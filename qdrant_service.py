"""
Steps 4 & 5: Qdrant integration.

  - ensure_collection : create the collection if it doesn't exist
  - upsert_chunks     : store chunk vectors + metadata
  - search_chunks     : query for the most relevant chunks
  - collection_info   : basic stats
"""

from typing import List, Optional

from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse
from qdrant_client.models import (
    Distance,
    PointStruct,
    VectorParams,
    Filter,
    FieldCondition,
    MatchValue,
)

from app.config import settings
from app.models.schemas import Chunk, RetrievedChunk, CollectionInfo


# ---------------------------------------------------------------------------
# Client (module-level singleton)
# ---------------------------------------------------------------------------

def _make_client() -> QdrantClient:
    kwargs = {"url": settings.qdrant_url}
    if settings.qdrant_api_key:
        kwargs["api_key"] = settings.qdrant_api_key
    return QdrantClient(**kwargs)


_client: Optional[QdrantClient] = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = _make_client()
    return _client


# ---------------------------------------------------------------------------
# Collection management
# ---------------------------------------------------------------------------

def ensure_collection(recreate: bool = False) -> None:
    """Create the Qdrant collection if it does not already exist."""
    client = get_client()
    name = settings.qdrant_collection

    existing = {c.name for c in client.get_collections().collections}

    if name in existing and recreate:
        client.delete_collection(name)
        existing.discard(name)

    if name not in existing:
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(
                size=settings.embedding_dim,
                distance=Distance.COSINE,
            ),
        )


def get_collection_info() -> CollectionInfo:
    client = get_client()
    name = settings.qdrant_collection
    try:
        info = client.get_collection(name)
        return CollectionInfo(
            name=name,
            vectors_count=info.vectors_count or 0,
            status=str(info.status),
        )
    except Exception:
        return CollectionInfo(name=name, vectors_count=0, status="not_found")


# ---------------------------------------------------------------------------
# Upsert
# ---------------------------------------------------------------------------

def upsert_chunks(chunks: List[Chunk], embeddings: List[List[float]]) -> int:
    """
    Store chunk vectors in Qdrant.  The chunk text and metadata go into the
    payload so we can reconstruct them at retrieval time without a separate DB.
    """
    ensure_collection()
    client = get_client()

    points = [
        PointStruct(
            id=chunk.id,
            vector=embedding,
            payload={
                "text": chunk.text,
                "source": chunk.source,
                "chunk_index": chunk.chunk_index,
                "token_count": chunk.token_count,
            },
        )
        for chunk, embedding in zip(chunks, embeddings)
    ]

    # Qdrant expects string UUIDs; PointStruct id can be str or int
    client.upsert(collection_name=settings.qdrant_collection, points=points)
    return len(points)


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------

def search_chunks(
    query_vector: List[float],
    top_k: int = 8,
    source_filter: Optional[str] = None,
) -> List[RetrievedChunk]:
    """
    Search for the most semantically similar chunks.

    Optionally filter by source filename so you can target a single document.
    """
    client = get_client()

    query_filter = None
    if source_filter:
        query_filter = Filter(
            must=[FieldCondition(key="source", match=MatchValue(value=source_filter))]
        )

    results = client.search(
        collection_name=settings.qdrant_collection,
        query_vector=query_vector,
        limit=top_k,
        query_filter=query_filter,
        with_payload=True,
    )

    return [
        RetrievedChunk(
            id=str(hit.id),
            text=hit.payload["text"],
            source=hit.payload["source"],
            chunk_index=hit.payload["chunk_index"],
            score=round(hit.score, 4),
        )
        for hit in results
    ]


def clear_collection() -> int:
    """Delete all points from the collection (useful for a fresh upload)."""
    client = get_client()
    name = settings.qdrant_collection
    info = client.get_collection(name)
    count = info.vectors_count or 0
    client.delete_collection(name)
    ensure_collection()
    return count
