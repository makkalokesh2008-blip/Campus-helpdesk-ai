"""Configurable document chunking and persistent ChromaDB ingestion for Module 3.

Reads STRICTLY from the single consolidated folder: `module_3/knowledge_base/`.
Supports JSON circulars, hostel directory JSON, TXT/MD manuals, searchable PDF handbooks,
and CSV timetables/resolved tickets.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict

import chromadb
import numpy as np
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings, Space
from chromadb.utils.embedding_functions import register_embedding_function

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.config import KNOWLEDGE_BASE_DIR, load_root_env

load_root_env()

logger = logging.getLogger("campus_helpdesk.m3.ingest")

M3_KB_DIR = KNOWLEDGE_BASE_DIR


@register_embedding_function
class CampusHashEmbeddingFunction(EmbeddingFunction[Documents]):
    """Deterministic, zero-external-download 384-dim semantic-lexical hash embedding function."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = int(dim)

    def __call__(self, input: Documents) -> Embeddings:
        vectors: list[list[float]] = []
        for doc in input:
            vec = np.zeros(self.dim, dtype=np.float32)
            text = doc.lower()
            words = re.findall(r"[a-z0-9]+", text)
            features: list[tuple[str, float]] = [(w, 2.0) for w in words]
            for i in range(len(words) - 1):
                features.append((f"{words[i]}_{words[i + 1]}", 1.5))
            for w in words:
                if len(w) >= 4:
                    for j in range(len(w) - 3):
                        features.append((w[j : j + 4], 0.5))
            for feat, weight in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[idx] += sign * weight
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec /= norm
            vectors.append(vec.tolist())
        return vectors

    @staticmethod
    def name() -> str:
        return "campus_hash_384"

    def default_space(self) -> Space:
        return "cosine"

    def get_config(self) -> Dict[str, Any]:
        return {"dim": self.dim}

    @staticmethod
    def build_from_config(config: Dict[str, Any]) -> "CampusHashEmbeddingFunction":
        return CampusHashEmbeddingFunction(dim=int(config.get("dim", 384)))


def get_chroma_client(local_path_override: str | None = None) -> tuple[Any, str]:
    """Connect to ChromaDB HTTP server in Docker, falling back cleanly to PersistentClient locally."""
    load_root_env()
    host = os.getenv("CHROMA_HOST", "localhost").strip()
    port = int(os.getenv("CHROMA_PORT", "8000"))
    local_path = local_path_override or os.getenv("CHROMA_LOCAL_PATH", "./module_3/vector_db")
    resolved_local = Path(local_path)
    if not resolved_local.is_absolute():
        resolved_local = ROOT_DIR / resolved_local

    chroma_mode = os.getenv("CHROMA_MODE", "auto").strip().lower()
    if chroma_mode == "http" or (chroma_mode == "auto" and host not in ("localhost", "127.0.0.1", "")):
        try:
            client = chromadb.HttpClient(host=host, port=port)
            client.heartbeat()
            return client, f"http://{host}:{port}"
        except Exception as exc:
            if chroma_mode == "http":
                raise RuntimeError(f"ChromaDB HTTP unavailable at {host}:{port}: {exc}") from exc
            logger.warning("ChromaDB HTTP (%s:%s) unreachable, using PersistentClient", host, port)

    resolved_local.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(resolved_local)), f"local:{resolved_local}"


def chunk_text(text: str, *, chunk_size: int = 400, chunk_overlap: int = 60) -> list[str]:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return []
    if len(clean) <= chunk_size:
        return [clean]
    chunks: list[str] = []
    step = max(1, chunk_size - chunk_overlap)
    start = 0
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        chunks.append(clean[start:end].strip())
        if end >= len(clean):
            break
        start += step
    return chunks


def _extract_pdf_text(pdf_path: Path) -> str:
    """Extract literal text strings from simple uncompressed PDF text streams (plus pypdf if available)."""
    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]

        reader = PdfReader(str(pdf_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except Exception:
        raw = pdf_path.read_bytes().decode("latin-1", errors="ignore")
        pieces = re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", raw)
        cleaned = [
            p.replace("\\(", "(").replace("\\)", ")").replace("\\\\", "\\")
            for p in pieces
        ]
        return " ".join(cleaned).strip()


def load_source_documents() -> list[dict[str, Any]]:
    """Load ALL mixed sources strictly from `module_3/knowledge_base/`."""
    docs: list[dict[str, Any]] = []
    if not M3_KB_DIR.is_dir():
        return docs

    # 1. Official Circulars JSON
    circ_path = M3_KB_DIR / "campus_circulars.json"
    if circ_path.is_file():
        circulars = json.loads(circ_path.read_text(encoding="utf-8"))
        for c in circulars:
            docs.append(
                {
                    "doc_id": c["id"],
                    "source": c["id"],
                    "source_file": "campus_circulars.json",
                    "citation": c["source"],
                    "category": c.get("category", "policy"),
                    "text": f"{c['title']} ({c['source']}): {c['content']}",
                }
            )

    # 2. Manuals (TXT / MD)
    for txt_path in sorted(list(M3_KB_DIR.glob("*.txt")) + list(M3_KB_DIR.glob("*.md"))):
        raw = txt_path.read_text(encoding="utf-8")
        sections = re.split(r"\n(?=## )", raw)
        for idx, sec in enumerate(sections):
            sec = sec.strip()
            if not sec:
                continue
            docs.append(
                {
                    "doc_id": f"{txt_path.stem}-{idx}",
                    "source": txt_path.name,
                    "source_file": txt_path.name,
                    "citation": f"{txt_path.name} (Section {idx + 1})",
                    "category": "manual",
                    "text": sec,
                }
            )

    # 3. Searchable PDFs
    for pdf_path in sorted(M3_KB_DIR.glob("*.pdf")):
        pdf_text = _extract_pdf_text(pdf_path)
        if pdf_text:
            docs.append(
                {
                    "doc_id": pdf_path.stem,
                    "source": pdf_path.name,
                    "source_file": pdf_path.name,
                    "citation": f"{pdf_path.name}",
                    "category": "handbook_pdf",
                    "text": pdf_text,
                }
            )

    # 4. Other JSON directories (excluding campus_circulars.json already loaded above)
    for json_path in sorted(M3_KB_DIR.glob("*.json")):
        if json_path.name == "campus_circulars.json":
            continue
        entries = json.loads(json_path.read_text(encoding="utf-8"))
        if isinstance(entries, list):
            for idx, entry in enumerate(entries):
                scope = entry.get("scope", f"DIR-{idx}")
                docs.append(
                    {
                        "doc_id": f"{json_path.stem}-{scope}",
                        "source": json_path.name,
                        "source_file": json_path.name,
                        "citation": f"{json_path.name} ({scope})",
                        "category": "directory",
                        "text": (
                            f"{entry.get('display_name', scope)} [{scope}] managed by "
                            f"{entry.get('warden_name', '')} ({entry.get('warden_email', '')}). "
                            f"Floors: {entry.get('floors', '')}, Wings: {', '.join(entry.get('wings', []))}. "
                            f"Facilities: {', '.join(entry.get('facilities', []))}. "
                            f"Contacts: {', '.join(entry.get('maintenance_contacts', []))}."
                        ),
                    }
                )

    # 5. CSV files (past resolved tickets + mess menu/timetables)
    for csv_path in sorted(M3_KB_DIR.glob("*.csv")):
        with csv_path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for idx, row in enumerate(reader):
                if "ticket_id" in row:
                    tkt = row.get("ticket_id", f"TKT-{idx}")
                    docs.append(
                        {
                            "doc_id": tkt,
                            "source": csv_path.name,
                            "source_file": csv_path.name,
                            "citation": f"{csv_path.name} ({tkt})",
                            "category": row.get("category", "past_ticket"),
                            "text": (
                                f"Resolved Ticket {tkt} [{row.get('category')}, {row.get('hostel_block')}, "
                                f"{row.get('department')}, ref {row.get('circular_ref')}]: "
                                f"{row.get('resolution_summary')}"
                            ),
                        }
                    )
                else:
                    day = row.get("day", f"Row-{idx}")
                    summary = ", ".join(f"{k}: {v}" for k, v in row.items() if v)
                    docs.append(
                        {
                            "doc_id": f"{csv_path.stem}-{day}",
                            "source": csv_path.name,
                            "source_file": csv_path.name,
                            "citation": f"{csv_path.name} ({day})",
                            "category": "timetable",
                            "text": f"Schedule & Mess Menu ({day}) — {summary}",
                        }
                    )
    return docs


def ingest_corpus(
    *,
    chunk_size: int = 400,
    chunk_overlap: int = 60,
    collection_name: str | None = None,
    local_path_override: str | None = None,
) -> dict[str, Any]:
    """Chunk documents from `module_3/knowledge_base/` and upsert into persistent ChromaDB."""
    client, chroma_endpoint = get_chroma_client(local_path_override=local_path_override)
    col_name = collection_name or os.getenv("CHROMA_COLLECTION", "campus_helpdesk_knowledge")
    ef = CampusHashEmbeddingFunction()

    try:
        client.delete_collection(name=col_name)
    except Exception:
        pass

    collection = client.get_or_create_collection(
        name=col_name,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )

    docs = load_source_documents()
    ids: list[str] = []
    texts: list[str] = []
    metadatas: list[dict[str, Any]] = []

    for doc in docs:
        chunks = chunk_text(doc["text"], chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for c_idx, chunk in enumerate(chunks):
            ids.append(f"{doc['doc_id']}__c{c_idx}")
            texts.append(chunk)
            metadatas.append(
                {
                    "source": doc["source"],
                    "source_file": doc["source_file"],
                    "citation": doc["citation"],
                    "category": doc["category"],
                    "chunk_index": c_idx,
                }
            )

    if ids:
        collection.upsert(ids=ids, documents=texts, metadatas=metadatas)

    return {
        "status": "ingested",
        "knowledge_base_dir": str(M3_KB_DIR),
        "collection": col_name,
        "chroma_endpoint": chroma_endpoint,
        "documents_processed": len(docs),
        "chunks_indexed": len(ids),
        "total_collection_count": collection.count(),
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
    }


if __name__ == "__main__":
    res = ingest_corpus()
    print(json.dumps(res, indent=2))
