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