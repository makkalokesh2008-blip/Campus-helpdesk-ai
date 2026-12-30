"""Train Custom PyTorch Encoder-Decoder Seq2Seq Transformer with held-out overlap evaluation."""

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
from module_2.models.seq2seq import HelpdeskSeq2SeqSummarizer
from module_2.models.tokenizer import VocabTokenizer
from module_2.train_encoder import save_loss_svg

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def _token_f1(pred: str, ref: str) -> float:
    p_toks = set(VocabTokenizer.tokenize(pred))
    r_toks = set(VocabTokenizer.tokenize(ref))
    if not p_toks or not r_toks:
        return 0.0
    inter = len(p_toks & r_toks)
    if inter == 0:
        return 0.0
    prec = inter / len(p_toks)
    rec = inter / len(r_toks)
    return 2 * prec * rec / (prec + rec)


def train_seq2seq(epochs: int = 45, batch_size: int = 32, lr: float = 2e-3) -> dict:
    torch.manual_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    records = load_dataset()
    train_recs = [r for r in records if r["split"] == "train"]
    val_recs = [r for r in records if r["split"] == "val"]
    test_recs = [r for r in records if r["split"] == "test"]

    tok = VocabTokenizer.fit(
        [r["text"] for r in train_recs] + [r["title"] for r in train_recs],
        max_vocab=2500,
    )
    src_len, tgt_len = 36, 16
    d_model, n_heads, num_layers, d_ff = 128, 4, 3, 256

    src_tr = torch.tensor([tok.encode(r["text"], max_len=src_len) for r in train_recs], dtype=torch.long)
    tgt_tr = torch.tensor(
        [tok.encode(r["title"], max_len=tgt_len, add_bos=True, add_eos=True) for r in train_recs],
        dtype=torch.long,
    )
    src_va = torch.tensor([tok.encode(r["text"], max_len=src_len) for r in val_recs], dtype=torch.long)
    tgt_va = torch.tensor(
        [tok.encode(r["title"], max_len=tgt_len, add_bos=True, add_eos=True) for r in val_recs],
        dtype=torch.long,
    )

    loader = DataLoader(TensorDataset(src_tr, tgt_tr), batch_size=batch_size, shuffle=True)
    model = HelpdeskSeq2SeqSummarizer(
        vocab_size=tok.vocab_size,
        d_model=d_model,
        n_heads=n_heads,
        num_encoder_layers=num_layers,
        num_decoder_layers=num_layers,
        d_ff=d_ff,
        max_len=src_len,
        pad_id=tok.pad_id,
        dropout=0.18,
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=2e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-4)
    criterion = nn.CrossEntropyLoss(ignore_index=tok.pad_id, label_smoothing=0.06)

    loss_history: list[float] = []
    val_loss_history: list[float] = []
    best_vf1 = -1.0
    best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    val_sample = val_recs[:60]
    for epoch in range(epochs):
        model.train()
        total_loss = 0.0
        for bx, by in loader:
            bx, by = bx.to(device), by.to(device)
            optimizer.zero_grad()
            logits = model(bx, by[:, :-1])
            loss = criterion(logits.reshape(-1, tok.vocab_size), by[:, 1:].reshape(-1))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += float(loss.item()) * bx.size(0)
        scheduler.step()
        loss_history.append(round(total_loss / max(len(train_recs), 1), 4))

        model.eval()
        with torch.inference_mode():
            v_logits = model(src_va.to(device), tgt_va[:, :-1].to(device))
            v_loss = criterion(
                v_logits.reshape(-1, tok.vocab_size), tgt_va[:, 1:].to(device).reshape(-1)
            )
            vloss_f = round(float(v_loss.item()), 4)
            val_loss_history.append(vloss_f)
            if epoch >= 8 and (epoch % 3 == 0 or epoch == epochs - 1):
                vf1s = []
                for vr in val_sample:
                    vsrc = torch.tensor([tok.encode(vr["text"], max_len=src_len)], dtype=torch.long, device=device)
                    vout = model.summarize_greedy(vsrc, bos_id=tok.bos_id, eos_id=tok.eos_id, max_len=12)
                    vf1s.append(_token_f1(tok.decode(vout[0].tolist()), vr["title"]))
                mean_vf1 = sum(vf1s) / max(len(vf1s), 1)
                if mean_vf1 >= best_vf1:
                    best_vf1 = mean_vf1
                    best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    tok.save(ARTIFACTS_DIR / "seq2seq_vocab.json")
    torch.save(
        {
            "state_dict": model.state_dict(),
            "vocab_size": tok.vocab_size,
            "src_len": src_len,
            "tgt_len": tgt_len,
            "d_model": d_model,
            "n_heads": n_heads,
            "num_layers": num_layers,
            "d_ff": d_ff,
        },
        ARTIFACTS_DIR / "seq2seq.pt",
    )
    save_loss_svg(loss_history, "Module 2 Seq2Seq Training Loss", ARTIFACTS_DIR / "seq2seq_loss.svg")

    samples = []
    f1_scores: list[float] = []
    # Sample across categories in test split
    seen_cats: set[str] = set()
    sample_pool: list[dict] = []
    for r in test_recs:
        if r["category"] not in seen_cats:
            seen_cats.add(r["category"])
            sample_pool.append(r)
    for r in test_recs:
        if len(sample_pool) >= 10:
            break
        if r not in sample_pool:
            sample_pool.append(r)

    for r in test_recs:
        src = torch.tensor([tok.encode(r["text"], max_len=src_len)], dtype=torch.long, device=device)
        out_ids = model.summarize_greedy(src, bos_id=tok.bos_id, eos_id=tok.eos_id, max_len=14)
        pred_sum = tok.decode(out_ids[0].tolist())
        f1_scores.append(_token_f1(pred_sum, r["title"]))
        if r in sample_pool:
            samples.append(
                {
                    "category": r["category"],
                    "input": r["text"],
                    "reference_title": r["title"],
                    "predicted_summary": pred_sum,
                }
            )

    avg_token_f1 = round(sum(f1_scores) / max(len(f1_scores), 1), 4)
    metrics = {
        "architecture": "HelpdeskSeq2SeqSummarizer",
        "device": str(device),
        "epochs": epochs,
        "vocab_size": tok.vocab_size,
        "final_loss": loss_history[-1],
        "final_val_loss": val_loss_history[-1],
        "test_token_f1": avg_token_f1,
        "loss_history": loss_history,
        "val_loss_history": val_loss_history,
        "sample_pairs": samples,
    }
    (ARTIFACTS_DIR / "seq2seq_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (ARTIFACTS_DIR / "seq2seq_samples.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    m = train_seq2seq()
    print(
        f"Seq2Seq trained on {m['device']}: train_loss={m['final_loss']}, "
        f"val_loss={m['final_val_loss']}, token_f1={m['test_token_f1']}"
    )
