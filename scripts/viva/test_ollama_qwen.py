r"""Standalone Viva Script — Module 4 Offline Qwen2.5-1.5B (Ollama) + Adapter Fallback.

Run directly:
  .\.venv\Scripts\python.exe scripts\viva\test_ollama_qwen.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_4.evaluate import predict_adapter, predict_ollama_qwen

SAMPLES = [
    "Water purifier not working in Hostel-A floor 1",
    "Stale dal and cold chapatis at Central Mess dinner",
    "Ceiling fan sparking in Hostel-C Room 204",
    "Central Library Wi-Fi keeps disconnecting during exam",
]


def main() -> None:
    items = sys.argv[1:] if len(sys.argv) > 1 else SAMPLES
    print("\n=== Module 4 Offline Model Routing (Ollama qwen2.5:1.5b -> Adapter Fallback) ===")
    for text in items:
        res = predict_ollama_qwen(text, adapted=True)
        if res is not None:
            mode = res.get("model_used", "ollama:qwen2.5:1.5b")
        else:
            res = predict_adapter(text)
            mode = "local_adapter_fallback (ollama unreachable)"
        print(
            f"- Text    : {text}\n"
            f"  Result  : cat={res['category']}, urgency={res['urgency']}, "
            f"scope={res.get('recommended_scope', 'N/A')} | engine={mode} ({res['latency_ms']} ms)\n"
        )

    eval_path = ROOT_DIR / "module_4" / "artifacts" / "eval_comparison.json"
    if eval_path.is_file():
        rep = json.loads(eval_path.read_text(encoding="utf-8"))
        print(
            f"Saved Comparison ({rep['heldout_count']} held-out, mode={rep.get('eval_mode')}):\n"
            f"  Base   : acc={rep['base_model']['routing_accuracy']}, f1={rep['base_model']['macro_f1']}, "
            f"avg_ms={rep['base_model']['avg_latency_ms']}\n"
            f"  Adapted: acc={rep['finetuned_model']['routing_accuracy']}, f1={rep['finetuned_model']['macro_f1']}, "
            f"avg_ms={rep['finetuned_model']['avg_latency_ms']}"
        )


if __name__ == "__main__":
    main()
