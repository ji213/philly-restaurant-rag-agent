"""
calibrate_score_threshold.py
Measures real similarity scores from the live Pinecone index so MIN_MATCH_SCORE can be
chosen from data instead of guessed.

It runs a labeled set of queries through the same embedding + vector search + grouping
steps the API uses (gpt-4o is never called), prints each query's best and 5th-best
restaurant score, and suggests a threshold in the gap between queries that should match
and queries that shouldn't.

Cost: one text-embedding-3-small call per query (a fraction of a cent in total) and one
Pinecone query per query.

Usage (from the backend folder, with the venv active):
    python scripts/test/calibrate_score_threshold.py
    python scripts/test/calibrate_score_threshold.py "rooftop bar" "korean bbq"   # add your own queries
"""

import os
import sys
from typing import List, Optional, Tuple

# Run from anywhere: import the backend packages and read backend/.env
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)

from config import settings  # noqa: E402
from services.aggregation import aggregate_matches_by_restaurant, fetch_size_for  # noqa: E402

TOP_K = 5

# label -> queries
#   match: clearly in the dataset, should pass the threshold
#   rare:  real requests the data may cover thinly; check these by eye
#   none:  not restaurant requests, should be filtered out
LABELED_QUERIES = {
    "match": [
        "cheesesteak",
        "brunch with mimosas",
        "pizza with outdoor seating",
        "cheap tacos",
        "Italian restaurant for a date night",
        "coffee shop to work from",
        "best burgers",
        "Chinese food in Chinatown",
        "sports bar with wings",
        "bakery with good pastries",
    ],
    "rare": [
        "Ethiopian food",
        "vegan ramen",
        "oyster bar",
        "late night dim sum",
        "gluten free bakery",
    ],
    "none": [
        "car repair shop",
        "hiking trails near the city",
        "dog groomer",
        "cheap hotel downtown",
        "tax accountant",
        "where to buy a used couch",
        "laptop repair",
        "yoga studio",
    ],
}


def score_query(query: str, embed, index) -> Tuple[Optional[float], Optional[float], List[str]]:
    """Returns (best restaurant score, 5th restaurant score, top restaurant names) with no score floor."""
    vector = embed(query)
    response = index.query(
        namespace=settings.PINECONE_NAMESPACE,
        vector=vector,
        top_k=fetch_size_for(TOP_K),
        include_metadata=True,
    )
    matches = response.get("matches", []) if hasattr(response, "get") else getattr(response, "matches", [])
    cards = aggregate_matches_by_restaurant(matches, top_k=TOP_K, min_score=0.0)
    if not cards:
        return None, None, []
    return cards[0].score, cards[-1].score, [c.restaurant_name for c in cards[:3]]


def suggest_threshold(results) -> Optional[float]:
    """
    Picks a value in the gap between the weakest 'match' query and the strongest 'none' query.
    Leans toward the low side of the gap (one third of the way up) so real but thin matches
    survive; the prompt instruction filters anything borderline that gets through.
    Returns None if the two groups overlap.
    """
    match_tops = [r["top"] for r in results if r["label"] == "match" and r["top"] is not None]
    none_tops = [r["top"] for r in results if r["label"] == "none" and r["top"] is not None]
    if not match_tops or not none_tops:
        return None
    lowest_match, highest_none = min(match_tops), max(none_tops)
    if lowest_match <= highest_none:
        return None
    return round(highest_none + (lowest_match - highest_none) / 3, 3)


def print_report(results, metric: str) -> None:
    print(f"\nIndex: {settings.PINECONE_INDEX_NAME}   namespace: {settings.PINECONE_NAMESPACE}   metric: {metric}")
    if metric not in ("cosine", "dotproduct", "unknown"):
        print("WARNING: with this metric a LOWER score means a closer match, so a minimum-score floor is the wrong tool.")
    print(f"Current MIN_MATCH_SCORE: {settings.MIN_MATCH_SCORE}\n")

    header = f"{'label':<7} {'query':<38} {'best':>6} {'5th':>6}  top restaurants"
    print(header)
    print("-" * len(header) + "-" * 30)
    for label in ("match", "rare", "none", "custom"):
        rows = sorted((r for r in results if r["label"] == label),
                      key=lambda r: -(r["top"] if r["top"] is not None else -1))
        for r in rows:
            best = f"{r['top']:.3f}" if r["top"] is not None else "  -  "
            fifth = f"{r['fifth']:.3f}" if r["fifth"] is not None else "  -  "
            names = ", ".join(r["names"]) if r["names"] else "(no results)"
            print(f"{label:<7} {r['query'][:38]:<38} {best:>6} {fifth:>6}  {names}")
        if rows:
            print()

    match_tops = [r["top"] for r in results if r["label"] == "match" and r["top"] is not None]
    none_tops = [r["top"] for r in results if r["label"] == "none" and r["top"] is not None]
    if match_tops and none_tops:
        print(f"Weakest 'match' query best score : {min(match_tops):.3f}")
        print(f"Strongest 'none' query best score: {max(none_tops):.3f}")

    suggestion = suggest_threshold(results)
    if suggestion is None:
        print("\nNo clean gap: some 'none' queries score as high as real matches.")
        print("Look at the rows above before picking a value; leaving MIN_MATCH_SCORE at 0 is safe.")
        return

    print(f"\nSuggested MIN_MATCH_SCORE: {suggestion}")
    below = [r["query"] for r in results if r["label"] == "rare" and r["top"] is not None and r["top"] < suggestion]
    if below:
        print(f"  'rare' queries that would be filtered at this value: {', '.join(below)}")
        print("  If those results looked relevant above, lower the value until they pass.")
    print(f"\nTo apply it, add this line to backend/.env and restart the backend:\n  MIN_MATCH_SCORE={suggestion}")


def main() -> None:
    # Imported here so the helpers above can be tested without API keys or a network
    from services.openai_service import inputquery_to_vector
    from services.pinecone_service import pc, index

    custom = [q for q in sys.argv[1:] if q.strip()]
    total = sum(len(v) for v in LABELED_QUERIES.values()) + len(custom)
    print(f"Scoring {total} queries against the live index (embedding + vector search only, no gpt-4o)...")

    try:
        metric = pc.describe_index(name=settings.PINECONE_INDEX_NAME).metric
    except Exception as e:
        metric = "unknown"
        print(f"Could not read the index metric ({e}); assuming higher score = closer match.")

    results = []
    labeled = [(label, q) for label, queries in LABELED_QUERIES.items() for q in queries] + [("custom", q) for q in custom]
    for label, query in labeled:
        try:
            top, fifth, names = score_query(query, inputquery_to_vector, index)
        except Exception as e:
            print(f"  failed on {query!r}: {e}")
            top, fifth, names = None, None, []
        results.append({"label": label, "query": query, "top": top, "fifth": fifth, "names": names})

    print_report(results, str(metric))


if __name__ == "__main__":
    main()
