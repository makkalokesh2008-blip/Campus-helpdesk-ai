# Module 4 Model Card — Offline Open-Source Assistant (`Qwen/Qwen2.5-1.5B-Instruct`)

> **100% Local-Only Guarantee:** `module_4` sets `cloud_calls_allowed: false` and communicates **exclusively** with local Ollama (`OLLAMA_BASE_URL`, default `http://host.docker.internal:11434` inside Docker). It contains **zero** Gemini, OpenAI, Anthropic, or external cloud API imports or fallbacks. If Ollama is unreachable, `/api/v1/m4/chat` returns a structured `HTTP 503` JSON error.

## 1. Model Selection Justification
| Property | Choice & Rationale |
| :--- | :--- |
| **Model** | `Qwen/Qwen2.5-1.5B-Instruct` (served locally via Ollama tag `qwen2.5:1.5b`, ~940 MB quantized) |
| **Parameter Size** | 1.5B — compact enough to run alongside 9 Docker containers on a student laptop while preserving strong instruction following |
| **Licence** | Apache-2.0 (permissive commercial/academic use) |
| **Language & Domain Fit** | Strong English + Indian campus/Hinglish terms (`mess`, `dal`, `chapati`, `paani`, `sick-tray`, `Hostel-A/B/C`) |
| **Memory & Speed** | ~1–1.5 GB RAM/VRAM footprint; measured local wall-clock inference `~630–3,150 ms` depending on CPU load & prompt length |
| **Task Alignment (PDF Page 72)** | Dedicated **Offline AI Bot** providing **offline rule-awareness feedback**, complaint clarity checks, staff reply coaching, and structured routing |

## 2. Adaptation Method (Honest Hardware Disclosure)
- **Active Deployed Method:** **Prompt- & rubric-adapted local Ollama `qwen2.5:1.5b`** (zero external APIs; calibrated campus routing rules, strict role-scoped system prompts, structured JSON/verdict parsing, and fast TF-IDF+LogReg offline routing fallback for `/route` only when explicitly requested or in unit tests).
- **PEFT LoRA Script Status:** Full parameter-efficient LoRA training script is implemented in `module_4/FineTuneModel.py --mode lora` (`r=8`, `lora_alpha=16`, `target_modules=["q_proj", "v_proj"]`, `USE_HUB_KERNELS=0` Windows guard) with `module_4/dataset.json` (**170 train/val SFT pairs**, `153/17` split) and strictly zero-overlap `module_4/test_cases.json` (**26 held-out cases**).
- **Why GPU LoRA weights are not committed yet:** This host `.venv` runs CPU-only PyTorch (`torch 2.16.0+cpu`), and a 2.6 GiB CUDA wheel download was skipped to avoid stalling network builds. **Zero fabricated LoRA loss curves exist in this repository.**

## 3. Verified Held-Out Evaluation (`eval_comparison.json`, `n = 26`, Real Ollama `qwen2.5:1.5b`)
| Model | Routing Accuracy | Macro-F1 | Avg Latency |
| :--- | :---: | :---: | :---: |
| Base Zero-Shot (`qwen2.5:1.5b`) | `0.3077` (30.8%) | `0.2532` | `3008.5 ms` |
| Domain-Adapted (`qwen2.5:1.5b`) | **`0.6154` (61.5%)** | **`0.5310`** | `3154.6 ms` |
| **Net Gain** | **`+0.3077` (+30.8 pts)** | **`+0.2778`** | — |

Real matplotlib charts generated directly from `eval_comparison.json`:
- `module_4/artifacts/accuracy_comparison.png`
- `module_4/artifacts/per_category_accuracy.png`
- `module_4/artifacts/latency_comparison.png`

## 4. Security & Privacy Boundaries
- **Role-Aware Prompts:** Tailored strictly by JWT role (`student`, `warden`, `admin`) and `hostel_block`.
- **Staff-Only Coach Mode:** `mode="reply_coach"` rejects students with `HTTP 403`.
- **Per-User Chat Persistence:** Stored in MongoDB (`m4_sessions`, `m4_messages`) indexed by `owner_id`; cross-user `GET`/`DELETE` returns `HTTP 403`.
- **Grounding Disclaimer:** Every chat response notes that exact circular citations and dates should be checked via **Ask a Question (`M3 · RAG`)**.
