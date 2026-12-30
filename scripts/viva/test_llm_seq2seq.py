r"""Standalone Viva Script — Module 2 Encoder-Decoder Seq2Seq Summarizer.

Run directly:
  .\.venv\Scripts\python.exe scripts\viva\test_llm_seq2seq.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import torch

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.main import _registry

COMPLAINTS = [
    "Water purifier RO machine in Hostel-A floor 1 pantry is not dispensing drinking water since morning.",
    "Dinner dal and chapatis served in Central Mess tasted stale and cold tonight.",
    "Ceiling fan inside Hostel-C Room 204 started sparking with a burning smell.",
    "Washroom basin tap pipe in Hostel-B room 214 leaking continuously since last night.",
]


def main() -> None:
    _registry.ensure_loaded()
    items = sys.argv[1:] if len(sys.argv) > 1 else COMPLAINTS
    print(f"\n=== Module 2 Seq2Seq Auto-Title Summarizer (device={_registry.device}) ===")
    for text in items:
        t0 = time.perf_counter()
        ids = torch.tensor(
            [_registry.seq_tok.encode(text, max_len=36)],
            dtype=torch.long,
            device=_registry.device,
        )
        out = _registry.seq2seq.summarize_greedy(
            ids,
            bos_id=_registry.seq_tok.bos_id,
            eos_id=_registry.seq_tok.eos_id,
            max_len=14,
        )
        summary = _registry.seq_tok.decode(out[0].tolist())
        dt = (time.perf_counter() - t0) * 1000
        print(f"- Raw Complaint : {text}\n  Seq2Seq Title : {summary} ({dt:.2f} ms)\n")


if __name__ == "__main__":
    main()
