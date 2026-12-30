r"""Standalone Test Script (Blueprint Parity): Load Decoder LM & Compare Sampling Presets.

Run:
  .\.venv\Scripts\python.exe module_2\test_llm_decoder.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import torch

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.models.decoder import HelpdeskDecoderLM
from module_2.models.tokenizer import VocabTokenizer
from module_2.train_decoder import ARTIFACTS_DIR, train_decoder


def _load_decoder():
    ckpt_path = ARTIFACTS_DIR / "decoder.pt"
    if not ckpt_path.is_file():
        train_decoder()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(ckpt_path, map_location=device, weights_only=True)
    tok = VocabTokenizer.load(ARTIFACTS_DIR / "decoder_vocab.json")
    model = HelpdeskDecoderLM(
        vocab_size=ckpt["vocab_size"],
        d_model=ckpt.get("d_model", 128),
        n_heads=ckpt.get("n_heads", 4),
        num_layers=ckpt.get("num_layers", 3),
        d_ff=ckpt.get("d_ff", 256),
        max_len=ckpt["max_len"],
        pad_id=tok.pad_id,
    ).to(device)
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, tok, device


def generate_text(prompt: str, temperature: float = 0.7, top_k: int = 15, top_p: float = 0.9) -> str:
    model, tok, device = _load_decoder()
    ids = torch.tensor(
        [tok.encode(prompt, max_len=24, add_bos=True, pad=False)],
        dtype=torch.long,
        device=device,
    )
    out = model.generate(
        ids,
        max_new_tokens=22,
        temperature=temperature,
        top_k=top_k,
        top_p=top_p,
        eos_id=tok.eos_id,
    )
    return tok.decode(out[0].tolist())


if __name__ == "__main__":
    prompt = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "water_supply :"
    _m, _t, dev = _load_decoder()
    print(f"=== Module 2 Decoder Sampling Comparison (device={dev}) ===")
    print(f"Prompt: {prompt!r}\n")
    for label, temp, tk, tp in [
        ("Deterministic", 0.2, 5, 0.50),
        ("Balanced", 0.7, 15, 0.90),
        ("Creative", 1.1, 40, 0.95),
    ]:
        t0 = time.perf_counter()
        out = generate_text(prompt, temperature=temp, top_k=tk, top_p=tp)
        dt = (time.perf_counter() - t0) * 1000
        print(f"[{label:13s}] temp={temp}, top_k={tk}, top_p={tp} ({dt:.2f} ms)\n  -> {out}\n")
