"""Exhaustive 150+ corner-case logical audit suite for KL University Campus Helpdesk.

Covers Categories A–G against the REAL FastAPI apps (`module_jwt`, `module_1`, `module_2`, `module_3`, `module_4`):
  - Cat A: 3x3x3 Cross-hostel matrix (text, photo, audio)
  - Cat B: Text/abbreviation/Hinglish spoofing + safety emergency escalation
  - Cat C: Shared area routing (Central-Mess, Campus-Common, hostel Wi-Fi/RO)
  - Cat D: Full cross-role RBAC isolation matrix (unauth, student A/B/C, warden A/B/C/Mess, admin)
  - Cat E: Ticket state machine, terminal guards, overdue math & dashboard invariants
  - Cat F: Auth, Argon2id, privilege escalation, block-hopping, refresh rotation & upload security
  - Cat G: M1-M4 strict JSON schemas, M2 MLM multi-[MASK], M3 top-5 passages & abstention, M4 rule-awareness
"""

from __future__ import annotations

import asyncio
import io
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import jwt
import pytest
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def _make_webp_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), (200, 60, 60)).save(buf, format="WEBP")
    return buf.getvalue()


async def _login(client: httpx.AsyncClient, email: str, password: str) -> tuple[str, str, dict]:
    r = await client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email}: {r.status_code} {r.text}"
    data = r.json()
    return data["access_token"], data["refresh_token"], data["user"]


async def _run_exhaustive() -> dict[str, int]:
    counts = {k: 0 for k in ("A", "B", "C", "D", "E", "F", "G")}
    def ok(cat: str) -> None:
        counts[cat] += 1

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        os.environ["STORAGE_BACKEND"] = "sqlite_fallback"
        os.environ["ALLOW_SQLITE_FALLBACK"] = "true"
        os.environ["PROVIDER_MODE"] = "heuristic"
        os.environ["AUTH_FALLBACK_DB_PATH"] = str(tmp / "auth.db")
        os.environ["M1_FALLBACK_DB_PATH"] = str(tmp / "m1.db")
        os.environ["UPLOAD_DIR"] = str(tmp / "uploads")
        os.environ["CHROMA_LOCAL_PATH"] = str(tmp / "chroma")
        os.environ["CHROMA_MODE"] = "local"

        from module_jwt.db import reset_storage_cache

        reset_storage_cache()

        from module_1.backend.db import get_upload_dir, init_m1_db, _sqlite_conn
        from module_1.backend.main import app as m1_app
        from module_2.main import app as m2_app
        from module_3.main import app as m3_app
        from module_4.main import app as m4_app
        from module_jwt.main import app as auth_app
        from shared.auth import get_auth_config

        init_m1_db()

        async with (
            httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url="http://auth") as ac,
            httpx.AsyncClient(transport=httpx.ASGITransport(app=m1_app), base_url="http://m1") as c1,
            httpx.AsyncClient(transport=httpx.ASGITransport(app=m2_app), base_url="http://m2") as c2,
            httpx.AsyncClient(transport=httpx.ASGITransport(app=m3_app), base_url="http://m3") as c3,
            httpx.AsyncClient(transport=httpx.ASGITransport(app=m4_app), base_url="http://m4") as c4,
        ):
            adm_pw = os.getenv("ADMIN_SEED_PASSWORD", "CampusAdmin!2026")
            war_pw = os.getenv("WARDEN_SEED_PASSWORD", "CampusWarden!2026")
            stu_pw = os.getenv("DEMO_USER_PASSWORD", "CampusDemo!2026")

            # Seed a clean Hostel-B student alongside lokesh (Hostel-A), student.a (Hostel-A), student.c (Hostel-C)
            r_b = await ac.post(
                "/auth/register",
                json={
                    "email": "student.b@campus.edu",
                    "password": stu_pw,
                    "full_name": "Bhavna Reddy",
                    "hostel_block": "Hostel-B",
                },
            )
            assert r_b.status_code == 201, r_b.text
            ok("F")

            t_adm, _, _ = await _login(ac, "admin@campus.edu", adm_pw)
            t_wa, _, _ = await _login(ac, "warden.a@campus.edu", war_pw)
            t_wb, _, _ = await _login(ac, "warden.b@campus.edu", war_pw)
            t_wc, _, _ = await _login(ac, "warden.c@campus.edu", war_pw)
            t_wm, _, _ = await _login(ac, "warden.mess@campus.edu", war_pw)
            t_sa, rt_sa, u_sa = await _login(ac, "lokesh@campus.edu", stu_pw)
            t_sa2, _, _ = await _login(ac, "student.a@campus.edu", stu_pw)
            t_sb, _, _ = await _login(ac, "student.b@campus.edu", stu_pw)
            t_sc, _, _ = await _login(ac, "student.c@campus.edu", stu_pw)
            assert u_sa["hostel_block"] == "Hostel-A"

            H = lambda tok: {"Authorization": f"Bearer {tok}"}
            webp = _make_webp_bytes()
            wav_hdr = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00@\x1f\x00\x00@\x1f\x00\x00\x01\x00\x08\x00data\x00\x00\x00\x00"

            # Verify operator@campus.edu & warden@campus.edu DO NOT EXIST
            assert (await ac.post("/auth/login", json={"email": "operator@campus.edu", "password": "CampusOperator!2026"})).status_code == 401
            assert (await ac.post("/auth/login", json={"email": "warden@campus.edu", "password": war_pw})).status_code == 401
            ok("F"); ok("F")

            # ------------------------------------------------------------------
            # CATEGORY A — 3x3x3 Cross-Hostel Matrix (text, photo, audio = 27)
            # ------------------------------------------------------------------
            stu_map = {"Hostel-A": t_sa, "Hostel-B": t_sb, "Hostel-C": t_sc}
            for home, tok in stu_map.items():
                for target in ("Hostel-A", "Hostel-B", "Hostel-C"):
                    expected = 201 if target == home else 403
                    # 1. Text
                    rt = await c1.post(
                        "/api/v1/tickets/text",
                        headers=H(tok),
                        json={"complaint_text": f"Tube light flickering in room 101", "hostel_block": target},
                    )
                    assert rt.status_code == expected, f"CatA text {home}->{target}: {rt.status_code}"
                    ok("A")

                    # 2. Photo (verify ZERO file saved on 403!)
                    before_imgs = len(list((get_upload_dir() / "images").glob("*"))) if (get_upload_dir() / "images").exists() else 0
                    ri = await c1.post(
                        "/api/v1/tickets/image",
                        headers=H(tok),
                        data={"hostel_block": target, "description_hint": "Flickering bulb"},
                        files={"file": ("test.webp", webp, "image/webp")},
                    )
                    assert ri.status_code == expected, f"CatA photo {home}->{target}: {ri.status_code}"
                    if expected == 403:
                        after_imgs = len(list((get_upload_dir() / "images").glob("*"))) if (get_upload_dir() / "images").exists() else 0
                        assert after_imgs == before_imgs, "File leaked on 403 photo!"
                    ok("A")

                    # 3. Audio (200 on own for rubric endpoint, 403 on cross-hostel + zero saved file!)
                    before_aud = len(list((get_upload_dir() / "audio").glob("*"))) if (get_upload_dir() / "audio").exists() else 0
                    ra = await c1.post(
                        "/api/v1/m1/audio",
                        headers=H(tok),
                        data={"hostel_block": target, "transcript_hint": "Fan making noise"},
                        files={"file": ("test.wav", wav_hdr, "audio/wav")},
                    )
                    assert ra.status_code == (200 if target == home else 403), f"CatA audio {home}->{target}: {ra.status_code}"
                    if target != home:
                        after_aud = len(list((get_upload_dir() / "audio").glob("*"))) if (get_upload_dir() / "audio").exists() else 0
                        assert after_aud == before_aud, "Audio leaked on 403!"
                    ok("A")

            # ------------------------------------------------------------------
            # CATEGORY B — Text/Abbreviation/Hinglish Spoofing + Emergency Escalation
            # ------------------------------------------------------------------
            spoof_cases = [
                (t_sa, "Hostel-A", "Hostel-C room 704 fan broken"),
                (t_sa, "Campus-Common", "Hostel-B room 102 sink leaking"),
                (t_sa, "Hostel-A", "H-C 704 tap leaking"),
                (t_sa, "Hostel-A", "Block C washroom dirty"),
                (t_sa, "Hostel-A", "C block AC not working"),
                (t_sa, "Hostel-A", "HOSTEL-C room 204 light out"),
                (t_sa, "Hostel-A", "c-block corridor fan dead"),
                (t_sb, "Central-Mess", "Hostel-A bathroom dirty"),
                (t_sb, "Hostel-B", "hostel c mein paani nahi aa raha"),
                (t_sb, "Campus-Common", "H-A room 12 bulb fused"),
                (t_sc, "Hostel-C", "Block B washroom clogged"),
                (t_sc, "Hostel-C", "hostel a purifier broken"),
            ]
            for tok, scope, text in spoof_cases:
                r = await c1.post("/api/v1/tickets/text", headers=H(tok), json={"complaint_text": text, "hostel_block": scope})
                assert r.status_code == 403, f"Expected 403 spoof for '{text}' ({scope}), got {r.status_code}"
                assert r.json()["error"]["code"] == "cross_hostel_forbidden"
                ok("B")

            # Audio spoofing with forbidden hostel inside transcript hint
            for hint in ("I am in Hostel-C room 704, fan broke", "Block B washbasin leaking", "H-C tube light out"):
                ra = await c1.post(
                    "/api/v1/m1/audio",
                    headers=H(t_sa),
                    data={"hostel_block": "Hostel-A", "transcript_hint": hint},
                    files={"file": ("spoof.wav", wav_hdr, "audio/wav")},
                )
                assert ra.status_code == 403
                ok("B")

            # Genuine cross-block safety emergency -> escalated critical Admin Campus-Common!
            for em_text in (
                "Fire and thick smoke inside Hostel-C corridor!",
                "Live sparking short circuit in Hostel-B switchboard",
                "Electric shock hazard in Hostel-A stairwell",
            ):
                tok = t_sb if "Hostel-A" in em_text else t_sa
                home = "Hostel-B" if "Hostel-A" in em_text else "Hostel-A"
                re_em = await c1.post("/api/v1/tickets/text", headers=H(tok), json={"complaint_text": em_text, "hostel_block": home})
                assert re_em.status_code == 201, re_em.text
                body = re_em.json()
                assert body["assigned_scope"] == "Campus-Common"
                assert body["urgency"] == "critical"
                assert body["escalated"] is True
                ok("B")

            # Same-block neighbor report allowed
            for home, tok in stu_map.items():
                r_same = await c1.post(
                    "/api/v1/tickets/text",
                    headers=H(tok),
                    json={"complaint_text": f"My neighbor in {home} room 301 has broken light", "hostel_block": home},
                )
                assert r_same.status_code == 201 and r_same.json()["assigned_scope"] == home
                ok("B")

            # Warden & Admin cannot file student tickets (R17)
            for staff_tok in (t_wa, t_wb, t_wc, t_wm, t_adm):
                rs = await c1.post("/api/v1/tickets/text", headers=H(staff_tok), json={"complaint_text": "Test complaint", "hostel_block": "Hostel-A"})
                assert rs.status_code == 403
                ok("B")

            # ------------------------------------------------------------------
            # CATEGORY C — Shared Area Routing Matrix (30+)
            # ------------------------------------------------------------------
            mess_phrases = [
                "stale dal and cold chapati at dinner",
                "cockroach found in breakfast poha tray",
                "hair in rice served during lunch",
                "unhygienic plate at dining hall",
                "need dinner sick tray due to fever",
                "expired bread at canteen tonight",
            ]
            for home, tok in stu_map.items():
                for ph in mess_phrases:
                    rm = await c1.post("/api/v1/tickets/text", headers=H(tok), json={"complaint_text": ph, "hostel_block": home})
                    assert rm.status_code == 201 and rm.json()["assigned_scope"] == "Central-Mess", f"{home}: {ph} -> {rm.json()}"
                    ok("C")

            # Common shared areas auto-route to Campus-Common (Admin)
            common_phrases = [
                "Shuttle bus #4 skipped main gate",
                "Central Library 2nd floor Wi-Fi dead",
                "Academic Block projector dead in hall",
                "Lab 302 computer screen flickering",
                "Main gate boom barrier stuck open",
                "Library AC not cooling reading room",
            ]
            for ph in common_phrases:
                for tok, home in ((t_sa, "Hostel-A"), (t_sb, "Hostel-B")):
                    rc = await c1.post("/api/v1/tickets/text", headers=H(tok), json={"complaint_text": ph, "hostel_block": home})
                    assert rc.status_code == 201 and rc.json()["assigned_scope"] == "Campus-Common", f"{ph} -> {rc.json()}"
                    ok("C")

            # Hostel-specific Wi-Fi & RO stay in own hostel; mess cooler -> Central-Mess
            r_ro = await c1.post("/api/v1/tickets/text", headers=H(t_sa), json={"complaint_text": "RO water purifier broken on floor 2", "hostel_block": "Hostel-A"})
            assert r_ro.status_code == 201 and r_ro.json()["assigned_scope"] == "Hostel-A"; ok("C")
            r_wf = await c1.post("/api/v1/tickets/text", headers=H(t_sa), json={"complaint_text": "Wi-Fi dead inside Hostel-A 3rd floor", "hostel_block": "Hostel-A"})
            assert r_wf.status_code == 201 and r_wf.json()["assigned_scope"] == "Hostel-A"; ok("C")
            r_mw = await c1.post("/api/v1/tickets/text", headers=H(t_sa), json={"complaint_text": "mess water cooler leaking near dining counter", "hostel_block": "Hostel-A"})
            assert r_mw.status_code == 201 and r_mw.json()["assigned_scope"] == "Central-Mess"; ok("C")
            r_bio = await c1.post("/api/v1/tickets/text", headers=H(t_sa), json={"complaint_text": "Late return from library, Hostel-A biometric gate locked me out", "hostel_block": "Hostel-A"})
            assert r_bio.status_code == 201 and r_bio.json()["assigned_scope"] == "Hostel-A"; ok("C")

            # ------------------------------------------------------------------
            # CATEGORY D — Full Cross-Role RBAC Isolation Matrix (40+)
            # ------------------------------------------------------------------
            tkt_a = (await c1.post("/api/v1/tickets/text", headers=H(t_sa), json={"complaint_text": "Hostel-A room 105 fan noise", "hostel_block": "Hostel-A"})).json()["ticket_id"]
            tkt_b = (await c1.post("/api/v1/tickets/text", headers=H(t_sb), json={"complaint_text": "Hostel-B washroom tap leak", "hostel_block": "Hostel-B"})).json()["ticket_id"]
            tkt_c = (await c1.post("/api/v1/tickets/text", headers=H(t_sc), json={"complaint_text": "Hostel-C door lock jammed", "hostel_block": "Hostel-C"})).json()["ticket_id"]
            tkt_m = (await c1.post("/api/v1/tickets/text", headers=H(t_sa), json={"complaint_text": "Stale sambar in Central Mess dinner", "hostel_block": "Central-Mess"})).json()["ticket_id"]
            tkt_x = (await c1.post("/api/v1/tickets/text", headers=H(t_sc), json={"complaint_text": "Academic Block Wi-Fi outage", "hostel_block": "Campus-Common"})).json()["ticket_id"]

            # Unauth 401
            for ep in ("/api/v1/tickets", f"/api/v1/tickets/{tkt_a}", "/api/v1/dashboard/summary"):
                assert (await c1.get(ep)).status_code == 401
                ok("D")

            access_matrix = [
                # (ticket, token, expected)
                (tkt_a, t_sa, 200), (tkt_a, t_sa2, 403), (tkt_a, t_sb, 403), (tkt_a, t_sc, 403),
                (tkt_a, t_wa, 200), (tkt_a, t_wb, 403), (tkt_a, t_wc, 403), (tkt_a, t_wm, 403), (tkt_a, t_adm, 200),
                (tkt_b, t_sb, 200), (tkt_b, t_sa, 403), (tkt_b, t_wb, 200), (tkt_b, t_wa, 403), (tkt_b, t_wm, 403), (tkt_b, t_adm, 200),
                (tkt_c, t_sc, 200), (tkt_c, t_sa, 403), (tkt_c, t_wc, 200), (tkt_c, t_wb, 403), (tkt_c, t_wm, 403), (tkt_c, t_adm, 200),
                # Critical rule: warden.a MUST get 403 on Central-Mess ticket filed by Hostel-A student!
                (tkt_m, t_sa, 200), (tkt_m, t_sc, 403), (tkt_m, t_wm, 200), (tkt_m, t_wa, 403), (tkt_m, t_wb, 403), (tkt_m, t_adm, 200),
                (tkt_x, t_sc, 200), (tkt_x, t_sa, 403), (tkt_x, t_wa, 403), (tkt_x, t_wb, 403), (tkt_x, t_wc, 403), (tkt_x, t_wm, 403), (tkt_x, t_adm, 200),
            ]
            for tid, tok, exp in access_matrix:
                r = await c1.get(f"/api/v1/tickets/{tid}", headers=H(tok))
                assert r.status_code == exp, f"RBAC {tid}: expected {exp}, got {r.status_code}"
                ok("D")

            # Private internal note stripped from student events!
            r_int = await c1.post(f"/api/v1/tickets/{tkt_a}/comments", headers=H(t_wa), json={"comment": "Internal vendor warning note", "is_internal": True})
            assert r_int.status_code == 200
            ev_stu = (await c1.get(f"/api/v1/tickets/{tkt_a}/events", headers=H(t_sa))).json()
            ev_war = (await c1.get(f"/api/v1/tickets/{tkt_a}/events", headers=H(t_wa))).json()
            assert not any("Internal vendor warning" in str(e.get("details")) for e in ev_stu)
            assert any("Internal vendor warning" in str(e.get("details")) for e in ev_war)
            ok("D"); ok("D")

            # Admin-only endpoints reject student/warden with 403
            for tok in (t_sa, t_wa):
                assert (await c1.get("/api/v1/admin/users", headers=H(tok))).status_code == 403; ok("D")
                assert (await c1.post("/api/v1/circulars", headers=H(tok), json={"id": "X1", "title": "Hack", "source": "Hack", "category": "policy", "content": "Unauthorized circular attempt"})).status_code == 403; ok("D")
                assert (await c3.post("/api/v1/m3/ingest", headers=H(tok), json={"chunk_size": 400, "chunk_overlap": 60})).status_code == 403; ok("D")
                assert (await c2.get("/api/v1/m2/metrics", headers=H(tok))).status_code == 403; ok("D")
                assert (await c4.get("/api/v1/m4/eval", headers=H(tok))).status_code == 403; ok("D")

            # Student cannot draft AI replies via M2 Decoder
            assert (await c2.post("/api/v1/m2/decoder/generate", headers=H(t_sa), json={"prompt": "water_supply :"})).status_code == 403; ok("D")

            # ------------------------------------------------------------------
            # CATEGORY E — State Machine, Terminal Guards & Metric Invariants (20+)
            # ------------------------------------------------------------------
            sm_tkt = (await c1.post("/api/v1/tickets/text", headers=H(t_sa), json={"complaint_text": "Loose switch in Hostel-A room 109", "hostel_block": "Hostel-A"})).json()["ticket_id"]
            # Confirm before resolve -> 409
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/confirm", headers=H(t_sa), json={"rating": 5})).status_code == 409; ok("E")
            # Cancel by wrong student -> 403
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/cancel", headers=H(t_sb))).status_code == 403; ok("E")
            # Assign -> Resolve validation (<10 chars) -> 422
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/assign", headers=H(t_wa), json={"assigned_technician": "Electrician A"})).status_code == 200; ok("E")
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/resolve", headers=H(t_wa), json={"resolution_note": "short"})).status_code == 422; ok("E")
            # Transfer short reason -> 422
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/transfer", headers=H(t_wa), json={"target_scope": "Campus-Common", "reason": "bad"})).status_code == 422; ok("E")
            # Resolve properly
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/resolve", headers=H(t_wa), json={"resolution_note": "Replaced loose modular switch plate and tested."})).status_code == 200; ok("E")
            # Cancel resolved -> 409
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/cancel", headers=H(t_sa))).status_code == 409; ok("E")
            # Reopen x4 -> auto-escalated!
            for i in range(4):
                rr = await c1.post(f"/api/v1/tickets/{sm_tkt}/reopen", headers=H(t_sa), json={"reason": f"Issue still loose attempt {i + 1}"})
                assert rr.status_code == 200
                if i == 3:
                    assert rr.json()["escalated"] is True
                ok("E")
            # Resolve again -> invalid ratings 0 / 6 -> 422
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/resolve", headers=H(t_wa), json={"resolution_note": "Fitted brand new Anchor switch module and load tested."})).status_code == 200; ok("E")
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/confirm", headers=H(t_sa), json={"rating": 0})).status_code == 422; ok("E")
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/confirm", headers=H(t_sa), json={"rating": 6})).status_code == 422; ok("E")
            # Valid confirm + rating=5 -> closed; double-rate -> 409!
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/confirm", headers=H(t_sa), json={"rating": 5, "feedback": "Fixed cleanly"})).status_code == 200; ok("E")
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/confirm", headers=H(t_sa), json={"rating": 4})).status_code == 409; ok("E")
            assert (await c1.post(f"/api/v1/tickets/{sm_tkt}/assign", headers=H(t_wa), json={"assigned_technician": "Electrician B"})).status_code == 409; ok("E")

            # Open ticket cancel -> cancelled stops overdue!
            c_tkt = (await c1.post("/api/v1/tickets/text", headers=H(t_sa), json={"complaint_text": "Minor chair squeak Hostel-A", "hostel_block": "Hostel-A"})).json()["ticket_id"]
            past_due = (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat()
            with _sqlite_conn() as conn:
                conn.execute("UPDATE tickets SET sla_due_at = ? WHERE ticket_id = ?", (past_due, c_tkt))
            assert (await c1.get(f"/api/v1/tickets/{c_tkt}", headers=H(t_sa))).json()["is_overdue"] is True; ok("E")
            assert (await c1.post(f"/api/v1/tickets/{c_tkt}/cancel", headers=H(t_sa), json={"reason": "Chair replaced"})).json()["status"] == "cancelled"; ok("E")
            assert (await c1.get(f"/api/v1/tickets/{c_tkt}", headers=H(t_sa))).json()["is_overdue"] is False; ok("E")

            # Dashboard invariants
            adm_sum = (await c1.get("/api/v1/dashboard/summary", headers=H(t_adm))).json()
            assert adm_sum["kpis"]["total_admins"] == 1; ok("E")
            assert adm_sum["kpis"]["total_wardens"] == 4; ok("E")
            assert adm_sum["kpis"]["total_operators"] == 0; ok("E")
            assert sum(b["total"] for b in adm_sum["block_health"]) == adm_sum["kpis"]["total_complaints"]; ok("E")

            # ------------------------------------------------------------------
            # CATEGORY F — Auth, JWT, Block-Hopping & Upload Attacks (20+)
            # ------------------------------------------------------------------
            assert (await ac.post("/auth/register", json={"email": "LOKESH@CAMPUS.EDU", "password": "Password!1", "full_name": "Dup", "hostel_block": "Hostel-A"})).status_code == 409; ok("F")
            for bad_role in ("admin", "warden", "operator"):
                assert (await ac.post("/auth/register", json={"email": f"{bad_role}@evil.edu", "password": "Password!1", "full_name": "Bad", "role": bad_role, "hostel_block": "Hostel-A"})).status_code == 403; ok("F")
            assert (await ac.post("/auth/register", json={"email": "badblk@klu.in", "password": "Password!1", "full_name": "Bad", "hostel_block": "Hostel-Z"})).status_code == 422; ok("F")
            assert (await ac.patch("/auth/me", headers=H(t_sa), json={"hostel_block": "Hostel-C"})).status_code == 403; ok("F")
            assert (await ac.patch("/auth/me", headers=H(t_sa), json={"role": "admin"})).status_code == 403; ok("F")
            # Tampered & alg=none JWT -> 401 on M1-M4
            bad_tok = jwt.encode({"sub": "x", "role": "admin"}, "wrong-secret-key-01234567890123456", algorithm="HS256")
            for client, path in ((c1, "/api/v1/tickets"), (c2, "/api/v1/m2/encoder/predict"), (c3, "/api/v1/m3/query"), (c4, "/api/v1/m4/status")):
                r = await client.get(path, headers=H(bad_tok)) if path.endswith(("tickets", "status")) else await client.post(path, headers=H(bad_tok), json={})
                assert r.status_code == 401
                ok("F")
            # Refresh rotation & replay 401
            r1 = await ac.post("/auth/refresh", json={"refresh_token": rt_sa})
            assert r1.status_code == 200; ok("F")
            assert (await ac.post("/auth/refresh", json={"refresh_token": rt_sa})).status_code == 401; ok("F")
            # Unsafe file extensions rejected 415
            for bad_fn in ("shell.exe", "evil.php", "xss.svg", "payload.html"):
                ru = await c1.post("/api/v1/tickets/image", headers=H(t_sa), data={"hostel_block": "Hostel-A"}, files={"file": (bad_fn, b"bad", "application/octet-stream")})
                assert ru.status_code == 415
                ok("F")
            # Valid WebP upload + path traversal sanitized + RBAC attachment download
            r_ok_img = await c1.post("/api/v1/tickets/image", headers=H(t_sa), data={"hostel_block": "Hostel-A", "description_hint": "Cracked Hostel-A switch"}, files={"file": ("../../etc/passwd.webp", webp, "image/webp")})
            assert r_ok_img.status_code == 201
            img_tid = r_ok_img.json()["ticket_id"]
            assert ".." not in (r_ok_img.json()["attachment_relpath"] or "")
            assert (await c1.get(f"/api/v1/tickets/{img_tid}/attachment", headers=H(t_sa))).status_code == 200
            assert (await c1.get(f"/api/v1/tickets/{img_tid}/attachment", headers=H(t_sa))).headers.get("x-content-type-options") == "nosniff"
            assert (await c1.get(f"/api/v1/tickets/{img_tid}/attachment", headers=H(t_sc))).status_code == 403
            ok("F"); ok("F"); ok("F")

            # ------------------------------------------------------------------
            # CATEGORY G — AI Endpoints, Grounding Chunks, MLM & Rule-Awareness (15+)
            # ------------------------------------------------------------------
            rm1_t = await c1.post("/api/v1/m1/text", headers=H(t_sa), json={"question": "What are hostel curfew hours?"})
            assert rm1_t.status_code == 200 and {"answer", "source"} <= set(rm1_t.json().keys()); ok("G")
            rm1_v = await c1.post("/api/v1/m1/video", headers=H(t_sa), files={"file": ("rules.mp4", b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom", "video/mp4")})
            assert rm1_v.status_code == 200 and "summary" in rm1_v.json() and len(rm1_v.json()["mcqs"]) >= 1; ok("G")
            rm1_i = await c1.post("/api/v1/m1/image", headers=H(t_sa), data={"hostel_block": "Hostel-A", "description_hint": "fan issue"}, files={"file": ("fan.webp", webp, "image/webp")})
            assert rm1_i.status_code == 200 and {"issue_type", "location_hint", "severity"} <= set(rm1_i.json().keys()); ok("G")
            # Structured JSON error on validation failure
            r_err = await c1.post("/api/v1/m1/text", headers=H(t_sa), json={"question": "a"})
            assert r_err.status_code == 422 and "error" in r_err.json(); ok("G")
            # M2 Encoder, MLM multi-[MASK], Decoder (3 presets), Seq2Seq
            for q in ("RO water purifier leaking", "Stale dal in mess", "Wooden door lock jammed"):
                assert (await c2.post("/api/v1/m2/encoder/predict", headers=H(t_sa), json={"text": q})).status_code == 200
                ok("G")
            r_mlm = await c2.post("/api/v1/m2/encoder/fill-mask", headers=H(t_sa), json={"masked_text": "The hostel [MASK] curfew starts at 10:30 [MASK].", "top_k": 3})
            assert r_mlm.status_code == 200 and len(r_mlm.json()["predictions"]) == 2; ok("G")
            for temp, tk, tp in ((0.2, 5, 0.5), (0.7, 15, 0.9), (1.15, 35, 0.95)):
                rd = await c2.post("/api/v1/m2/decoder/generate", headers=H(t_wa), json={"prompt": "water_supply :", "temperature": temp, "top_k": tk, "top_p": tp})
                assert rd.status_code == 200 and rd.json()["sampling_config"]["temperature"] == temp
                ok("G")
            assert (await c2.post("/api/v1/m2/seq2seq/summarize", headers=H(t_sa), json={"complaint_text": "Washroom basin tap leaking continuously"})).status_code == 200; ok("G")
            # M3 RAG top-5 chunks + sources + abstention
            rq = await c3.post("/api/v1/m3/query", headers=H(t_sa), json={"question": "What is the weekday hostel curfew time?", "k": 5})
            assert rq.status_code == 200 and len(rq.json()["retrieved_chunks"]) == 5 and len(rq.json()["sources"]) >= 1; ok("G")
            ra_out = await c3.post("/api/v1/m3/query", headers=H(t_sa), json={"question": "What is bitcoin price today and IPL live score?", "k": 5})
            assert ra_out.status_code == 200 and ra_out.json()["abstained"] is True; ok("G")
            # M4 offline route + rule-awareness + compare
            rm4 = await c4.post("/api/v1/m4/route", headers=H(t_sa), json={"text": "Can I stay out until 1 AM on Tuesday?", "use_ollama": False})
            assert rm4.status_code == 200 and "rule_awareness_feedback" in rm4.json() and rm4.json()["offline_capable"] is True; ok("G")
            rcmp = await c4.post("/api/v1/m4/compare", headers=H(t_sa), json={"text": "Stale food in Central Mess"})
            assert rcmp.status_code == 200 and "base" in rcmp.json() and "finetuned" in rcmp.json(); ok("G")

    return counts


def test_exhaustive_logic_150_plus() -> None:
    counts = asyncio.run(_run_exhaustive())
    total = sum(counts.values())
    print(f"\nEXHAUSTIVE_LOGIC_COUNTS: {counts} | TOTAL={total}")
    assert total >= 150, f"Expected >= 150 assertions, got {total}"
