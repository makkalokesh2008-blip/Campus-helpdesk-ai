"""Train Custom PyTorch Decoder-Only Causal Transformer LM with sampling comparisons."""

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
from module_2.train_encoder import save_loss_svg

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def train_decoder(epochs: int = 35, batch_size: int = 32, lr: float = 2e-3) -> dict:
    torch.manual_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    records = load_dataset()
    train_recs = [r for r in records if r["split"] == "train"]
    val_recs = [r for r in records if r["split"] == "val"]

    train_corpus = [f"{r['category']} : {r['response_draft']}" for r in train_recs]
    val_corpus = [f"{r['category']} : {r['response_draft']}" for r in val_recs]

    vocab_path = ARTIFACTS_DIR / "decoder_vocab.json"
    stage1_path = ARTIFACTS_DIR / "decoder_stage1.pt"
    if vocab_path.is_file() and stage1_path.is_file():
        tok = VocabTokenizer.load(vocab_path)
    else:
        tok = VocabTokenizer.fit(
            [r["text"] for r in train_recs] + train_corpus,
            max_vocab=2500,
        )

    max_len = 36
    d_model, n_heads, num_layers, d_ff = 128, 4, 3, 256

    seqs_tr = torch.tensor(
        [tok.encode(line, max_len=max_len, add_bos=True, add_eos=True) for line in train_corpus],
        dtype=torch.long,
    )
    seqs_va = torch.tensor(
        [tok.encode(line, max_len=max_len, add_bos=True, add_eos=True) for line in val_corpus],
        dtype=torch.long,
    )
    loader = DataLoader(TensorDataset(seqs_tr[:, :-1], seqs_tr[:, 1:]), batch_size=batch_size, shuffle=True)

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

    warm_started = False
    if stage1_path.is_file():
        ckpt1 = torch.load(stage1_path, map_location=device, weights_only=True)
        if ckpt1.get("vocab_size") == tok.vocab_size and ckpt1.get("d_model") == d_model:
            model.load_state_dict(ckpt1["state_dict"])
            warm_started = True

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=2e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-4)
    criterion = nn.CrossEntropyLoss(ignore_index=tok.pad_id, label_smoothing=0.08)

    loss_history: list[float] = []
    val_loss_history: list[float] = []
    best_val_loss = float("inf")
    best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    for _epoch in range(epochs):
        model.train()
        total_loss = 0.0
        for bx, by in loader:
            bx, by = bx.to(device), by.to(device)
            optimizer.zero_grad()
            logits = model(bx)
            loss = criterion(logits.reshape(-1, tok.vocab_size), by.reshape(-1))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += float(loss.item()) * bx.size(0)
        scheduler.step()
        loss_history.append(round(total_loss / max(len(train_recs), 1), 4))

        model.eval()
        with torch.inference_mode():
            v_logits = model(seqs_va[:, :-1].to(device))
            v_loss = criterion(
                v_logits.reshape(-1, tok.vocab_size), seqs_va[:, 1:].to(device).reshape(-1)
            )
            vf = round(float(v_loss.item()), 4)
            val_loss_history.append(vf)
            if vf <= best_val_loss:
                best_val_loss = vf
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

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
        ARTIFACTS_DIR / "decoder.pt",
    )
    save_loss_svg(loss_history, "Module 2 Decoder LM Training Loss", ARTIFACTS_DIR / "decoder_loss.svg")

    sample_prompt = "mess_food :"
    prompt_ids = torch.tensor(
        [tok.encode(sample_prompt, max_len=12, add_bos=True, add_eos=False, pad=False)],
        dtype=torch.long,
        device=device,
    )
    configs = [
        {"preset": "Deterministic (Focused)", "temperature": 0.2, "top_k": 5, "top_p": 0.5},
        {"preset": "Balanced (Recommended)", "temperature": 0.75, "top_k": 15, "top_p": 0.9},
        {"preset": "Creative (Diverse)", "temperature": 1.15, "top_k": 35, "top_p": 0.95},
    ]
    comparisons = []
    for cfg in configs:
        gen_ids = model.generate(
            prompt_ids,
            max_new_tokens=20,
            temperature=cfg["temperature"],
            top_k=cfg["top_k"],
            top_p=cfg["top_p"],
            eos_id=tok.eos_id,
        )
        comparisons.append({"prompt": sample_prompt, **cfg, "output": tok.decode(gen_ids[0].tolist())})

    metrics = {
        "architecture": "HelpdeskDecoderLM",
        "warm_started_from_stage1": warm_started,
        "device": str(device),
        "epochs": epochs,
        "vocab_size": tok.vocab_size,
        "final_loss": loss_history[-1],
        "final_val_loss": min(val_loss_history),
        "loss_history": loss_history,
        "val_loss_history": val_loss_history,
        "sampling_comparisons": comparisons,
    }
    (ARTIFACTS_DIR / "decoder_samples.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    return metrics


if __name__ == "__main__":
    m = train_decoder()
    print(f"Decoder trained on {m['device']}: train_loss={m['final_loss']}, best_val_loss={m['final_val_loss']}")
