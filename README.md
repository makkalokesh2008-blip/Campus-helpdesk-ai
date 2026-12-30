# KL University Campus Helpdesk (`Campus-helpdesk-ai`)

**GENAI Student Project #33** — Production-grade Campus & Hostel Helpdesk converting text, voice, photo, and video complaints into strictly routed tickets with **3-role JWT/RBAC (`student`, `warden`, `admin`)**, **custom PyTorch Transformers (Classifier, Bidirectional MLM `[MASK]`, Decoder, Seq2Seq)**, **persistent ChromaDB RAG with visible top-5 retrieved chunks & citations**, **offline Qwen2.5-1.5B rule-awareness feedback**, and **9-container Docker Compose microservices**.

## Clean 6-Module Architecture

| Pillar | Folder | Port | Purpose |
| :--- | :--- | :--- | :--- |
| **Shared Security** | `shared/` | *(lib)* | ONE canonical JWT + Argon2id + 3-role RBAC dependency (`shared/auth.py`) imported identically by M1–M4 |
| **1. Auth & RBAC** | `module_jwt/` | `:8000` | Strict 3-role JWT auth (`student`, `warden`, `admin`), refresh rotation + reuse revocation (`401`) |
| **2. Multimodal Intake & UI** | `module_1/` | `:8001` / `:5173` | Block-locked routing law, strict Pydantic v2 JSON (`text`, `audio`, `video` rules MCQs, `image`), state machine, React/Vite portals |
| **3. Custom Transformers + Tokenization** | `module_2/`, `module_tokenization/` | `:8002` | Encoder classifier, Bidirectional MLM (`[MASK]`), Decoder reply drafter (`temp`/`top_k`/`top_p`), Seq2Seq summarizer + Swagger UI `/docs` |
| **4. Persistent ChromaDB RAG** | `module_3/` | `:8003` | Single consolidated `module_3/knowledge_base/` (8 KL circulars JSON, searchable PDF handbook, manuals, CSV timetable, 42 resolved tickets) + top-5 passages on every answer |
| **5. Offline Model + LoRA** | `module_4/` | `:8004` | `Qwen/Qwen2.5-1.5B-Instruct` (Ollama + PEFT LoRA trainer) providing offline routing + rule-awareness feedback |
| **6. Docker Microservices** | `infra/` | `:80` | 9 containers (`gateway`, `frontend`, `module_jwt`, `module_1`–`module_4`, `chromadb`, `mongodb`) with dynamic DNS scaling |

## Key Engineering Guarantees
- **Strict 3 Roles Only (`student`, `warden`, `admin`):** `operator` retired; **Admin** exclusively owns `Campus-Common` (`Academic Block`, `Library`, `Labs`, `Transport / Shuttle`, `Main Gate`) + governance & `AI Modules`. **4 Wardens** exclusively own `Hostel-A`, `Hostel-B`, `Hostel-C`, and `Central-Mess` (cross-hostel food/hygiene).
- **Hard Block-Lock Routing Law:** A `Hostel-A` student submitting a complaint for `Hostel-C` (dropdown OR spoofed text/photo/audio) is **rejected with `HTTP 403`** before saving files or calling paid Gemini Vision API. Food/mess auto-routes to `Central-Mess`; shared Academic/Library/Transport auto-routes to `Campus-Common`; genuine life-safety emergencies escalate to Admin with `critical` priority.
- **Documentation:** [DEMO_CREDENTIALS.md](docs/DEMO_CREDENTIALS.md) · [DATA_MAP.md](docs/DATA_MAP.md) · [DEMO_CHECKS.md](docs/DEMO_CHECKS.md) · [DEPLOY_PUBLIC.md](infra/DEPLOY_PUBLIC.md)

## Quick Start

### Local Development (PowerShell)
```powershell
.\scripts\start_all_local.ps1   # Launches :8000–:8004 + :5173
.\scripts\stop_all_local.ps1    # Stops all local services cleanly
```

### 9-Container Docker Compose & Scaling
```powershell
docker compose -f infra/docker-compose.yml up -d --build
docker compose -f infra/docker-compose.yml ps
docker compose -f infra/docker-compose.yml up -d --scale module_3=2
curl -s http://localhost/health
```

### Verification Suite
```powershell
.\.venv\Scripts\pytest.exe module_1/tests/test_exhaustive_logic.py module_2/tests/test_module2.py module_3/tests/test_module3.py module_4/tests/test_module4.py -v
```
