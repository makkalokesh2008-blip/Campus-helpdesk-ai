r"""Standalone Viva Script — Live HTTP RBAC & 4-Warden Scope Isolation Matrix.

Tests live servers on :8000 (JWT) and :8001 (Module 1):
  .\.venv\Scripts\python.exe scripts\viva\test_rbac_isolation.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_jwt.security import load_root_env

load_root_env()

AUTH_URL = os.getenv("LIVE_AUTH_URL", "http://127.0.0.1:8000")
M1_URL = os.getenv("LIVE_M1_URL", "http://127.0.0.1:8001")


def _login(client: httpx.Client, email: str, password: str) -> dict[str, str]:
    r = client.post(f"{AUTH_URL}/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email}: {r.status_code} {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def main() -> None:
    admin_pw = os.getenv("ADMIN_SEED_PASSWORD", "CampusAdmin!2026")
    warden_pw = os.getenv("WARDEN_SEED_PASSWORD", "CampusWarden!2026")
    demo_pw = os.getenv("DEMO_USER_PASSWORD", "CampusDemo!2026")

    with httpx.Client(timeout=20.0) as client:
        h_admin = _login(client, "admin@campus.edu", admin_pw)
        h_wa = _login(client, "warden.a@campus.edu", warden_pw)
        h_wb = _login(client, "warden.b@campus.edu", warden_pw)
        h_wc = _login(client, "warden.c@campus.edu", warden_pw)
        h_wmess = _login(client, "warden.mess@campus.edu", warden_pw)
        h_sb = _login(client, "dhathri@klu.in", demo_pw)
        h_sa = _login(client, "lokesh@campus.edu", demo_pw)

        # 1. Admin total_wardens == 4, total_operators == 0
        r_sum = client.get(f"{M1_URL}/api/v1/dashboard/summary", headers=h_admin)
        assert r_sum.status_code == 200
        assert r_sum.json()["kpis"]["total_wardens"] == 4
        assert r_sum.json()["kpis"]["total_operators"] == 0
        print("[PASS] Admin sees all blocks, total_wardens == 4, total_operators == 0")

        # 2. Block-lock: Hostel-A student trying to submit Hostel-C or Hostel-B -> HTTP 403!
        r_cross = client.post(
            f"{M1_URL}/api/v1/tickets/text",
            headers=h_sa,
            json={
                "complaint_text": "Ceiling fan sparking in Hostel-C Room 704.",
                "hostel_block": "Hostel-C",
            },
        )
        assert r_cross.status_code == 403, f"Expected 403 cross_hostel_forbidden, got {r_cross.status_code} {r_cross.text}"
        print("[PASS] Block-lock rejected Hostel-A student submitting Hostel-C ticket (HTTP 403)")

        # 3. Hostel-A student submits own-block water purifier issue -> routes to Hostel-A
        r_t1 = client.post(
            f"{M1_URL}/api/v1/tickets/text",
            headers=h_sa,
            json={
                "complaint_text": "Water purifier not working in Hostel-A floor 1.",
                "hostel_block": "Hostel-A",
            },
        )
        assert r_t1.status_code == 201, r_t1.text
        t1 = r_t1.json()
        assert t1["assigned_scope"] == "Hostel-A" and "Hostel-A" in t1["title"]
        t1_id = t1["ticket_id"]

        assert client.get(f"{M1_URL}/api/v1/tickets/{t1_id}", headers=h_wa).status_code == 200
        assert client.get(f"{M1_URL}/api/v1/tickets/{t1_id}", headers=h_wb).status_code == 403
        assert client.get(f"{M1_URL}/api/v1/tickets/{t1_id}", headers=h_wc).status_code == 403
        assert client.get(f"{M1_URL}/api/v1/tickets/{t1_id}", headers=h_wmess).status_code == 403
        assert client.get(f"{M1_URL}/api/v1/tickets/{t1_id}", headers=h_sb).status_code == 403
        print(f"[PASS] Own-block Hostel-A routing ({t1_id}) -> warden.a=200, B/C/Mess/other student=403")

        # 4. Hostel-A student submits Central Mess complaint -> routes to Central-Mess
        r_t2 = client.post(
            f"{M1_URL}/api/v1/tickets/text",
            headers=h_sa,
            json={"complaint_text": "Stale sambar served at Central Mess dinner."},
        )
        assert r_t2.status_code == 201
        t2_id = r_t2.json()["ticket_id"]
        assert r_t2.json()["assigned_scope"] == "Central-Mess"
        assert client.get(f"{M1_URL}/api/v1/tickets/{t2_id}", headers=h_wmess).status_code == 200
        assert client.get(f"{M1_URL}/api/v1/tickets/{t2_id}", headers=h_wa).status_code == 403
        print(f"[PASS] Cross-hostel Central Mess routing ({t2_id}) -> warden.mess=200, warden.a=403")

        # 5. Library issue -> routes to Campus-Common (admin@campus.edu)
        r_t3 = client.post(
            f"{M1_URL}/api/v1/tickets/text",
            headers=h_sa,
            json={"complaint_text": "Central Library AC not cooling on second floor."},
        )
        assert r_t3.status_code == 201
        t3_id = r_t3.json()["ticket_id"]
        assert r_t3.json()["assigned_scope"] == "Campus-Common"
        assert client.get(f"{M1_URL}/api/v1/tickets/{t3_id}", headers=h_admin).status_code == 200
        assert client.get(f"{M1_URL}/api/v1/tickets/{t3_id}", headers=h_wa).status_code == 403
        print(f"[PASS] Campus-Common routing ({t3_id}) -> admin@campus.edu=200, warden.a=403")

        # 6. Privilege escalation rejection
        r_esc = client.post(
            f"{AUTH_URL}/auth/register",
            json={
                "email": "attacker.viva@campus.edu",
                "password": "StrongPassword!99",
                "full_name": "Attacker",
                "role": "warden",
            },
        )
        assert r_esc.status_code == 403
        print("[PASS] Role escalation via /auth/register rejected with HTTP 403")


if __name__ == "__main__":
    main()
