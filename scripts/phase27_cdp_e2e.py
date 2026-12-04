"""
FASE 27 — GLOBAL VERSIONING (SemVer), 25-CATEGORY AUDIT CENTER, TRACEABILITY MATRIX,
SHA-256 BACKUP RESTORE TEST, PERSISTENT GROWTH CENTER (0-90D), AI 12-AGENT BENCHMARK,
VISUAL AUTOMATION PRESETS & WCAG/8-VIEWPORT E2E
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

import re

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT_DIR / "UNION_GROWTH_OS_PHASE27_EVIDENCE"
OUT_DIR.mkdir(parents=True, exist_ok=True)

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROD_URL = "https://automacao.projetosunion.cloud"
CDP_PORT = 9347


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

    async def click_by_text(self, selector: str, substring: str, exact: bool = False) -> bool:
        js = f"""
        (() => {{
            const els = Array.from(document.querySelectorAll({json.dumps(selector)}));
            const target = els.find(el => {{
                if (el.disabled) return false;
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) return false;
                const txt = (el.innerText || el.getAttribute('aria-label') || '').trim().replace(/\\s+/g, ' ');
                return {'txt === ' + json.dumps(substring) if exact else 'txt.includes(' + json.dumps(substring) + ')'};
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

    async def click_aria(self, prefix: str) -> bool:
        ok = bool(
            await self.evaluate(
                f"(() => {{ const el = Array.from(document.querySelectorAll('button')).find(b => (b.getAttribute('aria-label') || '').includes({json.dumps(prefix)})); if (!el) return false; el.click(); return true; }})()"
            )
        )
        await asyncio.sleep(0.45)
        return ok

    async def wait_idle(self, timeout_s: float = 15.0):
        for _ in range(int(timeout_s / 0.4)):
            await asyncio.sleep(0.4)
            busy = await self.evaluate("document.querySelector('button[aria-label=\"Atualizar Dados\"]')?.getAttribute('data-loading') === 'true'")
            if not busy:
                return True
        return False

    async def wait_for_text(self, selector: str, substring: str, timeout_s: float = 14.0) -> bool:
        for _ in range(int(timeout_s / 0.4)):
            found = await self.evaluate(f"((document.querySelector({json.dumps(selector)})?.innerText) || '').includes({json.dumps(substring)})")
            if found:
                return True
            await asyncio.sleep(0.4)
        return False

    async def close(self):
        self._reader_task.cancel()


async def run_phase27_e2e():
    tmp_profile = tempfile.mkdtemp(prefix="ugos_p27_cdp_")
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

            # Fontes oficiais para validação contratual dinâmica (sem versões ou quantidades hardcoded)
            ver_payload = httpx.get(f"{PROD_URL}/api/v1/system/version", timeout=15.0).json()
            health_payload = httpx.get(f"{PROD_URL}/health", timeout=15.0).json()
            releases_payload = httpx.get(f"{PROD_URL}/api/v1/system/releases", timeout=15.0).json()
            expected_version = str(ver_payload.get("version") or "").strip()
            expected_env = str(ver_payload.get("environment_label") or "PRODUCTION").strip()
            expected_tag = str(ver_payload.get("git_tag") or f"v{expected_version}").strip()
            releases_list = releases_payload.get("releases") or []
            expected_releases_count = len(releases_list)
            prev_tag = str(releases_list[1].get("git_tag") or "") if expected_releases_count > 1 else expected_tag
            semver_valid = bool(re.match(r"^\d+\.\d+\.\d+$", expected_version))
            version_consistent_with_health = expected_version == str(health_payload.get("version") or "").strip()

            # Isolar exclusivamente no tenant QA_AUTOMATED_TENANT (setter compatível com React controlled select)
            qa_tid = await cdp.evaluate("""
                (() => {
                    const sel = document.querySelector('#ug-tenant-select');
                    if (!sel) return null;
                    const opt = Array.from(sel.options).find(o => o.text.includes('QA_AUTOMATED'));
                    if (!opt) return null;
                    const setSel = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, 'value').set;
                    setSel.call(sel, opt.value);
                    sel.dispatchEvent(new Event('change', { bubbles: true }));
                    return Number(opt.value);
                })()
            """)
            switched_qa = bool(qa_tid)
            await asyncio.sleep(2.4)
            await cdp.wait_idle()

            # 1. Global Header SemVer Badge (contrato dinâmico SemVer + consistência /health + /system/version)
            badge_text = await cdp.evaluate("(document.querySelector('#ug-version-badge-btn')?.innerText) || ''") or ""
            header_semver_ok = bool(
                semver_valid
                and version_consistent_with_health
                and expected_tag in badge_text
                and expected_env in badge_text
            )
            sh1 = await cdp.screenshot("01_phase27_header_semver_badge.png")
            if sh1:
                report["screenshots"].append(sh1)

            # 2. Release History Drawer (contagem real e releases oficiais via API)
            await cdp.evaluate("document.querySelector('#ug-version-badge-btn')?.click()")
            await cdp.wait_for_text("body", f"Histórico de Releases ({expected_releases_count})", timeout_s=10.0)
            await asyncio.sleep(0.4)
            body_txt = await cdp.evaluate("(document.body.innerText) || ''") or ""
            release_drawer_ok = (
                "Controle SemVer" in body_txt
                and expected_version in body_txt
                and f"Histórico de Releases ({expected_releases_count})" in body_txt
                and expected_releases_count > 0
                and prev_tag in body_txt
            )
            sh2 = await cdp.screenshot("02_phase27_release_history_drawer.png")
            if sh2:
                report["screenshots"].append(sh2)

            # Jump from Drawer -> Audit Center (or click menu)
            jumped_audit = await cdp.click_by_text("button", "Central de Auditoria")
            if not jumped_audit:
                await cdp.click_by_text("button", "Fechar")
                await cdp.click_by_text("aside button", "Gestão")
                await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Auditoria")
            await asyncio.sleep(1.5)
            await cdp.wait_idle()

            # 3. Audit Center Integrity: contrato dinâmico API (/system/maturity + /system/audit/run) + UI real
            token_val = await cdp.evaluate("localStorage.getItem('ug_token')") or ""
            api_hdrs = {"Authorization": f"Bearer {token_val}", "X-Tenant-Id": str(qa_tid or "")}
            maturity_api = httpx.get(f"{PROD_URL}/api/v1/system/maturity", headers=api_hdrs, timeout=15.0).json()
            pillars_api = maturity_api.get("pillars_31") or []
            dims_obj = maturity_api.get("dimensions_7") or {}
            dims_labels = [str(d.get("dimension") or k) for k, d in dims_obj.items()]
            pillar_names_unique = len({str(p.get("pillar") or p.get("name") or "").strip() for p in pillars_api if p.get("pillar") or p.get("name")})

            await cdp.click_by_text("main button", "EXECUTAR AUDITORIA COMPLETA")
            await asyncio.sleep(2.5)
            await cdp.wait_idle()
            await cdp.wait_for_text("main", "Scorecard Oficial", timeout_s=15.0)
            audit_hist = httpx.get(f"{PROD_URL}/api/v1/system/audit/history", headers=api_hdrs, timeout=15.0).json()
            latest_run = audit_hist.get("latest") or {}
            audit_cats_api = latest_run.get("categories") or []
            if not audit_cats_api:
                run_resp = httpx.post(f"{PROD_URL}/api/v1/system/audit/run", headers=api_hdrs, timeout=20.0).json()
                audit_cats_api = run_resp.get("categories") or []
                latest_run = run_resp

            main_txt = await cdp.evaluate("(document.querySelector('main')?.innerText) || ''") or ""
            first_pillar = str(pillars_api[0].get("pillar") or pillars_api[0].get("name") or "") if pillars_api else ""
            last_pillar = str(pillars_api[-1].get("pillar") or pillars_api[-1].get("name") or "") if pillars_api else ""
            pillars_rendered_ok = (
                len(pillars_api) > 0
                and pillar_names_unique == len(pillars_api)
                and len(dims_labels) > 0
                and all(dl in main_txt for dl in dims_labels)
                and bool(first_pillar and first_pillar in main_txt)
                and bool(last_pillar and last_pillar in main_txt)
                and str(maturity_api.get("overall_maturity_score")) in main_txt
            )

            # Validar também a aba das Categorias Históricas contra o payload real da auditoria
            await cdp.click_by_text("main button", "Categorias Históricas")
            await cdp.wait_for_text("main", str(latest_run.get("global_score") or "86"), timeout_s=12.0)
            await asyncio.sleep(0.4)
            hist_main_txt = await cdp.evaluate("(document.querySelector('main')?.innerText) || ''") or ""
            cat_names_unique = len({str(c.get("category") or c.get("name") or "").strip() for c in audit_cats_api if c.get("category") or c.get("name")})
            first_cat_name = str(audit_cats_api[0].get("category") or audit_cats_api[0].get("name") or "") if audit_cats_api else ""
            last_cat_name = str(audit_cats_api[-1].get("category") or audit_cats_api[-1].get("name") or "") if audit_cats_api else ""
            cats_rendered_ok = (
                len(audit_cats_api) > 0
                and cat_names_unique == len(audit_cats_api)
                and bool(first_cat_name and first_cat_name in hist_main_txt)
                and bool(last_cat_name and last_cat_name in hist_main_txt)
                and str(latest_run.get("global_score")) in hist_main_txt
            )
            audit_25_ok = bool(pillars_rendered_ok and cats_rendered_ok)
            report["audit_contract_validation"] = {
                "expected_version": expected_version,
                "expected_releases_count": expected_releases_count,
                "pillars_count": len(pillars_api),
                "dimensions_count": len(dims_labels),
                "categories_count": len(audit_cats_api),
                "pillars_rendered_ok": pillars_rendered_ok,
                "categories_rendered_ok": cats_rendered_ok,
            }
            sh3 = await cdp.screenshot("03_phase27_audit_25_categories.png")
            if sh3:
                report["screenshots"].append(sh3)

            # 4. Traceability Matrix
            await cdp.click_by_text("main button", "Matriz de Rastreabilidade")
            await cdp.wait_for_text("main", "Sistema SemVer + Histórico de Releases", timeout_s=8.0)
            await asyncio.sleep(0.4)
            traceability_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Sistema SemVer + Histórico de Releases') && t.includes('Growth Execution Center');
                })()
            """)
            sh4 = await cdp.screenshot("04_phase27_traceability_matrix.png")
            if sh4:
                report["screenshots"].append(sh4)

            # 5. Isolated Backup SHA-256 Restore Test
            await cdp.click_by_text("main button", "Backup, Histórico")
            await asyncio.sleep(0.6)
            await cdp.click_by_text("main button", "Testar Restauração Isolada")
            await cdp.wait_for_text("main", "Teste de Recuperação Isolada Concluído", timeout_s=15.0)
            await asyncio.sleep(0.4)
            restore_sha_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Teste de Recuperação Isolada Concluído') && t.includes('SHA-256');
                })()
            """)
            sh5 = await cdp.screenshot("05_phase27_backup_restore_test.png")
            if sh5:
                report["screenshots"].append(sh5)

            # 6. Persistent Growth Execution Center (0/7/30/90d + Concluir + Replanejar)
            await cdp.click_by_text("aside button", "Início")
            await asyncio.sleep(0.8)
            await cdp.click_by_text("main button", "Centro de Crescimento (0–90d)")
            await asyncio.sleep(1.2)
            await cdp.click_by_text("main button", "Gerar Plano 0–90d")
            await asyncio.sleep(1.2)
            await cdp.wait_for_text("main", "Gerar Plano 0–90d", timeout_s=15.0)
            await cdp.wait_for_text("main", "Plano de Execução Priorizado", timeout_s=15.0)
            await cdp.click_by_text("main button", "Concluir")
            done_ok = await cdp.wait_for_text("main", "Concluíd", timeout_s=12.0)
            await cdp.wait_idle()
            await asyncio.sleep(0.6)
            await cdp.click_by_text("main button", "Replanejar")
            replan_ok = await cdp.wait_for_text("main", "Replanejad", timeout_s=12.0)
            await cdp.wait_idle()
            await asyncio.sleep(0.5)
            growth_persist_ok = bool(done_ok and replan_ok) and await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Prioridade:') && t.includes('Responsável:') && t.includes('Meta de sucesso:') && (t.includes('Replanejada') || t.includes('Replanejado'));
                })()
            """)
            sh6 = await cdp.screenshot("06_phase27_persistent_growth_center.png")
            if sh6:
                report["screenshots"].append(sh6)

            # 7. AI Benchmark 12 Agents (R$ 0,00) + 8. Visual Automations Presets
            await cdp.click_by_text("aside button", "Inteligência Artificial")
            await asyncio.sleep(0.8)
            await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Automações 24/7")
            await cdp.wait_for_text("main", "Templates Visuais em 1 Clique", timeout_s=10.0)
            auto_presets_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Templates Visuais em 1 Clique') && t.includes('Ativar Preset em 1 Clique');
                })()
            """)
            sh8 = await cdp.screenshot("08_phase27_automations_presets_flow.png")
            if sh8:
                report["screenshots"].append(sh8)

            # Revelar sub-abas avançadas para abrir Modelos & Provedores e rodar Benchmark 12 Agentes
            await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Avançado")
            await asyncio.sleep(1.0)
            await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Modelos")
            await cdp.wait_for_text("main", "Política & Agentes", timeout_s=10.0)
            await cdp.click_by_text("main button", "Política & Agentes")
            await asyncio.sleep(0.6)
            await cdp.click_by_text("main button", "Benchmark 12 Agentes")
            await cdp.wait_for_text("main", "Resultado do Benchmark (12 agentes", timeout_s=12.0)
            await asyncio.sleep(0.4)
            ai_benchmark_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Resultado do Benchmark (12 agentes') && t.includes('Custo: R$ 0,00');
                })()
            """)
            sh7 = await cdp.screenshot("07_phase27_ai_benchmark_12_agents.png")
            if sh7:
                report["screenshots"].append(sh7)
            # Restaurar Modo Simples para manter o estado limpo
            await cdp.evaluate("document.querySelector('#ug-ui-mode-toggle')?.click()")
            await asyncio.sleep(0.6)

            await cdp.click_by_text("aside button", "Gestão")
            await cdp.click_by_text('nav[aria-label*="Submenus"] button', "Configurações & Planos")
            await asyncio.sleep(1.2)
            plans_ok = await cdp.evaluate("""
                (() => {
                    const t = document.querySelector('main')?.innerText || '';
                    return t.includes('Planos PLG & Consumo do Workspace') && t.includes('Cobrança desativada');
                })()
            """)
            sh9 = await cdp.screenshot("09_phase27_plans_entitlements.png")
            if sh9:
                report["screenshots"].append(sh9)

            # 9. Light Mode & WCAG & 8 Viewports
            await cdp.click_aria("Ativar Modo Claro")
            await asyncio.sleep(0.5)
            light_ok = await cdp.evaluate("document.documentElement.classList.contains('light')")
            sh10 = await cdp.screenshot("10_phase27_light_mode.png")
            if sh10:
                report["screenshots"].append(sh10)
            await cdp.click_aria("Ativar Modo Escuro")
            await asyncio.sleep(0.4)

            await cdp.click_by_text("aside button", "Início")
            await cdp.wait_idle()
            a11y = await cdp.evaluate("""
                (() => {
                    const btns = Array.from(document.querySelectorAll('button')).filter(b => b.getBoundingClientRect().width > 0);
                    const unlabeledBtns = btns.filter(b => !(b.innerText || '').trim() && !(b.getAttribute('aria-label') || '').trim() && !(b.getAttribute('title') || '').trim());
                    const inputs = Array.from(document.querySelectorAll('input, select, textarea')).filter(i => i.getBoundingClientRect().width > 0);
                    const unlabeledInputs = inputs.filter(i => !(i.getAttribute('aria-label') || '').trim() && !(i.getAttribute('placeholder') || '').trim() && !(i.id && document.querySelector(`label[for="${i.id}"]`)));
                    return {
                        lang: document.documentElement.lang,
                        total_buttons: btns.length,
                        unlabeled_buttons: unlabeledBtns.length,
                        unlabeled_inputs: unlabeledInputs.length,
                        passed: document.documentElement.lang === 'pt-BR' && unlabeledBtns.length === 0 && unlabeledInputs.length === 0
                    };
                })()
            """)
            report["accessibility"] = a11y or {}

            vp_list = [
                ("desktop_1920x1080", 1920, 1080, False),
                ("desktop_1440x900", 1440, 900, False),
                ("notebook_1366x768", 1366, 768, False),
                ("compact_1024x768", 1024, 768, False),
                ("tablet_768x1024", 768, 1024, True),
                ("mobile_430x932", 430, 932, True),
                ("mobile_390x844", 390, 844, True),
                ("mobile_small_360x800", 360, 800, True),
            ]
            for name, w, h, mob in vp_list:
                await cdp.set_viewport(w, h, mob)
                m = await cdp.evaluate("({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})")
                ov = max(0, (m or {}).get("sw", 0) - (m or {}).get("cw", 0))
                report["viewports"][name] = {
                    "scrollWidth": (m or {}).get("sw"),
                    "clientWidth": (m or {}).get("cw"),
                    "overflowPx": ov,
                    "passed": ov == 0,
                }
                if name == "mobile_small_360x800":
                    sh11 = await cdp.screenshot("11_phase27_mobile_360x800.png")
                    if sh11:
                        report["screenshots"].append(sh11)

            report["checks"] = {
                "login_ok": bool(login_ok),
                "switched_qa": bool(switched_qa),
                "header_semver_ok": bool(header_semver_ok),
                "release_drawer_ok": bool(release_drawer_ok),
                "audit_25_categories_ok": bool(audit_25_ok),
                "traceability_matrix_ok": bool(traceability_ok),
                "backup_restore_sha256_ok": bool(restore_sha_ok),
                "growth_center_persisted_ok": bool(growth_persist_ok),
                "ai_benchmark_12_agents_ok": bool(ai_benchmark_ok),
                "automations_presets_flow_ok": bool(auto_presets_ok),
                "plans_entitlements_ok": bool(plans_ok),
                "light_mode_ok": bool(light_ok),
                "total_elapsed_s": round(time.time() - t0, 2),
            }
            report["telemetry"] = {
                "console_errors_count": len(cdp.console_errors),
                "console_errors": cdp.console_errors,
                "exceptions_count": len(cdp.exceptions),
                "exceptions": cdp.exceptions,
                "network_4xx_5xx_count": len(cdp.network_4xx_5xx),
                "network_failed_count": len(cdp.network_failed),
                "url_token_leaks_count": len(cdp.url_token_leaks),
                "network_4xx_5xx": cdp.network_4xx_5xx,
                "network_failed": cdp.network_failed,
            }
            report["all_phase27_e2e_passed"] = (
                bool(
                    login_ok
                    and switched_qa
                    and header_semver_ok
                    and release_drawer_ok
                    and audit_25_ok
                    and traceability_ok
                    and restore_sha_ok
                    and growth_persist_ok
                    and ai_benchmark_ok
                    and auto_presets_ok
                    and plans_ok
                    and light_ok
                )
                and bool(report["accessibility"].get("passed"))
                and all(v.get("passed") for v in report["viewports"].values())
                and len(cdp.console_errors) == 0
                and len(cdp.exceptions) == 0
                and len(cdp.network_4xx_5xx) == 0
                and len(cdp.network_failed) == 0
                and len(cdp.url_token_leaks) == 0
            )
            await cdp.close()
    finally:
        proc.terminate()

    out_path = OUT_DIR / "phase27_cdp_e2e.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not report["all_phase27_e2e_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(run_phase27_e2e())
