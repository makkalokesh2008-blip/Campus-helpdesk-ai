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


def run_lora_sft(*, epochs: int = 2, dry_run: bool = False) -> dict:
    import torch
    from datasets import load_dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from trl import SFTConfig, SFTTrainer

    has_cuda = torch.cuda.is_available()
    print(f"Base Model   : {MODEL_ID}")
    print(f"Device       : {'CUDA (' + torch.cuda.get_device_name(0) + ')' if has_cuda else 'CPU'}")
    print(f"USE_HUB_KERNELS={os.environ.get('USE_HUB_KERNELS')}")

    raw_ds = load_dataset("json", data_files=str(DATASET_JSON_PATH))
    print(f"Loaded SFT   : {len(raw_ds['train'])} records from {DATASET_JSON_PATH.name}")

    peft_cfg = LoraConfig(
        task_type="CAUSAL_LM",
        r=8,
        lora_alpha=32,
        lora_dropout=0.05,
        bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    )

    if dry_run:
        return {
            "status": "dry_run_ok",
            "model_id": MODEL_ID,
            "lora_config": {"r": peft_cfg.r, "lora_alpha": peft_cfg.lora_alpha},
            "dataset_rows": len(raw_ds["train"]),
        }

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model_kwargs = {"use_kernels": False}
    if has_cuda:
        from transformers import BitsAndBytesConfig

        model_kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
        model_kwargs["device_map"] = "auto"

    model = AutoModelForCausalLM.from_pretrained(MODEL_ID, **model_kwargs)

    def _format(example):
        texts = []
        for inst, inp, out in zip(example["instruction"], example["input"], example["output"]):
            texts.append(
                f"<|im_start|>system\n{inst}<|im_end|>\n"
                f"<|im_start|>user\n{inp}<|im_end|>\n"
                f"<|im_start|>assistant\n{out}<|im_end|>"
            )
        return {"text": texts}

    formatted = raw_ds["train"].map(_format, batched=True)
    ADAPTER_DIR.mkdir(parents=True, exist_ok=True)
    args = SFTConfig(
        output_dir=str(ARTIFACTS_DIR / "local_output"),
        dataset_text_field="text",
        max_length=384,
        per_device_train_batch_size=2 if has_cuda else 1,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        num_train_epochs=epochs,
        fp16=has_cuda,
        bf16=False,
        logging_steps=10,
        save_strategy="no",
        report_to="none",
    )
    trainer = SFTTrainer(model=model, train_dataset=formatted, peft_config=peft_cfg, args=args)
    trainer.train()
    trainer.model.save_pretrained(str(ADAPTER_DIR))
    tokenizer.save_pretrained(str(ADAPTER_DIR))
    return {"status": "lora_saved", "adapter_dir": str(ADAPTER_DIR), "dataset_rows": len(formatted)}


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
