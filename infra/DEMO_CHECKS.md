# Campus Helpdesk — Live Grading & Demo Verification Checks

Run these commands during viva/grading to prove live MongoDB Atlas persistence, persistent ChromaDB RAG, multi-port `/health`, strict 403 block/student isolation, and Docker Compose microservice scaling.

---

## 1. Local 5-Service Boot & Multi-Port `/health`
```powershell
.\scripts\start_all_local.ps1
.\.venv\Scripts\python.exe scripts\viva\test_atlas_and_health.py
```

## 2. Live RBAC & 4-Warden Scope Isolation Matrix
```powershell
.\.venv\Scripts\python.exe scripts\viva\test_rbac_isolation.py
```
Verifies:
- `Admin` -> `200` on all blocks (`total_wardens == 4`)
- `Hostel-B` student reporting Hostel-A RO purifier -> routes to `Hostel-A` (`warden.a@campus.edu`); `warden.b` gets `403`
- `Hostel-C` student reporting Central Mess dinner -> routes to `Central-Mess` (`warden.mess@campus.edu`); `warden.c` gets `403`
- `Campus-Common` library issue -> routes to `operator@campus.edu`
- Cross-student access -> `403`
- Self-registration privilege escalation -> `403`

## 3. Standalone AI Viva Scripts (Module 2, 3, 4)
```powershell
.\.venv\Scripts\python.exe scripts\viva\test_llm_encoder.py
.\.venv\Scripts\python.exe scripts\viva\test_llm_decoder.py
.\.venv\Scripts\python.exe scripts\viva\test_llm_seq2seq.py
.\.venv\Scripts\python.exe scripts\viva\test_rag_chromadb.py
.\.venv\Scripts\python.exe scripts\viva\test_ollama_qwen.py
```

## 4. Docker Microservices & Horizontal Scaling
```powershell
docker compose -f infra/docker-compose.yml config -q
docker compose -f infra/docker-compose.yml up -d --build
docker compose -f infra/docker-compose.yml up -d --scale module_1=2 --scale module_3=2
curl -s http://localhost/api/health
```
