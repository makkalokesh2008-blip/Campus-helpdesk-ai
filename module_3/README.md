# Module 3 — Persistent ChromaDB RAG Pipeline (`:8003`)

## Architecture
- **Corpus (`module_3/data/` + `module_1/data/campus_circulars.json`)**: Hostel resident manual (`hostel_manual.txt`), library/exam/shuttle timetables (`library_exam_transport.md`), past resolved tickets (`past_resolved_tickets.csv`), and official campus circulars.
- **Persistent Vector Store**: Connects to `chromadb/chroma` over HTTP in Docker (`CHROMA_HOST:CHROMA_PORT`) or falls back seamlessly to `chromadb.PersistentClient(path="./module_3/vector_db")` locally.
- **Ingestion (`module_3/ingest.py`)**: Configurable `chunk_size` (`400` chars) and `chunk_overlap` (`60` chars) using deterministic 384-dim `CampusHashEmbeddingFunction` (`cosine` space).
- **Evaluation (`module_3/evaluate_rag.py`)**: Benchmarks 22 grounded Q&A pairs (`eval_questions.json`) for `retrieval_hit_rate@k` and `answer_faithfulness`.

## Run & Verify
```powershell
.\.venv\Scripts\python.exe module_3\ingest.py
.\.venv\Scripts\python.exe module_3\evaluate_rag.py
.\.venv\Scripts\python.exe -m uvicorn module_3.main:app --host 0.0.0.0 --port 8003 --reload
.\.venv\Scripts\pytest.exe module_3\tests\test_module3.py -v
```
