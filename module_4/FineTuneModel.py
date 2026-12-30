r"""KL University Fine-Tuning Pipeline (Blueprint Parity for Module 4/FineTuneModel.py).

Windows safety: sets USE_HUB_KERNELS=0 before importing transformers/peft.
Supports:
  --mode adapter          Fast calibrated local routing adapter (CPU-friendly)
  --mode lora             HuggingFace Qwen/Qwen2.5-1.5B-Instruct LoRA/PEFT (SFTTrainer)
  --mode lora --dry-run   Verify Qwen2.5 + PEFT + datasets stack imports without heavy download

Run:
  .\.venv\Scripts\python.exe module_4\FineTuneModel.py --mode adapter
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("USE_HUB_KERNELS", "0")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_4.finetune import ARTIFACTS_DIR, train_routing_adapter

DATASET_JSON_PATH = Path(__file__).resolve().parent / "dataset.json"
MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
ADAPTER_DIR = ARTIFACTS_DIR / "qwen_lora_adapter"


def _save_lora_loss_png(train_pts: list[dict], eval_pts: list[dict], out_path: Path) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig, ax = plt.subplots(figsize=(6.8, 3.6), dpi=130)
        if train_pts:
            ax.plot(
                [p["step"] for p in train_pts],
                [p["loss"] for p in train_pts],
                color="#2563EB",
                linewidth=2.2,
                marker="o",
                markersize=3.5,
                label="Train Loss",
            )
        if eval_pts:
            ax.plot(
                [p["step"] for p in eval_pts],
                [p["loss"] for p in eval_pts],
                color="#DC2626",
                linewidth=2.0,
                linestyle="--",
                marker="s",
                markersize=4,
                label="Val Loss",
            )
        ax.set_title("Module 4 Qwen2.5-1.5B-Instruct PEFT LoRA Loss Curve", fontsize=11, fontweight="bold")
        ax.set_xlabel("Optimizer Step")
        ax.set_ylabel("Cross-Entropy Loss")
        ax.legend(frameon=False)
        ax.grid(alpha=0.25)
        fig.tight_layout()
        fig.savefig(str(out_path))
        plt.close(fig)
    except Exception as exc:
        print(f"[warn] Could not save LoRA PNG chart: {exc}")


def run_lora_sft(*, epochs: int = 3, dry_run: bool = False) -> dict:
    import time
    import torch
    from datasets import load_dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from trl import SFTConfig, SFTTrainer

    has_cuda = torch.cuda.is_available()
    dev_name = torch.cuda.get_device_name(0) if has_cuda else "CPU"
    print(f"Base Model   : {MODEL_ID}")
    print(f"Device       : {'CUDA (' + dev_name + ')' if has_cuda else 'CPU'}")
    print(f"USE_HUB_KERNELS={os.environ.get('USE_HUB_KERNELS')}")

    raw_ds = load_dataset("json", data_files=str(DATASET_JSON_PATH))["train"]
    split = raw_ds.train_test_split(test_size=0.1, seed=42)
    train_ds, val_ds = split["train"], split["test"]
    print(f"Loaded SFT   : total={len(raw_ds)} (train={len(train_ds)}, val={len(val_ds)}) from {DATASET_JSON_PATH.name}")

    peft_cfg = LoraConfig(
        task_type="CAUSAL_LM",
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        bias="none",
        target_modules=["q_proj", "v_proj"],
    )

    if dry_run:
        return {
            "status": "dry_run_ok",
            "model_id": MODEL_ID,
            "device": dev_name,
            "lora_config": {"r": peft_cfg.r, "lora_alpha": peft_cfg.lora_alpha, "target_modules": ["q_proj", "v_proj"]},
            "train_rows": len(train_ds),
            "val_rows": len(val_ds),
        }

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model_kwargs: dict = {"use_kernels": False}
    use_4bit = False
    if has_cuda:
        model_kwargs["dtype"] = torch.float16
        model_kwargs["device_map"] = "auto"
        try:
            from transformers import BitsAndBytesConfig

            model_kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True,
            )
            model = AutoModelForCausalLM.from_pretrained(MODEL_ID, **model_kwargs)
            use_4bit = True
        except Exception as bnb_exc:
            print(f"[warn] 4-bit bnb unavailable ({type(bnb_exc).__name__}), loading fp16 directly on CUDA")
            model_kwargs.pop("quantization_config", None)
            model = AutoModelForCausalLM.from_pretrained(MODEL_ID, **model_kwargs)
    else:
        model = AutoModelForCausalLM.from_pretrained(MODEL_ID, **model_kwargs)

    if has_cuda and hasattr(model, "gradient_checkpointing_enable"):
        model.gradient_checkpointing_enable()

    def _format(example):
        texts = []
        for inst, inp, out in zip(example["instruction"], example["input"], example["output"]):
            texts.append(
                f"<|im_start|>system\n{inst}<|im_end|>\n"
                f"<|im_start|>user\n{inp}<|im_end|>\n"
                f"<|im_start|>assistant\n{out}<|im_end|>"
            )
        return {"text": texts}

    fmt_train = train_ds.map(_format, batched=True)
    fmt_val = val_ds.map(_format, batched=True)
    ADAPTER_DIR.mkdir(parents=True, exist_ok=True)

    args = SFTConfig(
        output_dir=str(ARTIFACTS_DIR / "local_output"),
        dataset_text_field="text",
        max_length=256,
        per_device_train_batch_size=2 if has_cuda else 1,
        per_device_eval_batch_size=2 if has_cuda else 1,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        num_train_epochs=epochs,
        fp16=has_cuda,
        bf16=False,
        logging_steps=5,
        eval_strategy="epoch",
        save_strategy="no",
        report_to="none",
    )
    t0 = time.perf_counter()
    trainer = SFTTrainer(
        model=model,
        train_dataset=fmt_train,
        eval_dataset=fmt_val,
        peft_config=peft_cfg,
        args=args,
    )
    trainer.train()
    elapsed_s = round(time.perf_counter() - t0, 2)
    trainer.model.save_pretrained(str(ADAPTER_DIR))
    tokenizer.save_pretrained(str(ADAPTER_DIR))

    train_pts = [
        {"step": int(h["step"]), "epoch": round(float(h.get("epoch", 0.0)), 2), "loss": round(float(h["loss"]), 4)}
        for h in trainer.state.log_history
        if "loss" in h
    ]
    eval_pts = [
        {"step": int(h["step"]), "epoch": round(float(h.get("epoch", 0.0)), 2), "loss": round(float(h["eval_loss"]), 4)}
        for h in trainer.state.log_history
        if "eval_loss" in h
    ]
    plot_path = ARTIFACTS_DIR / "plots" / "lora_loss.png"
    _save_lora_loss_png(train_pts, eval_pts, plot_path)

    metrics = {
        "status": "lora_saved",
        "model_id": MODEL_ID,
        "device": dev_name if has_cuda else "cpu",
        "cuda_used": has_cuda,
        "quantized_4bit": use_4bit,
        "lora_config": {"r": 8, "lora_alpha": 16, "lora_dropout": 0.05, "target_modules": ["q_proj", "v_proj"]},
        "epochs": epochs,
        "train_rows": len(fmt_train),
        "val_rows": len(fmt_val),
        "elapsed_seconds": elapsed_s,
        "start_train_loss": train_pts[0]["loss"] if train_pts else None,
        "final_train_loss": train_pts[-1]["loss"] if train_pts else None,
        "final_val_loss": eval_pts[-1]["loss"] if eval_pts else None,
        "train_loss_history": train_pts,
        "eval_loss_history": eval_pts,
        "adapter_dir": str(ADAPTER_DIR),
        "loss_plot": str(plot_path),
    }
    (ARTIFACTS_DIR / "lora_train_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Module 4 FineTuneModel (KL Campus Helpdesk)")
    parser.add_argument("--mode", choices=["adapter", "lora"], default="adapter")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    print("=== Module 4 FineTuneModel ===")
    if args.mode == "adapter":
        meta = train_routing_adapter()
        print("Fast-Path Adapter Trained:", json.dumps(meta, indent=2))
    else:
        print(json.dumps(run_lora_sft(epochs=args.epochs, dry_run=args.dry_run), indent=2))
