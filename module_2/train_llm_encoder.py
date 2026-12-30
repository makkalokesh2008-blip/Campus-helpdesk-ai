r"""Stage 1 Entry Point (Blueprint Parity): Train Custom PyTorch Encoder Classifier.

Run from repo root or module_2/:
  .\.venv\Scripts\python.exe module_2\train_llm_encoder.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.data.build_dataset import build_dataset
from module_2.models.encoder import HelpdeskEncoderClassifier
from module_2.train_encoder import ARTIFACTS_DIR, train_encoder

if __name__ == "__main__":
    print("=== Module 2: Training Custom PyTorch Encoder-Only Transformer ===")
    recs, meta = build_dataset()
    print(f"Dataset : {len(recs)} leak-free records | splits={meta['split_counts']}")
    metrics = train_encoder(epochs=36)
    probe_model = HelpdeskEncoderClassifier(
        vocab_size=metrics["vocab_size"], d_model=128, n_heads=4, num_layers=3, d_ff=256
    )
    params = sum(p.numel() for p in probe_model.parameters())
    print(f"Device  : {metrics['device']} | Parameters: {params:,}")
    print(
        f"Loss    : start={metrics['loss_history'][0]:.4f} -> end={metrics['loss_history'][-1]:.4f} "
        f"(val={metrics['val_loss_history'][-1]:.4f})"
    )
    print(
        f"Metrics : val_acc={metrics['val_category_accuracy']:.4f}, "
        f"test_acc={metrics['test_category_accuracy']:.4f}, "
        f"macro_f1={metrics['test_category_macro_f1']:.4f}, "
        f"urgency_acc={metrics['test_urgency_accuracy']:.4f}"
    )
    print(f"Saved   : {ARTIFACTS_DIR / 'encoder.pt'}")
