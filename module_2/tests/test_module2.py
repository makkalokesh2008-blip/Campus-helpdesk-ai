"""Tests for Module 2 custom PyTorch transformers and JWT-protected FastAPI endpoints."""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


async def _run_m2_checks() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        os.environ["STORAGE_BACKEND"] = "sqlite_fallback"
        os.environ["ALLOW_SQLITE_FALLBACK"] = "true"
        os.environ["AUTH_FALLBACK_DB_PATH"] = str(Path(tmpdir) / "auth_m2.db")

        from module_jwt.db import reset_storage_cache

        reset_storage_cache()

        from module_jwt.main import app as auth_app
        from module_2.main import app as m2_app

        async with (
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=auth_app), base_url="http://auth.local"
            ) as auth_client,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=m2_app), base_url="http://m2.local"
            ) as m2_client,
        ):
            r_health = await m2_client.get("/health")
            assert r_health.status_code == 200
            assert r_health.json()["status"] == "ok"

            # Must reject unauthenticated calls with JSON 401
            r_unauth = await m2_client.post("/api/v1/m2/classify", json={"text": "mess food spoiled"})
            assert r_unauth.status_code == 401
            assert "error" in r_unauth.json()

            login_resp = await auth_client.post(
                "/auth/login",
                json={
                    "email": "lokesh@campus.edu",
                    "password": os.getenv("DEMO_USER_PASSWORD", "CampusDemo!2026"),
                },
            )
            assert login_resp.status_code == 200, login_resp.text
            headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

            admin_resp = await auth_client.post(
                "/auth/login",
                json={
                    "email": "admin@campus.edu",
                    "password": os.getenv("ADMIN_SEED_PASSWORD", "CampusAdmin!2026"),
                },
            )
            assert admin_resp.status_code == 200, admin_resp.text
            admin_headers = {"Authorization": f"Bearer {admin_resp.json()['access_token']}"}

            r_cls = await m2_client.post(
                "/api/v1/m2/classify",
                headers=headers,
                json={"text": "Dinner rice and dal served in Central Mess smelled stale"},
            )
            assert r_cls.status_code == 200, r_cls.text
            assert r_cls.json()["category"] == "mess_food"

            # Student cannot draft staff replies (403); admin/warden can (200)
            assert (
                await m2_client.post(
                    "/api/v1/m2/draft",
                    headers=headers,
                    json={"prompt": "mess_food :", "max_new_tokens": 18},
                )
            ).status_code == 403

            r_draft = await m2_client.post(
                "/api/v1/m2/draft",
                headers=admin_headers,
                json={
                    "prompt": "mess_food :",
                    "temperature": 0.6,
                    "top_k": 10,
                    "top_p": 0.9,
                    "max_new_tokens": 18,
                },
            )
            assert r_draft.status_code == 200, r_draft.text
            assert isinstance(r_draft.json()["draft"], str) and len(r_draft.json()["draft"]) > 0

            r_sum = await m2_client.post(
                "/api/v1/m2/summarize",
                headers=headers,
                json={"complaint_text": "Main washroom riser pipe burst flooding Hostel B corridor"},
            )
            assert r_sum.status_code == 200, r_sum.text
            assert len(r_sum.json()["summary"]) > 0

            # Student cannot read internal metrics (403); admin can (200)
            assert (await m2_client.get("/api/v1/m2/metrics", headers=headers)).status_code == 403
            r_metrics = await m2_client.get("/api/v1/m2/metrics", headers=admin_headers)
            assert r_metrics.status_code == 200
            assert r_metrics.json()["encoder"]["test_category_accuracy"] >= 0.60


def test_module2_end_to_end() -> None:
    asyncio.run(_run_m2_checks())
