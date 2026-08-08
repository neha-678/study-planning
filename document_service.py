"""
Step 1 & 2: Document upload + chunking logic.

Supports PDF and plain-text files.
Chunks by paragraph first, then merges/splits to hit the target token window.
"""

import re
import uuid
from pathlib import Path
from typing import List

import fitz  # PyMuPDF

from app.config import settings
from app.models.schemas import Chunk


# ---------------------------------------------------------------------------
# Text extraction
# ---------------------------------------------------------------------------

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract all text from a PDF using PyMuPDF."""
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages = []
    for page in doc:
        pages.append(page.get_text("text"))
    return "\n\n".join(pages)


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Route to the correct extractor based on file extension."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_bytes)
    elif ext in {".txt", ".md", ".rst"}:
        return file_bytes.decode("utf-8", errors="replace")
    else:
        raise ValueError(f"Unsupported file type: {ext}. Use PDF or text files.")


# ---------------------------------------------------------------------------
# Tokenisation (simple word-based approximation)
# ---------------------------------------------------------------------------

def approx_token_count(text: str) -> int:
    """Rough token estimate: ~1.3 words per token is close enough for chunking."""
    words = len(text.split())
    return int(words / 1.3)


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def split_into_paragraphs(text: str) -> List[str]:
    """
    Split on blank lines.  Collapse runs of whitespace within each paragraph
    so we don't accidentally inflate token counts.
    """
    raw = re.split(r"\n{2,}", text)
    paras = []
    for p in raw:
        cleaned = re.sub(r"\s+", " ", p).strip()
        if len(cleaned) > 30:          # skip near-empty paragraphs
            paras.append(cleaned)
    return paras


def chunk_text(text: str, source: str) -> List[Chunk]:
    """
    Merge paragraphs into chunks that are ~chunk_size tokens each.

    Algorithm:
      1. Split text into paragraphs.
      2. Walk through paragraphs, accumulating them into a buffer.
      3. When the buffer exceeds chunk_size, emit a chunk and keep the last
         `chunk_overlap` tokens as context for the next chunk.
    """
    target = settings.chunk_size
    overlap = settings.chunk_overlap

    paragraphs = split_into_paragraphs(text)
    chunks: List[Chunk] = []
    buffer: List[str] = []
    buffer_tokens = 0
    chunk_index = 0

    def flush_buffer(buf: List[str], idx: int) -> Chunk:
        chunk_text_str = " ".join(buf)
        return Chunk(
            id=str(uuid.uuid4()),
            text=chunk_text_str,
            source=source,
            chunk_index=idx,
            token_count=approx_token_count(chunk_text_str),
        )

    for para in paragraphs:
        para_tokens = approx_token_count(para)

        # If a single paragraph is larger than target, split it by sentences
        if para_tokens > target:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for sent in sentences:
                s_tokens = approx_token_count(sent)
                if buffer_tokens + s_tokens > target and buffer:
                    chunks.append(flush_buffer(buffer, chunk_index))
                    chunk_index += 1
                    # Keep overlap: take words from end of buffer
                    overlap_text = " ".join(buffer).split()
                    overlap_words = overlap_text[-overlap:] if len(overlap_text) > overlap else overlap_text
                    buffer = [" ".join(overlap_words)] if overlap_words else []
                    buffer_tokens = approx_token_count(" ".join(buffer))
                buffer.append(sent)
                buffer_tokens += s_tokens
        else:
            if buffer_tokens + para_tokens > target and buffer:
                chunks.append(flush_buffer(buffer, chunk_index))
                chunk_index += 1
                overlap_text = " ".join(buffer).split()
                overlap_words = overlap_text[-overlap:] if len(overlap_text) > overlap else overlap_text
                buffer = [" ".join(overlap_words)] if overlap_words else []
                buffer_tokens = approx_token_count(" ".join(buffer))
            buffer.append(para)
            buffer_tokens += para_tokens

    # Flush remaining
    if buffer:
        chunks.append(flush_buffer(buffer, chunk_index))

    return chunks
