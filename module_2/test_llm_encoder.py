r"""Standalone Test Script (Blueprint Parity): Load & Evaluate Saved M2 Encoder Checkpoint.

Run from repo root or module_2/:
  .\.venv\Scripts\python.exe module_2\test_llm_encoder.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.data.build_dataset import CATEGORIES, URGENCIES
from module_2.models.encoder import HelpdeskEncoderClassifier
from module_2.models.tokenizer import VocabTokenizer
from module_2.train_encoder import ARTIFACTS_DIR, train_encoder

SAMPLE_COMPLAINTS = [
    "Water purifier not working in Hostel-A floor 1 pantry",
    "Stale dal and cold chapatis served in Central Mess dinner",
    "Live electrical sparks from ceiling fan regulator in Hostel-C room 204",
    "Campus-Secure Wi-Fi keeps disconnecting in Hostel-B wing 2",
    "Wooden cupboard door hinge snapped off inside Room 312",
    "Overflowing garbage dustbins near Hostel-A staircase",
]


def load_encoder_bundle():
    ckpt_path = ARTIFACTS_DIR / "encoder.pt"
    if not ckpt_path.is_file():
        train_encoder()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(ckpt_path, map_location=device, weights_only=True)
    tok = VocabTokenizer.load(ARTIFACTS_DIR / "encoder_vocab.json")
    model = HelpdeskEncoderClassifier(
        vocab_size=ckpt["vocab_size"],
        num_categories=len(CATEGORIES),
        num_urgencies=len(URGENCIES),
        d_model=ckpt.get("d_model", 128),
        n_heads=ckpt.get("n_heads", 4),
        num_layers=ckpt.get("num_layers", 3),
        d_ff=ckpt.get("d_ff", 256),
        max_len=ckpt["max_len"],
        pad_id=tok.pad_id,
    ).to(device)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, tok, device, ckpt["max_len"]


def classify_text(text: str) -> dict:
    model, tok, device, max_len = load_encoder_bundle()
    t0 = time.perf_counter()
    ids = torch.tensor([tok.encode(text, max_len=max_len)], dtype=torch.long, device=device)
    with torch.inference_mode():
        lc, lu = model(ids)
        pc = F.softmax(lc, dim=-1)[0]
        pu = F.softmax(lu, dim=-1)[0]
        ci, ui = int(pc.argmax().item()), int(pu.argmax().item())
    return {
        "category": CATEGORIES[ci],
        "urgency": URGENCIES[ui],
        "confidence": round(float(pc[ci].item()), 4),
        "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


if __name__ == "__main__":
    model, _tok, device, _ml = load_encoder_bundle()
    prompts = sys.argv[1:] if len(sys.argv) > 1 else SAMPLE_COMPLAINTS
    print(f"=== Module 2 Encoder Checkpoint Inference (device={device}) ===")
    for p in prompts:
        res = classify_text(p)
        print(
            f"- Complaint : {p}\n"
            f"  Predicted : {res['category']} (conf={res['confidence']:.3f}) | "
            f"Urgency: {res['urgency']} | Latency: {res['latency_ms']} ms\n"
        )
