"""Evaluate Module 3 ChromaDB RAG pipeline: Recall@1/3/5, MRR, Groundedness & Abstention."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_3.ingest import ingest_corpus
from module_3.RagService import answer_rag_query

EVAL_PATH = Path(__file__).resolve().parent / "eval_questions.json"
ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def evaluate_rag(*, k: int = 5, local_path_override: str | None = None) -> dict:
    ingest_corpus(local_path_override=local_path_override)
    questions = json.loads(EVAL_PATH.read_text(encoding="utf-8"))

    answerable_qs = [q for q in questions if q.get("answerable", True)]
    unanswerable_qs = [q for q in questions if not q.get("answerable", True)]

    r1_hits = 0
    r3_hits = 0
    r5_hits = 0
    mrr_sum = 0.0
    grounded_cnt = 0
    abstention_ok = 0
    per_question = []

    for item in questions:
        res = answer_rag_query(
            item["question"],
            k=k,
            use_llm=False,
            local_path_override=local_path_override,
        )
        is_answerable = item.get("answerable", True)
        retrieved_sources = [c["source"] for c in res["chunks"]]
        expected_sources = set(item["expected_sources"])

        if not is_answerable:
            correct_abstain = bool(res["abstained"])
            if correct_abstain:
                abstention_ok += 1
            per_question.append(
                {
                    "question_id": item["question_id"],
                    "question": item["question"],
                    "answerable": False,
                    "abstained": res["abstained"],
                    "hit_at_k": correct_abstain,
                    "faithful": correct_abstain,
                    "top_citation": None,
                }
            )
            continue

        # Compute rank of first matching expected source
        first_rank = None
        for idx, src in enumerate(retrieved_sources, start=1):
            if src in expected_sources:
                first_rank = idx
                break

        if first_rank is not None:
            if first_rank <= 1:
                r1_hits += 1
            if first_rank <= 3:
                r3_hits += 1
            if first_rank <= 5:
                r5_hits += 1
            mrr_sum += 1.0 / first_rank

        hit = first_rank is not None and first_rank <= k and not res["abstained"]
        combined_text = (res["answer"] + " " + " ".join(c["text"] for c in res["chunks"][:3])).lower()
        kw_matches = sum(1 for kw in item["expected_keywords"] if kw.lower() in combined_text)
        is_faithful = hit and kw_matches == len(item["expected_keywords"])
        if is_faithful:
            grounded_cnt += 1

        per_question.append(
            {
                "question_id": item["question_id"],
                "question": item["question"],
                "answerable": True,
                "first_hit_rank": first_rank,
                "abstained": res["abstained"],
                "hit_at_k": hit,
                "faithful": is_faithful,
                "top_citation": res["citations"][0] if res["citations"] else None,
            }
        )

    n_ans = max(len(answerable_qs), 1)
    n_unans = max(len(unanswerable_qs), 1)
    report = {
        "total_questions": len(questions),
        "answerable_questions": len(answerable_qs),
        "unanswerable_questions": len(unanswerable_qs),
        "k": k,
        "recall_at_1": round(r1_hits / n_ans, 4),
        "recall_at_3": round(r3_hits / n_ans, 4),
        "recall_at_5": round(r5_hits / n_ans, 4),
        "retrieval_hit_rate": round(r5_hits / n_ans, 4),
        "mrr": round(mrr_sum / n_ans, 4),
        "answer_faithfulness": round(grounded_cnt / n_ans, 4),
        "abstention_accuracy": round(abstention_ok / n_unans, 4),
        "results": per_question,
    }
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS_DIR / "rag_eval.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = evaluate_rag()
    print(
        f"RAG Eval ({rep['total_questions']} Qs): R@1={rep['recall_at_1']}, R@3={rep['recall_at_3']}, "
        f"R@5={rep['recall_at_5']}, MRR={rep['mrr']}, faithfulness={rep['answer_faithfulness']}, "
        f"abstention={rep['abstention_accuracy']}"
    )
