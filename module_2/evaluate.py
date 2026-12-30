"""Aggregate evaluation across all three Module 2 custom PyTorch transformers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.train_decoder import train_decoder
from module_2.train_encoder import train_encoder
from module_2.train_encoder_decoder import train_seq2seq

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def ensure_and_evaluate() -> dict:
    enc_path = ARTIFACTS_DIR / "encoder_metrics.json"
    dec_path = ARTIFACTS_DIR / "decoder_samples.json"
    seq_path = ARTIFACTS_DIR / "seq2seq_samples.json"

    enc = json.loads(enc_path.read_text(encoding="utf-8")) if enc_path.is_file() else train_encoder()
    dec = json.loads(dec_path.read_text(encoding="utf-8")) if dec_path.is_file() else train_decoder()
    seq = json.loads(seq_path.read_text(encoding="utf-8")) if seq_path.is_file() else train_seq2seq()

    summary = {
        "encoder": enc,
        "decoder": dec,
        "seq2seq": seq,
    }
    (ARTIFACTS_DIR / "m2_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Aggregate or retrain Module 2 summary metrics")
    parser.add_argument("--retrain", action="store_true", help="Retrain all 3 models before aggregating")
    args = parser.parse_args()

    if args.retrain:
        from module_2.data.build_dataset import build_dataset

        build_dataset()
        train_encoder(epochs=36)
        train_decoder(epochs=35)
        train_seq2seq(epochs=45)

    res = ensure_and_evaluate()
    print(
        "Module 2 evaluation complete:",
        f"enc_acc={res['encoder']['test_category_accuracy']}",
        f"enc_f1={res['encoder']['test_category_macro_f1']}",
        f"enc_urg_acc={res['encoder']['test_urgency_accuracy']}",
        f"dec_val_loss={res['decoder']['final_val_loss']}",
        f"seq_token_f1={res['seq2seq']['test_token_f1']}",
    )
