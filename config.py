from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Groq (free tier — https://console.groq.com/)
    groq_api_key: Optional[str] = None

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: Optional[str] = None
    qdrant_collection: str = "study_chunks"

    # Embedding model (local, no API key needed)
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # Chunking
    chunk_size: int = 400          # target tokens per chunk
    chunk_overlap: int = 50        # overlap between chunks

    # Retrieval
    retrieval_top_k: int = 8

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()