"""
Step 3: Generate embeddings for each chunk using a local sentence-transformer.

We use 'all-MiniLM-L6-v2':
  - 384-dimensional vectors
  - Fast, runs on CPU, no API key needed
  - Good semantic quality for RAG
"""

from functools import lru_cache
from typing import List

import numpy as np
from sentence_transformers import SentenceTransformer

from app.config import settings


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    """Load the model once and cache it for the process lifetime."""
    return SentenceTransformer(settings.embedding_model)


def embed_texts(texts: List[str]) -> List[List[float]]:
    """
    Embed a list of strings and return a list of float vectors.
    Normalises each vector to unit length (standard for cosine similarity).
    """
    model = _get_model()
    embeddings: np.ndarray = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True,   # unit vectors → cosine = dot product
        batch_size=32,
        show_progress_bar=False,
    )
    return embeddings.tolist()


def embed_query(query: str) -> List[float]:
    """Embed a single query string."""
    return embed_texts([query])[0]
