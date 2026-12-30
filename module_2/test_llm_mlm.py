r"""Standalone Test Script: Multi-[MASK] Prediction via Saved Module 2 MLM Checkpoint.

Run:
  .\.venv\Scripts\python.exe module_2\test_llm_mlm.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.models.tokenizer import VocabTokenizer
from module_2.train_llm_mlm import ARTIFACTS_DIR, MASK_TOKEN, HelpdeskMLMTransformer, train_mlm


def load_mlm_bundle():
    ckpt_path = ARTIFACTS_DIR / "mlm.pt"
    if not ckpt_path.is_file():
        train_mlm()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(ckpt_path, map_location=device, weights_only=True)
    tok = VocabTokenizer.load(ARTIFACTS_DIR / "mlm_vocab.json")
    model = HelpdeskMLMTransformer(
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
    return model, tok, device, int(ckpt["mask_id"]), int(ckpt["max_len"])


def tokenize_with_masks(text: str) -> list[str]:
    placeholder = " __mask_slot__ "
    pre = re.sub(r"\[MASK\]", placeholder, text, flags=re.IGNORECASE)
    raw = re.findall(r"__mask_slot__|[a-z0-9]+|[.,!?;:/-]", pre.lower())
    return [MASK_TOKEN if t == "__mask_slot__" else t for t in raw]


def fill_masks(masked_text: str, top_k: int = 5) -> dict:
    model, tok, device, mask_id, max_len = load_mlm_bundle()
    tokens = tokenize_with_masks(masked_text)
    ids = [tok.bos_id] + [tok.token_to_id.get(t, tok.unk_id) for t in tokens][: max_len - 2] + [tok.eos_id]
    mask_positions = [i for i, tid in enumerate(ids) if tid == mask_id]
    if not mask_positions:
        return {
            "masked_text": masked_text,
            "predictions": [],
            "filled_text": masked_text,
            "device": str(device),
        }

    x = torch.tensor([ids], dtype=torch.long, device=device)
    with torch.inference_mode():
        logits = model(x)[0]

    preds = []
    filled_tokens = list(tokens)
    for slot_idx, pos in enumerate(mask_positions, 1):
        probs = F.softmax(logits[pos], dim=-1)
        # Suppress special tokens
        for sp in (tok.pad_id, tok.unk_id, tok.bos_id, tok.eos_id, mask_id):
            probs[sp] = 0.0
        vals, indices = torch.topk(probs, k=min(top_k, probs.size(0)))
        top_items = [
            {"token": tok.id_to_token.get(int(idx), "?"), "probability": round(float(val), 4)}
            for val, idx in zip(vals, indices)
        ]
        preds.append({"position": slot_idx, "top_k": top_items})
        # Replace the next remaining mask token in output
        for ti, tv in enumerate(filled_tokens):
            if tv == MASK_TOKEN:
                filled_tokens[ti] = top_items[0]["token"]
                break

    filled_str = re.sub(r"\s+([.,!?;:])", r"\1", " ".join(filled_tokens))
    return {
        "masked_text": masked_text,
        "predictions": preds,
        "filled_text": filled_str,
        "device": str(device),
    }


if __name__ == "__main__":
    samples = [
        "The hostel [MASK] curfew starts at 10:30 pm.",
        "Ceiling [MASK] sparking in hostel [MASK] requires immediate dispatch.",
        "Stale [MASK] and cold chapatis served in central [MASK] dinner.",
    ]
    print("=== Module 2 Bidirectional MLM Multi-[MASK] Predictions ===")
    for s in samples:
        out = fill_masks(s, top_k=3)
        print(f"Input  : {s}")
        print(f"Filled : {out['filled_text']}")
        for p in out["predictions"]:
            print(f"  [MASK #{p['position']}] -> {p['top_k']}")
        print()
