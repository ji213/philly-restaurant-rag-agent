from pydantic import field_validator
from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    OPENAI_API_KEY: str
    PINECONE_API_KEY: str
    PINECONE_INDEX_NAME: str = "philly-restaurants"
    PINECONE_NAMESPACE: str = "philadelphia-food"
    MAX_CONCURRENT_REQUESTS: int = 5

    # Timeouts (seconds) and retry counts for outside services. The SDKs retry only
    # transient failures (connection errors, timeouts, 408/429/5xx), never 400/401/404.
    # Each can be overridden in .env.
    OPENAI_EMBED_TIMEOUT_S: float = 15.0     # normally < 0.5 s, but the first call after startup can take ~7 s
    OPENAI_EMBED_MAX_RETRIES: int = 2
    OPENAI_CHAT_TIMEOUT_S: float = 30.0      # gpt-4o answer normally takes 3-10 s
    OPENAI_CHAT_MAX_RETRIES: int = 1
    PINECONE_TIMEOUT_S: float = 8.0          # vector search normally takes < 0.5 s

    # Minimum similarity score a restaurant's best-matching review needs to be recommended.
    # 0.0 disables the filter. Pick the value with scripts/test/calibrate_score_threshold.py.
    MIN_MATCH_SCORE: float = 0.0

    # Chat router: classifies each chat message and rewrites follow-ups into a standalone search.
    # If it fails or times out, the message is searched as typed, so it never blocks a turn.
    OPENAI_ROUTER_MODEL: str = "gpt-4o-mini"
    OPENAI_ROUTER_TIMEOUT_S: float = 5.0
    OPENAI_ROUTER_MAX_RETRIES: int = 1

    # Conversation history (kept in memory; a session ends when it is idle past the TTL)
    HISTORY_MAX_MESSAGES: int = 20        # messages kept per session
    HISTORY_PROMPT_MESSAGES: int = 6      # most recent messages sent to the models
    HISTORY_TTL_S: int = 24 * 3600        # idle time before a session is forgotten
    HISTORY_MAX_SESSIONS: int = 1000      # memory cap; the least recently used session is dropped

    # Prompt size: each review snippet sent to the models is cut to this many characters
    REVIEW_SNIPPET_MAX_CHARS: int = 600

    ALLOWED_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    @field_validator("MIN_MATCH_SCORE", mode="before")
    @classmethod
    def blank_score_means_no_filter(cls, value):
        """A missing or blank MIN_MATCH_SCORE= line in .env falls back to 0.0 (no filtering)."""
        if value is None or (isinstance(value, str) and not value.strip()):
            return 0.0
        return value

    class Config:
        env_file = ".env"
        extra = "ignore"
    
settings = Settings()