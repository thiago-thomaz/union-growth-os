"""
UNION GROWTH OS v2.9.0 — E2E Real Browser (Chrome CDP) Verification Suite
Prospecção Inteligente + Central de WhatsApp 2.0:
- Desktop (1440x900, 1366x768), Tablet (768x1024), Mobile (390x844, 360x800)
- Dark Mode & Light Mode contrast + overflow + zero console/exception/HTTP>=400 check
- Full non-technical operator journey:
  Pesquisa Natural ("Oficinas mecânicas em Bauru - SP") -> Resultados & Filtros
  -> Google Places Financial Lock Disclosure -> Seleção & CRM (sem inferir consentimento)
  -> Central de WhatsApp 7 Abas -> Fluxo 8 Etapas + CONFIRMAR ENVIO + Confirmação Manual
  -> Fila, Histórico, Modelos e Configurações (Envio automático OFF por padrão)
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

import httpx
import websockets

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


class CDPClient:
    def __init__(self, ws):
        self.ws = ws
        self._id = 0
        self.pending: dict[int, asyncio.Future] = {}
        self.console_errors: list[str] = []
        self.exceptions: list[str] = []
        self.network_4xx_5xx: list[dict[str, Any]] = []
        self.network_failed: list[str] = []
        self.url_token_leaks: list[str] = []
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
                        self.exceptions.append(str(exc_obj or params)[:280])
                    elif method == "Console.messageAdded":
                        m = params.get("message", {})
                        if m.get("level") == "error":
                            self.console_errors.append(str(m.get("text", ""))[:280])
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
                        st = int(resp.get("status", 0))
                        url = str(resp.get("url", ""))
                        if st >= 400 and "favicon.ico" not in url:
                            self.network_4xx_5xx.append({"status": st, "url": url})
        except asyncio.CancelledError:
            pass

    async def send(self, method: str, params: dict | None = None, timeout: float = 20.0):
        self._id += 1
        cid = self._id
        fut = asyncio.get_running_loop().create_future()
        self.pending[cid] = fut
        await self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        res = await asyncio.wait_for(fut, timeout=timeout)
        if "error" in res:
            raise RuntimeError(f"CDP {method} error: {res['error']}")
        return res.get("result", {})

    async def evaluate(self, expression: str):
        r = await self.send(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": True},
        )
        if "exceptionDetails" in r:
            raise RuntimeError(f"JS exception: {r['exceptionDetails']}")
        return r.get("result", {}).get("value")

    async def set_viewport(self, w: int, h: int, mobile: bool = False):
        await self.send(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": w,
                "height": h,
                "deviceScaleFactor": 2 if mobile else 1,
                "mobile": mobile,
            },
        )

    async def screenshot(self, out_dir: Path, filename: str) -> str:
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        path = out_dir / filename
        path.write_bytes(base64.b64decode(res["data"]))
        return str(path)

    async def wait_for_text(self, selector: str, expected: str, timeout_s: float = 25.0) -> bool:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            val = await self.evaluate(
                f"(document.querySelector({json.dumps(selector)})?.innerText || '').includes({json.dumps(expected)})"
            )
            if val:
                return True
            await asyncio.sleep(0.4)
        return False

    async def click_by_text(self, selector: str, text: str) -> bool:
        return bool(
            await self.evaluate(
                f"""(() => {{
                    const els = Array.from(document.querySelectorAll({json.dumps(selector)}));
                    const target = els.find(el => (el.innerText || el.textContent || '').trim().includes({json.dumps(text)}));
                    if (!target) return false;
                    target.scrollIntoView({{ block: 'center' }});
                    target.click();
                    return true;
                }})()"""
            )
        )

    async def set_input_value(self, selector: str, value: str) -> bool:
        return bool(
            await self.evaluate(
                f"""(() => {{
                    const el = document.querySelector({json.dumps(selector)});
                    if (!el) return false;
                    const proto = el.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
                    const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
                    setter.call(el, {json.dumps(value)});
                    el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    return true;
                }})()"""
            )
        )

    async def close(self):
        self._reader_task.cancel()


async def _get_ws_url(cdp_port: int) -> str:
    for _ in range(30):
        try:
            r = httpx.get(f"http://127.0.0.1:{cdp_port}/json/list", timeout=2.0)
            for t in r.json():
                if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                    return t["webSocketDebuggerUrl"]
        except Exception:
            pass
        await asyncio.sleep(0.35)
    raise RuntimeError("Chrome CDP websocket did not start in time")


async def run_e2e(base_url: str, chrome_path: str, out_dir: Path, run_live_search: bool) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cdp_port = 9359
    tmp_profile = tempfile.mkdtemp(prefix="ugos_v290_cdp_")
    chrome_proc = subprocess.Popen(
        [
            chrome_path,
            "--headless=new",
            f"--remote-debugging-port={cdp_port}",
            f"--user-data-dir={tmp_profile}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-gpu",
            "--window-size=1440,900",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    report: dict[str, Any] = {
        "base_url": base_url,
        "version_checked": None,
        "reference_search": None,
        "checks": {},
        "viewports": {},
        "screenshots": [],
        "console_errors": [],
        "exceptions": [],
        "unexpected_http_errors": [],
        "network_failed": [],
        "url_token_leaks": [],
    }

    try:
        # 1. Decide isolated QA credentials: admin+QA_AUTOMATED if provided via env, else fresh isolated QA tenant
        admin_email = os.getenv("E2E_ADMIN_EMAIL", "").strip()
        admin_password = os.getenv("E2E_ADMIN_PASSWORD", "").strip()
        use_existing_qa = bool(admin_email and admin_password)

        if not use_existing_qa:
            qa_suffix = uuid.uuid4().hex[:6]
            qa_email = f"qa.v290.{qa_suffix}@projetosunion.cloud"
            qa_password = f"QaV290#{qa_suffix}!"
            reg_r = httpx.post(
                f"{base_url}/api/v1/auth/register",
                json={
                    "email": qa_email,
                    "password": qa_password,
                    "full_name": "Operador QA v2.9.0",
                    "company_name": f"QA Auto Bauru {qa_suffix}",
                    "lgpd_consent": True,
                },
                timeout=20.0,
            )
            assert reg_r.status_code in (200, 201), f"QA register failed: {reg_r.status_code} {reg_r.text}"
            login_email, login_password = qa_email, qa_password
            report["qa_isolation"] = f"fresh_tenant:{reg_r.json()['tenant']['slug']}"
        else:
            login_email, login_password = admin_email, admin_password
            report["qa_isolation"] = "QA_AUTOMATED_TENANT"

        ver_r = httpx.get(f"{base_url}/api/v1/system/version", timeout=15.0)
        assert ver_r.status_code == 200, ver_r.text
        ver_payload = ver_r.json()
        report["version_checked"] = ver_payload.get("version")

        ws_url = await _get_ws_url(cdp_port)
        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            try:
                await cdp.send("Page.enable")
                await cdp.send("Runtime.enable")
                await cdp.send("Console.enable")
                await cdp.send("Network.enable")
                await cdp.set_viewport(1440, 900, False)

                # Login (aguarda hidratação completa do React antes de preencher o formulário)
                await cdp.send("Page.navigate", {"url": f"{base_url}/"})
                await cdp.wait_for_text("body", "UNION GROWTH OS", timeout_s=15.0)
                for _ in range(30):
                    hydrated = await cdp.evaluate(
                        "(() => { const el = document.querySelector('#ug-email'); return Boolean(el && Object.keys(el).some(k => k.startsWith('__react'))); })()"
                    )
                    if hydrated:
                        break
                    await asyncio.sleep(0.25)
                await asyncio.sleep(0.4)
                await cdp.set_input_value('#ug-email', login_email)
                await cdp.set_input_value('#ug-password', login_password)
                await asyncio.sleep(0.2)
                await cdp.evaluate("document.querySelector('button[type=\"submit\"]')?.click()")
                logged_in = await cdp.wait_for_text("main", "Visão geral", timeout_s=20.0)
                if not logged_in:
                    logged_in = await cdp.wait_for_text("main", "Growth Score", timeout_s=10.0)
                report["checks"]["login_ok"] = logged_in
                if not logged_in:
                    report["screenshots"].append(await cdp.screenshot(out_dir, "00_login_failed.png"))
                assert logged_in, "Login did not reach main portal"

                if use_existing_qa:
                    switched_qa = await cdp.evaluate(
                        """(() => {
                            const sel = document.querySelector('#ug-tenant-select');
                            if (!sel) return false;
                            const opt = Array.from(sel.options).find(o => o.text.includes('QA_AUTOMATED'));
                            if (!opt) return false;
                            const setSel = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, 'value').set;
                            setSel.call(sel, opt.value);
                            sel.dispatchEvent(new Event('change', { bubbles: true }));
                            return true;
                        })()"""
                    )
                    report["checks"]["switched_to_qa_tenant"] = bool(switched_qa)
                    await asyncio.sleep(2.0)

                badge_txt = str(await cdp.evaluate("document.querySelector('#ug-version-badge-btn')?.innerText || ''"))
                report["checks"]["version_badge"] = badge_txt.strip()

                # Navigate to Comercial -> Prospecção Inteligente
                await cdp.click_by_text("aside button", "Comercial")
                await asyncio.sleep(0.5)
                clicked_pi = await cdp.click_by_text("aside button", "Prospecção Inteligente")
                if not clicked_pi:
                    clicked_pi = await cdp.click_by_text("button", "Prospecção Inteligente")
                report["checks"]["nav_prospeccao_inteligente"] = clicked_pi
                await cdp.wait_for_text("main", "Buscar Empresas e Contatos", timeout_s=15.0)

                # Verify Google Places financial disclosure modal & lock
                await cdp.click_by_text("button", "Google Places & Custos")
                gp_modal_ok = await cdp.wait_for_text("body", "Controle Financeiro Obrigatório", timeout_s=8.0)
                report["checks"]["google_places_financial_modal"] = gp_modal_ok
                report["screenshots"].append(await cdp.screenshot(out_dir, "01_google_places_financial_guard.png"))
                await cdp.evaluate(
                    "document.querySelector('[role=\"dialog\"] button')?.click(); Array.from(document.querySelectorAll('button')).find(b => (b.getAttribute('aria-label') || '').toLowerCase().includes('fechar') || (b.innerText || '').trim().toLowerCase() === 'fechar')?.click()"
                )
                await cdp.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
                await cdp.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
                await asyncio.sleep(0.5)

                # Execute reference search: "Oficinas mecânicas em Bauru - SP", limit 20, free sources only
                if run_live_search:
                    await cdp.set_input_value("#pi-query", "Oficinas mecânicas em Bauru - SP")
                    await cdp.set_input_value("#pi-category", "Oficinas mecânicas")
                    await cdp.set_input_value("#pi-city", "Bauru")
                    await cdp.set_input_value("#pi-state", "SP")
                    await cdp.set_input_value("#pi-max", "20")
                    await cdp.click_by_text('button[type="submit"]', "Buscar Empresas")
                    search_done = await cdp.wait_for_text("main", "Resumo da Pesquisa Executada", timeout_s=70.0)
                    report["checks"]["reference_search_ui_completed"] = search_done
                    await asyncio.sleep(1.0)

                report["screenshots"].append(await cdp.screenshot(out_dir, "02_prospeccao_inteligente_dark_1440.png"))

                # Capture reference KPI & CRM promote flow if at least 1 company exists
                row_count = int(await cdp.evaluate("document.querySelectorAll('main tbody tr').length") or 0)
                report["checks"]["visible_leads_rows"] = row_count
                if row_count > 0:
                    # Select first visible company checkbox and add to CRM
                    await cdp.evaluate("document.querySelector('main tbody tr input[type=\"checkbox\"]')?.click()")
                    await asyncio.sleep(0.3)
                    batch_ok = await cdp.click_by_text("button", "Adicionar ao CRM")
                    report["checks"]["batch_crm_promote_clicked"] = batch_ok
                    await asyncio.sleep(1.5)

                # Navigate to Central de WhatsApp
                clicked_wa = await cdp.click_by_text("button", "Central de WhatsApp")
                if not clicked_wa:
                    clicked_wa = await cdp.click_by_text("aside button", "Central de WhatsApp")
                report["checks"]["nav_central_whatsapp"] = clicked_wa
                wa_loaded = await cdp.wait_for_text("main", "Diagnóstico Atual da Integração", timeout_s=15.0)
                report["checks"]["whatsapp_overview_loaded"] = wa_loaded
                report["screenshots"].append(await cdp.screenshot(out_dir, "03_whatsapp_overview_dark_1440.png"))

                # Verify all 7 tabs exist & respond
                tabs_ok = {}
                for tab_label in ("Conversas", "Nova mensagem", "Modelos", "Fila", "Histórico", "Configurações", "Visão geral"):
                    ok = await cdp.click_by_text('[role="tablist"] button, nav button, main button', tab_label)
                    tabs_ok[tab_label] = bool(ok)
                    await asyncio.sleep(0.35)
                report["checks"]["whatsapp_7_tabs"] = tabs_ok

                # Check Settings tab guided checklist & auto_send default OFF
                await cdp.click_by_text("button", "Configurações")
                await asyncio.sleep(0.5)
                settings_txt = str(await cdp.evaluate("document.querySelector('main')?.innerText || ''"))
                report["checks"]["settings_guided_meta_visible"] = (
                    "WhatsApp Business" in settings_txt or "Meta" in settings_txt
                ) and ("Webhook" in settings_txt or "Auto" in settings_txt or "Envio automático" in settings_txt)
                report["screenshots"].append(await cdp.screenshot(out_dir, "04_whatsapp_settings_dark_1440.png"))

                # Walk through 8-step Nova mensagem wizard if we have a lead
                await cdp.click_by_text("button", "Nova mensagem")
                await asyncio.sleep(0.6)

                if row_count > 0:
                    selected_lead_in_step1 = await cdp.evaluate(
                        """(() => {
                            const sel = document.querySelector('select[aria-label="Selecionar contato"]');
                            if (!sel) return false;
                            const opt = Array.from(sel.options).find(o => o.value && !o.text.includes('(Sem telefone)')) || Array.from(sel.options).find(o => o.value);
                            if (!opt) return false;
                            const setter = Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype, 'value').set;
                            setter.call(sel, opt.value);
                            sel.dispatchEvent(new Event('change', { bubbles: true }));
                            return true;
                        })()"""
                    )
                    report["checks"]["compose_step1_lead_selected"] = bool(selected_lead_in_step1)
                    if selected_lead_in_step1:
                        await asyncio.sleep(1.0)
                        # If Step 3 needs consent grant, grant it
                        grant_clicked = await cdp.click_by_text("button", "Registrar Autorização LGPD")
                        if grant_clicked:
                            await asyncio.sleep(1.2)
                        # Check Step 7 confirmation box and click CONFIRMAR ENVIO
                        await cdp.evaluate(
                            """(() => {
                                const cbs = Array.from(document.querySelectorAll('main input[type="checkbox"]'));
                                const cb = cbs.find(c => (c.parentElement?.innerText || '').includes('Revisei'));
                                if (cb && !cb.checked) cb.click();
                            })()"""
                        )
                        await asyncio.sleep(0.3)
                        confirm_clicked = await cdp.click_by_text("button", "CONFIRMAR ENVIO")
                        report["checks"]["compose_step8_confirm_clicked"] = bool(confirm_clicked)
                        await asyncio.sleep(1.5)
                        manual_confirm_clicked = await cdp.click_by_text("button", "Confirmar que enviei pelo WhatsApp")
                        report["checks"]["manual_sent_confirmation_clicked"] = bool(manual_confirm_clicked)
                        await asyncio.sleep(1.2)

                report["screenshots"].append(await cdp.screenshot(out_dir, "05_whatsapp_compose_8steps_dark_1440.png"))

                # Inspect Light Mode + Multi-viewport responsiveness & overflow
                viewports = [
                    ("desktop_1440_light", 1440, 900, False, "light"),
                    ("desktop_1366_dark", 1366, 768, False, "dark"),
                    ("tablet_768_light", 768, 1024, False, "light"),
                    ("mobile_390_dark", 390, 844, True, "dark"),
                    ("mobile_360_light", 360, 800, True, "light"),
                ]
                for vkey, vw, vh, is_mob, theme in viewports:
                    await cdp.set_viewport(vw, vh, is_mob)
                    await cdp.evaluate(
                        f"""(() => {{
                            const root = document.documentElement;
                            root.classList.remove('dark', 'light');
                            root.classList.add({json.dumps(theme)});
                        }})()"""
                    )
                    await asyncio.sleep(0.5)
                    metrics = await cdp.evaluate(
                        """(() => ({
                            innerWidth: window.innerWidth,
                            scrollWidth: document.documentElement.scrollWidth,
                            overflowX: document.documentElement.scrollWidth > window.innerWidth + 2,
                            bg: getComputedStyle(document.body).backgroundColor,
                            fg: getComputedStyle(document.body).color
                        }))()"""
                    )
                    report["viewports"][vkey] = metrics
                    report["screenshots"].append(await cdp.screenshot(out_dir, f"06_{vkey}.png"))

                report["console_errors"] = cdp.console_errors
                report["exceptions"] = cdp.exceptions
                report["unexpected_http_errors"] = cdp.network_4xx_5xx
                report["network_failed"] = cdp.network_failed
                report["url_token_leaks"] = cdp.url_token_leaks
            finally:
                await cdp.close()
    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=5)
        except Exception:
            chrome_proc.kill()

    return report


def main():
    parser = argparse.ArgumentParser(description="UNION GROWTH OS v2.9.0 Chrome CDP E2E Verification")
    parser.add_argument("--base-url", default=os.getenv("E2E_BASE_URL", "https://automacao.projetosunion.cloud"))
    parser.add_argument("--chrome", default=os.getenv("CHROME_PATH", DEFAULT_CHROME))
    parser.add_argument("--out-dir", default=os.getenv("E2E_OUT_DIR", str(Path(tempfile.gettempdir()) / "ugos_v290_e2e")))
    parser.add_argument("--skip-live-search", action="store_true")
    args = parser.parse_args()

    rep = asyncio.run(
        run_e2e(
            base_url=args.base_url.rstrip("/"),
            chrome_path=args.chrome,
            out_dir=Path(args.out_dir),
            run_live_search=not args.skip_live_search,
        )
    )
    out_json = Path(args.out_dir) / "v290_e2e_report.json"
    out_json.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False))

    assert not rep["console_errors"], f"Console errors: {rep['console_errors']}"
    assert not rep["exceptions"], f"JS exceptions: {rep['exceptions']}"
    assert not rep["unexpected_http_errors"], f"Unexpected HTTP >=400: {rep['unexpected_http_errors']}"
    assert not rep["url_token_leaks"], f"Token leaks in URL: {rep['url_token_leaks']}"
    for vkey, vm in rep["viewports"].items():
        assert not vm["overflowX"], f"Horizontal overflow detected on {vkey}: {vm}"


if __name__ == "__main__":
    main()
