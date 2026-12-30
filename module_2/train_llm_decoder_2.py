r"""Stage 2 Decoder Training (Blueprint Parity): Refined Conditioned Helpdesk Reply Drafter.

Run:
  .\.venv\Scripts\python.exe module_2\train_llm_decoder_2.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.models.decoder import HelpdeskDecoderLM
from module_2.train_decoder import ARTIFACTS_DIR, train_decoder

if __name__ == "__main__":
    print("=== Module 2 Stage 2: Refined Helpdesk Reply Decoder LM ===")
    res = train_decoder(epochs=35)
    params = sum(
        p.numel()
        for p in HelpdeskDecoderLM(
            vocab_size=res["vocab_size"], d_model=128, n_heads=4, num_layers=3, d_ff=256
        ).parameters()
    )
    print(f"Device : {res['device']} | Params: {params:,} | Epochs: {res['epochs']}")
    print(
        f"Loss   : train {res['loss_history'][0]:.4f} -> {res['final_loss']:.4f} | "
        f"val={res['final_val_loss']:.4f}"
    )
    print(f"Saved  : {ARTIFACTS_DIR / 'decoder.pt'}")
    for sample in res["sampling_comparisons"]:
        print(
            f"  [{sample['preset']}] T={sample['temperature']}, k={sample['top_k']}, p={sample['top_p']}\n"
            f"    -> {sample['output']}"
        )
