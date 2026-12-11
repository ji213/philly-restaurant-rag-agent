import logging
import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from models.schemas import RecommendationRequest, RecommendationResponse
from services.openai_service import inputquery_to_vector, synthesize_response
from services.pinecone_service import query_vector_store
from services.errors import UpstreamServiceError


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

@app.get("/")
def read_root():
    """Health check root endpoint"""
    return {"status": "online", "message": "Philadelphia Restaurant API is running"}


@app.post("/api/recommend", response_model=RecommendationResponse)
def recommend_restaurants(payload: RecommendationRequest) -> RecommendationResponse:
    """
        Orchestration from request to recommendation reesponse
    """

    logger.info("Received recommendation request for query: '%s' (Zip: %s)", payload.query, payload.postal_code)

    # Milliseconds spent in each step, logged as one line when the request ends (success or failure)
    timings = {}
    request_start = time.perf_counter()

    def timed(step, func, **kwargs):
        step_start = time.perf_counter()
        try:
            return func(**kwargs)
        finally:
            timings[step] = (time.perf_counter() - step_start) * 1000

    try:
        # Convert user text to vector (raises UpstreamServiceError on failure)
        vector = timed("embed", inputquery_to_vector, userquery=payload.query)

        # Query Pinecone db using vector + optional zip
        restaurant_cards = timed("pinecone", query_vector_store,
            vector=vector,
            top_k=payload.top_k or 5,
            postal_code=payload.postal_code
        )

        if not restaurant_cards:
            logger.warning("No matching restaurants retreived ...")
            return RecommendationResponse(
                query=payload.query,
                recommendation=(
                    "I couldn't find any restaurants that match that request closely enough. "
                    "Try a different cuisine or dish, or a broader description."
                ),
                restaurants=[]
            )
        
        #Synthesize recommendation
        synthesized_text = timed(
            "llm", synthesize_response,
            userquery=payload.query,
            restaurantCards=restaurant_cards
        )

        #Package and return final response payload
        return RecommendationResponse(
            query=payload.query,
            recommendation=synthesized_text,
            restaurants=restaurant_cards
        )
    except UpstreamServiceError as upstream_err:
        # An external dependency failed: 502 Bad Gateway tells the client the problem is upstream,
        # not in their request. Details stay in the server log; the client gets a safe message.
        logger.error("Upstream failure from %s: %s", upstream_err.service, upstream_err)
        raise HTTPException(
            status_code=502,
            detail=f"The {upstream_err.service} service is unavailable right now. Please try again in a moment."
        )
    except HTTPException:
        # Re-raise explicit HTTP exceptions so FastAPI handles status codes correctly
        raise
    except Exception:
        logger.exception("Unexpected error occurred during recommendation orchestration.")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred while generating recommendations..."
        )
    finally:
        total_s = time.perf_counter() - request_start
        steps = " ".join(f"{step}={ms:.0f}ms" for step, ms in timings.items())
        logger.info("Request timing: %s total=%.1fs", steps, total_s)

