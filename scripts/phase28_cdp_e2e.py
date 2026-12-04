"""
FASE 28 — AUTONOMIA OPERACIONAL, SCORECARD 31 PILARES (A..AE), 7 DIMENSÕES,
CENTRAL DE PENDÊNCIAS 1-CLIQUE, 5 CONECTORES GRATUITOS, AI TELEMETRY (POLLINATIONS),
PAUSAR/RETOMAR AUTOMAÇÕES, CICLO AUTÔNOMO 10 ETAPAS & DUAL-THEME/MULTI-VIEWPORT E2E.
Executa em Chrome real contra produção (https://automacao.projetosunion.cloud) isolado em QA_AUTOMATED_TENANT.
"""
import asyncio
import base64
import json
import subprocess
import tempfile
import time
from pathlib import Path
import httpx
import websockets

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT_DIR / "UNION_GROWTH_OS_PHASE28_EVIDENCE"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROD_URL = "https://automacao.projetosunion.cloud"
CDP_PORT = 9348


class CDPClient:
    def __init__(self, ws):
        self.ws = ws
        self._id = 0
        self.pending = {}
        self.console_errors = []
        self.exceptions = []
        self.network_4xx_5xx = []
        self.network_failed = []
        self.url_token_leaks = []
        self._reader_task = asyncio.create_task(self._read_loop())

    async def _read_loop(self):
        try:
            async for raw in self.ws:
                msg = json.loads(raw)
                if "id" in msg:
                    fut = self.pending.pop(msg["id"], None)
                    if fut and not fut.done():
                        fut.set_result(msg)
                else:
                    method = msg.get("method", "")
                    params = msg.get("params", {})
                    if method == "Runtime.exceptionThrown":
                        exc_obj = params.get("exceptionDetails", {}).get("exception", {}).get("description", "")
                        self.exceptions.append(str(exc_obj or params)[:260])
                    elif method == "Console.messageAdded":
                        m = params.get("message", {})
                        if m.get("level") == "error":
                            self.console_errors.append(str(m.get("text", ""))[:260])
                    elif method == "Network.loadingFailed":
                        err = str(params.get("errorText") or "")
                        if err and not params.get("canceled"):
                            self.network_failed.append(err[:180])
                    elif method == "Network.requestWillBeSent":
                        url = params.get("request", {}).get("url", "")
                        if "access_token=" in url.lower() or "token=eyj" in url.lower():
                            self.url_token_leaks.append(url[:150])
                    elif method == "Network.responseReceived":
                        resp = params.get("response", {})
                        st = resp.get("status", 0)
                        url = resp.get("url", "")
                        if st >= 400 and "favicon.ico" not in url:
                            self.network_4xx_5xx.append({"status": st, "url": url})
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    async def send(self, method: str, params: dict | None = None):
        self._id += 1
        cid = self._id
        fut = asyncio.get_running_loop().create_future()
        self.pending[cid] = fut
        await self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        return await asyncio.wait_for(fut, timeout=25.0)

    async def evaluate(self, js: str):
        res = await self.send("Runtime.evaluate", {"expression": js, "awaitPromise": True, "returnByValue": True})
        return res.get("result", {}).get("result", {}).get("value")

    async def screenshot(self, filename: str):
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        b64 = res.get("result", {}).get("data", "")
        if b64:
            p = OUT_DIR / filename
            p.write_bytes(base64.b64decode(b64))
            return {"file": filename, "size_bytes": p.stat().st_size}
        return None

    async def set_viewport(self, width: int, height: int, mobile: bool = False):
        await self.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": mobile})
        await asyncio.sleep(0.45)

    async def click_by_text(self, selector: str, substring: str) -> bool:
        js = f"""
        (() => {{
            const els = Array.from(document.querySelectorAll({json.dumps(selector)}));
            const target = els.find(el => {{
                if (el.disabled) return false;
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) return false;
                const txt = (el.innerText || el.getAttribute('aria-label') || '').trim().replace(/\\s+/g, ' ');
                return txt.includes({json.dumps(substring)});
            }});
            if (!target) return false;
            target.scrollIntoView({{ block: 'center' }});
            target.click();
            return true;
        }})()
        """
        ok = bool(await self.evaluate(js))
        await asyncio.sleep(0.45)
        return ok

    async def wait_idle(self, timeout_s: float = 15.0):
        for _ in range(int(timeout_s / 0.4)):
            await asyncio.sleep(0.4)
            busy = await self.evaluate("document.querySelector('button[aria-label=\"Atualizar Dados\"]')?.getAttribute('data-loading') === 'true'")
            if not busy:
                return True
        return False

    async def wait_for_text(self, selector: str, substring: str, timeout_s: float = 18.0) -> bool:
        for _ in range(int(timeout_s / 0.4)):
            found = await self.evaluate(f"((document.querySelector({json.dumps(selector)})?.innerText) || '').includes({json.dumps(substring)})")
            if found:
                return True
            await asyncio.sleep(0.4)
        return False

    async def close(self):
        self._reader_task.cancel()


async def run_phase28_e2e():
    tmp_profile = tempfile.mkdtemp(prefix="ugos_p28_cdp_")
    proc = subprocess.Popen(
        [CHROME_PATH, "--headless=new", "--disable-gpu", "--no-sandbox", "--window-size=1920,1080", f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tmp_profile}", "about:blank"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    ws_url = None
    for _ in range(35):
        try:
            tabs = httpx.get(f"http://127.0.0.1:{CDP_PORT}/json", timeout=2.0).json()
            tab = next((t for t in tabs if t.get("type") == "page" and t.get("webSocketDebuggerUrl")), None)
            if tab:
                ws_url = tab["webSocketDebuggerUrl"]
                break
        except Exception:
            await asyncio.sleep(0.4)
    if not ws_url:
        proc.terminate()
        raise RuntimeError("Chrome CDP unavailable")

    report = {
        "prod_url": PROD_URL,
        "checks": {},
        "accessibility": {},
        "viewports": {},
        "screenshots": [],
        "telemetry": {},
    }

    try:
        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            await cdp.send("Page.enable")
            await cdp.send("Runtime.enable")
            await cdp.send("Console.enable")
            await cdp.send("Network.enable")
            await cdp.set_viewport(1920, 1080, False)

            t0 = time.time()
            await cdp.send("Page.navigate", {"url": f"{PROD_URL}/"})
            await asyncio.sleep(3.2)

            login_ok = await cdp.evaluate("""
                (() => {
                    const e = document.querySelector('input[type="email"]');
                    const p = document.querySelector('input[type="password"]');
                    const b = document.querySelector('button[type="submit"]');
                    if (!e || !p || !b) return false;
                    const setVal = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                    setVal.call(e, 'admin@projetosunion.cloud');
                    e.dispatchEvent(new Event('input', { bubbles: true }));
                    setVal.call(p, 'UnionGrowth#2026!');
                    p.dispatchEvent(new Event('input', { bubbles: true }));
                    b.click();
                    return true;
                })()
            """)
            await asyncio.sleep(4.2)
            await cdp.wait_idle()

            ver_payload = httpx.get(f"{PROD_URL}/api/v1/system/version", timeout=15.0).json()
            releases_payload = httpx.get(f"{PROD_URL}/api/v1/system/releases", timeout=15.0).json()
            expected_ver = str(ver_payload.get("version") or "").strip()
            expected_tag = str(ver_payload.get("git_tag") or f"v{expected_ver}").strip()
            expected_env = str(ver_payload.get("environment_label") or "PRODUCTION").strip()
            expected_rel_count = len(releases_payload.get("releases") or [])

            switched_qa = await cdp.evaluate("""
                (() => {
                    const sel = document.querySelector('#ug-tenant-select');
                    if (!sel) return false;
                    const opt = Array.from(sel.options).find(o => o.text.includes('QA_AUTOMATED'));
                    if (!opt) return false;
                    const setSel = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, 'value').set;
                    setSel.call(sel, opt.value);
                    sel.dispatchEvent(new Event('change', { bubbles: true }));
                    return true;
                })()
            """)
            await asyncio.sleep(2.2)
            await cdp.wait_idle()

            # 1. Dashboard Overview + Global Header SemVer Badge + Drawer
            dashboard_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Growth Score') && t.includes('ASK UNION');
                })()
            """)
            badge_txt = await cdp.evaluate("(document.querySelector('#ug-version-badge-btn')?.innerText) || ''") or ""
            header_v25_ok = bool(expected_ver and expected_tag in badge_txt and expected_env in badge_txt)
            await cdp.evaluate("document.querySelector('#ug-version-badge-btn')?.click()")
            await cdp.wait_for_text("body", f"Histórico de Releases ({expected_rel_count})", timeout_s=10.0)
            body_rel = await cdp.evaluate("(document.body.innerText) || ''") or ""
            release_history_ok = "Histórico de Releases" in body_rel and f"({expected_rel_count})" in body_rel and expected_ver in body_rel
            sh1 = await cdp.screenshot("01_phase28_header_v250_drawer.png")
            if sh1:
                report["screenshots"].append(sh1)

            # 2. Audit Center: 31 Pilares & 7 Dimensões + Central Acionável de Pendências
            jumped_audit = await cdp.click_by_text("button", "Central de Auditoria")
            if not jumped_audit:
                await cdp.click_by_text("aside button", "Gestão")
                await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Auditoria")
            await cdp.wait_for_text("main", "Scorecard Oficial de 31 Pilares (A..AE)", timeout_s=15.0)
            pillars_31_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Scorecard Oficial de 31 Pilares (A..AE)') && t.includes('A. Maturidade técnica') && t.includes('AE. Experiência de execução') && t.includes('INTEGRACOES');
                })()
            """)
            sh2 = await cdp.screenshot("02_phase28_maturity_31_pillars.png")
            if sh2:
                report["screenshots"].append(sh2)

            await cdp.click_by_text("main button", "Central de Pendências")
            await cdp.wait_for_text("main", "Central Acionável de Pendências", timeout_s=10.0)
            await cdp.click_by_text("main button", "Resolver Todas Autoexecutáveis")
            await asyncio.sleep(6.0)
            await cdp.wait_for_text("main", "VALIDADO", timeout_s=20.0)
            pendencies_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Central Acionável de Pendências') && t.includes('VALIDADO') && t.includes('DEPENDENTE_DE_CREDENCIAL');
                })()
            """)
            sh3 = await cdp.screenshot("03_phase28_pendency_resolution_center.png")
            if sh3:
                report["screenshots"].append(sh3)

            # 3. Free Public Connectors + Matrix + Audit Events
            await cdp.click_by_text("aside button", "Gestão")
            await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Integrações")
            await cdp.wait_for_text("main", "5 Conectores Públicos Gratuitos Operacionais", timeout_s=12.0)
            await cdp.click_by_text("main button", "Testar 5 Conectores Gratuitos Agora")
            await asyncio.sleep(5.0)
            await cdp.wait_for_text("main", "Matriz Real", timeout_s=15.0)
            free_connectors_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('5 Conectores Públicos Gratuitos Operacionais')
                        && t.includes('Matriz Real')
                        && (t.includes('Últimos Eventos de Saúde de Integrações') || t.includes('IntegrationAuditEvent'))
                        && t.includes('HTTP ');
                })()
            """)
            sh4 = await cdp.screenshot("04_phase28_free_connectors_matrix.png")
            if sh4:
                report["screenshots"].append(sh4)

            # 4. AI Agents Overview & AI Engines Hub Telemetry & Pollinations Free Tier
            await cdp.click_by_text("header button", "Modo Simples")
            await asyncio.sleep(0.5)
            await cdp.click_by_text("aside button", "Inteligência Artificial")
            await asyncio.sleep(0.6)
            agents_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('AI CEO') && (t.includes('Agentes') || t.includes('HYBRID') || t.includes('DETERMINISTIC'));
                })()
            """)
            await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Modelos & Provedores")
            await cdp.wait_for_text("main", "Telemetria Multimotor", timeout_s=15.0)
            ai_telemetry_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Telemetria Multimotor') && t.includes('pollinations_free');
                })()
            """)
            sh5 = await cdp.screenshot("05_phase28_ai_telemetry_pollinations.png")
            if sh5:
                report["screenshots"].append(sh5)

            # 5. Automations Pausar/Retomar + Ciclo Autônomo 10 Etapas
            await cdp.click_by_text("aside button", "Inteligência Artificial")
            await asyncio.sleep(0.5)
            await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Automações 24/7")
            await cdp.wait_for_text("main", "Ciclo Autônomo Completo de Marketing", timeout_s=15.0)
            await cdp.click_by_text("main button", "Executar Ciclo Autônomo (10 Etapas)")
            await cdp.wait_for_text("body", "etapas concluídas", timeout_s=22.0)
            await asyncio.sleep(0.6)
            toggled_pause = await cdp.click_by_text("main button", "Pausar")
            await cdp.wait_for_text("main", "Retomar", timeout_s=10.0)
            await asyncio.sleep(0.4)
            toggled_resume = await cdp.click_by_text("main button", "Retomar")
            await cdp.wait_idle()
            await asyncio.sleep(0.8)
            cycle_and_toggle_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Ciclo Autônomo Completo de Marketing') && t.includes('Pausar');
                })()
            """) and toggled_pause and toggled_resume
            sh6 = await cdp.screenshot("06_phase28_automations_toggle_autonomous_cycle.png")
            if sh6:
                report["screenshots"].append(sh6)

            # 6. Multi-Viewport Overflow (Mobile 390 + Tablet 768 + Desktop 1440)
            viewports = {}
            for vw, vh, mob, tag in [(390, 844, True, "mobile_390"), (768, 1024, True, "tablet_768"), (1440, 900, False, "desktop_1440")]:
                await cdp.set_viewport(vw, vh, mob)
                ov = await cdp.evaluate("Math.round(document.documentElement.scrollWidth - window.innerWidth)")
                viewports[tag] = {"overflow_px": ov, "ok": (ov or 0) <= 2}
            report["viewports"] = viewports

            # 7. Accessibility basics
            a11y = await cdp.evaluate("""
                (() => {
                    const imgs = Array.from(document.querySelectorAll('img')).filter(i => i.offsetParent !== null && !i.hasAttribute('alt')).length;
                    const btns = Array.from(document.querySelectorAll('button')).filter(b => b.offsetParent !== null && !b.innerText.trim() && !b.getAttribute('aria-label')).length;
                    return { lang: document.documentElement.lang, missing_alt: imgs, unlabeled_buttons: btns };
                })()
            """)
            report["accessibility"] = a11y

            await cdp.close()
            total_s = round(time.time() - t0, 2)
            unexpected_http = [e for e in cdp.network_4xx_5xx if e.get("status", 0) >= 400 and "/api/v1/" in e.get("url", "")]
            report["checks"] = {
                "login_ok": login_ok,
                "switched_qa": switched_qa,
                "dashboard_ok": dashboard_ok,
                "header_v25_ok": header_v25_ok,
                "release_history_ok": release_history_ok,
                "pillars_31_ok": pillars_31_ok,
                "pendencies_ok": pendencies_ok,
                "free_connectors_ok": free_connectors_ok,
                "agents_ok": agents_ok,
                "ai_telemetry_ok": ai_telemetry_ok,
                "cycle_and_toggle_ok": cycle_and_toggle_ok,
            }
            report["telemetry"] = {
                "elapsed_seconds": total_s,
                "console_errors_count": len(cdp.console_errors),
                "exceptions_count": len(cdp.exceptions),
                "http_api_errors_count": len(unexpected_http),
                "network_failed_count": len(cdp.network_failed),
                "url_token_leaks": len(cdp.url_token_leaks),
                "unexpected_http": unexpected_http,
                "network_failed": cdp.network_failed,
            }

            (OUT_DIR / "phase28_cdp_e2e_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps(report, indent=2, ensure_ascii=False))

            failed_checks = [k for k, v in report["checks"].items() if not v]
            assert not failed_checks, f"Checks falharam: {failed_checks}"
            assert not unexpected_http, f"Erros HTTP API >=400: {unexpected_http}"
            assert len(cdp.network_failed) == 0, f"Falhas de rede: {cdp.network_failed}"
            assert len(cdp.console_errors) == 0, f"Erros de console: {cdp.console_errors}"
            assert len(cdp.exceptions) == 0, f"Exceções JS: {cdp.exceptions}"
            assert len(cdp.url_token_leaks) == 0, "Token leak detectado em URL!"
            assert all(v["ok"] for v in viewports.values()), f"Overflow detectado: {viewports}"
            print("\nPHASE 28 CHROME CDP E2E — 100% PASS!")
    finally:
        proc.terminate()


if __name__ == "__main__":
    asyncio.run(run_phase28_e2e())
