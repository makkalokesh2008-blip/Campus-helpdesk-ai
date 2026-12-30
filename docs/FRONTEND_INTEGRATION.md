# Frontend Integration Guide (`module_1/frontend`)

This React 19 + Vite + TypeScript + Tailwind v4 frontend is intentionally decoupled into clean, swappable role shells backed by a single typed API layer (`src/api/client.ts`).

---

## 1. Custom Campus Photo Drop-In
Drop any local campus image at:
`module_1/frontend/public/kl-campus-hero.jpg`

`<KLCampusBackdrop />` in `src/components/KLUniversityHero.tsx` automatically renders it beneath the Auth split panel and Student Overview hero, falling back seamlessly to the built-in sunlit KL University architectural SVG skyline when absent.

---

## 2. Typed API & Auth Layer (`src/api/client.ts`, `src/context/AuthContext.tsx`)
- **Silent JWT Refresh Mutex**: `refreshAccessToken()` deduplicates concurrent refresh calls; `AuthContext` proactively rotates tokens when `secondsRemaining <= 90` and `requestWithAuth()` retries once on `HTTP 401`.
- **Relative Proxy Routes** (`vite.config.ts` in local dev, `infra/nginx.conf` in Docker):
  - `/api/auth/*` -> `module_jwt` (`:8000`)
  - `/api/v1/m1/*`, `/api/v1/tickets/*`, `/api/v1/dashboard/*`, `/api/v1/circulars*`, `/api/v1/notifications*`, `/api/v1/admin/*` -> `module_1` (`:8001`)
  - `/api/v1/m2/*` -> `module_2` (`:8002`)
  - `/api/v1/m3/*` -> `module_3` (`:8003`)
  - `/api/v1/m4/*` -> `module_4` (`:8004`)

---

## 3. Swappable Component Architecture (Claude UI Drop-In Friendly)

If replacing or reskinning any view with Claude-generated UI components, keep these exact file paths & exports:

| File | Props / Hook Dependencies | Purpose |
|---|---|---|
| `src/components/AuthScreen.tsx` | Uses `useAuth().login`, `useAuth().registerStudent` | Sign In + Student Register (eye toggles + Hostel A/B/C selector) |
| `src/components/AppShell.tsx` | `brandTitle`, `navItems`, `activeNav`, `onSelectNav`, `searchQuery`, `onSearchChange`, `scopeLabel`, `evaluatorMode?`, `onToggleEvaluatorMode?` | Responsive KL Navy sidebar + top search/notifications/profile header |
| `src/components/StudentPortal.tsx` | Uses `module1Api`, `module3Api`, `authApi` | Student **Campus Commons** (`Overview`, `Ask a Question`, `Report a Problem`, `My Tickets`, `Campus Rules`, `Help & Support`) |
| `src/components/WardenDashboard.tsx` | Uses `module1Api`, `module3Api`, `authApi` | Strictly scoped **Hostel-A/B/C** or **Central-Mess** Warden dashboard (zero student complaint forms) |
| `src/components/OperatorDashboard.tsx` | Uses `module1Api`, `module3Api` | **Campus-Common** Operator queue + inline RAG `AI Assistant` |
| `src/components/AdminDashboard.tsx` | Uses `adminApi`, `module1Api`, `module3Api` | University-wide governance + circular KB management |
| `src/components/AIModulesHub.tsx` | Uses `adminApi`, `module1Api..module4Api` | Admin-only `AI Modules` (`Service Health`, `M2`, `M3`, `M4`, `M1` strict JSON tester) |
| `src/components/TicketDrawer.tsx` | `{ ticket, onClose, onUpdated, evaluatorMode? }` | Authenticated attachment preview, SLA badge, AI reply draft, student 1–5 star rating, cancel/reopen, scope transfer, audit timeline |
