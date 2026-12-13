## service to control connections to open AI
import logging 
import httpx
from openai import OpenAI
from models.schemas import ChatMessage, RestaurantCard, RouteDecision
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

# Same pool again, short timeout for the chat router: it must be quick, and it has a fallback
router_client = client.with_options(
    timeout=httpx.Timeout(settings.OPENAI_ROUTER_TIMEOUT_S, connect=CONNECT_TIMEOUT_S),
    max_retries=settings.OPENAI_ROUTER_MAX_RETRIES,
)

RECOMMENDER_SYSTEM_PROMPT = (
    "You are an expert Philadelphia food content creator. "
    "Synthesize recommendations based solely on the provided context. "
    "If none of the provided restaurants actually fit the request, say so plainly "
    "instead of recommending them, and suggest how the user could rephrase or broaden the search."
)

CHAT_GUIDANCE = (
    " You are in an ongoing conversation: use the earlier messages to understand what the user means, "
    "refer back to them naturally, and avoid repeating restaurants you already described unless asked."
)

ROUTER_SYSTEM_PROMPT = """You route messages for a Philadelphia restaurant recommendation chat.
Read the conversation so far and the user's newest message, then return:

intent:
- "search": the user wants restaurant, food or drink recommendations in Philadelphia. This includes short
  requests like "pizza" or "cheap tacos" and follow-ups like "any open late?" or "what about Italian instead?".
  When in doubt between search and clarify, choose search.
- "clarify": there is nothing searchable yet (for example "food", "hmm", "idk", "hello") and the conversation
  gives no topic to build on.
- "off_topic": the request is not about restaurants, food or drink (for example car repair, homework, poems).

search_query (only for "search", otherwise null): one standalone search phrase that combines the newest
message with any earlier details that still apply (cuisine, price, vibe, dish, occasion), written so it makes
sense without the conversation. Describe the food and experience; do not include zip codes.

postal_codes: if the user mentions a Philadelphia neighborhood, landmark, area or zip code, in this message or
earlier in the conversation when it still applies, list the Philadelphia zip codes (5 digits, starting with 191)
that best cover it: usually 1 to 4. For a broad area such as "South Philly" list its main zip codes.
Return an empty list if no location applies or the user asks for anywhere in the city.

reply (only for "clarify" and "off_topic", otherwise null): one or two short, friendly sentences. For "clarify",
ask what kind of food, dish, price or vibe they want. For "off_topic", say you can only help with Philadelphia
restaurants and food, and invite a food question."""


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



def truncate_snippet(text: str, limit: int) -> str:
    """Cut text to at most `limit` characters, at the last space, and mark the cut with an ellipsis."""
    if limit <= 0 or len(text) <= limit:
        return text
    cut = text[:limit]
    # back up to the last space so no word is split; keep the hard cut if there is no space at all
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:.-") + "…"


def build_context_string(restaurantCards: List[RestaurantCard]) -> str:
    """Format restaurant cards for the model prompt. Review snippets are capped to keep the prompt small;
    the cards themselves (sent to the UI) keep the full text."""
    limit = settings.REVIEW_SNIPPET_MAX_CHARS
    return "\n\n".join([
        f"Restaurant: {card.restaurant_name}\n"
        f"Address: {card.full_address} (Zip: {card.postal_code})\n"
        f"Overall Rating: {card.stars_business} stars\n"
        f"Categories: {', '.join(card.categories)}\n"
        + "".join(
            f"Review {i}: {truncate_snippet(review, limit)}\n"
            for i, review in enumerate(card.reviews, start=1)
        )
        for card in restaurantCards
    ])


def _history_as_messages(history: List[ChatMessage]) -> List[dict]:
    """The most recent messages in OpenAI chat format. Assistant turns also list the restaurants shown,
    so the model knows what "those" or "the second one" refers to."""
    recent = history[-settings.HISTORY_PROMPT_MESSAGES:] if settings.HISTORY_PROMPT_MESSAGES > 0 else []
    messages = []
    for msg in recent:
        content = msg.content
        if msg.role == "assistant" and msg.restaurants:
            content += "\n(Restaurants shown: " + ", ".join(msg.restaurants) + ")"
        messages.append({"role": msg.role, "content": content})
    return messages


def route_message(message: str, history: List[ChatMessage]) -> RouteDecision:
    """
    Decide what to do with a chat message: search (with a standalone query and any zip codes),
    ask for more detail, or redirect an off-topic request.

    Never raises: if the router fails in any way, the message is searched exactly as typed.
    """
    fallback = RouteDecision(intent="search", search_query=message)

    try:
        response = router_client.chat.completions.parse(
            model=settings.OPENAI_ROUTER_MODEL,
            messages=[
                {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
                *_history_as_messages(history),
                {"role": "user", "content": message},
            ],
            response_format=RouteDecision,
            temperature=0,
        )
        choice = response.choices[0].message if response.choices else None
        decision = choice.parsed if choice else None
    except Exception:
        logger.warning("Chat router failed; searching the message as typed", exc_info=True)
        return fallback

    if decision is None:
        # covers a refusal or an answer that did not match the schema
        logger.warning("Chat router returned no usable decision; searching the message as typed")
        return fallback

    # fill in anything the model left out, so callers can rely on the fields they need
    if decision.intent == "search" and not (decision.search_query or "").strip():
        decision.search_query = message
    if decision.intent != "search" and not (decision.reply or "").strip():
        decision.reply = (
            "Could you tell me a bit more about what you're in the mood for? "
            "A cuisine, a dish, a price range or a neighborhood all help."
        )

    logger.info(
        "Chat router: intent=%s search_query=%r postal_codes=%s",
        decision.intent, decision.search_query, decision.postal_codes
    )
    return decision


TITLE_SYSTEM_PROMPT = (
    "Write a short title (2 to 5 words ideal but okay if its up to 9) for a restaurant-recommendation conversation that starts with "
    "the user's message below. Use sentence case, keep neighborhoods and dishes, "
    "and reply with the title alone: no quotes, no trailing punctuation, no emoji."
)

TITLE_MAX_CHARS = 60


def clean_title(raw: str) -> str:
    """Tidy a model-written title: one line, no wrapping quotes or trailing punctuation, capped length."""
    title = " ".join(raw.split())          # collapse newlines and repeated spaces
    title = title.strip(" \"'`*")          # drop wrapping quotes or markdown bold
    title = title.rstrip(".!?:;,")
    if len(title) > TITLE_MAX_CHARS:
        title = truncate_snippet(title, TITLE_MAX_CHARS)
    return title


def generate_title(message: str) -> str:
    """
    Write a short sidebar title for a conversation from its first message, with gpt-4o-mini.
    Raises UpstreamServiceError on any failure; the frontend then keeps its own trimmed title.
    """
    try:
        response = router_client.chat.completions.create(
            model=settings.OPENAI_ROUTER_MODEL,
            messages=[
                {"role": "system", "content": TITLE_SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ],
            temperature=0.3,
            max_tokens=20,
        )
    except Exception as e:
        logger.warning("Title generation failed", exc_info=True)
        raise UpstreamServiceError("OpenAI", "Title request failed") from e

    raw: Optional[str] = response.choices[0].message.content if response.choices else None
    title = clean_title(raw or "")
    if not title:
        raise UpstreamServiceError("OpenAI", "Title was empty")
    return title


def _complete(messages: List[dict]) -> str:
    """Send messages to gpt-4o and return the answer text, raising UpstreamServiceError on any failure."""
    try:
        response = chat_client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            temperature=0.7
        )
    except Exception as e:
        logger.exception("An exception occurred when attempting to synthesize the user response")
        raise UpstreamServiceError("OpenAI", "Chat completion request failed") from e

    # a missing or blank answer counts as a failed call
    answer: Optional[str] = response.choices[0].message.content if response.choices else None
    if not answer or not answer.strip():
        logger.error("OpenAI returned an empty chat completion")
        raise UpstreamServiceError("OpenAI", "Chat completion was empty")
    return answer


def synthesize_chat_response(message: str, history: List[ChatMessage], restaurantCards: List[RestaurantCard]) -> str:
    """
    Answer the newest chat message using the recent conversation and the retrieved restaurants.
    Raises UpstreamServiceError if OpenAI fails.
    """
    if not message or not restaurantCards:
        raise ValueError("synthesize_chat_response called without a message or restaurant cards")

    return _complete([
        {"role": "system", "content": RECOMMENDER_SYSTEM_PROMPT + CHAT_GUIDANCE},
        *_history_as_messages(history),
        {"role": "system", "content": f"Retrieved Context:\n{build_context_string(restaurantCards)}"},
        {"role": "user", "content": message},
    ])


def synthesize_response (userquery: str, restaurantCards: List[RestaurantCard]) -> str:
    #function to synthesize response
    # inputs restaurant cards object and users input query
    # generates a tailored response using gpt-4o or or gpt-4o-mini
    ## client.chat.completions.create()

    # Raises UpstreamServiceError if OpenAI fails, so an error is never returned as a recommendation

    # main.py handles the no-results case before calling this, so missing inputs are a programming error
    if not userquery or not restaurantCards:
        raise ValueError("synthesize_response called without a query or restaurant cards")

    return _complete([
        {"role": "system", "content": RECOMMENDER_SYSTEM_PROMPT},
        {"role": "system", "content": f"Retrieved Context:\n{build_context_string(restaurantCards)}"},
        {"role": "user", "content": userquery},
    ])