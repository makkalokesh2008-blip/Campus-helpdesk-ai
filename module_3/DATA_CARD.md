# Module 3 — RAG Knowledge Base Data Card

**Single Source of Truth Folder:** `module_3/knowledge_base/`

| File | Format | Content |
| :--- | :--- | :--- |
| `campus_circulars.json` | JSON | 8 canonical KL University circulars (`HM-2026-01` .. `HK-2026-08`) — shared directly with Module 1! |
| `kl_hostel_rules_handbook.pdf` | PDF 1.4 | Searchable handbook compiling all 8 official KL circulars |
| `hostel_manual.txt` | TXT | Detailed hostel biometric curfew, leave pass, and conduct manual |
| `library_exam_transport.md` | Markdown | Library exam hours, shuttle schedules, Night Safety Van, exam rules |
| `hostel_timetable_and_mess_menu.csv` | CSV | 7-day mess menu, sick-tray cutoffs, library & shuttle timetables |
| `hostel_blocks_directory.json` | JSON | `Hostel-A/B/C`, `Central-Mess`, and `Campus-Common` contacts & facilities |
| `past_resolved_tickets.csv` | CSV | 42 realistic resolved maintenance/dining/IT tickets |

- **Chunking Strategy:** `chunk_size=400` chars, `chunk_overlap=60` chars (preserves complete SLA/timing sentences across boundaries without diluting cosine retrieval).
- **Embeddings & Store:** `campus_hash_384` (deterministic 384-dim semantic-lexical hash embeddings) stored in **ChromaDB 1.5.9** (`campus_helpdesk_knowledge`, cosine HNSW space; persistent local `module_3/vector_db/` or Docker `chromadb:/data`).
- **Grounding Guarantee:** Every response returns `answer`, `citations`, `sources`, AND `retrieved_chunks` (default `k=5`), displayed openly inside Student `Ask a Question` and Warden `Policy Assistant`.
- **Governance:** Re-indexing (`POST /api/v1/m3/ingest` / `/reindex`) is strictly **Admin-only** (`HTTP 403` for students & wardens).
