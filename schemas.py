from pydantic import BaseModel, Field
from typing import List, Optional


# ── Upload ──────────────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    filename: str
    num_chunks: int
    collection: str
    message: str


# ── Chunks ───────────────────────────────────────────────────────────────────

class Chunk(BaseModel):
    id: str
    text: str
    source: str
    chunk_index: int
    token_count: int


# ── Retrieval ────────────────────────────────────────────────────────────────

class RetrievedChunk(BaseModel):
    id: str
    text: str
    source: str
    chunk_index: int
    score: float


class RetrievalRequest(BaseModel):
    query: str = Field(..., min_length=3, description="Topic or query to search for")
    top_k: int = Field(8, ge=1, le=20)


class RetrievalResponse(BaseModel):
    query: str
    chunks: List[RetrievedChunk]


# ── Study Plan ────────────────────────────────────────────────────────────────

class StudyTopic(BaseModel):
    topic: str
    summary: str
    key_concepts: List[str]
    suggested_duration_minutes: int
    priority: str          # "high" | "medium" | "low"
    source_chunks: List[str]   # chunk IDs used


class StudyPlanRequest(BaseModel):
    query: str = Field(..., min_length=3, description="What you want to study")
    days_available: int = Field(7, ge=1, le=30, description="Days available to study")
    hours_per_day: float = Field(2.0, ge=0.5, le=8.0, description="Hours per day")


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


# ── Collection Info ───────────────────────────────────────────────────────────

class CollectionInfo(BaseModel):
    name: str
    vectors_count: int
    status: str
