# KL University Campus Helpdesk — Canonical Staff Credentials (Strict 3 Roles)

> **Security Note:** These accounts exist for internal campus operations and local evaluation. Production deployments **MUST** override all seeded passwords via gitignored `.env` / `infra/.env` variables and never commit real API keys or DB passwords.
> **Email Policy:** Every account (staff and self-registered students) MUST use the official `@kluniversity.in` domain.
> **Public UI:** Demo credentials are **completely removed** from the Sign-In / Create Account screens.

## Canonical 1 Admin + 4 Scoped Wardens (`operator` retired; `Campus-Common` owned by Admin)

| Role | Name | Email | Env Password Variable | Default Local Password | Exclusive Scope |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Admin** (`1`) | KL Campus Admin | `admin@kluniversity.in` | `ADMIN_SEED_PASSWORD` | `CampusAdmin!2026` | `Campus-Common` (Academic, Library, Labs, Transport, Gate) + All-Block Oversight |
| **Warden** (`1/4`) | Dr. Anitha Rao | `warden.a@kluniversity.in` | `WARDEN_SEED_PASSWORD` | `CampusWarden!2026` | `Hostel-A` non-mess issues only (`403` on B/C/Mess/Common) |
| **Warden** (`2/4`) | Dr. R. K. Sharma | `warden.b@kluniversity.in` | `WARDEN_SEED_PASSWORD` | `CampusWarden!2026` | `Hostel-B` non-mess issues only (`403` on A/C/Mess/Common) |
| **Warden** (`3/4`) | Dr. Karthik Nair | `warden.c@kluniversity.in` | `WARDEN_SEED_PASSWORD` | `CampusWarden!2026` | `Hostel-C` non-mess issues only (`403` on A/B/Mess/Common) |
| **Warden** (`4/4`) | Prof. Meera Iyer | `warden.mess@kluniversity.in` | `WARDEN_SEED_PASSWORD` | `CampusWarden!2026` | `Central-Mess` food/hygiene/sick-tray from **ALL hostels A/B/C** (`403` on hostel rooms) |

## Students
Student registry starts clean (`0` pre-seeded sample accounts). Students register directly via **Create Account** using:
- **First Name** & **Last Name**
- **University Roll Number** (6–15 alphanumeric chars, unique)
- **Official `@kluniversity.in` Email**
- **Strong Password** (min 8 characters)
- **Assigned Hostel Block** (`Hostel-A`, `Hostel-B`, or `Hostel-C`)
