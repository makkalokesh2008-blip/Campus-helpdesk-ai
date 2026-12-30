"""FastAPI Module 3 Service: Persistent ChromaDB RAG Pipeline on :8003."""

from __future__ import annotations

import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_3.evaluate_rag import ARTIFACTS_DIR, evaluate_rag
from module_3.ingest import ingest_corpus
from module_3.RagService import answer_rag_query, ensure_collection
from shared.auth import (
    AuthenticatedUser,
    get_cors_origins,
    get_current_user,
    register_json_error_handlers,
    require_roles,
)


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_size: int = Field(default=400, ge=100, le=2000)
    chunk_overlap: int = Field(default=60, ge=0, le=400)


class RagQueryRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "question": "What are the weekday hostel curfew timings and late entry rules?",
                "k": 5,
            }
        },
    )
    question: str = Field(min_length=2, max_length=2000)
    k: int = Field(default=5, ge=1, le=15)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_collection()
    yield


app = FastAPI(
    title="Campus Helpdesk Module 3 — Persistent ChromaDB RAG",
    version="3.0.0",
    description="Grounded campus policy Q&A citing circulars with top-k retrieved passages from `module_3/knowledge_base/`.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_origin_regex=r"^https://[a-z0-9\-]+\.trycloudflare\.com$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_json_error_handlers(app)


@app.get("/health", tags=["health"])
@app.get("/api/v1/m3/health", tags=["health"])
async def health() -> dict:
    col, endpoint = ensure_collection()
    return {
        "status": "ok",
        "service": "module_3",
        "chroma_endpoint": endpoint,
        "collection": col.name,
        "chunks_indexed": col.count(),
    }


@app.post("/api/v1/m3/ingest", tags=["module3"])
@app.post("/api/v1/m3/reindex", tags=["module3"])
async def m3_ingest(
    payload: IngestRequest,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict:
    """Admin-only: re-chunk & re-index `module_3/knowledge_base/` into ChromaDB."""
    return ingest_corpus(chunk_size=payload.chunk_size, chunk_overlap=payload.chunk_overlap)


@app.post("/api/v1/m3/query", tags=["module3"])
async def m3_query(
    payload: RagQueryRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Retrieve top-k chunks (default 5) and return citation-grounded answer with passages."""
    return answer_rag_query(payload.question, k=payload.k)


@app.get("/api/v1/m3/eval", tags=["module3"])
async def m3_eval(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict:
    """Admin-only: return RAG benchmark metrics (Recall@1/3/5, MRR, faithfulness, abstention)."""
    eval_file = ARTIFACTS_DIR / "rag_eval.json"
    if eval_file.is_file():
        return json.loads(eval_file.read_text(encoding="utf-8"))
    return evaluate_rag()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "module_3.main:app",
        host="0.0.0.0",
        port=int(os.getenv("MODULE3_SERVICE_PORT", "8003")),
        reload=True,
    )
