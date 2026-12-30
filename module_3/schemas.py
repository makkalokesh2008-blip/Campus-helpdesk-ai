"""Pydantic v2 Contracts (Blueprint Parity) for Module 3 Vector DB RAG Engine."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class RagIngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_size: int = Field(default=400, ge=100, le=2000)
    chunk_overlap: int = Field(default=60, ge=0, le=400)


class RagQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=2, max_length=2000)
    k: int = Field(default=5, ge=1, le=15)


class RagChunk(BaseModel):
    chunk_id: str
    text: str
    source: str
    source_file: str
    citation: str
    category: str
    distance: float
    lexical_overlap: float
    score: float


class RagQueryResponse(BaseModel):
    answer: str
    citations: list[str]
    chunks: list[RagChunk]
    abstained: bool
    k: int
    provider: str
    provider_used: str
    chroma_endpoint: str
