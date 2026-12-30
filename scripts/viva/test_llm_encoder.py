r"""Standalone Viva Script — Module 2 Custom PyTorch Encoder-Only Classifier.

Run directly in PowerShell:
  .\.venv\Scripts\python.exe scripts\viva\test_llm_encoder.py
  .\.venv\Scripts\python.exe scripts\viva\test_llm_encoder.py "Water purifier not working in Hostel-A"
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.data.build_dataset import CATEGORIES, URGENCIES
from module_2.main import _registry

DEFAULT_PROMPTS = [
    "Water purifier not working in Hostel-A floor 1",
    "Stale dal and cold rice served at Central Mess dinner",
    "Live sparks coming from Hostel-C Room 204 fan regulator",
    "Campus-Secure Wi-Fi keeps disconnecting in Library third floor",
    "Wooden cupboard door hinge snapped off in Room 312",
]


def main() -> None:
    _registry.ensure_loaded()
    prompts = sys.argv[1:] if len(sys.argv) > 1 else DEFAULT_PROMPTS
    print(f"\n=== Module 2 Encoder Classifier (device={_registry.device}) ===")
    for text in prompts:
        t0 = time.perf_counter()
        ids = torch.tensor(
            [_registry.enc_tok.encode(text, max_len=36)],
            dtype=torch.long,
            device=_registry.device,
        )
        with torch.inference_mode():
            lc, lu = _registry.encoder(ids)
            pc = F.softmax(lc, dim=-1)[0]
            pu = F.softmax(lu, dim=-1)[0]
            c_idx = int(pc.argmax().item())
            u_idx = int(pu.argmax().item())
        dt = (time.perf_counter() - t0) * 1000
        print(
            f"- Prompt   : {text}\n"
            f"  Category : {CATEGORIES[c_idx]} (conf={float(pc[c_idx]):.3f}) | "
            f"Urgency: {URGENCIES[u_idx]} | Latency: {dt:.2f} ms\n"
        )


if __name__ == "__main__":
    main()
