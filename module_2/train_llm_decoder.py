r"""Stage 1 Decoder Training (Blueprint Parity): Base Causal LM on Campus Complaint + Reply Corpus.

Pretrains causal self-attention LM weights (`decoder_stage1.pt`) using a unified
vocabulary so Stage 2 (`train_llm_decoder_2.py`) can warm-start cleanly.
Run:
  .\.venv\Scripts\python.exe module_2\train_llm_decoder.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.data.build_dataset import load_dataset
from module_2.models.decoder import HelpdeskDecoderLM
from module_2.models.tokenizer import VocabTokenizer
from module_2.train_encoder import ARTIFACTS_DIR


def train_decoder_stage1(epochs: int = 24, batch_size: int = 32, lr: float = 2.5e-3) -> dict:
    torch.manual_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    records = load_dataset()
    train_recs = [r for r in records if r["split"] == "train"]
    train_corpus = [r["text"] for r in train_recs] + [
        f"{r['category']} : {r['response_draft']}" for r in train_recs
    ]
    # Fit shared decoder vocabulary across both complaints and departmental replies
    tok = VocabTokenizer.fit(train_corpus, max_vocab=2500)
    max_len = 36

    seqs = torch.tensor(
        [tok.encode(line, max_len=max_len, add_bos=True, add_eos=True) for line in train_corpus],
        dtype=torch.long,
    )
    loader = DataLoader(TensorDataset(seqs[:, :-1], seqs[:, 1:]), batch_size=batch_size, shuffle=True)
    d_model, n_heads, num_layers, d_ff = 128, 4, 3, 256
    model = HelpdeskDecoderLM(
        vocab_size=tok.vocab_size,
        d_model=d_model,
        n_heads=n_heads,
        num_layers=num_layers,
        d_ff=d_ff,
        max_len=max_len,
        pad_id=tok.pad_id,
        dropout=0.2,
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=2e-4)
    criterion = nn.CrossEntropyLoss(ignore_index=tok.pad_id, label_smoothing=0.05)

    losses: list[float] = []
    for _epoch in range(epochs):
        model.train()
        total = 0.0
        for bx, by in loader:
            bx, by = bx.to(device), by.to(device)
            optimizer.zero_grad()
            loss = criterion(model(bx).reshape(-1, tok.vocab_size), by.reshape(-1))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total += float(loss.item()) * bx.size(0)
        scheduler.step()
        losses.append(round(total / max(len(train_corpus), 1), 4))

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    tok.save(ARTIFACTS_DIR / "decoder_vocab.json")
    torch.save(
        {
            "state_dict": model.state_dict(),
            "vocab_size": tok.vocab_size,
            "max_len": max_len,
            "d_model": d_model,
            "n_heads": n_heads,
            "num_layers": num_layers,
            "d_ff": d_ff,
        },
        ARTIFACTS_DIR / "decoder_stage1.pt",
    )
    metrics = {
        "stage": "stage1_base_complaint_lm",
        "device": str(device),
        "params": sum(p.numel() for p in model.parameters()),
        "epochs": epochs,
        "loss_history": losses,
        "final_loss": losses[-1],
    }
    (ARTIFACTS_DIR / "decoder_stage1_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    print("=== Module 2 Stage 1: Base Causal Decoder LM ===")
    res = train_decoder_stage1()
    print(f"Device: {res['device']} | Params: {res['params']:,} | Loss: {res['loss_history'][0]:.4f} -> {res['final_loss']:.4f}")
    print(f"Saved : {ARTIFACTS_DIR / 'decoder_stage1.pt'}")
