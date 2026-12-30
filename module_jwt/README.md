# `module_jwt` — Authentication, RBAC & Shared Token Verification

Port: **8000**

## Security Architecture
- **Password Hashing**: `pwdlib` (`Argon2Hasher` primary + `BcryptHasher` verification fallback). Plaintext passwords are never stored or reversibly encrypted.
- **Tokens**:
  - **Access Token**: Short-lived HS256 JWT (`15` minutes) containing `sub`, `role`, `hostel_block`, `assigned_scope`, `iss`, `aud`, `jti`, `type="access"`.
  - **Refresh Token**: Signed HS256 JWT (`7` days) persisted in MongoDB `refresh_tokens` (`jti`, `revoked`, `replaced_by`). `/auth/refresh` rotates tokens and revokes the entire family if reuse is detected.
- **Registration**: `POST /auth/register` hardcodes `role="student"`, restricts hostel selection to `Hostel-A | Hostel-B | Hostel-C`, and rejects `role="warden" | "operator" | "admin"` with `403 FORBIDDEN`.
- **Shared Dependencies**: `verify_token`, `get_current_user`, `require_roles`, `ensure_ticket_access` reused by `module_1`, `module_2`, `module_3`, and `module_4`.

## Canonical Seed Roster (1 Admin · 4 Wardens · 1 Operator · 3 Students)
See [docs/DEMO_CREDENTIALS.md](../docs/DEMO_CREDENTIALS.md) for the full local credentials table and `.env` variables.
