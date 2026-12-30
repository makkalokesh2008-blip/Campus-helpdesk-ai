r"""Lightweight FAISS Vector Similarity Demo vs. Persistent ChromaDB (Module 3).

Uses faiss.IndexFlatL2 (when installed) over campus policy embeddings, with
a clean summary contrasting in-memory FAISS vs persistent ChromaDB in Module 3.

Run:
  .\.venv\Scripts\python.exe module_tokenization\RagFaiss.py
"""

from __future__ import annotations

import hashlib
import re
import numpy as np

DOCUMENTS = [
    "Circular HM-2026-01: Weekday hostel biometric curfew is 10:30 PM (11:30 PM on Fri/Sat).",
    "Circular CM-2026-02: Central Mess dinner runs 7:30 PM–9:45 PM; stale food gets 2-hour sample audit.",
    "Circular MT-2026-03: Critical sparks/pipe bursts have a 2-hour SLA; RO purifier issues 6-hour SLA.",
    "Circular IT-2026-04: Hostel Wi-Fi SSID is Campus-Secure (802.1X); personal routers are prohibited.",
    "Circular SEC-2026-05: 24x7 Health Centre ambulance ext. 1111; Night Safety Van 10:30 PM–1:30 AM.",
    "Circular LIB-2026-06: Central Library runs 8 AM–11 PM regular, and 24x7 during exam weeks.",
    "Circular TRP-2026-07: Electric campus shuttles loop every 15 minutes from 7:15 AM to 10:15 PM.",
    "Circular HK-2026-08: Common washrooms are cleaned twice daily; mosquito fogging every Wednesday.",
]


def embed_texts(texts: list[str], dim: int = 128) -> np.ndarray:
    mat = np.zeros((len(texts), dim), dtype="float32")
    for row_i, doc in enumerate(texts):
        words = re.findall(r"[a-z0-9]+", doc.lower())
        for w in words:
            d = hashlib.blake2b(w.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(d[:4], "little") % dim
            sign = 1.0 if (d[4] & 1) == 0 else -1.0
            mat[row_i, idx] += sign
        norm = float(np.linalg.norm(mat[row_i]))
        if norm > 0:
            mat[row_i] /= norm
    return mat


def main() -> None:
    doc_vecs = embed_texts(DOCUMENTS)
    query = "What is the hostel curfew time and late entry policy?"
    q_vec = embed_texts([query])

    try:
        import faiss

        engine = f"faiss.IndexFlatL2 (v{getattr(faiss, '__version__', 'installed')})"
        index = faiss.IndexFlatL2(doc_vecs.shape[1])
        index.add(doc_vecs)
        distances, indices = index.search(q_vec, k=3)
        top_idx, top_dist = indices[0].tolist(), distances[0].tolist()
    except ImportError:
        engine = "numpy_l2_fallback"
        dists = np.sum((doc_vecs - q_vec) ** 2, axis=1)
        order = np.argsort(dists)[:3]
        top_idx, top_dist = order.tolist(), [float(dists[i]) for i in order]

    print(f"=== Vector Similarity Search Demo ({engine}) ===")
    print(f"Query: {query}\n")
    for rank, (i, d) in enumerate(zip(top_idx, top_dist), 1):
        print(f"  {rank}. [L2 dist={d:.4f}] {DOCUMENTS[i]}")

    print(
        "\nComparison — FAISS (Module Tokenization) vs ChromaDB (Module 3):\n"
        "  * FAISS IndexFlatL2: ultra-fast in-memory exact L2/cosine prototype demo.\n"
        "  * ChromaDB (Module 3): persistent disk/HTTP Vector DB with HNSW index, "
        "metadata filters, and live re-indexing."
    )


if __name__ == "__main__":
    main()
