r"""KL University Model Evaluation (Blueprint Parity for Module 4/TestModel.py).

Tests live Ollama `qwen2.5:1.5b` (Zero-Shot Base vs Domain-Adapted) AND fast-path
adapter on `data/heldout_eval.json` (>= 24 held-out cases), recording honest
wall-clock latency_ms and exact JSON predictions.

Run:
  .\.venv\Scripts\python.exe module_4\TestModel.py
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("USE_HUB_KERNELS", "0")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_4.evaluate import evaluate_base_vs_finetuned, predict_adapter, predict_ollama_qwen

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Module 4 TestModel — Base vs Adapted Comparison")
    parser.add_argument("--mode", choices=["auto", "ollama", "adapter"], default="auto")
    args = parser.parse_args()

    print("=== Module 4 TestModel (Qwen2.5-1.5B Benchmark + Adapter Fallback) ===")
    rep = evaluate_base_vs_finetuned(mode=args.mode)
    print(f"Eval Mode     : {rep.get('eval_mode')} (Held-Out Cases: {rep['heldout_count']})")
    print(
        f"Base Model    : {rep['base_model']['name']} | "
        f"acc={rep['base_model']['routing_accuracy']:.4f} | "
        f"macro_f1={rep['base_model']['macro_f1']:.4f} | "
        f"avg_latency={rep['base_model']['avg_latency_ms']:.2f} ms"
    )
    print(
        f"Adapted Model : {rep['finetuned_model']['name']} | "
        f"acc={rep['finetuned_model']['routing_accuracy']:.4f} | "
        f"macro_f1={rep['finetuned_model']['macro_f1']:.4f} | "
        f"avg_latency={rep['finetuned_model']['avg_latency_ms']:.2f} ms"
    )
    print(f"Accuracy Gain : +{rep['accuracy_gain']:.4f}\n")

    sample_q = "Water purifier not working in Hostel-A floor 1"
    live_res = predict_ollama_qwen(sample_q, adapted=True)
    if live_res:
        print("Live Ollama Sample ->", json.dumps(live_res))
    else:
        print("Ollama unreachable; Local Fast-Path Adapter Sample ->", json.dumps(predict_adapter(sample_q)))
