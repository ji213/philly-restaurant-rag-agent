import os
import json
import logging
import time
import random
from datetime import datetime, timezone
from typing import Iterable, Optional, Set
from dotenv import load_dotenv
from pinecone import Index  # Import the class definition
from openai import OpenAI
from concurrent.futures import ThreadPoolExecutor
from utils.data_transformers import transform_review_to_payload
import threading


# Files written under the logs folder (relative to the working directory, normally backend/)
LOG_DIR = "logs"
FAILURE_LOG_NAME = "ingestion_failures.log"
FAILED_IDS_NAME = "failed_review_ids.txt"
FAILED_IDS_RETRYING_NAME = "failed_review_ids.retrying.txt"
CHECKPOINT_NAME = "ingest_checkpoint.json"


def retry_operation(operation, max_retries=3, initial_delay=2):
    ## helper function to retry failures

    if initial_delay <= 0:
        initial_delay = 1

    max_retries = int(max_retries)

    delay = initial_delay
    for attempt in range(max_retries):
        try:
            return operation()
        except Exception as e:
            if attempt == max_retries - 1:
                logging.error(f"❌ Operation permanently failed after {max_retries} attempts. Error details: {str(e)}")
                raise e

            # what if initial delay is passed in as 0? default to 1
            jitter = random.uniform(1.0, 3.0)
            sleep_time = delay * jitter

            logging.warning(f"⚠️ Operation failed on attempt {attempt + 1}. Retrying in {sleep_time:.2f} seconds...")

            time.sleep(sleep_time)
            delay *= 2


class IngestionState:
    """
    Thread-safe bookkeeping shared by the reader loop and the worker threads.

    -- Failed review IDs are appended to a replay file so they can be re-ingested
       later with --retry-failed, instead of re-running the whole review file.
    -- The checkpoint records the last review-file line whose batch has finished.
       Batches finish out of order, so the checkpoint only advances over an unbroken
       run of finished batches: every line at or before it is safe to skip on resume.
       A batch counts as finished once it succeeded OR its IDs were written to the
       replay file, so one bad batch can't stall the checkpoint forever.
    """

    def __init__(self, failed_ids_path: str, checkpoint_path: Optional[str], start_line: int,
                 review_path: str, namespace: str):
        self._lock = threading.Lock()
        self.failed_ids_path = failed_ids_path
        self.checkpoint_path = checkpoint_path
        self.review_path = review_path
        self.namespace = namespace

        self.last_completed_line = start_line
        self.failed_id_count = 0

        self._next_seq = 0       # next batch sequence number to hand out
        self._commit_seq = 0     # next batch sequence number the checkpoint is waiting on
        self._finished = {}      # seq -> end_line for batches finished out of order

    def next_batch_seq(self) -> int:
        """Called by the reader thread only, in file order."""
        seq = self._next_seq
        self._next_seq += 1
        return seq

    def record_failed_ids(self, review_ids: Iterable[str]) -> None:
        ids = [rid for rid in review_ids if rid]
        if not ids:
            return
        with self._lock:
            with open(self.failed_ids_path, "a", encoding="utf-8") as out:
                out.write("\n".join(ids) + "\n")
            self.failed_id_count += len(ids)

    def mark_batch_finished(self, seq: int, end_line: int) -> None:
        with self._lock:
            self._finished[seq] = end_line
            advanced = False
            while self._commit_seq in self._finished:
                self.last_completed_line = max(self.last_completed_line, self._finished.pop(self._commit_seq))
                self._commit_seq += 1
                advanced = True
            if advanced:
                self._write_checkpoint()

    def _write_checkpoint(self) -> None:
        # caller holds the lock
        if not self.checkpoint_path:
            return
        data = {
            "review_file": os.path.abspath(self.review_path),
            "namespace": self.namespace,
            "last_completed_line": self.last_completed_line,
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        # write to a temp file then swap, so a crash mid-write can't corrupt the checkpoint
        tmp_path = self.checkpoint_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as out:
            json.dump(data, out, indent=2)
        os.replace(tmp_path, self.checkpoint_path)


def load_checkpoint_line(checkpoint_path: str, review_path: str, namespace: str) -> int:
    """
    Returns the line to resume after, or 0 to start from the top.
    A checkpoint written for a different review file or namespace is ignored.
    """
    if not os.path.exists(checkpoint_path):
        return 0
    try:
        with open(checkpoint_path, "r", encoding="utf-8") as cp:
            data = json.load(cp)
    except Exception as e:
        logging.warning(f"⚠️ Could not read checkpoint {checkpoint_path}, starting from the top: {e}")
        print(f"⚠️ Could not read checkpoint {checkpoint_path}, starting from the top.")
        return 0

    if data.get("review_file") != os.path.abspath(review_path) or data.get("namespace") != namespace:
        logging.warning("⚠️ Checkpoint belongs to a different review file or namespace; starting from the top.")
        print("⚠️ Checkpoint belongs to a different review file or namespace; starting from the top.")
        return 0

    return int(data.get("last_completed_line", 0))


def read_failed_ids(*paths: str) -> Set[str]:
    """Union of review IDs in the given replay files (missing files are skipped)."""
    ids: Set[str] = set()
    for path in paths:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as src:
                ids.update(line.strip() for line in src if line.strip())
    return ids


def _append_failure_log(failure_log_path: str, title: str, details: str) -> None:
    with open(failure_log_path, "a", encoding="utf-8") as log_file:
        log_file.write(f"--- {title} ---\n{details}\n\n")


def process_and_upload_batch_worker(openai_client: OpenAI, index: Index, batch_data, namespace,
                                    failure_log_path, semaphore, state: IngestionState,
                                    batch_seq: int, end_line: int):
    """
    Worker function executed inside background threads.

    -- Ingest batch_data
    -- embed batch_data with text embedding model
    -- pass results in expected format into the pinecone vector db
    -- record the review IDs of anything that fails, then mark the batch finished
    """
    # randomized delay to ease pipeline
    time.sleep(random.uniform(0.1, 0.5))

    # Identify exactly which worker thread is executing this task
    thread_name = threading.current_thread().name

    try:
        logging.info(f"▶️ [{thread_name}] Starting batch {batch_seq} of size {len(batch_data)} (through line {end_line})...")

        if not batch_data:
            return

        # embed batch of x payloads into open AI model
        # The absolute technical limit is 2,048 input strings per API call.
        # response payload will have matrix
        #       -- index will match index of review from the input batch
        # use as little API calls as possible to minimize cost

        # list to assemble final payload for Pinecone
        output_payload = []
        chunk_size = int(os.getenv("PINECONE_CHUNK_SIZE", 100))

        # Extract just the review text strings
        review_to_embed = [row["metadata"]["review_text"] for row in batch_data]

        # One batch call
        response = retry_operation(
            lambda: openai_client.embeddings.create(
            model="text-embedding-3-small",
            input=review_to_embed
        ))

        # Map vector result from response back by positional index
        for i, row in enumerate(batch_data):
            # Structure the item exactly how Pinecone's client expects it
            output_payload.append({
                "id": row["id"],
                "values": response.data[i].embedding,
                "metadata": row["metadata"]
            })

        # now we have output_payload constructed, process into pinecone
        logging.info(f"🚀 [{thread_name}] Transmitting vectors to Pinecone Index under namespace '{namespace}'...")

        failed_chunks = 0
        for x in range(0, len(output_payload), chunk_size):
            chunk = output_payload[x: x + chunk_size]

            # push chunk
            try:
                retry_operation(
                    lambda: index.upsert(vectors=chunk, namespace=namespace)
                )
            except Exception as chunk_error:
                failed_chunks += 1
                state.record_failed_ids(item["id"] for item in chunk)
                _append_failure_log(
                    failure_log_path,
                    f"Chunk failure in batch {batch_seq} (items {x}-{x + len(chunk) - 1}, {len(chunk)} review IDs saved for retry)",
                    str(chunk_error),
                )

        if failed_chunks:
            logging.error(f"❌ [{thread_name}] Batch {batch_seq} finished with {failed_chunks} failed chunk(s); IDs saved for retry.")
        else:
            logging.info(f"✅ [{thread_name}] Batch {batch_seq} transmission completed successfully.")

    except Exception as worker_error:
        # Catch and trace any issues without crashing the main orchestrator thread.
        # Upserts are idempotent by review ID, so replaying the whole batch is safe.
        logging.error(f"❌ [{thread_name}] Batch {batch_seq} failed: {str(worker_error)}")
        state.record_failed_ids(row.get("id") for row in batch_data)
        _append_failure_log(
            failure_log_path,
            f"Batch {batch_seq} failure ({thread_name}, through line {end_line}, {len(batch_data)} review IDs saved for retry)",
            f"Error: {str(worker_error)}",
        )

    finally:
        # Mark finished first so the checkpoint can advance, then free the thread slot.
        # Releasing the semaphore inside 'finally' ensures the main loop can always continue.
        state.mark_batch_finished(batch_seq, end_line)
        semaphore.release()
        logging.info(f"🔓 [{thread_name}] Semaphore released. Active thread slots replenished.")


def process_review_pipeline(business_map: dict, openai_client: OpenAI, index: Index,
                            restart: bool = False, only_review_ids: Optional[Set[str]] = None,
                            review_path: Optional[str] = None) -> bool:
    """
    Streams the review file, batches Philadelphia reviews and hands batches to worker threads.

    -- Normal run: resumes after the saved checkpoint unless restart=True.
    -- Retry run (only_review_ids given): ingests just those review IDs, ignores and
       leaves the checkpoint untouched.

    Returns True if the whole review file was read, False if reading stopped early.
    """
    load_dotenv()

    # establish path for review file
    if review_path is None:
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        review_path = os.path.join(base_dir, 'Data', 'yelp_academic_dataset_review.json')

    # Configuration Parameters
    MAX_CONCURRENT_REQUESTS = int(os.getenv("MAX_CONCURRENT_REQUESTS", 5))
    BATCH_SIZE = int(os.getenv("BATCH_SIZE", 1000))

    # Pinecone will create this automatically
    NAMESPACE = os.getenv("PINECONE_NAMESPACE", "standard_namespace")

    os.makedirs(LOG_DIR, exist_ok=True)
    failure_log_path = os.path.join(LOG_DIR, FAILURE_LOG_NAME)
    failed_ids_path = os.path.join(LOG_DIR, FAILED_IDS_NAME)
    checkpoint_path = os.path.join(LOG_DIR, CHECKPOINT_NAME)

    retry_mode = only_review_ids is not None
    if retry_mode:
        start_line = 0
        print(f"\n🔁 Retry run: re-ingesting {len(only_review_ids)} previously failed review IDs (checkpoint ignored).")
    elif restart:
        start_line = 0
        print("\n⏮️ Restart requested: ignoring any checkpoint and reading from line 1.")
    else:
        start_line = load_checkpoint_line(checkpoint_path, review_path, NAMESPACE)
        if start_line:
            print(f"\n⏩ Checkpoint found: resuming after line {start_line:,} (use --restart to start over).")

    state = IngestionState(
        failed_ids_path=failed_ids_path,
        checkpoint_path=None if retry_mode else checkpoint_path,
        start_line=start_line,
        review_path=review_path,
        namespace=NAMESPACE,
    )

    # Init Throttling Semaphore
    # This guarantees no more than MAX_CONCURRENT_REQUESTS batches sit in RAM/Flight simultaneously
    semaphore = threading.BoundedSemaphore(MAX_CONCURRENT_REQUESTS)

    current_batch = []
    line_no = start_line
    queued_reviews = 0
    bad_lines = 0
    remaining_ids = set(only_review_ids) if retry_mode else None
    read_completed = False

    def submit_batch(executor, batch, end_line):
        seq = state.next_batch_seq()
        # Block the main thread here if all background slots are full
        semaphore.acquire()
        executor.submit(
            process_and_upload_batch_worker,
            openai_client, index, batch, NAMESPACE, failure_log_path, semaphore, state, seq, end_line
        )

    print(f"\nInitializing ThreadPoolExecutor with max_workers={MAX_CONCURRENT_REQUESTS}...")

    try:
        with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_REQUESTS, thread_name_prefix="ReviewWorker") as executor:
            with open(review_path, "r", encoding="utf-8") as review_file:
                for line_no, line in enumerate(review_file, start=1):
                    # Resume: skip lines already covered by the checkpoint
                    if line_no <= start_line:
                        continue

                    try:
                        if not line.strip():
                            continue

                        rev = json.loads(line)

                        if retry_mode:
                            rid = rev.get("review_id")
                            if rid not in remaining_ids:
                                continue
                            remaining_ids.discard(rid)
                        elif rev.get("business_id") not in business_map:
                            continue

                        payload = transform_review_to_payload(rev, business_map)
                        if payload:
                            current_batch.append(payload)
                            queued_reviews += 1

                        if len(current_batch) >= BATCH_SIZE:
                            submit_batch(executor, current_batch, line_no)
                            #Refresh variable for next batch
                            current_batch = []

                        # Retry run: stop reading once every requested ID has been found
                        if retry_mode and not remaining_ids:
                            break

                    except json.JSONDecodeError as decode_err:
                        bad_lines += 1
                        logging.error(f"❌ Malformed JSON at line {line_no}: {decode_err}")
                        _append_failure_log(failure_log_path, f"Parsing error at line {line_no}", f"Error details: {str(decode_err)}")
                    except Exception as row_error:
                        bad_lines += 1
                        logging.error(f"❌ Unexpected error at line {line_no}: {row_error}")
                        _append_failure_log(failure_log_path, f"Unexpected error at line {line_no}", f"Error details: {str(row_error)}")

                #Final sweep for trailing records
                if current_batch:
                    submit_batch(executor, current_batch, line_no)
                    current_batch = []

                read_completed = True

                # Lines after the last batch held no Philadelphia reviews; once every batch
                # before them finishes, this empty marker lets the checkpoint reach the last line.
                state.mark_batch_finished(state.next_batch_seq(), line_no)

    except FileNotFoundError:
        logging.error(f"❌ ERROR: Review file not found at {review_path}")
        print(f"❌ ERROR: Review file not found at {review_path}")
    except Exception as file_error:
        logging.error(f"❌ CRITICAL FILE SYSTEM ERROR at line {line_no}: {str(file_error)}")
        print(f"❌ CRITICAL FILE SYSTEM ERROR at line {line_no}: {str(file_error)}")

    # ---- Run summary ----
    print("\n🏁 Pipeline finished. All worker threads shut down.")
    print(f"   Reviews queued for upload : {queued_reviews:,}")
    print(f"   Malformed / skipped lines : {bad_lines:,}")
    print(f"   Review IDs saved for retry: {state.failed_id_count:,}"
          + (f"  -> {failed_ids_path} (run with --retry-failed)" if state.failed_id_count else ""))
    if retry_mode and remaining_ids:
        print(f"   ⚠️ {len(remaining_ids):,} requested IDs were not found in the review file.")
    if not retry_mode:
        print(f"   Checkpoint                : line {state.last_completed_line:,} ({checkpoint_path})")
    if not read_completed:
        print("   ⚠️ Reading stopped before the end of the file; re-run to resume from the checkpoint.")

    logging.info(
        f"Pipeline summary: queued={queued_reviews}, bad_lines={bad_lines}, "
        f"failed_ids={state.failed_id_count}, checkpoint={state.last_completed_line}, read_completed={read_completed}"
    )

    return read_completed
