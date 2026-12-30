"""Tests for Module 4 offline model adapter, held-out comparison, and JWT API."""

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


async def _run_m4_checks() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        os.environ["STORAGE_BACKEND"] = "sqlite_fallback"
        os.environ["ALLOW_SQLITE_FALLBACK"] = "true"
        os.environ["AUTH_FALLBACK_DB_PATH"] = str(Path(tmpdir) / "auth_m4.db")

        from module_jwt.db import reset_storage_cache

        reset_storage_cache()

        import json
        from module_jwt.main import app as auth_app
        from module_4.evaluate import ARTIFACTS_DIR, evaluate_base_vs_finetuned, predict_adapter
        from module_4.main import app as m4_app

        eval_path = ARTIFACTS_DIR / "eval_comparison.json"
        if eval_path.is_file():
            rep = json.loads(eval_path.read_text(encoding="utf-8"))
        else:
            rep = evaluate_base_vs_finetuned(mode="adapter")
        assert rep["heldout_count"] >= 20
        assert rep["finetuned_model"]["routing_accuracy"] > rep["base_model"]["routing_accuracy"]

        fast_pred = predict_adapter("Water purifier RO unit broken in Hostel-A")
        assert fast_pred["category"] == "water_supply"

        async with (
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=auth_app), base_url="http://auth.local"
            ) as auth_client,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=m4_app), base_url="http://m4.local"
            ) as m4_client,
        ):
            r_health = await m4_client.get("/health")
            assert r_health.status_code == 200
            assert r_health.json()["status"] == "ok"

            assert (
                await m4_client.post("/api/v1/m4/route", json={"text": "mess food spoiled"})
            ).status_code == 401

            login_resp = await auth_client.post(
                "/auth/login",
                json={
                    "email": "lokesh@campus.edu",
                    "password": os.getenv("DEMO_USER_PASSWORD", "CampusDemo!2026"),
                },
            )
            headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

            admin_resp = await auth_client.post(
                "/auth/login",
                json={
                    "email": "admin@campus.edu",
                    "password": os.getenv("ADMIN_SEED_PASSWORD", "CampusAdmin!2026"),
                },
            )
            admin_headers = {"Authorization": f"Bearer {admin_resp.json()['access_token']}"}

            r_route = await m4_client.post(
                "/api/v1/m4/route",
                headers=headers,
                json={"text": "Breakfast sambar in Central Mess tasted sour today"},
            )
            assert r_route.status_code == 200, r_route.text
            assert r_route.json()["category"] == "mess_food"
            assert r_route.json()["department"] == "Mess & Dining Committee"

            # Eval is admin-only
            assert (await m4_client.get("/api/v1/m4/eval", headers=headers)).status_code == 403
            r_eval = await m4_client.get("/api/v1/m4/eval", headers=admin_headers)
            assert r_eval.status_code == 200
            assert r_eval.json()["heldout_count"] >= 20


def test_module4_end_to_end() -> None:
    asyncio.run(_run_m4_checks())
