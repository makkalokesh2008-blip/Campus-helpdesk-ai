r"""Standalone Test Script (Blueprint Parity): Summarize Raw Complaints via Saved Seq2Seq Model.

Run:
  .\.venv\Scripts\python.exe module_2\test_llm_encoder_decoder.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import torch

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.models.seq2seq import HelpdeskSeq2SeqSummarizer
from module_2.models.tokenizer import VocabTokenizer
from module_2.train_encoder_decoder import ARTIFACTS_DIR, train_seq2seq

SAMPLE_COMPLAINTS = [
    "Water purifier RO machine in Hostel-A floor 1 pantry is not dispensing drinking water since morning.",
    "Dinner dal and chapatis served in Central Mess tasted stale and cold tonight.",
    "Ceiling fan inside Hostel-C Room 204 started sparking with a burning smell.",
    "Washroom basin tap pipe in Hostel-B room 214 leaking continuously since last night.",
    "Campus-Secure Wi-Fi keeps disconnecting in Hostel-B wing 2 study lounge.",
    "Wooden room door mortise lock jammed from inside Hostel-C room 305.",
]


def _load_seq2seq():
    ckpt_path = ARTIFACTS_DIR / "seq2seq.pt"
    if not ckpt_path.is_file():
        train_seq2seq()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(ckpt_path, map_location=device, weights_only=True)
    tok = VocabTokenizer.load(ARTIFACTS_DIR / "seq2seq_vocab.json")
    model = HelpdeskSeq2SeqSummarizer(
        vocab_size=ckpt["vocab_size"],
        d_model=ckpt.get("d_model", 128),
        n_heads=ckpt.get("n_heads", 4),
        num_encoder_layers=ckpt.get("num_layers", 3),
        num_decoder_layers=ckpt.get("num_layers", 3),
        d_ff=ckpt.get("d_ff", 256),
        max_len=ckpt["src_len"],
        pad_id=tok.pad_id,
    ).to(device)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, tok, device, ckpt["src_len"]


def generate_text(complaint_text: str) -> str:
    model, tok, device, src_len = _load_seq2seq()
    ids = torch.tensor([tok.encode(complaint_text, max_len=src_len)], dtype=torch.long, device=device)
    out = model.summarize_greedy(ids, bos_id=tok.bos_id, eos_id=tok.eos_id, max_len=14)
    return tok.decode(out[0].tolist())


if __name__ == "__main__":
    _m, _t, dev, _sl = _load_seq2seq()
    items = sys.argv[1:] if len(sys.argv) > 1 else SAMPLE_COMPLAINTS
    print(f"=== Module 2 Seq2Seq Auto-Title Summarizer (device={dev}) ===")
    for text in items:
        t0 = time.perf_counter()
        title = generate_text(text)
        dt = (time.perf_counter() - t0) * 1000
        print(f"- Raw Complaint : {text}\n  Seq2Seq Title : {title} ({dt:.2f} ms)\n")
