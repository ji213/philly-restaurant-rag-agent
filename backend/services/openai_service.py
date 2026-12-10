## service to control connections to open AI
import logging 
import time
import random
from openai import OpenAI
from models.schemas import RestaurantCard
from typing import List, Optional
from config import settings
from services.errors import UpstreamServiceError

# Configure logger to output to stdout/stderr
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Instantiate module-level logger
logger = logging.getLogger(__name__)

# initialize connection client at module level
try:
    client = OpenAI(api_key=settings.OPENAI_API_KEY)
except Exception:
    logger.exception("Exception when trying to establish connection to Open AI client")
    raise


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
                logger.error(f"❌ Operation permanently failed after {max_retries} attempts. Error details: {str(e)}")
                raise e

            # what if initial delay is passed in as 0? default to 1
            sleep_time = delay + random.uniform(0.1, 1.0)

            logger.warning(f"⚠️ Operation failed on attempt {attempt + 1}. Retrying in {sleep_time:.2f} seconds...")

            time.sleep(sleep_time)
            delay *= 2




def inputquery_to_vector(userquery: str) -> List[float]:
    # function to convert users query into a vector
    # connection established at module level
    # Raises UpstreamServiceError if OpenAI fails, so callers never get a silent []

    if not userquery:
        # the request schema rejects empty queries, so reaching this is a programming error
        raise ValueError("inputquery_to_vector called with an empty query")

    # data tranformation on the input user query?

    # need to utilize retry logic on this
    try:
        response = retry_operation(
            lambda: client.embeddings.create(
            model="text-embedding-3-small",
            input=userquery
        ))
    except Exception as e:
        logger.exception("Exception occurred when attempting to embed the user query...")
        raise UpstreamServiceError("OpenAI", "Embedding request failed") from e

    # pull vector embedding, and treat an empty one as a failed call
    embedding_vector: List[float] = response.data[0].embedding if response.data else []
    if not embedding_vector:
        logger.error("OpenAI returned an empty embedding for the user query")
        raise UpstreamServiceError("OpenAI", "Embedding response was empty")

    return embedding_vector



def synthesize_response (userquery: str, restaurantCards: List[RestaurantCard]) -> str:
    #function to synthesize response
    # inputs restaurant cards object and users input query
    # generates a tailored response using gpt-4o or or gpt-4o-mini
    ## client.chat.completions.create()

    # Raises UpstreamServiceError if OpenAI fails, so an error is never returned as a recommendation

    # main.py handles the no-results case before calling this, so missing inputs are a programming error
    if not userquery or not restaurantCards:
        raise ValueError("synthesize_response called without a query or restaurant cards")

    # build out context string with RestaurantCards
    context_string = "\n\n".join([
        f"Restaurant: {card.restaurant_name}\n"
        f"Address: {card.full_address} (Zip: {card.postal_code})\n"
        f"Overall Rating: {card.stars_business} stars\n"
        f"Categories: {', '.join(card.categories)}\n"
        + "".join(f"Review {i}: {review}\n" for i, review in enumerate(card.reviews, start=1))
        for card in restaurantCards
    ])

    # send request to gpt-4o with retry logic
    try:
        response = retry_operation(
            lambda: client.chat.completions.create(
                model="gpt-4o",
                messages= [
                    {
                        "role": "system",
                        "content": "You are an expert Philadepelphia food content creator. Synthesize recommendations based soley on provided context"
                    },
                    {
                        "role": "system",
                        "content": f"Retreived Context:\n{context_string}"
                    },
                    {
                        "role":"user",
                        "content": userquery
                    }
                ],
                temperature=0.7
                #, max_tokens = 1000
        ))
    except Exception as e:
        logger.exception("An exception occurred when attempting to synthesize the user response")
        raise UpstreamServiceError("OpenAI", "Chat completion request failed") from e

    # gather response; a missing or blank answer counts as a failed call
    synthesized_response: Optional[str] = response.choices[0].message.content if response.choices else None
    if not synthesized_response or not synthesized_response.strip():
        logger.error("OpenAI returned an empty chat completion")
        raise UpstreamServiceError("OpenAI", "Chat completion was empty")

    return synthesized_response