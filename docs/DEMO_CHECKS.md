# Review 1 Demo Walkthrough & Swagger UI Copy-Paste Payloads

## 1. Swagger UI Live Endpoints (Click `Authorize` → Paste Student/Admin JWT Bearer Token)

### Module 2 (`http://localhost:8002/docs`)
1. **Encoder Classifier** (`POST /api/v1/m2/encoder/predict`):
   ```json
   { "text": "Water purifier not working in Hostel-A floor 1 pantry" }
   ```
2. **Bidirectional MLM `[MASK]` Predictor** (`POST /api/v1/m2/encoder/fill-mask`):
   ```json
   { "masked_text": "Ceiling [MASK] sparking in hostel [MASK] requires immediate dispatch.", "top_k": 5 }
   ```
3. **Decoder Reply Drafter** (`POST /api/v1/m2/decoder/generate` — Warden/Admin only):
   ```json
   { "prompt": "water_supply :", "temperature": 0.7, "top_k": 15, "top_p": 0.9, "max_new_tokens": 24 }
   ```
4. **Seq2Seq Complaint Summarizer** (`POST /api/v1/m2/seq2seq/summarize`):
   ```json
   { "complaint_text": "Water purifier RO machine in Hostel-A floor 1 pantry stopped dispensing drinking water since morning." }
   ```

### Module 3 (`http://localhost:8003/docs`)
- **RAG Grounded Q&A** (`POST /api/v1/m3/query`):
  ```json
  { "question": "What are the weekday hostel curfew timings and late entry rules?", "k": 5 }
  ```
- **Admin-Only Re-index** (`POST /api/v1/m3/reindex`):
  ```json
  { "chunk_size": 400, "chunk_overlap": 60 }
  ```

### Module 4 (`http://localhost:8004/docs`)
- **Offline Routing + Rule-Awareness Feedback** (`POST /api/v1/m4/route`):
  ```json
  { "text": "Can I stay out until 1 AM on Tuesday? Also stale food in Hostel-A mess.", "use_ollama": true, "mode": "finetuned" }
  ```
- **Side-by-Side Base vs Adapted Compare** (`POST /api/v1/m4/compare`):
  ```json
  { "text": "RO water purifier stopped dispensing in Hostel-A floor 1 pantry" }
  ```

## 2. Live 9-Container Docker Scaling Check
```powershell
docker compose -f infra/docker-compose.yml up -d --build
docker compose -f infra/docker-compose.yml ps
docker compose -f infra/docker-compose.yml up -d --scale module_3=2
curl -s http://localhost/health
```
