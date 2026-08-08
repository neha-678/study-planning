"""
Step 6: Study plan generation.

Takes retrieved chunks and a structured prompt, calls the Groq API,
and parses the JSON response into a StudyPlan.

Groq is free to use and provides fast inference on open models like
llama-3.3-70b-versatile. Get a key at https://console.groq.com/
"""

import json
import os
import re
from typing import List, Optional

from groq import Groq

from app.models.schemas import (
    DailySchedule,
    RetrievedChunk,
    StudyPlan,
    StudyTopic,
)


# ---------------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are an expert academic tutor and study plan designer.

Given a set of source material chunks and a student's study goal, create a
structured, achievable study plan in JSON format.

Rules:
- Be specific: reference actual concepts from the source material
- Be realistic: respect the time constraints provided
- Prioritise: put foundational topics first, advanced ones later
- Be actionable: each topic should have clear, concrete key concepts

You MUST respond with ONLY valid JSON — no markdown fences, no commentary.
The JSON must exactly match the schema provided in the user message.
"""


def _build_user_prompt(
    query: str,
    chunks: List[RetrievedChunk],
    days: int,
    hours_per_day: float,
) -> str:
    total_minutes = int(days * hours_per_day * 60)

    context_blocks = []
    for i, chunk in enumerate(chunks, 1):
        context_blocks.append(
            f"[Chunk {i} | source: {chunk.source} | relevance: {chunk.score:.2f}]\n"
            f"{chunk.text}"
        )
    context = "\n\n---\n\n".join(context_blocks)

    schema = """
{
  "goal": "string — one-sentence description of what the student will achieve",
  "total_topics": number,
  "total_hours": number,
  "topics": [
    {
      "topic": "string — concise topic name",
      "summary": "string — 2-3 sentence explanation",
      "key_concepts": ["string", ...],
      "suggested_duration_minutes": number,
      "priority": "high" | "medium" | "low",
      "source_chunks": ["chunk_id", ...]
    }
  ],
  "daily_schedule": [
    {
      "day": number,
      "topics": ["topic name", ...],
      "total_minutes": number
    }
  ],
  "study_tips": ["string", ...]
}
"""

    return f"""STUDY GOAL: {query}

AVAILABLE TIME: {days} day(s) × {hours_per_day} h/day = {total_minutes} total minutes

SOURCE MATERIAL (use these as the primary reference):
{context}

Generate a study plan using ONLY the information in the source material above.
Map each topic back to the chunk IDs provided (use the Chunk IDs: {[c.id for c in chunks]}).
Fill the {days}-day schedule so that total_minutes per day ≈ {int(hours_per_day * 60)}.
Keep study_tips practical and specific to the material.

Respond with ONLY JSON matching this schema:
{schema}"""


# ---------------------------------------------------------------------------
# LLM call
# ---------------------------------------------------------------------------

def generate_study_plan(
    query: str,
    chunks: List[RetrievedChunk],
    days: int = 7,
    hours_per_day: float = 2.0,
    api_key: Optional[str] = None,
) -> StudyPlan:
    """
    Call the Groq API to generate a structured study plan.
    Falls back to a deterministic plan if no API key is configured.

    Model: llama-3.3-70b-versatile (free tier, fast inference)
    Get your key at https://console.groq.com/
    """
    effective_key = api_key or os.environ.get("GROQ_API_KEY", "")

    if not effective_key:
        return _fallback_plan(query, chunks, days, hours_per_day)

    client = Groq(api_key=effective_key)

    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        max_tokens=4096,
        temperature=0.3,       # lower temp → more consistent JSON output
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(query, chunks, days, hours_per_day)},
        ],
    )

    raw = completion.choices[0].message.content.strip()

    # Strip accidental markdown fences
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    data = json.loads(raw)
    return _parse_plan(data)


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def _parse_plan(data: dict) -> StudyPlan:
    topics = [
        StudyTopic(
            topic=t["topic"],
            summary=t.get("summary", ""),
            key_concepts=t.get("key_concepts", []),
            suggested_duration_minutes=int(t.get("suggested_duration_minutes", 30)),
            priority=t.get("priority", "medium"),
            source_chunks=t.get("source_chunks", []),
        )
        for t in data.get("topics", [])
    ]

    daily = [
        DailySchedule(
            day=d["day"],
            topics=d.get("topics", []),
            total_minutes=int(d.get("total_minutes", 0)),
        )
        for d in data.get("daily_schedule", [])
    ]

    return StudyPlan(
        goal=data.get("goal", "Complete the study plan"),
        total_topics=data.get("total_topics", len(topics)),
        total_hours=round(data.get("total_hours", 0), 1),
        topics=topics,
        daily_schedule=daily,
        study_tips=data.get("study_tips", []),
    )


# ---------------------------------------------------------------------------
# Fallback (no API key)
# ---------------------------------------------------------------------------

def _fallback_plan(
    query: str,
    chunks: List[RetrievedChunk],
    days: int,
    hours_per_day: float,
) -> StudyPlan:
    """
    Build a simple study plan directly from chunk text when no LLM key
    is available. Useful for testing the pipeline end-to-end.
    """
    minutes_per_day = int(hours_per_day * 60)
    topics = []

    for i, chunk in enumerate(chunks[:6]):
        # Extract a rough topic name from the first sentence
        first_sentence = chunk.text.split(".")[0][:60].strip()
        topic_name = first_sentence if first_sentence else f"Topic {i + 1}"

        topics.append(
            StudyTopic(
                topic=topic_name,
                summary=chunk.text[:200] + ("..." if len(chunk.text) > 200 else ""),
                key_concepts=[w for w in chunk.text.split()[:10] if len(w) > 4],
                suggested_duration_minutes=minutes_per_day // max(len(chunks[:6]), 1),
                priority="high" if i < 2 else ("medium" if i < 4 else "low"),
                source_chunks=[chunk.id],
            )
        )

    # Build daily schedule
    topics_per_day = max(1, len(topics) // days)
    daily = []
    for day in range(1, days + 1):
        start = (day - 1) * topics_per_day
        end = start + topics_per_day
        day_topics = [t.topic for t in topics[start:end]]
        daily.append(
            DailySchedule(
                day=day,
                topics=day_topics,
                total_minutes=minutes_per_day if day_topics else 0,
            )
        )

    return StudyPlan(
        goal=f"Master the key concepts related to: {query}",
        total_topics=len(topics),
        total_hours=round((days * hours_per_day), 1),
        topics=topics,
        daily_schedule=daily,
        study_tips=[
            "Review each chunk carefully before moving to the next topic.",
            "Take notes in your own words to reinforce understanding.",
            "Space your study sessions and revisit difficult concepts.",
        ],
    )