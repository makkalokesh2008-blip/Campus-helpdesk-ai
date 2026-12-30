r"""Live / In-Process API Test for Module 2 FastAPI Service (:8002).

Run against live servers (:8000 & :8002):
  .\.venv\Scripts\python.exe module_2\test_llm_api.py --live
Or run standalone in-process check:
  .\.venv\Scripts\python.exe module_2\test_llm_api.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_jwt.security import load_root_env

load_root_env()


async def run_api_test(auth_client: httpx.AsyncClient, m2_client: httpx.AsyncClient) -> None:
    pw = os.getenv("DEMO_USER_PASSWORD", "CampusDemo!2026")
    r_login = await auth_client.post("/auth/login", json={"email": "lokesh@campus.edu", "password": pw})
    assert r_login.status_code == 200, r_login.text
    headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

    r_h = await m2_client.get("/health")
    assert r_h.status_code == 200
    print("GET /health ->", json.dumps(r_h.json()))

    r_cls = await m2_client.post(
        "/api/v1/m2/classify",
        headers=headers,
        json={"text": "Water purifier not working in Hostel-A floor 1"},
    )
    assert r_cls.status_code == 200
    print("POST /api/v1/m2/classify ->", json.dumps(r_cls.json()))

    r_dft = await m2_client.post(
        "/api/v1/m2/draft",
        headers=headers,
        json={"prompt": "water_supply :", "temperature": 0.7, "top_k": 15, "top_p": 0.9},
    )
    assert r_dft.status_code == 200
    print("POST /api/v1/m2/draft ->", json.dumps(r_dft.json()))

    r_sum = await m2_client.post(
        "/api/v1/m2/summarize",
        headers=headers,
        json={"complaint_text": "Stale dal and cold chapatis served in Central Mess dinner"},
    )
    assert r_sum.status_code == 200
    print("POST /api/v1/m2/summarize ->", json.dumps(r_sum.json()))


async def _main(live: bool) -> None:
    if live:
        async with (
            httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=15.0) as ac,
            httpx.AsyncClient(base_url="http://127.0.0.1:8002", timeout=30.0) as m2c,
        ):
            await run_api_test(ac, m2c)
    else:
        with tempfile.TemporaryDirectory() as td:
            os.environ["STORAGE_BACKEND"] = "sqlite_fallback"
            os.environ["ALLOW_SQLITE_FALLBACK"] = "true"
            os.environ["AUTH_FALLBACK_DB_PATH"] = str(Path(td) / "auth.db")
            from module_jwt.db import reset_storage_cache

            reset_storage_cache()
            from module_2.main import app as m2_app
            from module_jwt.main import app as auth_app

            async with (
                httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url="http://auth") as ac,
                httpx.AsyncClient(transport=httpx.ASGITransport(app=m2_app), base_url="http://m2") as m2c,
            ):
                await run_api_test(ac, m2c)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--live", action="store_true")
    args = p.parse_args()
    asyncio.run(_main(args.live))
