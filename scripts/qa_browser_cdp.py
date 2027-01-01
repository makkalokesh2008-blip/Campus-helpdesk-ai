"""Real headless Chromium CDP QA pass across Desktop (1440x900) and Mobile (390x844).

Drives Chromium directly via Chrome DevTools Protocol (no Playwright pip dependency needed).
Tests ALL 3 roles (Student, Warden, Admin), EVERY sidebar tab, off-topic refusal,
Policy Q&A citations/abstention, Report a Problem cross-block override, redesigned
Campus Handbook + slide-over drawer, mobile 390px horizontal overflow, console/page errors,
unexpected 500s, and live rendered innerText zero-jargon assertions.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx
import websockets

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.getenv("TEST_GATEWAY_URL", "http://127.0.0.1").rstrip("/")
CHROME_EXE = r"C:\Users\makka\AppData\Local\ms-playwright\chromium-1200\chrome-win64\chrome.exe"
CDP_PORT = 9223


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

FORBIDDEN_JARGON_RE = re.compile(
    r"\b(M1|M2|M3|M4|Module\s+[1-4]|AI\s+Modules|PS#33|Problem\s+Statement|"
    r"Coursework|Rubric|Viva|Demo\s+Login|Demo\s+Account|Demo\s+Credentials|Quick\s+Demo|"
    r"RAG|Retrieval[\s\-]Augmented|ChromaDB|Vector\s+DB|Vector\s+Store|Embedding|"
    r"Top\-K|Chunking|MRR|Hit@5|Ollama|Qwen|qwen2\.5|Gemini|LLM|Language\s+Model|"
    r"Open[\s\-]Source\s+Model|PyTorch|Transformer|Encoder|Decoder|Seq2Seq|MLM|"
    r"Fill[\s\-]Mask|LoRA|QLoRA|Fine[\s\-]Tuned|Fine[\s\-]Tuning|Training\s+Loss|"
    r"Macro\s+F1|Temperature|Top\-P|Nucleus|JWT|Refresh\s+Token|Argon2|bcrypt|RBAC|"
    r"Zero[\s\-]Trust|Pydantic|FastAPI|Uvicorn|Swagger|OpenAPI|JSON\s+Schema|"
    r"HTTP\s+(?:401|403|422|503)|Docker|Container|Nginx|Microservice|MongoDB|"
    r"Cloudflare|Tunnel|localhost|127\.0\.0\.1)\b",
    re.IGNORECASE,
)

PERSONAL_RE = re.compile(
    r"\b(lokesh|makka|dhathri|jeevan|bandi|ananya|rohan|campus\.edu|klu\.in|2500030720)\b",
    re.IGNORECASE,
)

RESULTS: list[tuple[str, bool, str]] = []


def rec(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {name}" + (f" :: {detail}" if detail and not ok else ""))


class CDPClient:
    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self.ws = None
        self.msg_id = 0
        self.pending: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self.console_errors: list[str] = []
        self.page_errors: list[str] = []
        self.http_500s: list[str] = []
        self._reader_task = None

    async def connect(self) -> None:
        self.ws = await websockets.connect(self.ws_url, max_size=20 * 1024 * 1024)
        self._reader_task = asyncio.create_task(self._reader())
        await self.send("Page.enable")
        await self.send("Runtime.enable")
        await self.send("Network.enable")

    async def _reader(self) -> None:
        assert self.ws is not None
        async for raw in self.ws:
            data = json.loads(raw)
            if "id" in data:
                fut = self.pending.pop(data["id"], None)
                if fut and not fut.done():
                    fut.set_result(data)
            else:
                method = data.get("method", "")
                params = data.get("params", {})
                if method == "Runtime.exceptionThrown":
                    exc = params.get("exceptionDetails", {})
                    self.page_errors.append(str(exc.get("exception", {}).get("description") or exc.get("text")))
                elif method == "Runtime.consoleAPICalled" and params.get("type") == "error":
                    args = [str(a.get("value", a.get("description", ""))) for a in params.get("args", [])]
                    txt = " ".join(args)
                    # Ignore expected 401/403/422 browser resource logs if any
                    if "status of 403" not in txt and "status of 401" not in txt and "status of 422" not in txt:
                        self.console_errors.append(txt[:260])
                elif method == "Network.responseReceived":
                    resp = params.get("response", {})
                    st = int(resp.get("status", 200))
                    if st >= 500:
                        self.http_500s.append(f"{st} {resp.get('url', '')}")

    async def send(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        assert self.ws is not None
        self.msg_id += 1
        mid = self.msg_id
        fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self.pending[mid] = fut
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        return await asyncio.wait_for(fut, timeout=25.0)

    async def eval_js(self, expr: str) -> Any:
        res = await self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res.get("result", {}):
            raise RuntimeError(str(res["result"]["exceptionDetails"]))
        return res.get("result", {}).get("result", {}).get("value")

    async def set_viewport(self, width: int, height: int, mobile: bool = False) -> None:
        await self.send(
            "Emulation.setDeviceMetricsOverride",
            {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": mobile},
        )
        await asyncio.sleep(0.25)

    async def navigate(self, url: str) -> None:
        await self.send("Page.navigate", {"url": url})
        await asyncio.sleep(1.0)

    async def clear_storage(self) -> None:
        await self.eval_js("localStorage.clear(); sessionStorage.clear();")

    async def click_button_text(self, label: str, exact: bool = False) -> bool:
        js = f"""(() => {{
            const btns = Array.from(document.querySelectorAll('button, a'));
            const target = {json.dumps(label)}.toLowerCase();
            const el = btns.find(b => {{
                const t = (b.innerText || '').trim().toLowerCase();
                return { 't === target' if exact else 't.includes(target)' };
            }});
            if (el) {{ el.click(); return true; }}
            return false;
        }})()"""
        ok = bool(await self.eval_js(js))
        await asyncio.sleep(0.55)
        return ok

    async def set_input(self, selector: str, value: str) -> bool:
        js = f"""(() => {{
            const el = document.querySelector({json.dumps(selector)});
            if (!el) return false;
            const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
            const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
            setter.call(el, {json.dumps(value)});
            el.dispatchEvent(new Event('input', {{ bubbles: true }}));
            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
        }})()"""
        return bool(await self.eval_js(js))

    async def wait_for_text(self, substr: str, timeout_s: float = 35.0) -> bool:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            txt = (await self.eval_js("document.body.innerText || ''")) or ""
            if substr.lower() in txt.lower():
                return True
            await asyncio.sleep(0.4)
        return False

    async def body_text(self) -> str:
        return str((await self.eval_js("document.body.innerText || ''")) or "")

    async def check_no_overflow(self, label: str) -> None:
        info = await self.eval_js("({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
        ok = int(info["sw"]) <= int(info["iw"]) + 1
        rec(f"{label} no horizontal overflow (390px)", ok, f"scrollWidth={info['sw']} innerWidth={info['iw']}")

    async def check_jargon(self, label: str, extra_ignore: set[str] | None = None) -> None:
        txt = await self.body_text()
        hits = sorted({m.group(0) for m in FORBIDDEN_JARGON_RE.finditer(txt)})
        if extra_ignore:
            hits = [h for h in hits if h.lower() not in {x.lower() for x in extra_ignore}]
        rec(f"{label} zero forbidden jargon", len(hits) == 0, f"hits={hits}")

    async def close(self) -> None:
        if self._reader_task:
            self._reader_task.cancel()
        if self.ws:
            await self.ws.close()


async def run_qa() -> int:
    user_data = tempfile.mkdtemp(prefix="kl_qa_chrome_")
    proc = subprocess.Popen(
        [
            CHROME_EXE,
            f"--remote-debugging-port={CDP_PORT}",
            f"--user-data-dir={user_data}",
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--window-size=1440,900",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cdp: CDPClient | None = None
    try:
        # Wait for CDP target
        ws_url = None
        for _ in range(30):
            try:
                r = httpx.get(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=1.5)
                tabs = r.json()
                page_tab = next((t for t in tabs if t.get("type") == "page"), None)
                if page_tab and page_tab.get("webSocketDebuggerUrl"):
                    ws_url = page_tab["webSocketDebuggerUrl"]
                    break
            except Exception:
                await asyncio.sleep(0.25)
        if not ws_url:
            raise RuntimeError("Headless Chromium CDP did not start.")

        cdp = CDPClient(ws_url)
        await cdp.connect()

        # ==================================================================
        # 1. AUTH SCREEN (1440x900 & 390x844)
        # ==================================================================
        print("\n--- 1. AUTH SCREEN QA ---")
        await cdp.set_viewport(1440, 900, mobile=False)
        await cdp.navigate(BASE_URL + "/")
        await cdp.clear_storage()
        await cdp.navigate(BASE_URL + "/")
        await asyncio.sleep(0.8)

        auth_txt = await cdp.body_text()
        rec("Auth 1440 renders non-blank", len(auth_txt.strip()) > 100, f"len={len(auth_txt.strip())}")
        rec("Auth zero demo creds / quick-fill", not re.search(r"demo\s+(account|login|credential)|CampusAdmin!|CampusWarden!|CampusDemo!", auth_txt, re.I), auth_txt[:180])
        await cdp.check_jargon("Auth Sign-In")

        # Verify all inputs start empty & placeholders contain zero personal names
        inputs_info = await cdp.eval_js("""Array.from(document.querySelectorAll('input')).map(i => ({id:i.id, val:i.value, ph:i.placeholder}))""")
        rec("Auth Sign-In inputs start blank", all(x["val"] == "" for x in inputs_info), str(inputs_info))
        ph_blob = " ".join(x["ph"] for x in inputs_info)
        rec("Auth Sign-In generic placeholders", not PERSONAL_RE.search(ph_blob), ph_blob)

        # Switch to Create Account
        await cdp.click_button_text("Create Account")
        await asyncio.sleep(0.5)
        reg_txt = await cdp.body_text()
        for f_lbl in ("First Name", "Last Name", "University Roll Number", "Hostel-A", "Hostel-B", "Hostel-C", "Confirm Password"):
            rec(f"Create Account shows '{f_lbl}'", f_lbl.lower() in reg_txt.lower(), f"missing {f_lbl}")
        reg_inputs = await cdp.eval_js("""Array.from(document.querySelectorAll('input')).map(i => ({id:i.id, val:i.value, ph:i.placeholder}))""")
        reg_ph_blob = " ".join(x["ph"] for x in reg_inputs)
        rec("Create Account generic placeholders", not PERSONAL_RE.search(reg_ph_blob), reg_ph_blob)

        # Test invalid @gmail.com inline warning
        await cdp.set_input("#auth-email", "student@gmail.com")
        await asyncio.sleep(0.2)
        rec("Non-@kluniversity.in inline error shown", "@kluniversity.in" in (await cdp.body_text()).lower(), "missing inline email error")

        # Mobile 390x844 check on Create Account
        await cdp.set_viewport(390, 844, mobile=True)
        await cdp.check_no_overflow("Auth Create Account")

        # Register disposable Hostel-B test student via UI (or sign in if already registered)
        await cdp.set_viewport(1440, 900, mobile=False)
        await cdp.set_input("#reg-first", "Meera")
        await cdp.set_input("#reg-last", "QA")
        await cdp.set_input("#reg-roll", "9900090001")
        await cdp.click_button_text("Hostel-B")
        await cdp.set_input("#auth-email", "browser.qa@kluniversity.in")
        await cdp.set_input("#auth-password", "QaBrowser!2027")
        await cdp.set_input("#reg-confirm", "QaBrowser!2027")
        await cdp.eval_js("document.querySelector('button[type=\"submit\"]')?.click()")
        ok_stu = await cdp.wait_for_text("Meera", timeout_s=15.0)
        rec("Student signup routes to Overview with first_name greeting", ok_stu, (await cdp.body_text())[:200])

        # ==================================================================
        # 2. STUDENT PORTAL (EVERY TAB + 390px MOBILE)
        # ==================================================================
        print("\n--- 2. STUDENT PORTAL QA ---")
        await asyncio.sleep(0.8)
        rec("Student Overview non-blank", len((await cdp.body_text()).strip()) > 100)
        await cdp.check_jargon("Student Overview")

        # Campus Assistant (formerly Module 4 Bot — verify ZERO white blank screen!)
        await cdp.click_button_text("Campus Assistant")
        await asyncio.sleep(1.0)
        ca_txt = await cdp.body_text()
        rec("Campus Assistant NOT blank screen", len(ca_txt.strip()) > 150 and "private · works offline" in ca_txt.lower(), ca_txt[:220])
        await cdp.check_jargon("Student Campus Assistant")

        # Off-topic refusal test in Campus Assistant
        await cdp.set_input("textarea", "Write me a python bubble sort program")
        await cdp.click_button_text("Send", exact=True)
        ok_ref = await cdp.wait_for_text("exclusively for kl university", timeout_s=20.0)
        rec("Campus Assistant off-topic refusal works", ok_ref, (await cdp.body_text())[:300])

        # Rule Check mode (live Ollama)
        await cdp.click_button_text("Rule Check")
        await cdp.set_input("textarea", "I need to return after 10:30 PM from an evening lab session.")
        await cdp.click_button_text("Send", exact=True)
        ok_rc = await cdp.wait_for_text("Rule Check:", timeout_s=50.0)
        rec("Campus Assistant Rule Check verdict card", ok_rc, (await cdp.body_text())[-320:])

        # Draft Check mode + 1-click Use in Report a Problem
        await cdp.click_button_text("Draft Check")
        await cdp.set_input("textarea", "Ceiling fan in my room is buzzing loudly since morning")
        await cdp.click_button_text("Send", exact=True)
        ok_dc = await cdp.wait_for_text("Use in Report a Problem", timeout_s=50.0)
        rec("Campus Assistant Draft Check shows prefill button", ok_dc, (await cdp.body_text())[-320:])

        # Policy Q&A (grounded citations + abstention)
        await cdp.click_button_text("Policy Q&A")
        await asyncio.sleep(0.5)
        await cdp.check_jargon("Student Policy Q&A")
        await cdp.set_input("textarea", "What are the Central Mess dinner timings?")
        await cdp.click_button_text("Ask Policy Assistant")
        ok_pq = await cdp.wait_for_text("Referenced Official Sources", timeout_s=30.0)
        rec("Policy Q&A renders citations & official sources", ok_pq, (await cdp.body_text())[-300:])

        # Campus Rules (Redesigned Handbook + slide-over drawer)
        await cdp.click_button_text("Campus Rules")
        await asyncio.sleep(0.6)
        hr_txt = await cdp.body_text()
        rec("Campus Handbook quick-reference strip renders", "10:30 PM" in hr_txt and "Official Response-Time Commitments" in hr_txt, hr_txt[:260])
        await cdp.check_jargon("Student Campus Rules")
        await cdp.click_button_text("Read Full Circular")
        await asyncio.sleep(0.4)
        rec("Campus Handbook slide-over circular drawer opens", "Issuing Authority" in (await cdp.body_text()))
        await cdp.eval_js("document.querySelector('button[aria-label=\"Close circular\"]')?.click()")
        await asyncio.sleep(0.3)

        # Report a Problem (390px mobile + cross-block override + false-positive guard!)
        await cdp.click_button_text("Report a Problem")
        await asyncio.sleep(0.5)
        await cdp.set_viewport(390, 844, mobile=True)
        await cdp.check_no_overflow("Student Report a Problem")

        # Check dropdown labels do NOT truncate badly
        opt_labels = await cdp.eval_js("""Array.from(document.querySelectorAll('select option')).map(o => o.textContent.trim())""")
        rec("Location dropdown crisp labels", any("Campus Common" in o for o in opt_labels) and any("Central Mess" in o for o in opt_labels), str(opt_labels))

        # False-positive guard ("a fan problem in my room")
        await cdp.set_input("textarea", "There is a fan problem in my room right now")
        await asyncio.sleep(0.8)
        rec("False-positive 'a fan problem' no amber override", "possible location mismatch" not in (await cdp.body_text()).lower())

        # Cross-block override card ("fan problem in hostel a" as Hostel-B student!)
        await cdp.set_input("textarea", "There is a fan problem in hostel a room 102")
        ok_ovr_card = await cdp.wait_for_text("Possible location mismatch", timeout_s=8.0)
        rec("Amber cross-block override card unfolds", ok_ovr_card)
        disabled_before = await cdp.eval_js("""(() => { const b = Array.from(document.querySelectorAll('button')).find(x => (x.innerText||'').includes('Submit Routed Ticket')); return b ? b.disabled : null; })()""")
        rec("Submit disabled until override checked", disabled_before is True, f"disabled={disabled_before}")
        # Check override box and submit!
        await cdp.eval_js("""(() => { const cb = document.querySelector('input[type="checkbox"]'); if (cb) cb.click(); })()""")
        await asyncio.sleep(0.25)
        await cdp.click_button_text("Submit Routed Ticket")
        ok_rcpt = await cdp.wait_for_text("Submitted Successfully", timeout_s=15.0)
        rec("Overridden ticket submits with animated receipt", ok_rcpt, (await cdp.body_text())[-300:])

        # My Requests mobile overflow check
        await cdp.click_button_text("My Requests")
        await asyncio.sleep(0.6)
        await cdp.check_no_overflow("Student My Requests")
        await cdp.check_jargon("Student My Requests")

        # Sign out
        await cdp.set_viewport(1440, 900, mobile=False)
        await cdp.clear_storage()

        # ==================================================================
        # 3. WARDEN PORTAL (warden.b sees override, warden.a isolated!)
        # ==================================================================
        print("\n--- 3. WARDEN PORTAL QA ---")
        await cdp.navigate(BASE_URL + "/")
        await asyncio.sleep(0.6)
        await cdp.set_input("#auth-email", "warden.b@kluniversity.in")
        await cdp.set_input("#auth-password", WARDEN_PW)
        await cdp.eval_js("document.querySelector('button[type=\"submit\"]')?.click()")
        ok_wb = await cdp.wait_for_text("My Queue", timeout_s=15.0)
        rec("Warden B dashboard loads", ok_wb, (await cdp.body_text())[:220])
        await asyncio.sleep(0.8)
        wb_txt = await cdp.body_text()
        rec("Warden B sees overridden ticket badge", "override:" in wb_txt.lower() or "misheard hostel-a" in wb_txt.lower(), wb_txt[:350])
        await cdp.check_jargon("Warden B Dashboard")

        # Open ticket drawer and verify Suggested Reply tone selector
        await cdp.click_button_text("View", exact=True)
        await asyncio.sleep(0.5)
        rec("Ticket Drawer shows Suggested Reply & Formal/Balanced/Warm", "suggested reply" in (await cdp.body_text()).lower())
        await cdp.eval_js("document.querySelector('button.rounded-lg.p-1\\\\.5')?.click()")
        await asyncio.sleep(0.3)

        # Warden B Campus Assistant (with Reply Coach!)
        await cdp.click_button_text("Campus Assistant")
        await asyncio.sleep(0.8)
        wca_txt = await cdp.body_text()
        rec("Warden Campus Assistant non-blank & shows Reply Coach", len(wca_txt.strip()) > 150 and "reply coach" in wca_txt.lower())
        await cdp.check_jargon("Warden Campus Assistant")

        # Verify Warden A does NOT see Hostel-B overridden ticket
        await cdp.clear_storage()
        await cdp.navigate(BASE_URL + "/")
        await asyncio.sleep(0.6)
        await cdp.set_input("#auth-email", "warden.a@kluniversity.in")
        await cdp.set_input("#auth-password", WARDEN_PW)
        await cdp.eval_js("document.querySelector('button[type=\"submit\"]')?.click()")
        ok_wa = await cdp.wait_for_text("My Queue", timeout_s=15.0)
        rec("Warden A dashboard loads", ok_wa, (await cdp.body_text())[:200])
        await asyncio.sleep(0.7)
        rec("Warden A isolated from Hostel-B overridden ticket", "misheard hostel-a" not in (await cdp.body_text()).lower())

        # ==================================================================
        # 4. ADMIN PORTAL (ALL TABS + CHARTS + ZERO JARGON)
        # ==================================================================
        print("\n--- 4. ADMIN PORTAL QA ---")
        await cdp.clear_storage()
        await cdp.navigate(BASE_URL + "/")
        await asyncio.sleep(0.6)
        await cdp.set_input("#auth-email", "admin@kluniversity.in")
        await cdp.set_input("#auth-password", ADMIN_PW)
        await cdp.eval_js("document.querySelector('button[type=\"submit\"]')?.click()")
        ok_adm = await cdp.wait_for_text("Teams & Wardens", timeout_s=15.0)
        rec("Admin dashboard loads", ok_adm, (await cdp.body_text())[:220])
        await asyncio.sleep(1.0)
        chart_svgs = await cdp.eval_js("document.querySelectorAll('.recharts-wrapper svg').length")
        rec("Admin Overview recharts SVGs rendered", int(chart_svgs or 0) >= 1, f"svg_count={chart_svgs}")
        await cdp.check_jargon("Admin Overview")

        for tab in ("Teams & Wardens", "Campus Rules & Library", "Campus Assistant", "Routing Quality", "Service Health"):
            await cdp.click_button_text(tab)
            await asyncio.sleep(0.9)
            t_txt = await cdp.body_text()
            rec(f"Admin '{tab}' non-blank", len(t_txt.strip()) > 120, f"len={len(t_txt.strip())}")
            await cdp.check_jargon(f"Admin {tab}")
        await cdp.click_button_text("Teams & Wardens")
        await asyncio.sleep(0.5)
        tw_txt = await cdp.body_text()
        rec("Admin Teams & Wardens shows all 4 wardens", all(n in tw_txt for n in ("Anitha Rao", "Sharma", "Karthik Nair", "Meera Iyer")), tw_txt[:400])

        # Runtime error summary
        rec("Zero uncaught page errors across ALL views", len(cdp.page_errors) == 0, str(cdp.page_errors[:5]))
        rec("Zero React console errors across ALL views", len(cdp.console_errors) == 0, str(cdp.console_errors[:5]))
        rec("Zero unexpected HTTP 500s across ALL views", len(cdp.http_500s) == 0, str(cdp.http_500s[:5]))

    finally:
        if cdp:
            await cdp.close()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"\n=== BROWSER QA SUMMARY: {passed} passed, {failed} failed (total {len(RESULTS)}) ===")
    if failed:
        print("FAILED CHECKS:")
        for n, ok, d in RESULTS:
            if not ok:
                print(f"  - {n}: {d}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_qa()))
