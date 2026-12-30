# Data Architecture & Ownership Map

| Layer / Store | Exact Path / Container | Contents | Who Can Read | Who Can Modify |
| :--- | :--- | :--- | :--- | :--- |
| **Raw RAG Knowledge Base** | `module_3/knowledge_base/` | 8 KL circulars JSON, searchable handbook PDF, hostel manual TXT, library/exam/transport MD, 7-day mess/shuttle CSV, blocks directory JSON, 42 resolved tickets CSV | Authenticated RAG queries | **`admin` only** |
| **Vector Database (ChromaDB)** | Local: `module_3/vector_db/` · Docker: `chromadb:/data` | `campus_helpdesk_knowledge` HNSW cosine chunks (`chunk_size=400`, `overlap=60`, `384`-dim embeddings) | `student`, `warden`, `admin` (via `/api/v1/m3/query`) | **`admin` only** (via `/api/v1/m3/ingest` or `/reindex`) |
| **Operational DB (MongoDB)** | Docker: `mongodb:/data/db` (or Atlas via `MONGODB_URI`) | `users`, `refresh_tokens`, `student_allowlist`, `tickets`, `ticket_events`, `circulars` | Role-scoped strictly server-side (`student` own tickets, `warden` own block/mess, `admin` all + `Campus-Common`) | Role-enforced FastAPI endpoints only |
| **Media Attachments** | Local: `module_1/data/uploads/` · Docker: `m1_uploads` volume | Random UUID-named uploaded photos, audio, and videos (max `30 MB`) | RBAC-checked `/api/v1/tickets/{id}/attachment` (`nosniff`) | Ticket owner upload (after block-lock check!) |
| **ML Artifacts** | `module_2/artifacts/`, `module_4/artifacts/` | `.pt` weights (gitignored), loss curves (`.png`/`.svg`), metrics JSON | **`admin` only** (`/metrics`, `/eval`) | Training scripts only |
