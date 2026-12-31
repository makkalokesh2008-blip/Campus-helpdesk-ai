"""Canonical ChromaDB Top-k Retrieval, Abstention Detection & Grounded Synthesis for Module 3.

Every answer ALWAYS returns `citations`, `sources`, AND `retrieved_chunks` (top-k, default k=5)
so Student, Warden, and Admin UIs satisfy the Problem Statement #33 grounding rule.
"""

from __future__ import annotations

import logging
import os
import re
import sys
from pathlib import Path
from typing import Any

import chromadb

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_3.ingest import CampusHashEmbeddingFunction, get_chroma_client, ingest_corpus
from shared.config import load_root_env

load_root_env()

logger = logging.getLogger("campus_helpdesk.m3.rag")


def ensure_collection(local_path_override: str | None = None):
    client, endpoint = get_chroma_client(local_path_override=local_path_override)
    col_name = os.getenv("CHROMA_COLLECTION", "campus_helpdesk_knowledge")
    ef = CampusHashEmbeddingFunction()
    col = client.get_or_create_collection(
        name=col_name,
        embedding_function=ef,
        metadata={"hnsw:space": "cosine"},
    )
    if col.count() == 0:
        ingest_corpus(collection_name=col_name, local_path_override=local_path_override)
        col = client.get_or_create_collection(
            name=col_name,
            embedding_function=ef,
            metadata={"hnsw:space": "cosine"},
        )
    return col, endpoint


def _lexical_rerank_score(question: str, chunk_text: str) -> float:
    stop = {"what", "when", "where", "which", "how", "are", "the", "for", "and", "with", "does", "can", "into", "from"}
    q_tokens = {t for t in re.findall(r"[a-z0-9]+", question.lower()) if len(t) > 2 and t not in stop}
    c_tokens = set(re.findall(r"[a-z0-9]+", chunk_text.lower()))
    if not q_tokens:
        return 0.0
    return len(q_tokens & c_tokens) / float(len(q_tokens))


def retrieve_top_k(
    question: str,
    *,
    k: int = 5,
    local_path_override: str | None = None,
) -> tuple[list[dict[str, Any]], str]:
    col, endpoint = ensure_collection(local_path_override=local_path_override)
    fetch_n = min(max(k * 2, k), max(col.count(), 1))
    res = col.query(
        query_texts=[question],
        n_results=fetch_n,
        include=["documents", "metadatas", "distances"],
    )

    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]
    ids = (res.get("ids") or [[]])[0]

    candidates: list[dict[str, Any]] = []
    for cid, text, meta, dist in zip(ids, docs, metas, dists):
        lex = _lexical_rerank_score(question, text)
        vec_sim = max(0.0, 1.0 - float(dist))
        combined = round(0.65 * vec_sim + 0.35 * lex, 4)
        candidates.append(
            {
                "chunk_id": cid,
                "text": text,
                "source": meta.get("source", "unknown"),
                "source_file": meta.get("source_file", "unknown"),
                "citation": meta.get("citation", "unknown"),
                "category": meta.get("category", "policy"),
                "distance": round(float(dist), 4),
                "lexical_overlap": round(lex, 4),
                "score": combined,
            }
        )

    candidates.sort(key=lambda item: item["score"], reverse=True)
    return candidates[:k], endpoint


def _synthesize_with_gemini(question: str, chunks: list[dict[str, Any]]) -> str | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or os.getenv("PROVIDER_MODE", "auto").strip().lower() == "heuristic":
        return None
    try:
        from google import genai

        context = "\n\n".join(f"[{c['citation']}]\n{c['text']}" for c in chunks)
        prompt = (
            "Answer the campus helpdesk question concisely using ONLY the retrieved context chunks below. "
            "If the retrieved chunks do NOT contain the answer, respond strictly with: "
            "'This question is outside the official campus circulars and hostel manuals.' "
            "Otherwise include inline circular or document citations.\n\n"
            f"CONTEXT:\n{context}\n\nQUESTION: {question}"
        )
        client = genai.Client(api_key=api_key)
        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        resp = client.models.generate_content(model=model, contents=prompt)
        text = (resp.text or "").strip()
        return text or None
    except Exception as exc:
        logger.warning("Gemini RAG synthesis fallback triggered: %s", exc)
        return None


def _synthesize_with_ollama(question: str, chunks: list[dict[str, Any]]) -> str | None:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/")
    if not base_url or os.getenv("PROVIDER_MODE", "auto").strip().lower() == "heuristic":
        return None
    model = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()
    try:
        import json
        import urllib.request

        context = "\n\n".join(f"[{c['citation']}]\n{c['text']}" for c in chunks)
        prompt = (
            "You are KL University Campus Helpdesk RAG assistant. Answer in 2-3 concise sentences "
            "using ONLY the retrieved context chunks below. If the context does NOT answer the question, "
            "reply strictly with: 'This question is outside the official campus circulars and hostel manuals.' "
            "Always cite the circular ID or document name.\n\n"
            f"CONTEXT:\n{context}\n\nQUESTION: {question}\nANSWER:"
        )
        payload = json.dumps(
            {
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": 180},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = str(data.get("response") or "").strip()
        return text or None
    except Exception as exc:
        logger.warning("Ollama RAG synthesis fallback triggered: %s", exc)
        return None


def answer_rag_query(
    question: str,
    *,
    k: int = 5,
    use_llm: bool = True,
    local_path_override: str | None = None,
) -> dict[str, Any]:
    chunks, endpoint = retrieve_top_k(question, k=k, local_path_override=local_path_override)
    top_score = chunks[0]["score"] if chunks else 0.0
    top_lex = chunks[0]["lexical_overlap"] if chunks else 0.0

    # Abstain honestly when retrieved chunks lack meaningful policy support
    abstained = (not chunks) or (top_score < 0.23 and top_lex < 0.35)
    sources = list(dict.fromkeys(c["source_file"] for c in chunks))

    if abstained:
        return {
            "answer": (
                "I could not find this information in the official KL University campus circulars "
                "or hostel manuals. Please contact the Campus Helpdesk or report an issue directly."
            ),
            "citations": [],
            "sources": [],
            "chunks": chunks,
            "retrieved_chunks": chunks,
            "abstained": True,
            "k": k,
            "provider": "abstention_guard",
            "provider_used": "abstention_guard",
            "chroma_endpoint": endpoint,
        }

    citations = list(dict.fromkeys(c["citation"] for c in chunks))
    answer: str | None = None
    provider = "extractive_rag"
    mode = os.getenv("PROVIDER_MODE", "auto").strip().lower()
    if use_llm and chunks:
        if mode == "ollama":
            llm_ans = _synthesize_with_ollama(question, chunks[:3])
            if llm_ans:
                answer, provider = llm_ans, "ollama_rag"
        else:
            llm_ans = _synthesize_with_gemini(question, chunks[:3])
            if llm_ans:
                answer, provider = llm_ans, "gemini_rag"
            else:
                ollama_ans = _synthesize_with_ollama(question, chunks[:3])
                if ollama_ans:
                    answer, provider = ollama_ans, "ollama_rag"

        if answer and "outside the official campus circulars" in answer.lower():
            return {
                "answer": answer,
                "citations": [],
                "sources": [],
                "chunks": chunks,
                "retrieved_chunks": chunks,
                "abstained": True,
                "k": k,
                "provider": "abstention_guard",
                "provider_used": "abstention_guard",
                "chroma_endpoint": endpoint,
            }

    if not answer:
        top = chunks[0]
        answer = f"{top['text']} [Source: {top['citation']}]"

    return {
        "answer": answer,
        "citations": citations,
        "sources": sources,
        "chunks": chunks,
        "retrieved_chunks": chunks,
        "abstained": False,
        "k": k,
        "provider": provider,
        "provider_used": provider,
        "chroma_endpoint": endpoint,
    }


def query_rag_engine(question: str, k: int = 5, use_llm: bool = True) -> dict[str, Any]:
    return answer_rag_query(question, k=k, use_llm=use_llm)


if __name__ == "__main__":
    print(f"=== Module 3 RagService Self-Test (chromadb v{chromadb.__version__}) ===")
    col, endpoint = ensure_collection()
    print(f"Collection: {col.name} | Endpoint: {endpoint} | Chunks: {col.count()}\n")
    test_queries = [
        "What is the weekday hostel biometric curfew time and late entry deadline?",
        "What are the Central Mess dinner and sick-tray cutoff timings?",
        "What is the SLA for live electrical sparks vs RO water purifier issues?",
        "What is the current bitcoin price and flight ticket refund policy?",
    ]
    for idx, q in enumerate(test_queries, 1):
        res = answer_rag_query(q, k=5, use_llm=True)
        print(f"[{idx}] Q: {q}")
        print(f"    Provider={res['provider_used']} | Abstained={res['abstained']} | Chunks={len(res['retrieved_chunks'])}")
        print(f"    Sources ={res['sources']}")
        print(f"    Answer  ={res['answer'][:200]}\n")
