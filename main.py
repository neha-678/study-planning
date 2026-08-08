"""
StudyPlan AI — single-file backend (flat layout, no app/ folder needed)
Run with:  uvicorn main:app --reload --port 8000
"""

# ─────────────────────────────────────────────────────────────────────────────
# 0. Config  (reads from .env in the same folder)
# ─────────────────────────────────────────────────────────────────────────────
from pydantic_settings import BaseSettings
from typing import Optional, List


class Settings(BaseSettings):
    groq_api_key: Optional[str] = None
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: Optional[str] = None
    qdrant_collection: str = "study_chunks"
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dim: int = 384
    chunk_size: int = 400
    chunk_overlap: int = 50
    retrieval_top_k: int = 8

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()


# ─────────────────────────────────────────────────────────────────────────────
# 1. Schemas  (Pydantic models)
# ─────────────────────────────────────────────────────────────────────────────
from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    filename: str
    num_chunks: int
    collection: str
    message: str


class Chunk(BaseModel):
    id: str
    text: str
    source: str
    chunk_index: int
    token_count: int


class RetrievedChunk(BaseModel):
    id: str
    text: str
    source: str
    chunk_index: int
    score: float


class RetrievalRequest(BaseModel):
    query: str = Field(..., min_length=3)
    top_k: int = Field(8, ge=1, le=20)


class RetrievalResponse(BaseModel):
    query: str
    chunks: List[RetrievedChunk]


class StudyTopic(BaseModel):
    topic: str
    summary: str
    key_concepts: List[str]
    suggested_duration_minutes: int
    priority: str
    source_chunks: List[str]


class StudyPlanRequest(BaseModel):
    query: str = Field(..., min_length=3)
    days_available: int = Field(7, ge=1, le=30)
    hours_per_day: float = Field(2.0, ge=0.5, le=8.0)


class DailySchedule(BaseModel):
    day: int
    topics: List[str]
    total_minutes: int


class StudyPlan(BaseModel):
    goal: str
    total_topics: int
    total_hours: float
    topics: List[StudyTopic]
    daily_schedule: List[DailySchedule]
    study_tips: List[str]


class StudyPlanResponse(BaseModel):
    query: str
    plan: StudyPlan
    retrieved_chunks: List[RetrievedChunk]


class CollectionInfo(BaseModel):
    name: str
    vectors_count: int
    status: str


# ─────────────────────────────────────────────────────────────────────────────
# 2. Document service  (extract text + chunk)
# ─────────────────────────────────────────────────────────────────────────────
import re
import uuid
from pathlib import Path


def extract_text_from_pdf(file_bytes: bytes) -> str:
    import fitz  # PyMuPDF
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = []
    for i, page in enumerate(doc):
        text = page.get_text("text").strip()
        if text:
            pages.append(f"[Slide {i+1}] {text}")
    return "\n".join(pages)


def extract_text(file_bytes: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_bytes)
    elif ext in {".txt", ".md", ".rst"}:
        return file_bytes.decode("utf-8", errors="replace")
    else:
        raise ValueError(f"Unsupported file type: {ext}. Use PDF or text files.")


def approx_token_count(text: str) -> int:
    return int(len(text.split()) / 1.3)


def split_into_paragraphs(text: str) -> List[str]:
    raw = re.split(r"\n+", text)
    cleaned = [re.sub(r"\s+", " ", p).strip() for p in raw if len(p.strip()) > 10]
    # Merge short segments so slide decks get meaningful chunks
    merged = []
    buffer = ""
    for p in cleaned:
        buffer = (buffer + " " + p).strip()
        if len(buffer.split()) >= 30:
            merged.append(buffer)
            buffer = ""
    if buffer:
        merged.append(buffer)
    return merged


def chunk_text(text: str, source: str) -> List[Chunk]:
    target = settings.chunk_size
    overlap = settings.chunk_overlap
    paragraphs = split_into_paragraphs(text)
    chunks: List[Chunk] = []
    buffer: List[str] = []
    buffer_tokens = 0
    chunk_index = 0

    def flush(buf: List[str], idx: int) -> Chunk:
        t = " ".join(buf)
        return Chunk(id=str(uuid.uuid4()), text=t, source=source,
                     chunk_index=idx, token_count=approx_token_count(t))

    def trim_overlap(buf: List[str]) -> List[str]:
        words = " ".join(buf).split()
        kept = words[-overlap:] if len(words) > overlap else words
        return [" ".join(kept)] if kept else []

    for para in paragraphs:
        para_tokens = approx_token_count(para)
        if para_tokens > target:
            for sent in re.split(r"(?<=[.!?])\s+", para):
                s_tok = approx_token_count(sent)
                if buffer_tokens + s_tok > target and buffer:
                    chunks.append(flush(buffer, chunk_index)); chunk_index += 1
                    buffer = trim_overlap(buffer); buffer_tokens = approx_token_count(" ".join(buffer))
                buffer.append(sent); buffer_tokens += s_tok
        else:
            if buffer_tokens + para_tokens > target and buffer:
                chunks.append(flush(buffer, chunk_index)); chunk_index += 1
                buffer = trim_overlap(buffer); buffer_tokens = approx_token_count(" ".join(buffer))
            buffer.append(para); buffer_tokens += para_tokens

    if buffer:
        chunks.append(flush(buffer, chunk_index))
    return chunks


# ─────────────────────────────────────────────────────────────────────────────
# 3. Embedding service
# ─────────────────────────────────────────────────────────────────────────────
from functools import lru_cache
import numpy as np


@lru_cache(maxsize=1)
def _get_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(settings.embedding_model)


def embed_texts(texts: List[str]) -> List[List[float]]:
    model = _get_model()
    embeddings: np.ndarray = model.encode(
        texts, convert_to_numpy=True, normalize_embeddings=True,
        batch_size=32, show_progress_bar=False,
    )
    return embeddings.tolist()


def embed_query(query: str) -> List[float]:
    return embed_texts([query])[0]


# ─────────────────────────────────────────────────────────────────────────────
# 4 & 5. Qdrant service
# ─────────────────────────────────────────────────────────────────────────────
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams, Filter, FieldCondition, MatchValue

_qdrant_client: Optional[QdrantClient] = None


def get_client() -> QdrantClient:
    global _qdrant_client
    if _qdrant_client is None:
        kwargs = {"url": settings.qdrant_url}
        if settings.qdrant_api_key:
            kwargs["api_key"] = settings.qdrant_api_key
        _qdrant_client = QdrantClient(**kwargs)
    return _qdrant_client


def ensure_collection(recreate: bool = False) -> None:
    client = get_client()
    name = settings.qdrant_collection
    existing = {c.name for c in client.get_collections().collections}
    if name in existing and recreate:
        client.delete_collection(name); existing.discard(name)
    if name not in existing:
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(size=settings.embedding_dim, distance=Distance.COSINE),
        )


def get_collection_info() -> CollectionInfo:
    client = get_client()
    name = settings.qdrant_collection
    try:
        info = client.get_collection(name)
        return CollectionInfo(name=name, vectors_count=client.count(name).count or 0, status=str(info.status))
    except Exception:
        return CollectionInfo(name=name, vectors_count=0, status="not_found")


def upsert_chunks(chunks: List[Chunk], embeddings: List[List[float]]) -> int:
    ensure_collection()
    client = get_client()
    points = [
        PointStruct(id=c.id, vector=e,
                    payload={"text": c.text, "source": c.source,
                             "chunk_index": c.chunk_index, "token_count": c.token_count})
        for c, e in zip(chunks, embeddings)
    ]
    client.upsert(collection_name=settings.qdrant_collection, points=points)
    return len(points)


def search_chunks(query_vector: List[float], top_k: int = 8,
                  source_filter: Optional[str] = None) -> List[RetrievedChunk]:
    client = get_client()
    query_filter = None
    if source_filter:
        query_filter = Filter(must=[FieldCondition(key="source", match=MatchValue(value=source_filter))])
    results = client.search(
        collection_name=settings.qdrant_collection,
        query_vector=query_vector,
        limit=top_k,
        query_filter=query_filter,
        with_payload=True,
    )
    return [RetrievedChunk(id=str(h.id), text=h.payload["text"], source=h.payload["source"],
                           chunk_index=h.payload["chunk_index"], score=round(h.score, 4))
            for h in results]


def clear_collection() -> int:
    client = get_client()
    name = settings.qdrant_collection
    info = client.get_collection(name)
    count = info.vectors_count or 0
    client.delete_collection(name)
    ensure_collection()
    return count


# ─────────────────────────────────────────────────────────────────────────────
# 6. Study plan service  (Groq LLM)
# ─────────────────────────────────────────────────────────────────────────────
import json
import os

SYSTEM_PROMPT = """You are an expert academic tutor and study plan designer.
Given source material chunks and a student's study goal, create a structured
study plan in JSON format.
Rules:
- Reference actual concepts from the source material
- Respect the time constraints provided
- Put foundational topics first, advanced ones later
- Each topic should have clear, concrete key concepts
You MUST respond with ONLY valid JSON — no markdown fences, no commentary."""


def _build_user_prompt(query: str, chunks: List[RetrievedChunk], days: int, hours_per_day: float) -> str:
    total_minutes = int(days * hours_per_day * 60)
    context = "\n\n---\n\n".join(
        f"[Chunk {i} | source: {c.source} | relevance: {c.score:.2f}]\n{c.text}"
        for i, c in enumerate(chunks, 1)
    )
    schema = """{
  "goal": "string",
  "total_topics": number,
  "total_hours": number,
  "topics": [
    {
      "topic": "string",
      "summary": "string",
      "key_concepts": ["string"],
      "suggested_duration_minutes": number,
      "priority": "high"|"medium"|"low",
      "source_chunks": ["chunk_id"]
    }
  ],
  "daily_schedule": [{"day": number, "topics": ["string"], "total_minutes": number}],
  "study_tips": ["string"]
}"""
    return f"""STUDY GOAL: {query}

AVAILABLE TIME: {days} day(s) x {hours_per_day} h/day = {total_minutes} total minutes

SOURCE MATERIAL:
{context}

Fill the {days}-day schedule so total_minutes per day ≈ {int(hours_per_day * 60)}.
Chunk IDs for reference: {[c.id for c in chunks]}

Respond with ONLY JSON matching this schema:
{schema}"""


def generate_study_plan(query: str, chunks: List[RetrievedChunk], days: int = 7,
                        hours_per_day: float = 2.0, api_key: Optional[str] = None) -> StudyPlan:
    effective_key = api_key or os.environ.get("GROQ_API_KEY", "")
    if not effective_key:
        return _fallback_plan(query, chunks, days, hours_per_day)

    from groq import Groq
    client = Groq(api_key=effective_key)
    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        max_tokens=4096,
        temperature=0.3,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(query, chunks, days, hours_per_day)},
        ],
    )
    raw = completion.choices[0].message.content.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    return _parse_plan(json.loads(raw))


def _parse_plan(data: dict) -> StudyPlan:
    topics = [
        StudyTopic(
            topic=t["topic"], summary=t.get("summary", ""),
            key_concepts=t.get("key_concepts", []),
            suggested_duration_minutes=int(t.get("suggested_duration_minutes", 30)),
            priority=t.get("priority", "medium"),
            source_chunks=t.get("source_chunks", []),
        ) for t in data.get("topics", [])
    ]
    daily = [
        DailySchedule(day=d["day"], topics=d.get("topics", []),
                      total_minutes=int(d.get("total_minutes", 0)))
        for d in data.get("daily_schedule", [])
    ]
    return StudyPlan(
        goal=data.get("goal", "Complete the study plan"),
        total_topics=data.get("total_topics", len(topics)),
        total_hours=round(data.get("total_hours", 0), 1),
        topics=topics, daily_schedule=daily,
        study_tips=data.get("study_tips", []),
    )


def _fallback_plan(query: str, chunks: List[RetrievedChunk], days: int, hours_per_day: float) -> StudyPlan:
    mpd = int(hours_per_day * 60)
    topics = [
        StudyTopic(
            topic=c.text.split(".")[0][:60].strip() or f"Topic {i+1}",
            summary=c.text[:200] + ("..." if len(c.text) > 200 else ""),
            key_concepts=[w for w in c.text.split()[:10] if len(w) > 4],
            suggested_duration_minutes=mpd // max(len(chunks[:6]), 1),
            priority="high" if i < 2 else ("medium" if i < 4 else "low"),
            source_chunks=[c.id],
        ) for i, c in enumerate(chunks[:6])
    ]
    tpd = max(1, len(topics) // days)
    daily = [
        DailySchedule(
            day=day,
            topics=[t.topic for t in topics[(day-1)*tpd: day*tpd]],
            total_minutes=mpd if topics[(day-1)*tpd: day*tpd] else 0,
        ) for day in range(1, days + 1)
    ]
    return StudyPlan(
        goal=f"Master key concepts related to: {query}",
        total_topics=len(topics), total_hours=round(days * hours_per_day, 1),
        topics=topics, daily_schedule=daily,
        study_tips=[
            "Review each chunk carefully before moving to the next topic.",
            "Take notes in your own words to reinforce understanding.",
            "Space your study sessions and revisit difficult concepts.",
        ],
    )


# ─────────────────────────────────────────────────────────────────────────────
# 7. FastAPI app + routes
# ─────────────────────────────────────────────────────────────────────────────
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="StudyPlan AI",
    description="RAG-powered study plan generator.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["ops"])
async def health():
    return {"status": "ok", "service": "studyplan-api"}


@app.post("/api/upload", response_model=UploadResponse, tags=["ingestion"])
async def upload_document(
    file: UploadFile = File(...),
    clear_existing: bool = Form(False),
):
    if not file.filename:
        raise HTTPException(400, "No filename provided")

    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in {".pdf", ".txt", ".md", ".rst"}:
        raise HTTPException(415, f"Unsupported file type '{ext}'. Use PDF, TXT, MD, or RST.")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(400, "Uploaded file is empty")
    if len(file_bytes) > 20 * 1024 * 1024:
        raise HTTPException(413, "File too large (max 20 MB)")

    try:
        text = extract_text(file_bytes, file.filename)
    except ValueError as e:
        raise HTTPException(415, str(e))
    except Exception as e:
        raise HTTPException(422, f"Failed to parse document: {e}")

    if len(text.strip()) < 50:
        raise HTTPException(422, "Document appears to contain no readable text")

    chunks = chunk_text(text, source=file.filename)
    if not chunks:
        raise HTTPException(422, "Could not extract any chunks from document")

    try:
        embeddings = embed_texts([c.text for c in chunks])
    except Exception as e:
        raise HTTPException(500, f"Embedding failed: {e}")

    try:
        if clear_existing:
            clear_collection()
        ensure_collection()
        upsert_chunks(chunks, embeddings)
    except Exception as e:
        raise HTTPException(500, f"Qdrant storage failed: {e}")

    info = get_collection_info()
    return UploadResponse(
        filename=file.filename,
        num_chunks=len(chunks),
        collection=info.name,
        message=(
            f"Processed '{file.filename}' into {len(chunks)} chunks "
            f"and stored in '{info.name}' (total vectors: {info.vectors_count})."
        ),
    )


@app.post("/api/retrieve", response_model=RetrievalResponse, tags=["retrieval"])
async def retrieve_chunks(request: RetrievalRequest):
    info = get_collection_info()
    if info.vectors_count == 0:
        raise HTTPException(404, "No documents indexed yet. Upload a document first.")
    try:
        qv = embed_query(request.query)
    except Exception as e:
        raise HTTPException(500, f"Embedding failed: {e}")
    try:
        chunks = search_chunks(qv, top_k=request.top_k)
    except Exception as e:
        raise HTTPException(500, f"Qdrant search failed: {e}")
    return RetrievalResponse(query=request.query, chunks=chunks)


@app.post("/api/study-plan", response_model=StudyPlanResponse, tags=["study-plan"])
async def create_study_plan(request: StudyPlanRequest):
    info = get_collection_info()
    if info.vectors_count == 0:
        raise HTTPException(404, "No documents indexed. Upload a file first.")

    try:
        qv = embed_query(request.query)
        chunks = search_chunks(qv, top_k=settings.retrieval_top_k)
    except Exception as e:
        raise HTTPException(500, f"Retrieval failed: {e}")

    if not chunks:
        raise HTTPException(404, "No relevant content found. Try a different topic.")

    try:
        plan = generate_study_plan(
            query=request.query,
            chunks=chunks,
            days=request.days_available,
            hours_per_day=request.hours_per_day,
            api_key=os.environ.get("GROQ_API_KEY"),
        )
    except Exception as e:
        raise HTTPException(500, f"Study plan generation failed: {e}")

    return StudyPlanResponse(query=request.query, plan=plan, retrieved_chunks=chunks)


@app.get("/api/collection-info", tags=["study-plan"])
async def collection_info():
    return get_collection_info()
