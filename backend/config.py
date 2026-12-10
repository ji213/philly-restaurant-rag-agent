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
    OPENAI_EMBED_TIMEOUT_S: float = 8.0      # embedding the query normally takes < 0.5 s
    OPENAI_EMBED_MAX_RETRIES: int = 2
    OPENAI_CHAT_TIMEOUT_S: float = 30.0      # gpt-4o answer normally takes 3-10 s
    OPENAI_CHAT_MAX_RETRIES: int = 1
    PINECONE_TIMEOUT_S: float = 8.0          # vector search normally takes < 0.5 s

    ALLOWED_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    class Config:
        env_file = ".env"
        extra = "ignore"
    
settings = Settings()