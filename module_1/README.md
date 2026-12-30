# Module 1 — Multimodal Campus Complaint Intake, Smart Routing & Role-Isolated Dashboards

## 1. Strict Multimodal Endpoints & Pydantic v2 Contracts

All endpoints enforce Bearer JWT verification via `module_jwt.security` and return **JSON only** on success and error (`401`, `403`, `404`, `422`, `500`), with `X-Storage-Backend` and `X-Provider-Mode` diagnostic headers.

### Rubric-Required Endpoints (`extra="forbid"`)
1. **`POST /api/v1/m1/text`** *(Authenticated)* -> `{ "answer": "str", "source": "str" }`
2. **`POST /api/v1/m1/audio`** *(Authenticated, `multipart/form-data` `file`, optional `hostel_block`, `transcript_hint`)* -> `{ "transcript": "str", "category": "...", "urgency": "low|medium|high|critical", "ticket": { "ticket_id", "title", "department", "status", "owner_id", "summary" } }`
3. **`POST /api/v1/m1/video`** *(Authenticated Orientation Briefing & Policy Quiz)* -> `{ "summary": "str", "mcqs": [{ "question", "options", "answer" }] }`
4. **`POST /api/v1/m1/image`** *(Authenticated, `multipart/form-data` `file`, optional `hostel_block`, `description_hint`)* -> `{ "issue_type": "str", "location_hint": "str", "severity": "low|medium|high|critical" }`

### Production Ticket Intake, Location Override & Workflow Endpoints
- **`POST /api/v1/tickets/text`** — Direct text complaint with smart location override (`Hostel-A`, `Hostel-B`, `Hostel-C`, `Central-Mess`, `Campus-Common`).
- **`POST /api/v1/tickets/image`** — Creates a persisted routed ticket from photo triage (never fabricates offline descriptions).
- **`POST /api/v1/tickets/video`** — Video complaint intake into routed ticket (no MCQs).
- **`GET /api/v1/tickets`**, **`GET /api/v1/tickets/{ticket_id}`**, **`GET /api/v1/tickets/{ticket_id}/events`**, **`POST /api/v1/tickets/{ticket_id}/comments`**
- **`POST /api/v1/tickets/{ticket_id}/reopen`** *(owner student)*
- **`PATCH /api/v1/tickets/{ticket_id}`** / **`PATCH /api/v1/tickets/{ticket_id}/status`** *(scoped warden / operator / admin)*
- **`POST /api/v1/tickets/{ticket_id}/transfer`** *(transfer between scopes with logged audit reason)*
- **`GET /api/v1/tickets/export/csv`** *(scoped CSV download)*
- **`GET /api/v1/dashboard/summary`**, **`GET /api/v1/circulars`**, **`POST /api/v1/circulars`**, **`GET /api/v1/notifications`**

## 2. Server-Side Role Isolation
- **Students**: Only their own tickets (`403` on others).
- **4 Wardens** (`warden.a`, `warden.b`, `warden.c`, `warden.mess`): Strictly restricted to their `assigned_scope` (`403` cross-block).
- **1 Campus Operator** (`operator@campus.edu`): Scoped to `Campus-Common` and escalated items.
- **1 Admin** (`admin@campus.edu`): Global analytics, staff provisioning, allowlist, circulars, audit events, and live diagnostics (`/api/v1/admin/diagnostics`).

## 3. Run & Test
```powershell
.\.venv\Scripts\pytest.exe module_1/tests/verify_module1.py -v
```
