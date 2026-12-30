# Module 4 — Offline Open-Source Model & Fine-Tuning (`:8004`)

## Model Selection & Justification
- **Selected Open-Source Model**: `Qwen/Qwen2.5-1.5B-Instruct`
- **Licence**: Apache-2.0 (permissive for academic & commercial deployment)
- **Resource Footprint**: ~1.0 GB quantized (`qwen2.5:1.5b` in Ollama) / ~3.1 GB FP16, fitting comfortably inside the local 6 GB NVIDIA RTX 4050 GPU and CPU environments.
- **Fit for Task**: Strong instruction adherence, structured JSON routing accuracy, and low-latency local inference for Campus Services triage without cloud dependency.

## Fine-Tuning & Evaluation
- `module_4/finetune.py`:
  - `--mode adapter` (default): Trains a calibrated domain + urgency routing adapter over `train_pairs.json` and `module_2` training splits.
  - `--mode lora_hf`: Runs PEFT LoRA (`r=8`, `lora_alpha=16`, `q_proj`/`v_proj`) on `Qwen/Qwen2.5-1.5B-Instruct` with `USE_HUB_KERNELS=0` Windows safety.
- `module_4/evaluate.py`: Benchmarks base vs. fine-tuned on 24 held-out cases (`heldout_eval.json`) and exports `module_4/artifacts/eval_comparison.json`.

## Run & Verify
```powershell
.\.venv\Scripts\python.exe module_4\finetune.py --mode adapter
.\.venv\Scripts\python.exe module_4\evaluate.py
.\.venv\Scripts\python.exe -m uvicorn module_4.main:app --host 0.0.0.0 --port 8004 --reload
.\.venv\Scripts\pytest.exe module_4\tests\test_module4.py -v
```
