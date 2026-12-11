## service to control connections to open AI
import logging 
import httpx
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

# Connecting should be quick everywhere; a slow connect means OpenAI is unreachable
CONNECT_TIMEOUT_S = 3.0

# initialize connection client at module level.
# The SDK is the only retry layer: it retries connection errors, timeouts and
# 408/409/429/5xx with exponential backoff (honouring Retry-After), and fails
# immediately on 400/401/403/404/422, so bad requests are never retried.
# These client defaults fit the embedding call; the chat call overrides them below.
try:
    client = OpenAI(
        api_key=settings.OPENAI_API_KEY,
        timeout=httpx.Timeout(settings.OPENAI_EMBED_TIMEOUT_S, connect=CONNECT_TIMEOUT_S),
        max_retries=settings.OPENAI_EMBED_MAX_RETRIES,
    )
except Exception:
    logger.exception("Exception when trying to establish connection to Open AI client")
    raise

# Same connection pool, longer timeout and fewer retries for gpt-4o answers
chat_client = client.with_options(
    timeout=httpx.Timeout(settings.OPENAI_CHAT_TIMEOUT_S, connect=CONNECT_TIMEOUT_S),
    max_retries=settings.OPENAI_CHAT_MAX_RETRIES,
)


def inputquery_to_vector(userquery: str) -> List[float]:
    # function to convert users query into a vector
    # connection established at module level
    # Raises UpstreamServiceError if OpenAI fails, so callers never get a silent []

    if not userquery:
        # the request schema rejects empty queries, so reaching this is a programming error
        raise ValueError("inputquery_to_vector called with an empty query")

    # data tranformation on the input user query?

    # retries and timeout come from the client settings above
    try:
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=userquery
        )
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

    # send request to gpt-4o (chat_client carries the longer timeout and its retry count)
    try:
        response = chat_client.chat.completions.create(
                model="gpt-4o",
                messages= [
                    {
                        "role": "system",
                        "content": (
                            "You are an expert Philadelphia food content creator. "
                            "Synthesize recommendations based solely on the provided context. "
                            "If none of the provided restaurants actually fit the request, say so plainly "
                            "instead of recommending them, and suggest how the user could rephrase or broaden the search."
                        )
                    },
                    {
                        "role": "system",
                        "content": f"Retrieved Context:\n{context_string}"
                    },
                    {
                        "role":"user",
                        "content": userquery
                    }
                ],
                temperature=0.7
                #, max_tokens = 1000
        )
    except Exception as e:
        logger.exception("An exception occurred when attempting to synthesize the user response")
        raise UpstreamServiceError("OpenAI", "Chat completion request failed") from e

    # gather response; a missing or blank answer counts as a failed call
    synthesized_response: Optional[str] = response.choices[0].message.content if response.choices else None
    if not synthesized_response or not synthesized_response.strip():
        logger.error("OpenAI returned an empty chat completion")
        raise UpstreamServiceError("OpenAI", "Chat completion was empty")

    return synthesized_response