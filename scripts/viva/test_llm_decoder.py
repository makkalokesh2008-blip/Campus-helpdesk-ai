r"""Standalone Viva Script — Module 2 Custom PyTorch Decoder LM (Sampling Controls).

Demonstrates temperature, top_k, and top_p presets side-by-side:
  .\.venv\Scripts\python.exe scripts\viva\test_llm_decoder.py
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

PRESETS = [
    ("Deterministic (Low Temp)", 0.25, 5, 0.55),
    ("Balanced Staff Reply", 0.65, 15, 0.85),
    ("Creative / Diverse", 1.15, 40, 0.95),
]


def main() -> None:
    _registry.ensure_loaded()
    prompt = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "water_supply :"
    print(f"\n=== Module 2 Decoder LM Sampling Comparison (device={_registry.device}) ===")
    print(f"Prompt: {prompt!r}\n")

    for label, temp, top_k, top_p in PRESETS:
        t0 = time.perf_counter()
        ids = torch.tensor(
            [_registry.dec_tok.encode(prompt, max_len=24, add_bos=True, pad=False)],
            dtype=torch.long,
            device=_registry.device,
        )
        out = _registry.decoder.generate(
            ids,
            max_new_tokens=22,
            temperature=temp,
            top_k=top_k,
            top_p=top_p,
            eos_id=_registry.dec_tok.eos_id,
        )
        text = _registry.dec_tok.decode(out[0].tolist())
        dt = (time.perf_counter() - t0) * 1000
        print(
            f"[{label}] temp={temp}, top_k={top_k}, top_p={top_p} ({dt:.2f} ms)\n"
            f"  -> {text}\n"
        )


if __name__ == "__main__":
    main()
