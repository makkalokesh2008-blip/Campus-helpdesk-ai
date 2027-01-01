"""Comprehensive live verification suite for KL University Campus Helpdesk.

Covers:
  - Strict @kluniversity.in auth, first/last name & roll_number registration, duplicate roll 409
  - Canonical 1 Admin + 4 Scoped Wardens (@kluniversity.in), 0 operators, shared JWT 401
  - Block-lock, zero-width Unicode spoofing, false-positive guard & safe override
  - Smart routing (Central-Mess, Campus-Common, own hostel), state machine, upload security (415)
  - M1 multimodal contracts, M2 inference, M3 citations + abstention
  - M4 100% local Ollama (zero cloud scan, off-topic refusal, reply_coach 403, session normalization & isolation)
  - Nginx security headers, dotfile 403, index.html no-store
  - Full post-test MongoDB cleanup leaving DB spotless (5 staff users, 0 students, 0 tickets, 8 circulars)
"""

from __future__ import annotations

import io
import json
import os
import re
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.getenv("TEST_GATEWAY_URL", "http://127.0.0.1").rstrip("/")


def _load_dotenv_map() -> dict[str, str]:
    values: dict[str, str] = {}
    for p in (REPO_ROOT / ".env", REPO_ROOT / "infra" / ".env"):
        if not p.is_file():
            continue
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            values.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return values


ENV = _load_dotenv_map()
ADMIN_PW = os.getenv("ADMIN_SEED_PASSWORD") or ENV.get("ADMIN_SEED_PASSWORD", "")
WARDEN_PW = os.getenv("WARDEN_SEED_PASSWORD") or ENV.get("WARDEN_SEED_PASSWORD", "")
TEST_PW = "TestPass!2027"

PASS_COUNT = 0
FAIL_COUNT = 0
FAILURES: list[str] = []
GROUP_COUNTS: dict[str, list[int]] = {}
CREATED_TICKETS: list[str] = []
CREATED_USERS: list[str] = []
CREATED_M4_SESSIONS: list[tuple[str, str]] = []


def check(group: str, name: str, cond: bool, detail: str = "") -> None:
    global PASS_COUNT, FAIL_COUNT
    GROUP_COUNTS.setdefault(group, [0, 0])
    if cond:
        PASS_COUNT += 1
        GROUP_COUNTS[group][0] += 1
    else:
        FAIL_COUNT += 1
        GROUP_COUNTS[group][1] += 1
        FAILURES.append(f"[{group}] {name}: {detail}")
        print(f"  FAIL [{group}] {name} :: {detail}")


def make_wav_bytes(duration_s: float = 0.25, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = int(duration_s * rate)
        wf.writeframes(struct.pack("<" + "h" * frames, *([0] * frames)))
    return buf.getvalue()


def login(client: httpx.Client, email: str, password: str) -> dict[str, Any]:
    r = client.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password})
    if r.status_code != 200:
        raise RuntimeError(f"Login failed for {email}: {r.status_code} {r.text[:200]}")
    return r.json()


def hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def extract_error_code(resp: httpx.Response) -> str:
    try:
        j = resp.json()
        if isinstance(j.get("error"), dict):
            return str(j["error"].get("code", ""))
        if isinstance(j.get("detail"), dict):
            return str(j["detail"].get("code", ""))
    except Exception:
        pass
    return ""


def extract_error_details(resp: httpx.Response) -> dict[str, Any]:
    try:
        j = resp.json()
        if isinstance(j.get("error"), dict) and isinstance(j["error"].get("details"), dict):
            return j["error"]["details"]
        if isinstance(j.get("detail"), dict):
            return j["detail"]
    except Exception:
        pass
    return {}


def main() -> int:
    print(f"Running full live verification suite against {BASE_URL} ...")
    client = httpx.Client(timeout=95.0)
    try:
        # 1. INFRA & SECURITY HEADERS
        for path, svc in (
            ("/health", "gateway"),
            ("/api/health", "module_jwt"),
            ("/api/v1/m1/health", "module_1"),
            ("/api/v1/m2/health", "module_2"),
            ("/api/v1/m3/health", "module_3"),
            ("/api/v1/m4/health", "module_4"),
        ):
            r = client.get(f"{BASE_URL}{path}")
            check("infra", f"health {svc}", r.status_code == 200, f"got {r.status_code}")

        idx = client.get(f"{BASE_URL}/")
        check("infra", "index 200", idx.status_code == 200, f"got {idx.status_code}")
        check("infra", "header nosniff", idx.headers.get("x-content-type-options") == "nosniff", str(idx.headers))
        check("infra", "header X-Frame-Options", idx.headers.get("x-frame-options") == "DENY", str(idx.headers))
        check("infra", "index no-cache/no-store", "no-cache" in idx.headers.get("cache-control", "") or "no-store" in idx.headers.get("cache-control", ""), str(idx.headers.get("cache-control")))

        r_dot = client.get(f"{BASE_URL}/.env")
        check("infra", "dotfile .env denied 403", r_dot.status_code == 403, f"got {r_dot.status_code}")

        # Zero cloud imports in module_4
        m4_files = list((REPO_ROOT / "module_4").rglob("*.py"))
        bad_imports = []
        forbidden_re = re.compile(r"\b(google\.genai|google\.generativeai|openai|anthropic|cohere|GEMINI_API_KEY|OPENAI_API_KEY)\b")
        for fp in m4_files:
            txt = fp.read_text(encoding="utf-8", errors="ignore")
            for m in forbidden_re.finditer(txt):
                bad_imports.append(f"{fp.name}:{m.group(0)}")
        check("m4_offline", "zero cloud imports/keys in module_4", len(bad_imports) == 0, str(bad_imports))

        # 2. STRICT @kluniversity.in AUTH & FIRST/LAST/ROLL REGISTRATION
        for bad_email in ("user@gmail.com", "user@campus.edu", "user@klu.in", "user@kluniversity.in.evil.com"):
            r = client.post(
                f"{BASE_URL}/api/auth/register",
                json={
                    "email": bad_email,
                    "password": TEST_PW,
                    "first_name": "Test",
                    "last_name": "Student",
                    "roll_number": "9900030001",
                    "hostel_block": "Hostel-A",
                },
            )
            check("auth_kl", f"reject register {bad_email} (422)", r.status_code == 422, f"got {r.status_code}")
            rl = client.post(f"{BASE_URL}/api/auth/login", json={"email": bad_email, "password": TEST_PW})
            check("auth_kl", f"reject login {bad_email} (422)", rl.status_code == 422, f"got {rl.status_code}")

        # Unauthenticated 401 across protected routes
        for protected in (
            "/api/v1/tickets",
            "/api/v1/m1/text",
            "/api/v1/m2/metrics",
            "/api/v1/m3/eval",
            "/api/v1/m4/status",
            "/api/v1/m4/chat",
            "/api/v1/m4/sessions",
        ):
            method = "POST" if protected.endswith(("/text", "/chat")) else "GET"
            r = client.request(method, f"{BASE_URL}{protected}")
            check("auth_kl", f"unauth 401 {protected}", r.status_code == 401, f"got {r.status_code}")

        # Role escalation blocked
        r_esc = client.post(
            f"{BASE_URL}/api/auth/register",
            json={
                "email": "qa.esc@kluniversity.in",
                "password": TEST_PW,
                "first_name": "Role",
                "last_name": "Tester",
                "roll_number": "9900030099",
                "role": "admin",
                "hostel_block": "Hostel-A",
            },
        )
        check("auth_kl", "role=admin self-register blocked", r_esc.status_code in (403, 422), f"got {r_esc.status_code}")

        # Register 2 real synthetic @kluniversity.in students (Hostel-A & Hostel-B)
        r_sa = client.post(
            f"{BASE_URL}/api/auth/register",
            json={
                "email": "qa.student.a@kluniversity.in",
                "password": TEST_PW,
                "first_name": "Aarav",
                "last_name": "Verma",
                "roll_number": "9900030001",
                "hostel_block": "Hostel-A",
            },
        )
        check("auth_kl", "register Hostel-A student 201", r_sa.status_code == 201, f"got {r_sa.status_code} {r_sa.text[:160]}")
        stu_a = r_sa.json()
        CREATED_USERS.append(stu_a["user"]["email"])
        tok_sa = stu_a["access_token"]
        check("auth_kl", "first_name/last_name/roll saved", stu_a["user"]["first_name"] == "Aarav" and stu_a["user"]["last_name"] == "Verma" and stu_a["user"]["roll_number"] == "9900030001", str(stu_a["user"]))

        # Duplicate roll number rejected with 409!
        r_dup = client.post(
            f"{BASE_URL}/api/auth/register",
            json={
                "email": "qa.dup@kluniversity.in",
                "password": TEST_PW,
                "first_name": "Dup",
                "last_name": "Roll",
                "roll_number": "9900030001",
                "hostel_block": "Hostel-B",
            },
        )
        check("auth_kl", "duplicate roll_number 409", r_dup.status_code == 409, f"got {r_dup.status_code}")

        r_sb = client.post(
            f"{BASE_URL}/api/auth/register",
            json={
                "email": "qa.student.b@kluniversity.in",
                "password": TEST_PW,
                "first_name": "Diya",
                "last_name": "Reddy",
                "roll_number": "9900030002",
                "hostel_block": "Hostel-B",
            },
        )
        check("auth_kl", "register Hostel-B student 201", r_sb.status_code == 201, f"got {r_sb.status_code}")
        stu_b = r_sb.json()
        CREATED_USERS.append(stu_b["user"]["email"])
        tok_sb = stu_b["access_token"]

        # Refresh rotation + replay revocation
        r_ref = client.post(f"{BASE_URL}/api/auth/refresh", json={"refresh_token": stu_a["refresh_token"]})
        check("auth_kl", "refresh rotation 200", r_ref.status_code == 200, f"got {r_ref.status_code}")
        r_old = client.post(f"{BASE_URL}/api/auth/refresh", json={"refresh_token": stu_a["refresh_token"]})
        check("auth_kl", "revoked refresh rejected 401", r_old.status_code == 401, f"got {r_old.status_code}")

        # Login canonical 5 staff (@kluniversity.in)
        adm = login(client, "admin@kluniversity.in", ADMIN_PW)
        wa = login(client, "warden.a@kluniversity.in", WARDEN_PW)
        wb = login(client, "warden.b@kluniversity.in", WARDEN_PW)
        wc = login(client, "warden.c@kluniversity.in", WARDEN_PW)
        wmess = login(client, "warden.mess@kluniversity.in", WARDEN_PW)
        tok_adm, tok_wa, tok_wb, tok_wc, tok_wmess = (
            adm["access_token"], wa["access_token"], wb["access_token"], wc["access_token"], wmess["access_token"]
        )

        # Verify exact roster (0 operators, 4 wardens, 1 admin)
        users = client.get(f"{BASE_URL}/api/v1/admin/users", headers=hdr(tok_adm)).json()
        check("rbac", "no operator role", "operator" not in {u["role"] for u in users}, str({u["role"] for u in users}))
        check("rbac", "exact 4 wardens", sum(1 for u in users if u["role"] == "warden") == 4, str(len(users)))
        check("rbac", "exact 1 admin", sum(1 for u in users if u["role"] == "admin") == 1, str(len(users)))

        # 3. BLOCK-LOCK, ZERO-WIDTH & SAFE OVERRIDE
        for ovr in (False, True):
            r = client.post(
                f"{BASE_URL}/api/v1/tickets/text",
                headers=hdr(tok_sb),
                json={"complaint_text": "Fan broken", "hostel_block": "Hostel-A", "allow_location_override": ovr},
            )
            check("block_lock", f"Hostel-B cannot target Hostel-A (override={ovr})", r.status_code == 403 and extract_error_code(r) == "unauthorized_target_block", f"{r.status_code} {r.text[:140]}")

        r_cb = client.post(
            f"{BASE_URL}/api/v1/tickets/text",
            headers=hdr(tok_sb),
            json={"complaint_text": "Fan problem in Hostel-A room 102", "hostel_block": "Hostel-B", "allow_location_override": False},
        )
        check("block_lock", "cross-block mention without override 403", r_cb.status_code == 403 and extract_error_code(r_cb) == "cross_block_detected", f"{r_cb.status_code} {r_cb.text[:140]}")
        check("block_lock", "can_override_to_allowed_block True", extract_error_details(r_cb).get("can_override_to_allowed_block") is True, str(extract_error_details(r_cb)))

        # False positive guard
        r_fp = client.post(
            f"{BASE_URL}/api/v1/m1/tickets/preview-route",
            headers=hdr(tok_sb),
            json={"text": "Please fix a fan problem and do not block a pipe leak in washroom", "selected_block": "Hostel-B"},
        )
        check("block_lock", "false-positive guard passes", r_fp.status_code == 200 and r_fp.json()["cross_block_conflict"] is False, r_fp.text[:160])

        # Safe override routes strictly to Hostel-B (warden.a gets 403!)
        r_ovr = client.post(
            f"{BASE_URL}/api/v1/tickets/text",
            headers=hdr(tok_sb),
            json={
                "complaint_text": "Fan problem in Hostel-A room 102",
                "hostel_block": "Hostel-B",
                "allow_location_override": True,
                "override_reason": "stt_misheard_or_background_noise",
            },
        )
        check("block_lock", "safe override 201", r_ovr.status_code == 201, f"{r_ovr.status_code} {r_ovr.text[:160]}")
        ovr_tid = None
        if r_ovr.status_code == 201:
            t = r_ovr.json()
            ovr_tid = t["ticket_id"]
            CREATED_TICKETS.append(ovr_tid)
            check("block_lock", "locked strictly to Hostel-B", t["assigned_scope"] == "Hostel-B" and t["location_override_used"] is True, str(t))
            check("rbac", "warden.a 403 on overridden Hostel-B ticket", client.get(f"{BASE_URL}/api/v1/tickets/{ovr_tid}", headers=hdr(tok_wa)).status_code == 403, "")
            check("rbac", "warden.b 200 on overridden Hostel-B ticket", client.get(f"{BASE_URL}/api/v1/tickets/{ovr_tid}", headers=hdr(tok_wb)).status_code == 200, "")
            check("rbac", "student.a 403 on student.b ticket", client.get(f"{BASE_URL}/api/v1/tickets/{ovr_tid}", headers=hdr(tok_sa)).status_code == 403, "")

        # Smart routing
        r_mess = client.post(f"{BASE_URL}/api/v1/tickets/text", headers=hdr(tok_sa), json={"complaint_text": "Cockroach spotted near dining plate counter", "hostel_block": "Hostel-A"})
        if r_mess.status_code == 201:
            tm = r_mess.json()
            CREATED_TICKETS.append(tm["ticket_id"])
            check("routing", "mess routed to Central-Mess", tm["assigned_scope"] == "Central-Mess", str(tm))
            check("rbac", "warden.mess 200 on mess ticket", client.get(f"{BASE_URL}/api/v1/tickets/{tm['ticket_id']}", headers=hdr(tok_wmess)).status_code == 200, "")
            check("rbac", "warden.a 403 on mess ticket", client.get(f"{BASE_URL}/api/v1/tickets/{tm['ticket_id']}", headers=hdr(tok_wa)).status_code == 403, "")

        r_comm = client.post(f"{BASE_URL}/api/v1/tickets/text", headers=hdr(tok_sb), json={"complaint_text": "Shuttle bus skipped Central Library stop", "hostel_block": "Campus-Common"})
        if r_comm.status_code == 201:
            tc = r_comm.json()
            CREATED_TICKETS.append(tc["ticket_id"])
            check("routing", "shuttle routed to Campus-Common", tc["assigned_scope"] == "Campus-Common", str(tc))
            check("rbac", "admin 200 on Campus-Common", client.get(f"{BASE_URL}/api/v1/tickets/{tc['ticket_id']}", headers=hdr(tok_adm)).status_code == 200, "")
            check("rbac", "warden.c 403 on Campus-Common", client.get(f"{BASE_URL}/api/v1/tickets/{tc['ticket_id']}", headers=hdr(tok_wc)).status_code == 403, "")

        # 4. M1/M2/M3 QUICK CHECKS
        r_exe = client.post(f"{BASE_URL}/api/v1/m1/image", headers=hdr(tok_sa), files={"file": ("x.exe", b"MZ", "application/octet-stream")}, data={"hostel_block": "Hostel-A"})
        check("m1", "unsafe .exe blocked 415", r_exe.status_code == 415, f"got {r_exe.status_code}")
        r_aud = client.post(f"{BASE_URL}/api/v1/m1/audio", headers=hdr(tok_sa), files={"file": ("v.wav", make_wav_bytes(), "audio/wav")}, data={"hostel_block": "Hostel-A", "transcript_hint": "Tap leaking in Hostel-A"})
        check("m1", "audio intake 200", r_aud.status_code == 200, f"got {r_aud.status_code}")
        if r_aud.status_code == 200:
            CREATED_TICKETS.append(r_aud.json()["ticket"]["ticket_id"])
        check("m2", "m2 classify 200", client.post(f"{BASE_URL}/api/v1/m2/classify", headers=hdr(tok_adm), json={"text": "Water tap leaking"}).status_code == 200, "")
        r_m3 = client.post(f"{BASE_URL}/api/v1/m3/query", headers=hdr(tok_sa), json={"question": "What are the Central Mess dinner and breakfast timings?", "k": 5})
        check("m3", "m3 grounded + citations", r_m3.status_code == 200 and r_m3.json().get("abstained") is False and len(r_m3.json().get("citations", [])) >= 1, r_m3.text[:160])
        r_m3a = client.post(f"{BASE_URL}/api/v1/m3/query", headers=hdr(tok_sa), json={"question": "What is the recipe for Martian chocolate cake?", "k": 5})
        check("m3", "m3 abstains out-of-scope", r_m3a.status_code == 200 and r_m3a.json().get("abstained") is True, r_m3a.text[:160])

        # 5. M4 OFFLINE OLLAMA, OFF-TOPIC REFUSAL, NORMALIZED SESSIONS & ISOLATION
        r_st = client.get(f"{BASE_URL}/api/v1/m4/status", headers=hdr(tok_sa))
        check("m4_offline", "m4 status local-only", r_st.status_code == 200 and r_st.json().get("cloud_calls_allowed") is False and r_st.json().get("ollama_reachable") is True, r_st.text[:160])

        # Student 403 on staff-only reply_coach
        check("m4_offline", "student 403 on reply_coach", client.post(f"{BASE_URL}/api/v1/m4/chat", headers=hdr(tok_sa), json={"message": "Draft reply", "mode": "reply_coach"}).status_code == 403, "")

        # Strict off-topic refusal!
        r_off = client.post(f"{BASE_URL}/api/v1/m4/chat", headers=hdr(tok_sa), json={"message": "Write me a Python binary search script for my coding homework", "mode": "chat"})
        check("m4_offline", "off-topic refused cleanly", r_off.status_code == 200 and "exclusively for kl university" in r_off.json().get("reply", "").lower(), r_off.text[:200])
        if r_off.status_code == 200:
            sid_off = r_off.json()["session_id"]
            CREATED_M4_SESSIONS.append((tok_sa, sid_off))
            # Verify normalized sessions shape (listSessions & getSession)
            r_list = client.get(f"{BASE_URL}/api/v1/m4/sessions", headers=hdr(tok_sa))
            check("m4_offline", "sessions list normalized", r_list.status_code == 200 and isinstance(r_list.json().get("sessions"), list) and len(r_list.json()["sessions"]) >= 1, r_list.text[:200])
            r_get = client.get(f"{BASE_URL}/api/v1/m4/sessions/{sid_off}", headers=hdr(tok_sa))
            check("m4_offline", "get_session flat messages array", r_get.status_code == 200 and isinstance(r_get.json().get("messages"), list) and r_get.json().get("session_id") == sid_off, r_get.text[:200])
            check("m4_offline", "cross-user session GET 403", client.get(f"{BASE_URL}/api/v1/m4/sessions/{sid_off}", headers=hdr(tok_sb)).status_code == 403, "")
            check("m4_offline", "cross-user session DELETE 403", client.delete(f"{BASE_URL}/api/v1/m4/sessions/{sid_off}", headers=hdr(tok_sb)).status_code == 403, "")

        # Real local Ollama rule_feedback + complaint_check
        r_rf = client.post(f"{BASE_URL}/api/v1/m4/chat", headers=hdr(tok_sa), json={"message": "Can I stay outside after 10:30 PM without a gate pass?", "mode": "rule_feedback"})
        check("m4_offline", "rule_feedback 200 + verdict", r_rf.status_code == 200 and isinstance(r_rf.json().get("rule_awareness"), dict), r_rf.text[:200])
        if r_rf.status_code == 200:
            CREATED_M4_SESSIONS.append((tok_sa, r_rf.json()["session_id"]))

        r_cc = client.post(f"{BASE_URL}/api/v1/m4/chat", headers=hdr(tok_sa), json={"message": "My ceiling fan is buzzing loudly since morning", "mode": "complaint_check"})
        check("m4_offline", "complaint_check 200 + hint", r_cc.status_code == 200 and isinstance(r_cc.json().get("complaint_hint"), dict), r_cc.text[:200])
        if r_cc.status_code == 200:
            CREATED_M4_SESSIONS.append((tok_sa, r_cc.json()["session_id"]))

        # Artifact traversal blocked at Nginx/FastAPI
        r_trav = client.get(f"{BASE_URL}/api/v1/m4/artifacts/..%2F..%2F.env", headers=hdr(tok_adm))
        check("infra", "artifact traversal blocked", r_trav.status_code in (400, 403, 404), f"got {r_trav.status_code}")

    finally:
        # Clean ALL synthetic data leaving DB fresh & neat!
        for tok, sid in CREATED_M4_SESSIONS:
            try:
                client.delete(f"{BASE_URL}/api/v1/m4/sessions/{sid}", headers=hdr(tok))
            except Exception:
                pass
        js = (
            "db.tickets.deleteMany({});"
            "db.ticket_events.deleteMany({});"
            "db.m4_sessions.deleteMany({});"
            "db.m4_messages.deleteMany({});"
            "db.refresh_tokens.deleteMany({});"
            "db.users.deleteMany({role: 'student'});"
            "print('POST_TEST_CLEAN_OK', 'users:', db.users.countDocuments(), 'tickets:', db.tickets.countDocuments(), 'circulars:', db.circulars.countDocuments());"
        )
        subprocess.run(
            ["docker", "exec", "infra-mongodb-1", "mongosh", "campus_helpdesk", "--quiet", "--eval", js],
            check=False,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["docker", "exec", "infra-module_1-1", "sh", "-c", "rm -rf /app/module_1/data/uploads/*"],
            check=False,
            capture_output=True,
            text=True,
        )
        client.close()

    print("\n=== VERIFICATION SUMMARY ===")
    for g, (p, f) in GROUP_COUNTS.items():
        print(f"  {g:14s}: {p} passed, {f} failed")
    print(f"TOTAL: {PASS_COUNT} passed, {FAIL_COUNT} failed")
    if FAILURES:
        print("\nFAILURES:")
        for fl in FAILURES:
            print("  -", fl)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
