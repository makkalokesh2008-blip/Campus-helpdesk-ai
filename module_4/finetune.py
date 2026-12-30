"""LoRA/PEFT fine-tuning script for Qwen2.5-1.5B-Instruct + fast calibrated routing adapter."""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
from pathlib import Path

os.environ.setdefault("USE_HUB_KERNELS", "0")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.data.build_dataset import load_dataset as load_m2_dataset

DATA_DIR = Path(__file__).resolve().parent / "data"
ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
TRAIN_PAIRS_PATH = DATA_DIR / "train_pairs.json"


def train_routing_adapter() -> dict:
    """Train the lightweight fast-path routing adapter from M4 + M2 training splits."""
    train_pairs = json.loads(TRAIN_PAIRS_PATH.read_text(encoding="utf-8"))
    m2_train = [r for r in load_m2_dataset() if r["split"] == "train"]

    texts = [p["input"] for p in train_pairs] + [r["text"] for r in m2_train]
    cats = [p["category"] for p in train_pairs] + [r["category"] for r in m2_train]
    urgs = [p["urgency"] for p in train_pairs] + [r["urgency"] for r in m2_train]

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, max_features=3500)
    X = vectorizer.fit_transform(texts)

    cat_clf = LogisticRegression(max_iter=1000, random_state=42)
    cat_clf.fit(X, cats)

    urg_clf = LogisticRegression(max_iter=1000, random_state=42)
    urg_clf.fit(X, urgs)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model_family": "Lightweight Fast-Path Adapter (TF-IDF + LogisticRegression)",
        "vectorizer": vectorizer,
        "category_clf": cat_clf,
        "urgency_clf": urg_clf,
        "train_samples": len(texts),
    }
    with (ARTIFACTS_DIR / "routing_adapter.pkl").open("wb") as fh:
        pickle.dump(bundle, fh)

    meta = {
        "mode": "fast_path_adapter",
        "base_model": "Qwen/Qwen2.5-1.5B-Instruct",
        "train_samples": len(texts),
        "categories": sorted(set(cats)),
    }
    (ARTIFACTS_DIR / "finetune_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def run_lora_hf(base_model: str = "Qwen/Qwen2.5-1.5B-Instruct", epochs: int = 1) -> dict:
    """Run PEFT LoRA fine-tuning on Qwen/Qwen2.5-1.5B-Instruct (requires cached/HF weights)."""
    import torch
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(base_model, trust_remote_code=False)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.float16 if device == "cuda" else torch.float32,
        device_map="auto" if device == "cuda" else None,
    )
    lora_cfg = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        target_modules=["q_proj", "v_proj"],
    )
    peft_model = get_peft_model(model, lora_cfg)
    peft_model.train()

    train_pairs = json.loads(TRAIN_PAIRS_PATH.read_text(encoding="utf-8"))
    optimizer = torch.optim.AdamW(peft_model.parameters(), lr=2e-4)
    losses: list[float] = []

    for _ in range(epochs):
        for pair in train_pairs[:16]:
            prompt = f"### Instruction:\n{pair['instruction']}\n### Input:\n{pair['input']}\n### Response:\n{pair['response']}"
            enc = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=160).to(peft_model.device)
            out = peft_model(**enc, labels=enc["input_ids"])
            out.loss.backward()
            optimizer.step()
            optimizer.zero_grad()
            losses.append(round(float(out.loss.item()), 4))

    out_dir = ARTIFACTS_DIR / "qwen_lora_adapter"
    out_dir.mkdir(parents=True, exist_ok=True)
    peft_model.save_pretrained(str(out_dir))
    return {"mode": "lora_hf", "base_model": base_model, "steps": len(losses), "final_loss": losses[-1]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fine-tune Module 4 campus helpdesk router")
    parser.add_argument("--mode", choices=["adapter", "lora_hf"], default="adapter")
    parser.add_argument("--base-model", default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--epochs", type=int, default=1)
    args = parser.parse_args()

    if args.mode == "lora_hf":
        print(json.dumps(run_lora_hf(base_model=args.base_model, epochs=args.epochs), indent=2))
    else:
        print(json.dumps(train_routing_adapter(), indent=2))
