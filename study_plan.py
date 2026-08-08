"""
Step 6 endpoint: /study-plan

Retrieves relevant chunks for a query and passes them to the LLM to generate
a structured study plan in JSON.
"""

import os

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.models.schemas import StudyPlanRequest, StudyPlanResponse
from app.services.embedding_service import embed_query
from app.services.qdrant_service import search_chunks, get_collection_info
from app.services.study_plan_service import generate_study_plan

router = APIRouter()


@router.post(
    "/study-plan",
    response_model=StudyPlanResponse,
    summary="Generate a study plan from your uploaded documents",
)
async def create_study_plan(request: StudyPlanRequest):
    """
    Full pipeline:
      1. Embed the study query
      2. Retrieve top-k relevant chunks from Qdrant
      3. Pass chunks + constraints to LLM → structured JSON study plan
    """
    info = get_collection_info()
    if info.vectors_count == 0:
        raise HTTPException(
            status_code=404,
            detail="No documents indexed. Upload a syllabus or notes file first.",
        )

    # Retrieve relevant chunks
    try:
        query_vector = embed_query(request.query)
        chunks = search_chunks(query_vector, top_k=settings.retrieval_top_k)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Retrieval failed: {e}")

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail="No relevant content found for that query. Try a different topic.",
        )

    # Generate study plan via LLM
    try:
        plan = generate_study_plan(
            query=request.query,
            chunks=chunks,
            days=request.days_available,
            hours_per_day=request.hours_per_day,
            api_key=os.environ.get("GROQ_API_KEY"),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Study plan generation failed: {e}")

    return StudyPlanResponse(
        query=request.query,
        plan=plan,
        retrieved_chunks=chunks,
    )


@router.get("/collection-info", summary="Check what's been indexed")
async def collection_info():
    return get_collection_info()