"""Comprehensive verification suite for module_jwt + module_1 (KL University Campus Helpdesk).

Usage:
  pytest module_1/tests/verify_module1.py -v          # Isolated in-process ASGI suite
  python module_1/tests/verify_module1.py             # CLI in-process run
  python module_1/tests/verify_module1.py --live      # Run against live servers on :8000 and :8001
"""

from __future__ import annotations

import argparse
import asyncio
import io
import os
import sys
import tempfile
import uuid
import wave
from pathlib import Path

import httpx
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_1.backend.schemas import (
    AudioComplaintResponse,
    ImageComplaintResponse,
    TextAnswerResponse,
    VideoRulesResponse,
)


def _make_sample_wav() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 8000)
    return buf.getvalue()


def _make_sample_png(color: tuple[int, int, int] = (30, 38, 52)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (160, 120), color=color)
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_sample_mp4_bytes() -> bytes:
    return b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 256


async def run_verification(
    auth_client: httpx.AsyncClient,
    m1_client: httpx.AsyncClient,
    *,
    test_allowlist_toggle: bool = False,
) -> None:
    demo_pw = os.getenv("DEMO_USER_PASSWORD", "CampusDemo!2026")
    warden_pw = os.getenv("WARDEN_SEED_PASSWORD", "CampusWarden!2026")
    admin_pw = os.getenv("ADMIN_SEED_PASSWORD", "CampusAdmin!2026")

    # 1. Health & explicit storage backend reporting
    r_auth_health = await auth_client.get("/health")
    assert r_auth_health.status_code == 200, r_auth_health.text
    assert r_auth_health.json()["status"] == "ok"
    assert r_auth_health.json()["storage_backend"] in ("mongodb", "sqlite_fallback")
    assert "X-Storage-Backend" in r_auth_health.headers

    r_m1_health = await m1_client.get("/health")
    assert r_m1_health.status_code == 200, r_m1_health.text
    assert r_m1_health.json()["status"] == "ok"
    assert r_m1_health.json()["storage_backend"] in ("mongodb", "sqlite_fallback")
    assert "X-Storage-Backend" in r_m1_health.headers

    # 2. Unauthenticated request must return JSON 401 (never HTML)
    r_unauth = await m1_client.get("/api/v1/tickets")
    assert r_unauth.status_code == 401, r_unauth.text
    assert r_unauth.headers["content-type"].startswith("application/json")
    assert "error" in r_unauth.json()

    # 3. Student-only registration + role escalation rejection (403)
    for forbidden_role in ("warden", "operator", "admin"):
        r_escalate = await auth_client.post(
            "/auth/register",
            json={
                "email": f"escalate.{uuid.uuid4().hex[:6]}@campus.edu",
                "password": "StrongPassword!99",
                "full_name": "Escalation Attempt",
                "role": forbidden_role,
            },
        )
        assert r_escalate.status_code == 403, r_escalate.text

    # 4. Canonical strict 3-role logins: 1 Admin, 4 Wardens, 3 Students (NO operator)
    async def login(email: str, password: str) -> dict:
        resp = await auth_client.post("/auth/login", json={"email": email, "password": password})
        assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
        return resp.json()

    stu_a = await login("lokesh@campus.edu", demo_pw)
    stu_a2 = await login("student.a@campus.edu", demo_pw)
    stu_c = await login("student.c@campus.edu", demo_pw)
    warden_a = await login("warden.a@campus.edu", warden_pw)
    warden_b = await login("warden.b@campus.edu", warden_pw)
    warden_c = await login("warden.c@campus.edu", warden_pw)
    warden_mess = await login("warden.mess@campus.edu", warden_pw)
    admin = await login("admin@campus.edu", admin_pw)

    # 5. Refresh token rotation + reuse detection + logout revocation
    old_refresh = stu_a["refresh_token"]
    r_refresh = await auth_client.post("/auth/refresh", json={"refresh_token": old_refresh})
    assert r_refresh.status_code == 200, r_refresh.text
    rotated_refresh = r_refresh.json()["refresh_token"]
    assert rotated_refresh != old_refresh

    r_reuse = await auth_client.post("/auth/refresh", json={"refresh_token": old_refresh})
    assert r_reuse.status_code == 401, r_reuse.text

    stu_a = await login("lokesh@campus.edu", demo_pw)
    r_logout = await auth_client.post(
        "/auth/logout", json={"refresh_token": stu_a["refresh_token"]}
    )
    assert r_logout.status_code == 200
    assert (
        await auth_client.post("/auth/refresh", json={"refresh_token": stu_a["refresh_token"]})
    ).status_code == 401

    stu_a = await login("lokesh@campus.edu", demo_pw)
    stu_a_h = {"Authorization": f"Bearer {stu_a['access_token']}"}
    stu_a2_h = {"Authorization": f"Bearer {stu_a2['access_token']}"}
    stu_c_h = {"Authorization": f"Bearer {stu_c['access_token']}"}
    w_a_h = {"Authorization": f"Bearer {warden_a['access_token']}"}
    w_b_h = {"Authorization": f"Bearer {warden_b['access_token']}"}
    w_c_h = {"Authorization": f"Bearer {warden_c['access_token']}"}
    w_mess_h = {"Authorization": f"Bearer {warden_mess['access_token']}"}
    admin_h = {"Authorization": f"Bearer {admin['access_token']}"}

    r_me = await auth_client.get("/auth/me", headers=stu_a_h)
    assert r_me.status_code == 200 and r_me.json()["email"] == "lokesh@campus.edu"
    assert r_me.json()["hostel_block"] == "Hostel-A"

    # Admin dashboard summary MUST report total_wardens == 4 and total_operators == 0
    r_admin_sum = await m1_client.get("/api/v1/dashboard/summary", headers=admin_h)
    assert r_admin_sum.status_code == 200, r_admin_sum.text
    assert r_admin_sum.json()["kpis"]["total_wardens"] == 4
    assert r_admin_sum.json()["kpis"]["total_operators"] == 0

    # 6. Allowlist enforcement verification (when running in-process)
    if test_allowlist_toggle:
        os.environ["STUDENT_ALLOWLIST_ENFORCED"] = "true"
        r_blocked = await auth_client.post(
            "/auth/register",
            json={
                "email": f"not.allowlisted.{uuid.uuid4().hex[:5]}@campus.edu",
                "password": "StrongPassword!99",
                "full_name": "Unlisted Student",
                "role": "student",
                "hostel_block": "Hostel-B",
            },
        )
        assert r_blocked.status_code == 403, r_blocked.text

        r_allowed = await auth_client.post(
            "/auth/register",
            json={
                "email": "allowed.student@campus.edu",
                "password": "StrongPassword!99",
                "full_name": "Rohan Kulkarni",
                "role": "student",
                "hostel_block": "Hostel-C",
            },
        )
        assert r_allowed.status_code == 201, r_allowed.text
        assert r_allowed.json()["user"]["role"] == "student"
        os.environ["STUDENT_ALLOWLIST_ENFORCED"] = "false"

    # 7. Module 1 Endpoint 1: POST /api/v1/m1/text
    r_text = await m1_client.post(
        "/api/v1/m1/text",
        headers=stu_a_h,
        json={"question": "What is the weekday hostel biometric curfew time?"},
    )
    assert r_text.status_code == 200, r_text.text
    text_parsed = TextAnswerResponse.model_validate(r_text.json())
    assert "10:30" in text_parsed.answer
    assert "HC-2026-04" in text_parsed.source

    # 8. Strict Block-Lock & Domain Routing Matrix
    # 8a. Hostel-A student tries to file for Hostel-C -> MUST return HTTP 403!
    r_block_c = await m1_client.post(
        "/api/v1/tickets/text",
        headers=stu_a_h,
        json={
            "complaint_text": "Ceiling fan broken in Hostel-C Room 704.",
            "hostel_block": "Hostel-C",
        },
    )
    assert r_block_c.status_code == 403, r_block_c.text

    # 8b. Hostel-A student reports own-block broken RO purifier -> routes to Hostel-A (warden.a)
    r_own_loc = await m1_client.post(
        "/api/v1/tickets/text",
        headers=stu_a_h,
        json={
            "complaint_text": "Water purifier not working in Hostel-A floor 1.",
            "hostel_block": "Hostel-A",
            "room_number": "Floor 1",
        },
    )
    assert r_own_loc.status_code == 201, r_own_loc.text
    own_tkt = r_own_loc.json()
    assert own_tkt["assigned_scope"] == "Hostel-A"
    assert own_tkt["category"] in ("water_supply", "plumbing")
    assert "Hostel-A" in own_tkt["title"]
    assert own_tkt["assigned_warden"] == "war-anitha-a"
    own_tkt_id = own_tkt["ticket_id"]

    # Hostel-B, Hostel-C, Central-Mess wardens get 403 on Hostel-A ticket; Hostel-A warden gets 200
    assert (await m1_client.get(f"/api/v1/tickets/{own_tkt_id}", headers=w_a_h)).status_code == 200
    assert (await m1_client.get(f"/api/v1/tickets/{own_tkt_id}", headers=w_b_h)).status_code == 403
    assert (await m1_client.get(f"/api/v1/tickets/{own_tkt_id}", headers=w_c_h)).status_code == 403
    assert (await m1_client.get(f"/api/v1/tickets/{own_tkt_id}", headers=w_mess_h)).status_code == 403

    # 8c. Hostel-C student reports stale food in Central Mess -> MUST route to Central-Mess (warden.mess)
    r_mess_tkt = await m1_client.post(
        "/api/v1/tickets/text",
        headers=stu_c_h,
        json={
            "complaint_text": "Stale dal and cold chapatis served at Central Mess dinner.",
            "hostel_block": "Hostel-C",
        },
    )
    assert r_mess_tkt.status_code == 201, r_mess_tkt.text
    mess_tkt = r_mess_tkt.json()
    assert mess_tkt["category"] == "mess_food"
    assert mess_tkt["assigned_scope"] == "Central-Mess"
    assert mess_tkt["assigned_warden"] == "war-meera-mess"
    mess_tkt_id = mess_tkt["ticket_id"]
    assert (await m1_client.get(f"/api/v1/tickets/{mess_tkt_id}", headers=w_mess_h)).status_code == 200
    assert (await m1_client.get(f"/api/v1/tickets/{mess_tkt_id}", headers=w_c_h)).status_code == 403

    # 8d. Hostel-C student reports own-block fan issue -> routes to Hostel-C (warden.c)
    r_c_tkt = await m1_client.post(
        "/api/v1/tickets/text",
        headers=stu_c_h,
        json={
            "complaint_text": "Ceiling fan wobbling loudly in Hostel-C Room 204.",
            "hostel_block": "Hostel-C",
        },
    )
    assert r_c_tkt.status_code == 201, r_c_tkt.text
    c_tkt = r_c_tkt.json()
    assert c_tkt["assigned_scope"] == "Hostel-C"
    assert c_tkt["assigned_warden"] == "war-karthik-c"
    assert (await m1_client.get(f"/api/v1/tickets/{c_tkt['ticket_id']}", headers=w_c_h)).status_code == 200
    assert (await m1_client.get(f"/api/v1/tickets/{c_tkt['ticket_id']}", headers=w_a_h)).status_code == 403

    # 8e. Academic Block / Library complaint -> MUST route to Campus-Common (admin@campus.edu)
    r_adm_tkt = await m1_client.post(
        "/api/v1/tickets/text",
        headers=stu_a_h,
        json={"complaint_text": "Central Library third floor reading room AC is not cooling."},
    )
    assert r_adm_tkt.status_code == 201, r_adm_tkt.text
    adm_tkt = r_adm_tkt.json()
    assert adm_tkt["assigned_scope"] == "Campus-Common"
    assert adm_tkt["assigned_warden"] == "adm-ops-01"
    assert (await m1_client.get(f"/api/v1/tickets/{adm_tkt['ticket_id']}", headers=admin_h)).status_code == 200
    assert (await m1_client.get(f"/api/v1/tickets/{adm_tkt['ticket_id']}", headers=w_a_h)).status_code == 403

    # 9. Module 1 Endpoint 2: POST /api/v1/m1/audio
    r_audio_mess = await m1_client.post(
        "/api/v1/m1/audio",
        headers=stu_a_h,
        files={"file": ("voice_memo_01.wav", _make_sample_wav(), "audio/wav")},
        data={
            "hostel_block": "Hostel-A",
            "transcript_hint": "Dinner rice and curry in the central mess smelled spoiled today.",
        },
    )
    assert r_audio_mess.status_code == 200, r_audio_mess.text
    mess_parsed = AudioComplaintResponse.model_validate(r_audio_mess.json())
    assert mess_parsed.category == "mess_food"
    assert mess_parsed.ticket.department == "Mess & Dining Committee"
    assert "carpentry" not in mess_parsed.category.lower()

    r_audio_generic = await m1_client.post(
        "/api/v1/m1/audio",
        headers=stu_a_h,
        files={"file": ("recording_0042.wav", _make_sample_wav(), "audio/wav")},
        data={"hostel_block": "Hostel-A"},
    )
    assert r_audio_generic.status_code == 200, r_audio_generic.text
    generic_parsed = AudioComplaintResponse.model_validate(r_audio_generic.json())
    assert generic_parsed.category == "general_inquiry"
    generic_detail = await m1_client.get(
        f"/api/v1/tickets/{generic_parsed.ticket.ticket_id}", headers=stu_a_h
    )
    assert generic_detail.status_code == 200
    assert generic_detail.json()["confidence"] == "low"
    assert generic_detail.json()["needs_review"] is True

    # 10. Module 1 Endpoint 3: Orientation Video Quiz (/m1/video) vs Video Complaint (/tickets/video, NO MCQs!)
    r_video_quiz = await m1_client.post(
        "/api/v1/m1/video",
        headers=stu_a_h,
        files={"file": ("hostel_curfew_rules.mp4", _make_sample_mp4_bytes(), "video/mp4")},
        data={"context_note": "Focus on biometric curfew and late entry pass rules."},
    )
    assert r_video_quiz.status_code == 200, r_video_quiz.text
    video_parsed = VideoRulesResponse.model_validate(r_video_quiz.json())
    assert len(video_parsed.mcqs) >= 1
    for mcq in video_parsed.mcqs:
        assert mcq.answer in mcq.options

    r_video_tkt = await m1_client.post(
        "/api/v1/tickets/video",
        headers=stu_a_h,
        files={"file": ("pipe_leak_clip.mp4", _make_sample_mp4_bytes(), "video/mp4")},
        data={"hostel_block": "Hostel-A", "context_note": "Bathroom tap leaking steadily in Room 214"},
    )
    assert r_video_tkt.status_code == 201, r_video_tkt.text
    assert "mcqs" not in r_video_tkt.json()
    assert r_video_tkt.json()["assigned_scope"] == "Hostel-A"

    # 11. Module 1 Endpoint 4: Photo Triage & Ticket Creation (NO fake corridor distribution panel!)
    r_img_mess = await m1_client.post(
        "/api/v1/m1/image",
        headers=stu_a_h,
        files={"file": ("central_mess_dinner_tray.png", _make_sample_png(), "image/png")},
        data={"hostel_block": "Central-Mess", "description_hint": "Stale food served at dinner counter"},
    )
    assert r_img_mess.status_code == 200, r_img_mess.text
    img_mess = ImageComplaintResponse.model_validate(r_img_mess.json())
    assert "mess" in img_mess.issue_type.lower() or "food" in img_mess.issue_type.lower()

    # WEBP image upload + RBAC-protected attachment preview (200 owner/warden, 403 wrong student/warden)
    webp_buf = io.BytesIO()
    Image.new("RGB", (200, 140), color=(24, 30, 44)).save(webp_buf, format="WEBP")
    r_img_fan = await m1_client.post(
        "/api/v1/tickets/image",
        headers=stu_a_h,
        files={"file": ("fan.webp", webp_buf.getvalue(), "image/webp")},
        data={"hostel_block": "Hostel-A"},
    )
    assert r_img_fan.status_code == 201, r_img_fan.text
    fan_tkt = r_img_fan.json()
    assert "corridor distribution panel" not in fan_tkt["summary"].lower()
    assert "corridor distribution panel" not in (fan_tkt.get("location_detail") or "").lower()
    fan_id = fan_tkt["ticket_id"]
    assert (await m1_client.get(f"/api/v1/tickets/{fan_id}/attachment", headers=stu_a_h)).status_code == 200
    assert (await m1_client.get(f"/api/v1/tickets/{fan_id}/attachment", headers=w_a_h)).status_code == 200
    assert (await m1_client.get(f"/api/v1/tickets/{fan_id}/attachment", headers=stu_a2_h)).status_code == 403
    assert (await m1_client.get(f"/api/v1/tickets/{fan_id}/attachment", headers=w_b_h)).status_code == 403

    # 12. Cross-student 403 privacy, comments, and warden status updates
    assert (await m1_client.get(f"/api/v1/tickets/{own_tkt_id}", headers=stu_a2_h)).status_code == 403
    assert (
        await m1_client.post(
            f"/api/v1/tickets/{own_tkt_id}/comments",
            headers=stu_a2_h,
            json={"comment": "Should be blocked"},
        )
    ).status_code == 403

    r_comment = await m1_client.post(
        f"/api/v1/tickets/{own_tkt_id}/comments",
        headers=stu_a_h,
        json={"comment": "Water tank still empty on floor 1."},
    )
    assert r_comment.status_code == 200, r_comment.text
    assert (
        await m1_client.patch(
            f"/api/v1/tickets/{own_tkt_id}/status",
            headers=stu_a_h,
            json={"status": "resolved"},
        )
    ).status_code == 403

    r_w_patch = await m1_client.patch(
        f"/api/v1/tickets/{own_tkt_id}/status",
        headers=w_a_h,
        json={
            "status": "resolved",
            "assigned_department": "Water Works & RO Maintenance",
            "assigned_handler": "RO Technician-01",
            "resolution_note": "Replaced RO booster pump in Hostel-A Floor 1",
        },
    )
    assert r_w_patch.status_code == 200, r_w_patch.text
    assert r_w_patch.json()["status"] == "resolved"

    # Student confirms resolution with 5-star rating -> updates live satisfaction_rate_pct
    r_close = await m1_client.post(
        f"/api/v1/tickets/{own_tkt_id}/confirm-close",
        headers=stu_a_h,
        json={"rating": 5, "feedback": "Quick repair!"},
    )
    assert r_close.status_code == 200, r_close.text
    assert r_close.json()["status"] == "closed" and r_close.json()["rating"] == 5

    # Student can withdraw own still-open ticket -> status == "cancelled"
    r_cancel = await m1_client.patch(f"/api/v1/tickets/{fan_id}/cancel", headers=stu_a_h)
    assert r_cancel.status_code == 200 and r_cancel.json()["status"] == "cancelled"

    # 13. Admin governance & staff provisioning checks
    assert (await m1_client.get("/api/v1/admin/audit-events", headers=stu_a_h)).status_code == 403
    assert (await m1_client.get("/api/v1/admin/audit-events", headers=w_a_h)).status_code == 403
    r_audit = await m1_client.get("/api/v1/admin/audit-events", headers=admin_h)
    assert r_audit.status_code == 200 and len(r_audit.json()) >= 3

    # Deactivate stu_c, verify 403 on /api/v1/tickets, then reactivate
    r_deact = await m1_client.patch(
        f"/api/v1/admin/users/{stu_c['user']['user_id']}/active",
        headers=admin_h,
        json={"is_active": False},
    )
    assert r_deact.status_code == 200 and r_deact.json()["is_active"] is False
    assert (await m1_client.get("/api/v1/tickets", headers=stu_c_h)).status_code == 403

    r_react = await m1_client.patch(
        f"/api/v1/admin/users/{stu_c['user']['user_id']}/active",
        headers=admin_h,
        json={"is_active": True},
    )
    assert r_react.status_code == 200 and r_react.json()["is_active"] is True


async def _run_in_process() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        os.environ["STORAGE_BACKEND"] = "sqlite_fallback"
        os.environ["ALLOW_SQLITE_FALLBACK"] = "true"
        os.environ["AUTH_FALLBACK_DB_PATH"] = str(Path(tmpdir) / "auth_test.db")
        os.environ["M1_FALLBACK_DB_PATH"] = str(Path(tmpdir) / "m1_test.db")
        os.environ["UPLOAD_DIR"] = str(Path(tmpdir) / "uploads")
        os.environ["PROVIDER_MODE"] = "heuristic"
        os.environ["STUDENT_ALLOWLIST_ENFORCED"] = "false"

        from module_jwt.db import reset_storage_cache

        reset_storage_cache()

        from module_jwt.main import app as auth_app
        from module_1.backend.main import app as m1_app

        async with (
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=auth_app), base_url="http://auth.local"
            ) as auth_client,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=m1_app), base_url="http://m1.local"
            ) as m1_client,
        ):
            await run_verification(auth_client, m1_client, test_allowlist_toggle=True)


async def _run_live(auth_url: str, m1_url: str) -> None:
    async with (
        httpx.AsyncClient(base_url=auth_url, timeout=15.0) as auth_client,
        httpx.AsyncClient(base_url=m1_url, timeout=30.0) as m1_client,
    ):
        await run_verification(auth_client, m1_client, test_allowlist_toggle=False)


def test_module1_end_to_end() -> None:
    asyncio.run(_run_in_process())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify module_jwt + module_1 end-to-end")
    parser.add_argument("--live", action="store_true", help="Test against live HTTP servers")
    parser.add_argument("--auth-url", default="http://localhost:8000")
    parser.add_argument("--m1-url", default="http://localhost:8001")
    args = parser.parse_args()

    if args.live:
        asyncio.run(_run_live(args.auth_url, args.m1_url))
        print("LIVE VERIFICATION PASSED")
    else:
        asyncio.run(_run_in_process())
        print("IN-PROCESS VERIFICATION PASSED")
