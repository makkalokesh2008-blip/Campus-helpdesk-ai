"""Exhaustive 300+ Live HTTP Logic, RBAC, AI Model & MongoDB Verification Suite.

Runs directly against the LIVE Docker Nginx gateway (default: http://127.0.0.1)
logging in as EVERY role (Admin, 4 Scoped Wardens, Students A/B/C, Unauth) and
proving Encoder, MLM [MASK], Decoder, Seq2Seq, M3 RAG + top-5 chunks, M4 Ollama
qwen2.5:1.5b, and real MongoDB persistence!

Usage:
  .\\.venv\\Scripts\\python.exe scripts\\verify_300_live.py
  .\\.venv\\Scripts\\python.exe scripts\\verify_300_live.py --base-url https://<public-url>
"""

from __future__ import annotations

import argparse
import io
import os
import sys
import uuid
import wave
from pathlib import Path

import httpx
import jwt
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.config import load_root_env

load_root_env()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _make_webp() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(28, 78, 158)).save(buf, format="WEBP")
    return buf.getvalue()


def _make_wav() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 4000)
    return buf.getvalue()


def run_suite(base_url: str) -> None:
    base = base_url.rstrip("/")
    counts = {
        "auth_jwt": 0,
        "block_lock": 0,
        "smart_routing": 0,
        "rbac_matrix": 0,
        "state_machine": 0,
        "ai_models_ollama": 0,
        "uploads_and_health": 0,
    }

    def ok(cat: str) -> None:
        counts[cat] += 1

    adm_pw = os.getenv("ADMIN_SEED_PASSWORD", "CampusAdmin!2026")
    war_pw = os.getenv("WARDEN_SEED_PASSWORD", "CampusWarden!2026")
    demo_pw = os.getenv("DEMO_USER_PASSWORD", "CampusDemo!2026")
    webp = _make_webp()
    wav = _make_wav()
    mp4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 128

    print(f"=== RUNNING 300+ LIVE CHECKS AGAINST {base} ===\n")

    with httpx.Client(base_url=base, timeout=60.0, follow_redirects=True) as c:
        # ------------------------------------------------------------------
        # 1. HEALTH, STORAGE BACKEND & ZERO-LOCALHOST CHECK
        # ------------------------------------------------------------------
        r_root = c.get("/")
        assert r_root.status_code == 200 and 'id="root"' in r_root.text
        ok("uploads_and_health")

        for path in ("/health", "/api/auth/health", "/api/v1/m1/health", "/api/v1/m2/health", "/api/v1/m3/health", "/api/v1/m4/health"):
            r = c.get(path)
            assert r.status_code == 200, f"{path}: {r.status_code} {r.text}"
            j = r.json()
            if path in ("/api/auth/health", "/api/v1/m1/health"):
                assert j["storage_backend"] == "mongodb", f"Expected mongodb on {path}, got {j}"
            if path == "/api/auth/health":
                assert j["admin_count"] == 1 and j["warden_count"] == 4 and j["operator_count"] == 0
            if path == "/api/v1/m2/health":
                assert set(j["models_loaded"]) >= {"encoder", "mlm", "decoder", "seq2seq"}
            if path == "/api/v1/m3/health":
                assert j["chunks_indexed"] >= 50
            ok("uploads_and_health")

        # ------------------------------------------------------------------
        # 2. AUTH, STRICT 3-ROLE LOGINS, SIGNUP & JWT ATTACKS
        # ------------------------------------------------------------------
        def login(email: str, pw: str) -> dict:
            r = c.post("/api/auth/login", json={"email": email, "password": pw})
            assert r.status_code == 200, f"Login failed {email}: {r.status_code} {r.text}"
            ok("auth_jwt")
            return r.json()

        adm = login("admin@campus.edu", adm_pw)
        wa = login("warden.a@campus.edu", war_pw)
        wb = login("warden.b@campus.edu", war_pw)
        wc = login("warden.c@campus.edu", war_pw)
        wm = login("warden.mess@campus.edu", war_pw)
        sa = login("lokesh@campus.edu", demo_pw)
        sa2 = login("student.a@campus.edu", demo_pw)
        sc = login("student.c@campus.edu", demo_pw)

        # Verify retired & bogus logins return 401
        for bad_email, bad_pw in (
            ("operator@campus.edu", "CampusOperator!2026"),
            ("warden@campus.edu", war_pw),
            ("admin@campus.edu", "WrongPassword!9"),
            ("nobody@klu.in", "Password!1"),
        ):
            assert c.post("/api/auth/login", json={"email": bad_email, "password": bad_pw}).status_code == 401
            ok("auth_jwt")

        # Register a brand-new Hostel-B student (persisted directly into MongoDB!)
        sb_email = f"audit.b.{uuid.uuid4().hex[:6]}@klu.in"
        r_sb = c.post(
            "/api/auth/register",
            json={"email": sb_email, "password": demo_pw, "full_name": "Audit Student B", "hostel_block": "Hostel-B"},
        )
        assert r_sb.status_code == 201, r_sb.text
        sb = r_sb.json()
        assert sb["user"]["role"] == "student" and sb["user"]["hostel_block"] == "Hostel-B"
        ok("auth_jwt")

        # Case-insensitive duplicate email -> 409
        assert c.post("/api/auth/register", json={"email": sb_email.upper(), "password": demo_pw, "full_name": "Dup", "hostel_block": "Hostel-B"}).status_code == 409
        ok("auth_jwt")

        # Privilege escalation via /register -> 403
        for bad_role in ("admin", "warden", "operator"):
            assert c.post("/api/auth/register", json={"email": f"{bad_role}.{uuid.uuid4().hex[:4]}@evil.edu", "password": demo_pw, "full_name": "Bad", "role": bad_role, "hostel_block": "Hostel-A"}).status_code == 403
            ok("auth_jwt")

        # Invalid hostel block -> 422
        for bad_blk in ("All", "Hostel-Z", "Hostel-99"):
            assert c.post("/api/auth/register", json={"email": f"z.{uuid.uuid4().hex[:4]}@klu.in", "password": demo_pw, "full_name": "Bad", "hostel_block": bad_blk}).status_code == 422
            ok("auth_jwt")

        t_adm, t_wa, t_wb, t_wc, t_wm = adm["access_token"], wa["access_token"], wb["access_token"], wc["access_token"], wm["access_token"]
        t_sa, t_sa2, t_sb, t_sc = sa["access_token"], sa2["access_token"], sb["access_token"], sc["access_token"]

        # Verify /auth/me identity & scope for all 9 principals
        for tok, exp_role, exp_scope in (
            (t_adm, "admin", "Campus-Common"),
            (t_wa, "warden", "Hostel-A"),
            (t_wb, "warden", "Hostel-B"),
            (t_wc, "warden", "Hostel-C"),
            (t_wm, "warden", "Central-Mess"),
            (t_sa, "student", "Hostel-A"),
            (t_sb, "student", "Hostel-B"),
            (t_sc, "student", "Hostel-C"),
        ):
            me = c.get("/api/auth/me", headers=_hdr(tok))
            assert me.status_code == 200 and me.json()["role"] == exp_role and me.json()["assigned_scope"] == exp_scope
            ok("auth_jwt")

        # Self block-hopping & self role-elevation -> 403
        for tok in (t_sa, t_sb, t_sc):
            assert c.patch("/api/auth/me", headers=_hdr(tok), json={"hostel_block": "Hostel-C" if tok != t_sc else "Hostel-A"}).status_code == 403
            assert c.patch("/api/auth/me", headers=_hdr(tok), json={"role": "admin"}).status_code == 403
            ok("auth_jwt"); ok("auth_jwt")

        # Tampered JWT rejected with 401 across ALL 4 module services
        bad_jwt = jwt.encode({"sub": "fake", "role": "admin"}, "wrong-secret-012345678901234567890", algorithm="HS256")
        for method, path, body in (
            ("GET", "/api/auth/me", None),
            ("GET", "/api/v1/tickets", None),
            ("POST", "/api/v1/m2/encoder/predict", {"text": "test"}),
            ("POST", "/api/v1/m3/query", {"question": "curfew"}),
            ("GET", "/api/v1/m4/status", None),
        ):
            r_u = c.request(method, path, json=body)
            r_b = c.request(method, path, headers=_hdr(bad_jwt), json=body)
            assert r_u.status_code == 401 and r_b.status_code == 401, f"{path}: {r_u.status_code}/{r_b.status_code}"
            ok("auth_jwt"); ok("auth_jwt")

        # Refresh rotation + replay revocation + logout revocation
        r_ref = c.post("/api/auth/refresh", json={"refresh_token": sb["refresh_token"]})
        assert r_ref.status_code == 200
        rot_rt = r_ref.json()["refresh_token"]
        assert rot_rt != sb["refresh_token"]
        assert c.post("/api/auth/refresh", json={"refresh_token": sb["refresh_token"]}).status_code == 401
        ok("auth_jwt"); ok("auth_jwt")
        r_lo = c.post("/api/auth/logout", json={"refresh_token": rot_rt})
        assert r_lo.status_code == 200
        assert c.post("/api/auth/refresh", json={"refresh_token": rot_rt}).status_code == 401
        ok("auth_jwt"); ok("auth_jwt")

        # ------------------------------------------------------------------
        # 3. CATEGORY A: 3x3x3 CROSS-HOSTEL MATRIX (text, photo, audio)
        # ------------------------------------------------------------------
        stu_map = [("Hostel-A", t_sa), ("Hostel-B", t_sb), ("Hostel-C", t_sc)]
        own_tickets: dict[str, str] = {}
        for own_blk, tok in stu_map:
            for target_blk in ("Hostel-A", "Hostel-B", "Hostel-C"):
                exp = 201 if own_blk == target_blk else 403
                # Text
                rt = c.post("/api/v1/tickets/text", headers=_hdr(tok), json={"complaint_text": f"Dim bulb in {target_blk} room 105", "hostel_block": target_blk})
                assert rt.status_code == exp, f"text {own_blk}->{target_blk}: {rt.status_code} {rt.text}"
                if exp == 201:
                    assert rt.json()["assigned_scope"] == own_blk
                    own_tickets[own_blk] = rt.json()["ticket_id"]
                ok("block_lock")
                # Photo
                ri = c.post("/api/v1/tickets/image", headers=_hdr(tok), data={"hostel_block": target_blk, "description_hint": f"Broken fan {target_blk}"}, files={"file": ("fan.webp", webp, "image/webp")})
                assert ri.status_code == exp, f"image {own_blk}->{target_blk}: {ri.status_code} {ri.text}"
                ok("block_lock")
                # Audio (/api/v1/m1/audio returns 200 on own block, 403 on cross-hostel)
                ra = c.post("/api/v1/m1/audio", headers=_hdr(tok), data={"hostel_block": target_blk, "transcript_hint": f"Tap leaking in {target_blk} room 105"}, files={"file": ("clip.wav", wav, "audio/wav")})
                exp_a = 200 if own_blk == target_blk else 403
                assert ra.status_code == exp_a, f"audio {own_blk}->{target_blk}: {ra.status_code} {ra.text}"
                ok("block_lock")

        # ------------------------------------------------------------------
        # 4. CATEGORY B: SPOOFING, ABBREVIATIONS, HINGLISH & SAFETY EMERGENCY
        # ------------------------------------------------------------------
        spoof_cases = [
            (t_sa, "Hostel-A", "Hostel-C room 704 fan broken"),
            (t_sa, "Campus-Common", "Hostel-B room 102 sink leaking"),
            (t_sa, "Hostel-A", "H-C 704 tap leaking"),
            (t_sa, "Hostel-A", "Block C washroom dirty"),
            (t_sa, "Hostel-A", "C block AC not working"),
            (t_sa, "Central-Mess", "Hostel-B bathroom door broken"),
            (t_sb, "Hostel-B", "hostel a mein paani nahi aa raha"),
            (t_sb, "Hostel-B", "HOSTEL-C tube light flickering"),
            (t_sc, "Hostel-C", "Hostel-A room 202 socket loose"),
            (t_sc, "Campus-Common", "H-A corridor light off"),
            (t_sc, "Central-Mess", "Hostel-B lift stuck with no food"),
        ]
        for tok, sel, txt in spoof_cases:
            r = c.post("/api/v1/tickets/text", headers=_hdr(tok), json={"complaint_text": txt, "hostel_block": sel})
            assert r.status_code == 403, f"Spoof not blocked ({sel} | {txt}): {r.status_code} {r.text}"
            ok("block_lock")

        # Genuine life-safety cross-block emergency -> Campus-Common Admin critical escalation!
        r_em = c.post("/api/v1/tickets/text", headers=_hdr(t_sa), json={"complaint_text": "Fire and live sparking short circuit in Hostel-C corridor!", "hostel_block": "Hostel-A"})
        assert r_em.status_code == 201 and r_em.json()["assigned_scope"] == "Campus-Common" and r_em.json()["urgency"] == "critical" and r_em.json()["escalated"] is True
        em_id = r_em.json()["ticket_id"]
        ok("block_lock")

        # Same-block mention -> 201
        r_same = c.post("/api/v1/tickets/text", headers=_hdr(t_sc), json={"complaint_text": "Neighbor in Hostel-C room 301 has flickering light", "hostel_block": "Hostel-C"})
        assert r_same.status_code == 201 and r_same.json()["assigned_scope"] == "Hostel-C"
        ok("block_lock")

        # Staff cannot file student tickets -> 403
        for staff_tok in (t_wa, t_wb, t_wc, t_wm, t_adm):
            assert c.post("/api/v1/tickets/text", headers=_hdr(staff_tok), json={"complaint_text": "Test", "hostel_block": "Hostel-A"}).status_code == 403
            ok("block_lock")

        # ------------------------------------------------------------------
        # 5. CATEGORY C: SMART ROUTING (MESS, COMMON, TRANSPORT, HOSTEL WI-FI)
        # ------------------------------------------------------------------
        mess_tickets: dict[str, str] = {}
        for own_blk, tok in stu_map:
            for txt in (
                "Stale dal and cold chapatis served at dinner",
                "Cockroach spotted near dining plate counter",
                "Sick tray dinner needed for fever patient",
            ):
                r = c.post("/api/v1/tickets/text", headers=_hdr(tok), json={"complaint_text": txt, "hostel_block": own_blk})
                assert r.status_code == 201 and r.json()["assigned_scope"] == "Central-Mess", f"{own_blk}: {r.text}"
                mess_tickets[own_blk] = r.json()["ticket_id"]
                ok("smart_routing")

            # RO water stays in own hostel
            r_ro = c.post("/api/v1/tickets/text", headers=_hdr(tok), json={"complaint_text": f"RO water purifier broken on floor 2 of {own_blk}", "hostel_block": own_blk})
            assert r_ro.status_code == 201 and r_ro.json()["assigned_scope"] == own_blk
            ok("smart_routing")

            # Hostel Wi-Fi stays in own hostel
            r_wf = c.post("/api/v1/tickets/text", headers=_hdr(tok), json={"complaint_text": f"{own_blk} 3rd floor Wi-Fi access point dead", "hostel_block": own_blk})
            assert r_wf.status_code == 201 and r_wf.json()["assigned_scope"] == own_blk
            ok("smart_routing")

            # Shared Campus-Common (Transport / Library / Academic / Lab / Gate) -> Campus-Common (Admin)
            for common_txt in (
                "Shuttle bus #4 skipped Main Gate pickup",
                "Central Library 2nd floor Wi-Fi dead",
                "Academic Block 2 projector flickering",
                "Computer Lab 302 Ethernet link down",
            ):
                rc = c.post("/api/v1/tickets/text", headers=_hdr(tok), json={"complaint_text": common_txt, "hostel_block": own_blk})
                assert rc.status_code == 201 and rc.json()["assigned_scope"] == "Campus-Common", f"{common_txt}: {rc.text}"
                ok("smart_routing")

        common_tkt = c.post("/api/v1/tickets/text", headers=_hdr(t_sa), json={"complaint_text": "Main gate parking barrier arm stuck", "hostel_block": "Campus-Common"})
        assert common_tkt.status_code == 201 and common_tkt.json()["assigned_scope"] == "Campus-Common"
        common_id = common_tkt.json()["ticket_id"]
        ok("smart_routing")

        # ------------------------------------------------------------------
        # 6. CATEGORY D: FULL CROSS-ROLE RBAC MATRIX (ALL 5 SCOPES x ALL ROLES)
        # ------------------------------------------------------------------
        scope_tickets = {
            "Hostel-A": (own_tickets["Hostel-A"], t_sa, t_wa),
            "Hostel-B": (own_tickets["Hostel-B"], t_sb, t_wb),
            "Hostel-C": (own_tickets["Hostel-C"], t_sc, t_wc),
            "Central-Mess": (mess_tickets["Hostel-A"], t_sa, t_wm),
            "Campus-Common": (common_id, t_sa, t_adm),
        }
        all_principals = [
            ("student.a", t_sa), ("student.a2", t_sa2), ("student.b", t_sb), ("student.c", t_sc),
            ("warden.a", t_wa), ("warden.b", t_wb), ("warden.c", t_wc), ("warden.mess", t_wm), ("admin", t_adm),
        ]
        for scope_name, (tid, owner_tok, scope_staff_tok) in scope_tickets.items():
            for pname, ptok in all_principals:
                allowed = ptok in (owner_tok, scope_staff_tok, t_adm)
                exp = 200 if allowed else 403
                rg = c.get(f"/api/v1/tickets/{tid}", headers=_hdr(ptok))
                assert rg.status_code == exp, f"GET {scope_name} by {pname}: got {rg.status_code}, exp {exp}"
                ok("rbac_matrix")
                rcm = c.post(f"/api/v1/tickets/{tid}/comments", headers=_hdr(ptok), json={"comment": f"Check by {pname}"})
                assert rcm.status_code == exp, f"COMMENT {scope_name} by {pname}: got {rcm.status_code}, exp {exp}"
                ok("rbac_matrix")

        # Internal staff comment MUST be stripped from student /events & visible to warden /events!
        tid_a = own_tickets["Hostel-A"]
        assert c.post(f"/api/v1/tickets/{tid_a}/comments", headers=_hdr(t_wa), json={"comment": "SECRET_INTERNAL_WARDEN_NOTE", "is_internal": True}).status_code == 200
        ok("rbac_matrix")
        stu_view = c.get(f"/api/v1/tickets/{tid_a}/events", headers=_hdr(t_sa))
        assert stu_view.status_code == 200 and "SECRET_INTERNAL_WARDEN_NOTE" not in stu_view.text
        ok("rbac_matrix")
        wa_view = c.get(f"/api/v1/tickets/{tid_a}/events", headers=_hdr(t_wa))
        assert wa_view.status_code == 200 and "SECRET_INTERNAL_WARDEN_NOTE" in wa_view.text
        ok("rbac_matrix")

        # List scoping invariant for all 4 wardens
        for wtok, wscope in ((t_wa, "Hostel-A"), (t_wb, "Hostel-B"), (t_wc, "Hostel-C"), (t_wm, "Central-Mess")):
            wl = c.get("/api/v1/tickets", headers=_hdr(wtok)).json()
            rows = wl["tickets"] if isinstance(wl, dict) and "tickets" in wl else wl
            assert all(t["assigned_scope"] == wscope for t in rows), f"Scope leak for {wscope}"
            ok("rbac_matrix")

        # Admin-only routes rejected for students & wardens -> 403
        for non_adm in (t_sa, t_sb, t_sc, t_wa, t_wb, t_wc, t_wm):
            for method, path, body in (
                ("GET", "/api/v1/admin/audit-events", None),
                ("POST", "/api/v1/circulars", {"id": "X-1", "title": "Bad", "department": "D", "content": "Bad content here"}),
                ("POST", "/api/v1/m3/ingest", {"chunk_size": 400, "chunk_overlap": 60}),
                ("GET", "/api/v1/m2/metrics", None),
                ("GET", "/api/v1/m4/eval", None),
            ):
                rr = c.request(method, path, headers=_hdr(non_adm), json=body)
                assert rr.status_code == 403, f"Expected 403 on {path} got {rr.status_code}"
                ok("rbac_matrix")

        # Decoder reply drafting staff-only (student=403, warden/admin=200)
        for tok in (t_sa, t_sb, t_sc):
            assert c.post("/api/v1/m2/decoder/generate", headers=_hdr(tok), json={"prompt": "water_supply :"}).status_code == 403
            ok("rbac_matrix")
        for tok in (t_wa, t_wb, t_wc, t_wm, t_adm):
            assert c.post("/api/v1/m2/decoder/generate", headers=_hdr(tok), json={"prompt": "water_supply :", "max_new_tokens": 12}).status_code == 200
            ok("rbac_matrix")

        # ------------------------------------------------------------------
        # 7. CATEGORY E: STATE MACHINE, TERMINAL GUARDS & METRIC INVARIANTS
        # ------------------------------------------------------------------
        sm = c.post("/api/v1/tickets/text", headers=_hdr(t_sa), json={"complaint_text": "Loose switchboard Hostel-A room 111", "hostel_block": "Hostel-A"}).json()["ticket_id"]
        assert c.post(f"/api/v1/tickets/{sm}/confirm", headers=_hdr(t_sa), json={"rating": 5}).status_code == 409; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/cancel", headers=_hdr(t_sb)).status_code == 403; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/assign", headers=_hdr(t_wa), json={"assigned_technician": "Electrician A"}).status_code == 200; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/resolve", headers=_hdr(t_wa), json={"resolution_note": "ok"}).status_code == 422; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/transfer", headers=_hdr(t_wa), json={"target_scope": "Campus-Common", "reason": "no"}).status_code == 422; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/resolve", headers=_hdr(t_wa), json={"resolution_note": "Replaced switchboard faceplate and checked earthing."}).status_code == 200; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/cancel", headers=_hdr(t_sa)).status_code == 409; ok("state_machine")
        for i in range(4):
            rr = c.post(f"/api/v1/tickets/{sm}/reopen", headers=_hdr(t_sa), json={"reason": f"Loose contact observed retry {i+1}"})
            assert rr.status_code == 200
            if i == 3:
                assert rr.json()["escalated"] is True
            ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/resolve", headers=_hdr(t_wa), json={"resolution_note": "Installed new modular board and load tested 100%."}).status_code == 200; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/confirm", headers=_hdr(t_sa), json={"rating": 0}).status_code == 422; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/confirm", headers=_hdr(t_sa), json={"rating": 6}).status_code == 422; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/confirm", headers=_hdr(t_sa), json={"rating": 5, "feedback": "Works well now"}).status_code == 200; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/confirm", headers=_hdr(t_sa), json={"rating": 4}).status_code == 409; ok("state_machine")
        assert c.post(f"/api/v1/tickets/{sm}/assign", headers=_hdr(t_wa), json={"assigned_technician": "Electrician B"}).status_code == 409; ok("state_machine")

        # Cancel open ticket -> cancelled
        cn = c.post("/api/v1/tickets/text", headers=_hdr(t_sa), json={"complaint_text": "Squeaking chair Hostel-A room 111", "hostel_block": "Hostel-A"}).json()["ticket_id"]
        rcn = c.post(f"/api/v1/tickets/{cn}/cancel", headers=_hdr(t_sa), json={"reason": "Chair fixed by roommate"})
        assert rcn.status_code == 200 and rcn.json()["status"] == "cancelled" and rcn.json()["is_overdue"] is False
        ok("state_machine")

        # Dashboard invariants (real MongoDB!)
        adm_sum = c.get("/api/v1/dashboard/summary", headers=_hdr(t_adm)).json()
        assert adm_sum["kpis"]["total_admins"] == 1 and adm_sum["kpis"]["total_wardens"] == 4 and adm_sum["kpis"]["total_operators"] == 0
        assert sum(b["total"] for b in adm_sum["block_health"]) == adm_sum["kpis"]["total_complaints"]
        ok("state_machine"); ok("state_machine")

        # ------------------------------------------------------------------
        # 8. CATEGORY F: UPLOADS & PATH TRAVERSAL SAFETY
        # ------------------------------------------------------------------
        for bad_fn in ("evil.exe", "shell.php", "xss.svg", "page.html"):
            assert c.post("/api/v1/tickets/image", headers=_hdr(t_sa), data={"hostel_block": "Hostel-A"}, files={"file": (bad_fn, b"bad", "application/octet-stream")}).status_code == 415
            ok("uploads_and_health")
        r_img = c.post("/api/v1/tickets/image", headers=_hdr(t_sa), data={"hostel_block": "Hostel-A", "description_hint": "Cracked Hostel-A switch"}, files={"file": ("../../etc/passwd.webp", webp, "image/webp")})
        assert r_img.status_code == 201 and ".." not in (r_img.json()["attachment_relpath"] or "")
        img_id = r_img.json()["ticket_id"]
        ra_ok = c.get(f"/api/v1/tickets/{img_id}/attachment", headers=_hdr(t_sa))
        assert ra_ok.status_code == 200 and ra_ok.headers.get("x-content-type-options") == "nosniff"
        assert c.get(f"/api/v1/tickets/{img_id}/attachment", headers=_hdr(t_wa)).status_code == 200
        assert c.get(f"/api/v1/tickets/{img_id}/attachment", headers=_hdr(t_sc)).status_code == 403
        assert c.get(f"/api/v1/tickets/{img_id}/attachment", headers=_hdr(t_wb)).status_code == 403
        ok("uploads_and_health"); ok("uploads_and_health"); ok("uploads_and_health"); ok("uploads_and_health")

        # ------------------------------------------------------------------
        # 9. CATEGORY G: ALL AI MODELS, OLLAMA qwen2.5:1.5b, RAG CHUNKS & M1 SCHEMAS
        # ------------------------------------------------------------------
        m1_t = c.post("/api/v1/m1/text", headers=_hdr(t_sa), json={"question": "What are hostel curfew timings?"})
        assert m1_t.status_code == 200 and {"answer", "source"} <= set(m1_t.json().keys()); ok("ai_models_ollama")
        m1_a = c.post("/api/v1/m1/audio", headers=_hdr(t_sa), data={"hostel_block": "Hostel-A", "transcript_hint": "Mess dinner rice stale today"}, files={"file": ("m.wav", wav, "audio/wav")})
        assert m1_a.status_code == 200 and {"transcript", "category", "urgency", "ticket"} <= set(m1_a.json().keys()); ok("ai_models_ollama")
        m1_v = c.post("/api/v1/m1/video", headers=_hdr(t_sa), files={"file": ("rules.mp4", mp4, "video/mp4")})
        assert m1_v.status_code == 200 and "summary" in m1_v.json() and len(m1_v.json()["mcqs"]) >= 1; ok("ai_models_ollama")
        m1_i = c.post("/api/v1/m1/image", headers=_hdr(t_sa), data={"hostel_block": "Hostel-A", "description_hint": "Fan broken"}, files={"file": ("f.webp", webp, "image/webp")})
        assert m1_i.status_code == 200 and {"issue_type", "location_hint", "severity"} <= set(m1_i.json().keys()); ok("ai_models_ollama")
        assert c.post("/api/v1/m1/text", headers=_hdr(t_sa), json={"question": "x"}).status_code == 422; ok("ai_models_ollama")

        # M2 Encoder, MLM multi-[MASK], Decoder (3 presets), Seq2Seq
        for q in ("RO water purifier leaking", "Stale dal in Central Mess", "Wooden door lock cylinder jammed"):
            rc = c.post("/api/v1/m2/encoder/predict", headers=_hdr(t_sa), json={"text": q})
            assert rc.status_code == 200 and "category" in rc.json()
            ok("ai_models_ollama")
        rmlm1 = c.post("/api/v1/m2/encoder/fill-mask", headers=_hdr(t_sa), json={"masked_text": "The hostel [MASK] curfew starts at 10:30 pm.", "top_k": 3})
        rmlm2 = c.post("/api/v1/m2/encoder/fill-mask", headers=_hdr(t_sa), json={"masked_text": "Stale [MASK] and cold chapatis served in central [MASK] dinner.", "top_k": 3})
        assert rmlm1.status_code == 200 and len(rmlm1.json()["predictions"]) == 1; ok("ai_models_ollama")
        assert rmlm2.status_code == 200 and len(rmlm2.json()["predictions"]) == 2 and "[mask]" not in rmlm2.json()["filled_text"]; ok("ai_models_ollama")
        for temp, tk, tp in ((0.2, 5, 0.5), (0.7, 15, 0.9), (1.15, 35, 0.95)):
            rd = c.post("/api/v1/m2/decoder/generate", headers=_hdr(t_wa), json={"prompt": "water_supply :", "temperature": temp, "top_k": tk, "top_p": tp})
            assert rd.status_code == 200 and rd.json()["sampling_config"]["temperature"] == temp
            ok("ai_models_ollama")
        rseq = c.post("/api/v1/m2/seq2seq/summarize", headers=_hdr(t_sa), json={"complaint_text": "Main washroom riser pipe burst flooding Hostel A corridor"})
        assert rseq.status_code == 200 and len(rseq.json()["summary"]) > 0; ok("ai_models_ollama")

        # M3 RAG top-5 chunks + sources + abstention
        rq = c.post("/api/v1/m3/query", headers=_hdr(t_sa), json={"question": "What is the weekday hostel curfew time?", "k": 5})
        assert rq.status_code == 200 and len(rq.json()["retrieved_chunks"]) == 5 and len(rq.json()["sources"]) >= 1; ok("ai_models_ollama")
        ra_abs = c.post("/api/v1/m3/query", headers=_hdr(t_sa), json={"question": "What is bitcoin price today and IPL live score?", "k": 5})
        assert ra_abs.status_code == 200 and ra_abs.json()["abstained"] is True; ok("ai_models_ollama")

        # M4 LIVE Ollama qwen2.5:1.5b status, route, rule-awareness & compare!
        rm4s = c.get("/api/v1/m4/status", headers=_hdr(t_sa))
        assert rm4s.status_code == 200 and rm4s.json()["ollama_reachable"] is True and rm4s.json()["offline_capable"] is True; ok("ai_models_ollama")
        rm4r = c.post("/api/v1/m4/route", headers=_hdr(t_sa), json={"text": "Can I stay out until 1 AM on Tuesday?", "use_ollama": True})
        assert rm4r.status_code == 200 and "rule_awareness_feedback" in rm4r.json() and "ollama" in rm4r.json().get("model_used", ""); ok("ai_models_ollama")
        rm4c = c.post("/api/v1/m4/compare", headers=_hdr(t_sa), json={"text": "Stale food in Central Mess"})
        assert rm4c.status_code == 200 and "base" in rm4c.json() and "finetuned" in rm4c.json(); ok("ai_models_ollama")

        # Keep reference to emergency ticket
        assert c.get(f"/api/v1/tickets/{em_id}", headers=_hdr(t_adm)).status_code == 200; ok("rbac_matrix")

    total = sum(counts.values())
    print("\n=== LIVE 300+ VERIFICATION SUMMARY ===")
    for k, v in counts.items():
        print(f"  {k:<20} : {v} PASS")
    print(f"  {'TOTAL ASSERTIONS':<20} : {total} PASS")
    print(f"  M2 MLM Sample        : '{rmlm2.json()['filled_text']}'")
    print(f"  M2 Seq2Seq Sample    : '{rseq.json()['summary']}'")
    print(f"  M3 RAG Provider      : {rq.json().get('provider')} | chunks={len(rq.json()['retrieved_chunks'])} | sources={rq.json()['sources']}")
    print(f"  M4 Ollama Model      : {rm4r.json().get('model_used')} | latency={rm4r.json().get('latency_ms')} ms")
    assert total >= 250, f"Expected >= 250 checks, got {total}"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://127.0.0.1")
    args = p.parse_args()
    run_suite(args.base_url)
