import logging
import time
import uuid
from typing import List, Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from models.schemas import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    RecommendationRequest,
    RecommendationResponse,
    RestaurantCard,
    TitleRequest,
    TitleResponse,
)
from services.errors import UpstreamServiceError
from services.history_store import get_history_store
from services.openai_service import (
    generate_title,
    inputquery_to_vector,
    route_message,
    synthesize_chat_response,
    synthesize_response,
)
from services.pinecone_service import query_vector_store


# Configure logger to output to stdout/stderr
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize FastAPI application instance
app = FastAPI(
    title="Philadelphia Restaurant Recommendation API",
    description="Vector search and LLM-synthesized recommendation engine",
    version="1.0.0"
)

# Configure CORS Middleware to allow React/Vite frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

NO_MATCH_MESSAGE = (
    "I couldn't find any restaurants that match that request closely enough. "
    "Try a different cuisine or dish, or a broader description."
)


# ---------------------------------------------------------------------------
# Error handling shared by every endpoint
# ---------------------------------------------------------------------------

@app.exception_handler(UpstreamServiceError)
def handle_upstream_error(request: Request, exc: UpstreamServiceError) -> JSONResponse:
    # An external dependency failed: 502 Bad Gateway tells the client the problem is upstream,
    # not in their request. Details stay in the server log; the client gets a safe message.
    logger.error("Upstream failure from %s on %s: %s", exc.service, request.url.path, exc)
    return JSONResponse(
        status_code=502,
        content={"detail": f"The {exc.service} service is unavailable right now. Please try again in a moment."},
    )


@app.exception_handler(Exception)
def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Anything else is a bug on our side. HTTPException and validation errors (422) have their
    # own handlers in FastAPI, so they never reach this one.
    logger.error("Unexpected error on %s", request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again."},
    )


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

class StepTimer:
    """Records how long each step of a request takes, and logs it as one line at the end."""

    def __init__(self):
        self.timings = {}
        self._start = time.perf_counter()

    def run(self, step, func, **kwargs):
        step_start = time.perf_counter()
        try:
            return func(**kwargs)
        finally:
            self.timings[step] = (time.perf_counter() - step_start) * 1000

    def log(self, endpoint: str) -> None:
        total_s = time.perf_counter() - self._start
        steps = " ".join(f"{step}={ms:.0f}ms" for step, ms in self.timings.items())
        logger.info("Request timing (%s): %s total=%.1fs", endpoint, steps, total_s)


def run_search(
    timer: StepTimer,
    query: str,
    top_k: int,
    postal_code: Optional[str] = None,
    postal_codes: Optional[List[str]] = None,
) -> List[RestaurantCard]:
    """Embed the query and search Pinecone. Raises UpstreamServiceError if either service fails."""
    vector = timer.run("embed", inputquery_to_vector, userquery=query)
    return timer.run(
        "pinecone", query_vector_store,
        vector=vector,
        top_k=top_k,
        postal_code=postal_code,
        postal_codes=postal_codes,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/")
def read_root():
    """Health check root endpoint"""
    return {"status": "online", "message": "Philadelphia Restaurant API is running"}


@app.post("/api/recommend", response_model=RecommendationResponse)
def recommend_restaurants(payload: RecommendationRequest) -> RecommendationResponse:
    """One question in, one recommendation out. Nothing is remembered between requests."""

    logger.info("Received recommendation request for query: '%s' (Zip: %s)", payload.query, payload.postal_code)
    timer = StepTimer()

    try:
        restaurant_cards = run_search(
            timer, payload.query, payload.top_k or 5, postal_code=payload.postal_code
        )

        if not restaurant_cards:
            logger.warning("No matching restaurants retrieved for the recommendation request")
            return RecommendationResponse(query=payload.query, recommendation=NO_MATCH_MESSAGE, restaurants=[])

        synthesized_text = timer.run(
            "llm", synthesize_response,
            userquery=payload.query,
            restaurantCards=restaurant_cards
        )

        return RecommendationResponse(
            query=payload.query,
            recommendation=synthesized_text,
            restaurants=restaurant_cards
        )
    finally:
        timer.log("recommend")


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest) -> ChatResponse:
    """
    One turn of a conversation. Omit session_id to start a new conversation; send back the
    returned session_id to continue it. A turn is saved only if every step succeeds.
    """
    session_id = payload.session_id or uuid.uuid4()
    session_key = str(session_id)
    store = get_history_store()
    history = store.get(session_key)
    timer = StepTimer()

    logger.info("Chat message for session %s… (%d earlier messages)", session_key[:8], len(history))

    try:
        # 1. decide what to do: search (with a standalone query and zip codes), clarify, or off-topic
        decision = timer.run("route", route_message, message=payload.message, history=history)

        restaurant_cards: List[RestaurantCard] = []
        if decision.intent == "search":
            # 2. search with the rewritten query, focused on the zip codes found in the conversation
            restaurant_cards = run_search(
                timer, decision.search_query, payload.top_k or 5, postal_codes=decision.postal_codes
            )
            # 3. answer with the conversation and the restaurants, or say nothing fit
            if restaurant_cards:
                reply = timer.run(
                    "llm", synthesize_chat_response,
                    message=payload.message,
                    history=history,
                    restaurantCards=restaurant_cards
                )
            else:
                reply = NO_MATCH_MESSAGE
        else:
            # clarify / off_topic: the router already wrote the reply; no search, no gpt-4o
            reply = decision.reply

        # 4. every step succeeded, so save the turn (an exception above skips this line)
        store.append_turn(
            session_key,
            ChatMessage(role="user", content=payload.message),
            ChatMessage(
                role="assistant",
                content=reply,
                restaurants=[card.restaurant_name for card in restaurant_cards],
            ),
        )

        searched = decision.intent == "search"
        return ChatResponse(
            session_id=session_id,
            intent=decision.intent,
            reply=reply,
            restaurants=restaurant_cards,
            search_query=decision.search_query if searched else None,
            postal_codes=decision.postal_codes if searched else [],
        )
    finally:
        timer.log("chat")


@app.post("/api/title", response_model=TitleResponse)
def title(payload: TitleRequest) -> TitleResponse:
    """
    A short title for the conversation sidebar, written from the conversation's first message.
    Stateless: no session, no history. Returns 502 if OpenAI fails; the UI keeps its own title then.
    """
    timer = StepTimer()
    try:
        return TitleResponse(title=timer.run("title", generate_title, message=payload.message))
    finally:
        timer.log("title")
