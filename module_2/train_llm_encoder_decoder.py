r"""Entry Point (Blueprint Parity): Train Custom PyTorch Encoder-Decoder Seq2Seq Summarizer.

Run:
  .\.venv\Scripts\python.exe module_2\train_llm_encoder_decoder.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.models.seq2seq import HelpdeskSeq2SeqSummarizer
from module_2.train_encoder_decoder import ARTIFACTS_DIR, train_seq2seq

if __name__ == "__main__":
    print("=== Module 2: Training Custom PyTorch Encoder-Decoder Seq2Seq Transformer ===")
    res = train_seq2seq(epochs=45)
    params = sum(
        p.numel()
        for p in HelpdeskSeq2SeqSummarizer(
            vocab_size=res["vocab_size"],
            d_model=128,
            n_heads=4,
            num_encoder_layers=3,
            num_decoder_layers=3,
            d_ff=256,
        ).parameters()
    )
    print(f"Device : {res['device']} | Params: {params:,} | Epochs: {res['epochs']}")
    print(
        f"Loss   : train {res['loss_history'][0]:.4f} -> {res['final_loss']:.4f} | "
        f"val={res['final_val_loss']:.4f} | test_token_f1={res['test_token_f1']:.4f}"
    )
    print(f"Saved  : {ARTIFACTS_DIR / 'seq2seq.pt'}")
