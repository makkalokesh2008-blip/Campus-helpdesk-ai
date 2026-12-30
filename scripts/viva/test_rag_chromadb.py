r"""Standalone Viva Script — Module 3 Persistent ChromaDB Top-5 RAG Query.

Run directly:
  .\.venv\Scripts\python.exe scripts\viva\test_rag_chromadb.py "What is the weekday hostel curfew?"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_3.rag_service import answer_rag_query


def main() -> None:
    q = (
        " ".join(sys.argv[1:])
        if len(sys.argv) > 1
        else "What is the weekday hostel biometric curfew and Central Mess dinner timing?"
    )
    res = answer_rag_query(q, k=5, use_llm=True)
    print("\n=== Module 3 Persistent ChromaDB RAG (k=5) ===")
    print(f"Endpoint  : {res['chroma_endpoint']}")
    print(f"Provider  : {res['provider_used']} | Abstained: {res['abstained']}")
    print(f"Citations : {res['citations']}")
    print(f"Answer    : {res['answer']}\n")
    print("Top Chunks:")
    for i, c in enumerate(res["chunks"], 1):
        print(f"  {i}. [{c['citation']}] score={c['score']:.4f} | {c['text'][:130]}...")

    eval_path = ROOT_DIR / "module_3" / "artifacts" / "rag_eval.json"
    if eval_path.is_file():
        rep = json.loads(eval_path.read_text(encoding="utf-8"))
        print(
            f"\nSaved RAG Benchmark ({rep['total_questions']} Qs): "
            f"R@1={rep.get('recall_at_1')}, R@3={rep.get('recall_at_3')}, "
            f"R@5={rep.get('recall_at_5')}, MRR={rep.get('mrr')}, "
            f"Abstention={rep.get('abstention_accuracy')}"
        )


if __name__ == "__main__":
    main()
