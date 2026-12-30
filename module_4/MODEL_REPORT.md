# Module 4 — Offline Open-Source Model & Rule-Awareness Report

- **Selected Base Model:** `Qwen/Qwen2.5-1.5B-Instruct` (served locally via Ollama `qwen2.5:1.5b` and PEFT-compatible via `FineTuneModel.py --mode lora`).
- **Why This Model Suits Problem Statement #33:**
  - **Licence:** Apache-2.0 (permissive commercial & academic use).
  - **Size & Memory:** ~1.5B parameters (~1.1–1.5 GB Q4 quantized via Ollama, fits easily inside our **NVIDIA RTX 4050 6 GB VRAM** laptop AND CPU-only cloud VMs with swapfile).
  - **Language & Domain Fit:** Strong English + Hinglish instruction following and reliable strict-JSON output for routing (`category`, `urgency`, `recommended_scope`, `sla_hours`).
- **Task:** **Offline Rule-Awareness Feedback** + structured complaint routing (100% zero-internet capable).
- **Fine-Tuning Strategy:** Parameter-Efficient Fine-Tuning (**PEFT LoRA**, `r=8`, `lora_alpha=32`, targeting `q_proj, k_proj, v_proj, o_proj`, `USE_HUB_KERNELS=0` Windows guard) on `module_4/dataset.json` (`132` KL SFT records), plus a fast-path calibrated offline fallback adapter (`1,968` samples) when Ollama is stopped.
- **Hardware Note:** Current `.venv` ships CPU-only PyTorch (`torch 2.16.0+cpu`), while `nvidia-smi` detects an **RTX 4050 Laptop GPU (6,141 MiB VRAM)**. For GPU-accelerated LoRA runs, install CUDA PyTorch wheel in `.venv` (`uv pip install --index-url https://download.pytorch.org/whl/cu126 torch`) and run `FineTuneModel.py --mode lora`.
- **Honest Offline Deployment Behavior:**
  - Laptop / GPU host: `module_4` uses local Ollama (`host.docker.internal:11434`) for `qwen2.5:1.5b` live inference (~2.8–3.0 s wall-clock latency).
  - Small CPU Cloud VM: `module_4` automatically falls back to the lightweight calibrated offline adapter with honest `model_used` reporting — never crashes or returns HTTP 500!
- **Benchmark (`module_4/test_cases.json` / `heldout_eval.json`, 24 held-out cases):**
  - Zero-Shot Base (`qwen2.5:1.5b`): `acc=0.5000`, `macro_f1=0.4556`, `avg_latency=3032.12 ms`
  - Domain-Adapted (`qwen2.5:1.5b`): **`acc=0.7917`**, **`macro_f1=0.7889`**, **`avg_latency=2969.96 ms`** (`+0.2917` gain)
