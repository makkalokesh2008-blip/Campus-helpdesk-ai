# KL University Campus Helpdesk — Canonical Demo Credentials (Strict 3 Roles)

> **Security Note:** These accounts exist strictly for local evaluation and coursework grading (`SEED_DEMO_USERS=true`). Production deployments **MUST** override all seeded passwords via gitignored `.env` / `infra/.env` variables and never commit real API keys or DB passwords.

## Exact 3-Role Organizational Roster (`operator` retired; `Campus-Common` owned by Admin)

| Role | Name | Email | Env Password Variable | Default Local Password | Exclusive Scope |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Admin** (`1`) | KL Campus Admin | `admin@campus.edu` | `ADMIN_SEED_PASSWORD` | `CampusAdmin!2026` | `Campus-Common` (Academic, Library, Labs, Transport, Gate) + All-Block Governance + `AI Modules` |
| **Warden** (`1/4`) | Dr. Anitha Rao | `warden.a@campus.edu` | `WARDEN_SEED_PASSWORD` | `CampusWarden!2026` | `Hostel-A` non-mess issues only (`403` on B/C/Mess/Common) |
| **Warden** (`2/4`) | Dr. R. K. Sharma | `warden.b@campus.edu` | `WARDEN_SEED_PASSWORD` | `CampusWarden!2026` | `Hostel-B` non-mess issues only (`403` on A/C/Mess/Common) |
| **Warden** (`3/4`) | Dr. Karthik Nair | `warden.c@campus.edu` | `WARDEN_SEED_PASSWORD` | `CampusWarden!2026` | `Hostel-C` non-mess issues only (`403` on A/B/Mess/Common) |
| **Warden** (`4/4`) | Prof. Meera Iyer | `warden.mess@campus.edu` | `WARDEN_SEED_PASSWORD` | `CampusWarden!2026` | `Central-Mess` food/hygiene/sick-tray from **ALL hostels A/B/C** (`403` on hostel rooms) |
| **Student** | Lokesh Makka | `lokesh@campus.edu` | `DEMO_USER_PASSWORD` | `CampusDemo!2026` | `Hostel-A` (may submit ONLY `Hostel-A`, `Central-Mess`, or `Campus-Common`) |
| **Student** | Ananya Rao | `student.a@campus.edu` | `DEMO_USER_PASSWORD` | `CampusDemo!2026` | `Hostel-A` |
| **Student** | Rohan Kulkarni | `student.c@campus.edu` | `DEMO_USER_PASSWORD` | `CampusDemo!2026` | `Hostel-C` |
| **Student** | Dhathri | `dhathri@klu.in` | *(user-registered)* | *(preserved)* | `Hostel-B` |
