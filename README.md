# StudyPlan AI — Week 3: Ingestion & Retrieval Foundation

A RAG-powered study plan generator. Upload a syllabus or notes document → chunk it → embed it → store in Qdrant → retrieve relevant content → generate a personalised study plan with Claude.

## Architecture

```
Frontend (Next.js :3000)
   ↓ POST /api/upload
   ↓ POST /api/study-plan
Backend (FastAPI :8000)
   ↓ chunk_text()       ← document_service.py
   ↓ embed_texts()      ← embedding_service.py (all-MiniLM-L6-v2)
   ↓ upsert_chunks()    ← qdrant_service.py
   ↓ search_chunks()    ← qdrant_service.py
   ↓ generate_study_plan() ← study_plan_service.py (Claude API)
Qdrant :6333
```

## Stack

| Layer      | Tech                                  |
|------------|---------------------------------------|
| Frontend   | Next.js 15, TypeScript, inline styles |
| Backend    | FastAPI, Python 3.11+                 |
| Embeddings | sentence-transformers (MiniLM-L6-v2)  |
| Vector DB  | Qdrant (local Docker or Cloud)        |
| LLM        | Anthropic Claude (claude-sonnet-4-6)  |

## Quick Start

### 1. Start Qdrant
```bash
docker run -p 6333:6333 qdrant/qdrant
```

### 2. Backend
```bash
cd backend
cp .env.example .env
# Add GROQ_API_KEY to .env
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000

## API Endpoints

| Method | Path                  | Description                              |
|--------|-----------------------|------------------------------------------|
| POST   | /api/upload           | Upload + chunk + embed + store in Qdrant |
| POST   | /api/retrieve         | Query Qdrant for relevant chunks         |
| POST   | /api/study-plan       | Retrieve + generate plan with LLM        |
| GET    | /api/collection-info  | Qdrant collection stats                  |
| GET    | /health               | Liveness check                           |
| GET    | /docs                 | Swagger UI                               |

## Pipeline (Step by Step)

### Step 1–2: Document Upload & Chunking
- Accepts PDF (PyMuPDF), TXT, MD, RST
- Splits on double newlines (paragraph boundaries)
- Merges short paragraphs / splits long ones to hit ~400 tokens
- 50-token overlap between chunks for context continuity

### Step 3: Embeddings
- Model: `all-MiniLM-L6-v2` (384-dim, runs on CPU, no API key)
- Normalised to unit vectors → cosine = dot product in Qdrant

### Step 4: Qdrant Storage
- Collection: `study_chunks` (configurable via `QDRANT_COLLECTION`)
- Each point: vector + payload `{text, source, chunk_index, token_count}`
- Auto-creates collection on first upload

### Step 5: Retrieval
- Embed query with the same MiniLM model
- Cosine similarity search → top-k chunks (default 8)
- Optional source filter

### Step 6: Study Plan Generation
- Retrieved chunks + constraints → structured prompt → Claude
- Output: JSON with `goal`, `topics[]`, `daily_schedule[]`, `study_tips[]`
- Falls back to a deterministic plan if no API key is set

## Configuration (`.env`)

```
GROQ_API_KEY=sk-groq-...
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=                    # only for Qdrant Cloud
QDRANT_COLLECTION=study_chunks
EMBEDDING_MODEL=all-MiniLM-L6-v2
CHUNK_SIZE=400
CHUNK_OVERLAP=50
RETRIEVAL_TOP_K=8
```

## What's NOT included (Week 4+)

- Quiz generation
- Adaptive difficulty
- User persistence / auth
- Session history
