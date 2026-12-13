from pinecone import Pinecone 
from config import settings
from models.schemas import RestaurantCard
from services.errors import UpstreamServiceError
from services.aggregation import aggregate_matches_by_restaurant, fetch_size_for
from typing import List, Optional
import logging

# Configure logger to output to stdout/stderr
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Instantiate module-level logger
logger = logging.getLogger(__name__)


# at Module level so this is initialized only Once when the module is loaded / server boots
# timeout applies to each attempt. The data-plane index uses the SDK's default retries:
# 3 attempts on connection errors and 408/429/500/502/503/504, backing off 1 s then 2 s.
# (A custom RetryConfig passed to Pinecone() is not forwarded to pc.Index(), so we rely on the default.)
try:
    pc = Pinecone(api_key=settings.PINECONE_API_KEY, timeout=settings.PINECONE_TIMEOUT_S)
    index = pc.Index(settings.PINECONE_INDEX_NAME)
    logger.info("Successfully connected to Pinecone index")
except Exception:
    logger.exception("Failed to connect to Pinecone client")
    raise

# Surrounding zip map
SURROUNDING_ZIP_MAP = {
    # Center City & Surrounds
    "19102": ["19102", "19103", "19107", "19146"],
    "19103": ["19103", "19102", "19107", "19106", "19146", "19130"],
    "19104": ["19104", "19146", "19130", "19143", "19131"],
    "19106": ["19106", "19107", "19123", "19147", "19103"],
    "19107": ["19107", "19102", "19103", "19106", "19123", "19147"],
    "19123": ["19123", "19106", "19107", "19130", "19122", "19125"],
    "19130": ["19130", "19103", "19123", "19104", "19121"],
    "19146": ["19146", "19103", "19104", "19147", "19145"],
    "19147": ["19147", "19106", "19107", "19146", "19148"],
    "19148": ["19148", "19147", "19145", "19146"],
    "19145": ["19145", "19148", "19146"],

    # Fishtown / River Wards
    "19125": ["19125", "19123", "19122", "19134"],
    "19122": ["19122", "19123", "19125", "19121"],

    # Manayunk & Northwest
    "19127": ["19127", "19128"],
    "19128": ["19128", "19127", "19119", "19144"],
    "19118": ["19118", "19119"],
    "19119": ["19118", "19119", "19128", "19144"],
}

def expand_zip_codes(postal_codes: List[str]) -> List[str]:
    """Each requested zip plus its neighbors from SURROUNDING_ZIP_MAP, without duplicates, in order."""
    expanded: List[str] = []
    for code in postal_codes:
        for zip_code in SURROUNDING_ZIP_MAP.get(code, [code]):
            if zip_code not in expanded:
                expanded.append(zip_code)
    return expanded


def _search(vector: List[float], top_k: int, filter_dict: Optional[dict]) -> List[RestaurantCard]:
    """One Pinecone query, grouped into restaurant cards (restaurants below MIN_MATCH_SCORE are dropped)."""
    fetch_k = fetch_size_for(top_k)
    logger.info("Executing Pinecone vector search (fetching %d reviews for top %d restaurants) ...", fetch_k, top_k)
    response = index.query(
        namespace=settings.PINECONE_NAMESPACE,
        vector=vector,
        top_k=fetch_k,
        include_metadata=True,
        filter=filter_dict
    )
    matches = response.get("matches", [])

    # collapse review-level matches into one card per restaurant
    restaurant_cards = aggregate_matches_by_restaurant(
        matches, top_k=top_k, min_score=settings.MIN_MATCH_SCORE
    )
    logger.info(
        "Retrieved %d review matches from Pinecone, grouped into %d restaurants",
        len(matches), len(restaurant_cards)
    )
    return restaurant_cards


def query_vector_store(
    vector: List[float],
    top_k: int = 5,
    postal_code: Optional[str] = None,
    postal_codes: Optional[List[str]] = None,
) -> List[RestaurantCard]:
    """
    Queries Pinecone vector store using query embedding vector and optional zip code filters.
    Returns up to top_k RestaurantCard objects, one per restaurant. An empty list
    means the search ran and found nothing; a Pinecone failure raises UpstreamServiceError.

    postal_code (one zip, from /api/recommend) and postal_codes (several, from the chat router)
    are combined, and each is widened to its neighboring zips. If the zip-filtered search finds
    no restaurant good enough, the search is repeated city-wide.

    The index holds one vector per review, so we over-fetch review matches and
    group them by restaurant before returning.
    """
    ## validate input vector is supplied; callers always pass one, so this is a programming error
    if not vector:
        raise ValueError("query_vector_store called without an embedding vector")

    requested = list(postal_codes or [])
    if postal_code and postal_code not in requested:
        requested.insert(0, postal_code)

    target_zips = expand_zip_codes(requested)
    filter_dict = {"postal_code": {"$in": target_zips}} if target_zips else None
    if filter_dict:
        logger.info("Applying multi-zip filter for %s: %s", requested, target_zips)

    # Query pinecone with exception handling
    try:
        restaurant_cards = _search(vector, top_k, filter_dict)

        ## fall back to a city-wide search when the zip filter leaves nothing worth recommending
        ## (no matches at all, or none above MIN_MATCH_SCORE)
        if not restaurant_cards and filter_dict:
            logger.warning("No restaurants passed in zips %s. Retrying city-wide search...", target_zips)
            restaurant_cards = _search(vector, top_k, None)

        return restaurant_cards

    except Exception as e:
        logger.exception("An error occurred while querying the Pinecone index.")
        raise UpstreamServiceError("Pinecone", "Vector search failed") from e
