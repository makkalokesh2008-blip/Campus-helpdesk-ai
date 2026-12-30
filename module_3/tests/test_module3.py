"""Tests for Module 3 ChromaDB ingestion, top-k retrieval, eval metrics, and RBAC."""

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


async def _run_m3_checks() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        os.environ["STORAGE_BACKEND"] = "sqlite_fallback"
        os.environ["ALLOW_SQLITE_FALLBACK"] = "true"
        os.environ["AUTH_FALLBACK_DB_PATH"] = str(Path(tmpdir) / "auth_m3.db")
        os.environ["CHROMA_MODE"] = "local"
        os.environ["CHROMA_LOCAL_PATH"] = str(Path(tmpdir) / "chroma_test_db")
        os.environ["PROVIDER_MODE"] = "heuristic"

        from module_jwt.db import reset_storage_cache

        reset_storage_cache()

        from module_jwt.main import app as auth_app
        from module_3.evaluate_rag import evaluate_rag
        from module_3.main import app as m3_app

        report = evaluate_rag(local_path_override=os.environ["CHROMA_LOCAL_PATH"])
        assert report["total_questions"] >= 20
        assert report["retrieval_hit_rate"] >= 0.85, report

        async with (
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=auth_app), base_url="http://auth.local"
            ) as auth_client,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=m3_app), base_url="http://m3.local"
            ) as m3_client,
        ):
            r_health = await m3_client.get("/health")
            assert r_health.status_code == 200
            assert r_health.json()["chunks_indexed"] > 0

            # Unauthenticated check
            assert (
                await m3_client.post("/api/v1/m3/query", json={"question": "curfew time"})
            ).status_code == 401

            stu = await auth_client.post(
                "/auth/login",
                json={
                    "email": "lokesh@campus.edu",
                    "password": os.getenv("DEMO_USER_PASSWORD", "CampusDemo!2026"),
                },
            )
            stu_headers = {"Authorization": f"Bearer {stu.json()['access_token']}"}

            warden = await auth_client.post(
                "/auth/login",
                json={
                    "email": "warden.b@campus.edu",
                    "password": os.getenv("WARDEN_SEED_PASSWORD", "CampusWarden!2026"),
                },
            )
            warden_headers = {"Authorization": f"Bearer {warden.json()['access_token']}"}

            admin = await auth_client.post(
                "/auth/login",
                json={
                    "email": "admin@campus.edu",
                    "password": os.getenv("ADMIN_SEED_PASSWORD", "CampusAdmin!2026"),
                },
            )
            admin_headers = {"Authorization": f"Bearer {admin.json()['access_token']}"}

            # Student & warden cannot re-ingest (403); admin can (200)
            assert (
                await m3_client.post(
                    "/api/v1/m3/ingest",
                    headers=stu_headers,
                    json={"chunk_size": 400, "chunk_overlap": 60},
                )
            ).status_code == 403
            assert (
                await m3_client.post(
                    "/api/v1/m3/ingest",
                    headers=warden_headers,
                    json={"chunk_size": 400, "chunk_overlap": 60},
                )
            ).status_code == 403
            r_ing = await m3_client.post(
                "/api/v1/m3/ingest",
                headers=admin_headers,
                json={"chunk_size": 400, "chunk_overlap": 60},
            )
            assert r_ing.status_code == 200
            assert r_ing.json()["chunks_indexed"] > 0

            r_q = await m3_client.post(
                "/api/v1/m3/query",
                headers=stu_headers,
                json={"question": "What is the weekday hostel curfew time?", "k": 5},
            )
            assert r_q.status_code == 200, r_q.text
            body = r_q.json()
            assert "10:30" in body["answer"]
            assert len(body["chunks"]) == 5
            assert len(body["retrieved_chunks"]) == 5
            assert len(body["citations"]) >= 1

            assert (await m3_client.get("/api/v1/m3/eval", headers=stu_headers)).status_code == 403
            r_ev = await m3_client.get("/api/v1/m3/eval", headers=admin_headers)
            assert r_ev.status_code == 200
            assert r_ev.json()["total_questions"] >= 20


def test_module3_end_to_end() -> None:
    asyncio.run(_run_m3_checks())
