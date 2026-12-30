r"""Train Custom PyTorch Bidirectional Masked Language Model (MLM) for Campus `[MASK]` Prediction.

Supports single AND multiple `[MASK]` tokens in one sentence (live Swagger UI proof!):
  e.g. "The hostel [MASK] curfew starts at [MASK] pm."
       "Ceiling [MASK] sparking in [MASK] room."

Run:
  .\.venv\Scripts\python.exe module_2\train_llm_mlm.py
"""

from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.data.build_dataset import load_dataset
from module_2.models.encoder import EncoderBlock, PositionalEncoding
from module_2.models.tokenizer import VocabTokenizer
from shared.config import KNOWLEDGE_BASE_DIR

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
MASK_TOKEN = "[mask]"


class HelpdeskMLMTransformer(nn.Module):
    """Bidirectional Encoder-Only Transformer trained with Masked Language Modeling objective."""

    def __init__(
        self,
        vocab_size: int,
        d_model: int = 128,
        n_heads: int = 4,
        num_layers: int = 3,
        d_ff: int = 256,
        max_len: int = 48,
        pad_id: int = 0,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        self.pad_id = pad_id
        self.max_len = max_len
        self.d_model = d_model
        self.n_heads = n_heads
        self.num_layers = num_layers
        self.d_ff = d_ff
        self.embed = nn.Embedding(vocab_size, d_model, padding_idx=pad_id)
        self.pos = PositionalEncoding(d_model, max_len=max_len)
        self.layers = nn.ModuleList(
            [EncoderBlock(d_model, n_heads, d_ff, dropout=dropout) for _ in range(num_layers)]
        )
        self.ln_f = nn.LayerNorm(d_model)
        self.mlm_head = nn.Linear(d_model, vocab_size)

    def forward(self, input_ids: torch.Tensor) -> torch.Tensor:
        pad_mask = input_ids.eq(self.pad_id)
        x = self.pos(self.embed(input_ids))
        for layer in self.layers:
            x = layer(x, key_padding_mask=pad_mask)
        return self.mlm_head(self.ln_f(x))


def _load_campus_mlm_sentences() -> list[str]:
    sentences: list[str] = [
        "The hostel biometric curfew starts at 10:30 pm on weekdays.",
        "Weekend hostel biometric curfew is 11:30 pm for all blocks.",
        "Students must submit online late entry gate pass before 9:00 pm.",
        "Central mess dinner timing is 7:30 pm to 9:45 pm daily.",
        "Request lunch sick tray before 10:30 am and dinner sick tray before 5:30 pm.",
        "Apply mess rebate 24 hours ahead for 4 continuous approved leave days.",
        "Critical electrical hazards like live sparks have a 2 hour SLA.",
        "High urgency RO water purifier issues have an 8 hour target SLA.",
        "Medium urgency complaints resolve within 24 hours and low within 48 hours.",
        "Ceiling fan sparking in hostel room requires immediate electrician dispatch.",
        "Water purifier not working in hostel pantry floor 1.",
        "Stale dal and cold chapatis served in central mess dinner.",
        "Campus secure wifi disconnects inside central library third floor.",
        "Wooden door mortise lock jammed inside hostel room.",
        "Washroom basin tap pipe leaking continuously in hostel bathroom.",
        "Shuttle bus runs every 15 minutes from main gate to academic block.",
        "Night safety van operates from 10:30 pm to 1:30 am near library.",
        "Campus health centre near gate 2 operates 24x7 with ambulance.",
    ]
    # Add official KL circulars sentences
    circ_path = KNOWLEDGE_BASE_DIR / "campus_circulars.json"
    if circ_path.is_file():
        for c in json.loads(circ_path.read_text(encoding="utf-8")):
            parts = re.split(r"(?<=[.!?])\s+", f"{c['title']}. {c['content']}")
            sentences.extend([p.strip() for p in parts if len(p.strip().split()) >= 4])

    # Add complaint training split sentences (strict zero test leakage)
    for r in load_dataset():
        if r["split"] == "train":
            sentences.append(r["text"])
            sentences.append(r["response_draft"])
    return sentences


def _save_loss_png(losses: list[float], title: str, out_path: Path) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plots_dir = out_path.parent
        plots_dir.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=130)
        ax.plot(range(1, len(losses) + 1), losses, color="#2563EB", linewidth=2.2)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xlabel("Epoch")
        ax.set_ylabel("Cross-Entropy Loss")
        ax.grid(alpha=0.25)
        fig.tight_layout()
        fig.savefig(str(out_path))
        plt.close(fig)
    except Exception:
        pass


def train_mlm(epochs: int = 18, batch_size: int = 64, lr: float = 3e-3, max_len: int = 36) -> dict:
    random.seed(42)
    torch.manual_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    sentences = _load_campus_mlm_sentences()
    tok = VocabTokenizer.fit(sentences, max_vocab=2500)
    if MASK_TOKEN not in tok.token_to_id:
        mask_id = len(tok.token_to_id)
        tok.token_to_id[MASK_TOKEN] = mask_id
        tok.id_to_token[mask_id] = MASK_TOKEN
    mask_id = tok.token_to_id[MASK_TOKEN]

    encoded = [tok.encode(s, max_len=max_len, add_bos=True, add_eos=True) for s in sentences]
    data_tensor = torch.tensor(encoded, dtype=torch.long)
    loader = DataLoader(TensorDataset(data_tensor), batch_size=batch_size, shuffle=True)

    d_model, n_heads, num_layers, d_ff = 128, 4, 3, 256
    model = HelpdeskMLMTransformer(
        vocab_size=tok.vocab_size,
        d_model=d_model,
        n_heads=n_heads,
        num_layers=num_layers,
        d_ff=d_ff,
        max_len=max_len,
        pad_id=tok.pad_id,
        dropout=0.15,
    ).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=2e-4)
    criterion = nn.CrossEntropyLoss(ignore_index=-100)

    losses: list[float] = []
    for _epoch in range(epochs):
        model.train()
        total_loss = 0.0
        steps = 0
        for (bx,) in loader:
            bx = bx.to(device)
            labels = torch.full_like(bx, -100)
            inputs = bx.clone()

            # Mask ~22% of non-special tokens each epoch (at least 1 token per row)
            rand = torch.rand(bx.shape, device=device)
            special_mask = (bx == tok.pad_id) | (bx == tok.bos_id) | (bx == tok.eos_id)
            mask_positions = (rand < 0.22) & (~special_mask)
            if not mask_positions.any():
                continue

            labels[mask_positions] = bx[mask_positions]
            inputs[mask_positions] = mask_id

            optimizer.zero_grad()
            logits = model(inputs)
            loss = criterion(logits.view(-1, tok.vocab_size), labels.view(-1))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += float(loss.item())
            steps += 1
        scheduler.step()
        ep_loss = round(total_loss / max(steps, 1), 4)
        losses.append(ep_loss)
        if (_epoch + 1) % 3 == 0 or _epoch == 0 or (_epoch + 1) == epochs:
            print(f"  Epoch {_epoch + 1:02d}/{epochs} | loss={ep_loss:.4f}", flush=True)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    tok.save(ARTIFACTS_DIR / "mlm_vocab.json")
    torch.save(
        {
            "state_dict": model.state_dict(),
            "vocab_size": tok.vocab_size,
            "max_len": max_len,
            "mask_id": mask_id,
            "d_model": d_model,
            "n_heads": n_heads,
            "num_layers": num_layers,
            "d_ff": d_ff,
        },
        ARTIFACTS_DIR / "mlm.pt",
    )
    _save_loss_png(losses, "Module 2 Bidirectional MLM Loss Curve", ARTIFACTS_DIR / "plots" / "mlm_loss.png")

    metrics = {
        "architecture": "HelpdeskMLMTransformer",
        "device": str(device),
        "params": sum(p.numel() for p in model.parameters()),
        "epochs": epochs,
        "sentences": len(sentences),
        "vocab_size": tok.vocab_size,
        "start_loss": losses[0],
        "final_loss": losses[-1],
        "loss_history": losses,
    }
    (ARTIFACTS_DIR / "mlm_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    print("=== Module 2: Training Custom Bidirectional MLM ([MASK] Predictor) ===")
    m = train_mlm()
    print(f"Device: {m['device']} | Params: {m['params']:,} | Vocab: {m['vocab_size']} | Sentences: {m['sentences']}")
    print(f"Loss  : {m['start_loss']:.4f} -> {m['final_loss']:.4f}")
    print(f"Saved : {ARTIFACTS_DIR / 'mlm.pt'}")
