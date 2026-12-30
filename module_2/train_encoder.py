"""Train Custom PyTorch Encoder-Only Transformer with per-class F1 & confusion matrix."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import torch
import torch.nn as nn
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from torch.utils.data import DataLoader, TensorDataset

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.data.build_dataset import CATEGORIES, URGENCIES, load_dataset
from module_2.models.encoder import HelpdeskEncoderClassifier
from module_2.models.tokenizer import VocabTokenizer

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def save_loss_svg(losses: list[float], title: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h, pad = 520, 220, 32
    max_l = max(losses) if losses else 1.0
    min_l = min(losses) if losses else 0.0
    span = max(max_l - min_l, 1e-6)
    pts: list[str] = []
    for idx, val in enumerate(losses):
        x = pad + (idx / max(len(losses) - 1, 1)) * (w - 2 * pad)
        y = (h - pad) - ((val - min_l) / span) * (h - 2 * pad)
        pts.append(f"{x:.1f},{y:.1f}")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
        f'<rect width="{w}" height="{h}" fill="#f8fafc" rx="8" stroke="#e2e8f0"/>'
        f'<text x="{pad}" y="20" fill="#0f2b5b" font-family="monospace" font-size="12">{title}</text>'
        f'<polyline fill="none" stroke="#2563eb" stroke-width="2.5" points="{" ".join(pts)}"/>'
        f'<text x="{pad}" y="{h-8}" fill="#475569" font-family="monospace" font-size="10">'
        f'start={losses[0]:.3f} -> end={losses[-1]:.3f}</text></svg>'
    )
    out_path.write_text(svg, encoding="utf-8")


def train_encoder(epochs: int = 36, batch_size: int = 32, lr: float = 1.6e-3) -> dict:
    torch.manual_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    records = load_dataset()

    train_recs = [r for r in records if r["split"] == "train"]
    val_recs = [r for r in records if r["split"] == "val"]
    test_recs = [r for r in records if r["split"] == "test"]

    tok = VocabTokenizer.fit([r["text"] for r in train_recs], max_vocab=2500)
    cat_to_idx = {c: i for i, c in enumerate(CATEGORIES)}
    urg_to_idx = {u: i for i, u in enumerate(URGENCIES)}

    def to_tensors(items: list[dict]) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        x = torch.tensor([tok.encode(i["text"], max_len=36) for i in items], dtype=torch.long)
        yc = torch.tensor([cat_to_idx[i["category"]] for i in items], dtype=torch.long)
        yu = torch.tensor([urg_to_idx[i["urgency"]] for i in items], dtype=torch.long)
        return x, yc, yu

    x_tr, yc_tr, yu_tr = to_tensors(train_recs)
    x_va, yc_va, yu_va = to_tensors(val_recs)
    x_te, yc_te, yu_te = to_tensors(test_recs)

    loader = DataLoader(TensorDataset(x_tr, yc_tr, yu_tr), batch_size=batch_size, shuffle=True)

    d_model, n_heads, num_layers, d_ff = 128, 4, 3, 256
    model = HelpdeskEncoderClassifier(
        vocab_size=tok.vocab_size,
        num_categories=len(CATEGORIES),
        num_urgencies=len(URGENCIES),
        d_model=d_model,
        n_heads=n_heads,
        num_layers=num_layers,
        d_ff=d_ff,
        max_len=36,
        pad_id=tok.pad_id,
        dropout=0.22,
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=2e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-4)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.06)

    train_loss_history: list[float] = []
    val_loss_history: list[float] = []
    best_score = -1.0
    best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    for _epoch in range(epochs):
        model.train()
        total_loss = 0.0
        for bx, byc, byu in loader:
            bx, byc, byu = bx.to(device), byc.to(device), byu.to(device)
            optimizer.zero_grad()
            lc, lu = model(bx)
            loss = criterion(lc, byc) + 0.85 * criterion(lu, byu)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += float(loss.item()) * bx.size(0)
        scheduler.step()
        train_loss_history.append(round(total_loss / max(len(train_recs), 1), 4))

        model.eval()
        with torch.inference_mode():
            vlc, vlu = model(x_va.to(device))
            vloss = criterion(vlc, yc_va.to(device)) + 0.85 * criterion(vlu, yu_va.to(device))
            val_loss_history.append(round(float(vloss.item()), 4))
            va_cat_acc = accuracy_score(yc_va.numpy(), vlc.argmax(dim=-1).cpu().numpy())
            va_urg_acc = accuracy_score(yu_va.numpy(), vlu.argmax(dim=-1).cpu().numpy())
            combined = 0.7 * va_cat_acc + 0.3 * va_urg_acc
            if combined >= best_score:
                best_score = combined
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

    model.eval()
    with torch.inference_mode():
        vc, _vu = model(x_va.to(device))
        tc, tu = model(x_te.to(device))
        val_cat_acc = accuracy_score(yc_va.numpy(), vc.argmax(dim=-1).cpu().numpy())
        test_cat_preds = tc.argmax(dim=-1).cpu().numpy()
        test_urg_preds = tu.argmax(dim=-1).cpu().numpy()
        test_cat_acc = accuracy_score(yc_te.numpy(), test_cat_preds)
        test_cat_f1 = f1_score(yc_te.numpy(), test_cat_preds, average="macro", zero_division=0)
        test_urg_acc = accuracy_score(yu_te.numpy(), test_urg_preds)

    cls_rep = classification_report(
        yc_te.numpy(),
        test_cat_preds,
        labels=list(range(len(CATEGORIES))),
        target_names=CATEGORIES,
        output_dict=True,
        zero_division=0,
    )
    per_class = {
        cat: {
            "precision": round(float(cls_rep[cat]["precision"]), 4),
            "recall": round(float(cls_rep[cat]["recall"]), 4),
            "f1": round(float(cls_rep[cat]["f1-score"]), 4),
            "support": int(cls_rep[cat]["support"]),
        }
        for cat in CATEGORIES
    }
    cm = confusion_matrix(
        yc_te.numpy(), test_cat_preds, labels=list(range(len(CATEGORIES)))
    ).tolist()

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    tok.save(ARTIFACTS_DIR / "encoder_vocab.json")
    torch.save(
        {
            "state_dict": model.state_dict(),
            "vocab_size": tok.vocab_size,
            "categories": CATEGORIES,
            "urgencies": URGENCIES,
            "max_len": 36,
            "d_model": d_model,
            "n_heads": n_heads,
            "num_layers": num_layers,
            "d_ff": d_ff,
        },
        ARTIFACTS_DIR / "encoder.pt",
    )
    save_loss_svg(train_loss_history, "Module 2 Encoder Training Loss", ARTIFACTS_DIR / "encoder_loss.svg")

    metrics = {
        "architecture": "HelpdeskEncoderClassifier",
        "device": str(device),
        "epochs": epochs,
        "train_samples": len(train_recs),
        "val_samples": len(val_recs),
        "test_samples": len(test_recs),
        "vocab_size": tok.vocab_size,
        "val_category_accuracy": round(float(val_cat_acc), 4),
        "test_category_accuracy": round(float(test_cat_acc), 4),
        "test_category_macro_f1": round(float(test_cat_f1), 4),
        "test_urgency_accuracy": round(float(test_urg_acc), 4),
        "per_class_metrics": per_class,
        "confusion_matrix": {"labels": CATEGORIES, "matrix": cm},
        "loss_history": train_loss_history,
        "val_loss_history": val_loss_history,
    }
    (ARTIFACTS_DIR / "encoder_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    return metrics


if __name__ == "__main__":
    m = train_encoder()
    print(
        f"Encoder trained on {m['device']}: val_acc={m['val_category_accuracy']}, "
        f"test_acc={m['test_category_accuracy']}, macro_f1={m['test_category_macro_f1']}"
    )
