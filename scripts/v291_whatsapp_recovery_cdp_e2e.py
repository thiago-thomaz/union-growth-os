"""
UNION GROWTH OS v2.9.1 — Chrome CDP End-to-End Acceptance Suite (Seção 9)
WhatsApp Functional Recovery:
- Desktop (1440x900) Dark & Light + Mobile (390x844) Dark & Light
- Open Central de WhatsApp -> Add/Select test contact -> Check phone & consent
- Write free message with accents, emojis and punctuation -> Live preview check
- Click explicit "Abrir WhatsApp" -> capture actual Page.windowOpen URL & verify exact wa.me UTF-8 URL
- Verify "WhatsApp aberto. Revise a mensagem e conclua o envio no aplicativo."
- Click separate "Registrar envio manual" -> verify Histórico displays "Envio manual confirmado pelo usuário"
- Verify CRM -> WhatsApp shortcut & Integrações -> Abrir Central WhatsApp shortcut
- Assert 0 console errors, 0 JS exceptions, 0 unexpected HTTP>=400, 0 horizontal overflow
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
import urllib.parse
import uuid
from pathlib import Path
from typing import Any

import httpx
import websockets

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
        self.opened_windows: list[str] = []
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
                    elif method == "Page.windowOpen":
                        if params.get("url"):
                            self.opened_windows.append(str(params["url"]))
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
            {"width": w, "height": h, "deviceScaleFactor": 2 if mobile else 1, "mobile": mobile},
        )

    async def screenshot(self, out_dir: Path, filename: str) -> str:
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        path = out_dir / filename
        path.write_bytes(base64.b64decode(res["data"]))
        return str(path)

    async def wait_for_text(self, selector: str, expected: str, timeout_s: float = 20.0) -> bool:
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            val = await self.evaluate(
                f"(document.querySelector({json.dumps(selector)})?.innerText || '').includes({json.dumps(expected)})"
            )
            if val:
                return True
            await asyncio.sleep(0.35)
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
    raise RuntimeError("Chrome CDP websocket did not start")


async def run_e2e(base_url: str, chrome_path: str, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cdp_port = 9361
    tmp_profile = tempfile.mkdtemp(prefix="ugos_v291_cdp_")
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
        "checks": {},
        "wa_me_url_verified": "",
        "opened_windows": [],
        "viewports": {},
        "screenshots": [],
        "console_errors": [],
        "exceptions": [],
        "unexpected_http_errors": [],
        "network_failed": [],
        "url_token_leaks": [],
    }

    try:
        qa_suffix = uuid.uuid4().hex[:6]
        qa_email = f"qa.v291.{qa_suffix}@projetosunion.cloud"
        qa_password = f"QaV291#{qa_suffix}!"
        reg_r = httpx.post(
            f"{base_url}/api/v1/auth/register",
            json={
                "email": qa_email,
                "password": qa_password,
                "full_name": "Operador Recuperação v2.9.1",
                "company_name": f"QA WhatsApp {qa_suffix}",
                "lgpd_consent": True,
            },
            timeout=20.0,
        )
        assert reg_r.status_code in (200, 201), f"QA register failed: {reg_r.status_code} {reg_r.text}"
        tok = reg_r.json()["access_token"]
        report["qa_isolation"] = reg_r.json()["tenant"]["slug"]

        # Cria também 1 lead CRM para validar o botão WhatsApp direto no módulo Leads & CRM
        crm_add = httpx.post(
            f"{base_url}/api/v1/crm/leads",
            headers={"Authorization": f"Bearer {tok}"},
            json={
                "full_name": "Contato CRM Teste WhatsApp",
                "email": f"crm.{qa_suffix}@cliente.com.br",
                "phone": "(14) 99123-7788",
                "company_name": "Oficina CRM Teste",
                "consent_lgpd": True,
            },
            timeout=15.0,
        )
        assert crm_add.status_code in (200, 201), crm_add.text

        ver_r = httpx.get(f"{base_url}/api/v1/system/version", timeout=15.0)
        assert ver_r.status_code == 200
        report["version_checked"] = ver_r.json().get("version")

        ws_url = await _get_ws_url(cdp_port)
        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            try:
                await cdp.send("Page.enable")
                await cdp.send("Runtime.enable")
                await cdp.send("Console.enable")
                await cdp.send("Network.enable")
                await cdp.set_viewport(1440, 900, False)

                # Intercept window.open gracefully so we capture the exact URL in JS too
                await cdp.send("Page.navigate", {"url": f"{base_url}/"})
                await cdp.wait_for_text("body", "UNION GROWTH OS", timeout_s=15.0)
                for _ in range(30):
                    hydrated = await cdp.evaluate(
                        "Boolean(document.querySelector('#ug-email') && Object.keys(document.querySelector('#ug-email')).some(k => k.startsWith('__react')))"
                    )
                    if hydrated:
                        break
                    await asyncio.sleep(0.25)
                await cdp.set_input_value("#ug-email", qa_email)
                await cdp.set_input_value("#ug-password", qa_password)
                await cdp.evaluate("document.querySelector('button[type=\"submit\"]')?.click()")
                logged_in = await cdp.wait_for_text("main", "Visão geral", timeout_s=20.0)
                report["checks"]["login_ok"] = logged_in
                assert logged_in, "Login failed"

                # Verificar botão WhatsApp direto em Comercial -> Leads & CRM
                await cdp.click_by_text("aside button", "Comercial")
                await asyncio.sleep(0.35)
                await cdp.click_by_text("aside button", "Leads & CRM")
                crm_ready = await cdp.wait_for_text("main", "Contato CRM Teste WhatsApp", timeout_s=12.0)
                report["checks"]["crm_lead_visible"] = crm_ready
                clicked_crm_wa = await cdp.click_by_text("main button", "WhatsApp")
                report["checks"]["crm_whatsapp_shortcut"] = clicked_crm_wa
                wa_loaded = await cdp.wait_for_text("main", "1. Selecionar Contato", timeout_s=12.0)
                report["checks"]["central_whatsapp_loaded"] = wa_loaded
                assert wa_loaded, "Central de WhatsApp did not open"

                # Cadastrar um novo contato de teste diretamente pela UI (+ Novo Contato / Teste)
                await cdp.click_by_text("main button", "+ Novo Contato / Teste")
                await asyncio.sleep(0.3)
                await cdp.set_input_value('input[aria-label="Nome do contato ou empresa"]', "Auto Mecânica QA Teste")
                await cdp.set_input_value('input[aria-label="Telefone com DDD"]', "(14) 99876-5432")
                await cdp.set_input_value('input[aria-label="Cidade do contato"]', "Bauru")
                # Marcar consentimento e preencher origem/evidência
                await cdp.evaluate(
                    """(() => {
                        const cb = Array.from(document.querySelectorAll('main input[type="checkbox"]')).find(c => (c.parentElement?.innerText || '').includes('consentimento'));
                        if (cb && !cb.checked) cb.click();
                    })()"""
                )
                await asyncio.sleep(0.2)
                await cdp.set_input_value('input[placeholder*="Origem"]', "Número de teste autorizado")
                await cdp.set_input_value('input[placeholder*="Evidência"]', "Validação QA v2.9.1")
                await cdp.click_by_text('main button[type="submit"]', "Salvar & Selecionar")
                contact_selected = await cdp.wait_for_text("main", "+5514998765432", timeout_s=10.0)
                report["checks"]["manual_test_contact_added_and_validated"] = contact_selected

                # Escrever mensagem com acentos, emojis e texto real -> checar preview
                test_msg = "Olá equipe! 🔧 Confirmação de orçamento em Bauru — atenção aos detalhes & entrega rápida ✅"
                await cdp.set_input_value('textarea[aria-label="Mensagem WhatsApp"]', test_msg)
                await asyncio.sleep(0.4)
                body_prev = str(await cdp.evaluate("document.querySelector('main')?.innerText || ''"))
                report["checks"]["live_preview_matches"] = test_msg in body_prev
                report["screenshots"].append(await cdp.screenshot(out_dir, "01_whatsapp_compose_desktop_dark.png"))

                # Instalar wrapper leve no window.open para capturar URL exata mesmo sem bloquear popup
                await cdp.evaluate(
                    """(() => {
                        window.__capturedWaOpenUrl = null;
                        const origOpen = window.open;
                        window.open = function(url, target, features) {
                            window.__capturedWaOpenUrl = String(url || '');
                            return origOpen.call(window, url, target, features);
                        };
                    })()"""
                )

                # Clicar explícito Abrir WhatsApp
                clicked_open = await cdp.click_by_text("main button", "Abrir WhatsApp")
                report["checks"]["open_whatsapp_clicked"] = clicked_open
                opened_notice = await cdp.wait_for_text(
                    "main",
                    "WhatsApp aberto. Revise a mensagem e conclua o envio no aplicativo.",
                    timeout_s=12.0,
                )
                report["checks"]["whatsapp_opened_status_shown"] = opened_notice

                captured_url = str(await cdp.evaluate("window.__capturedWaOpenUrl || ''") or "")
                anchor_url = str(await cdp.evaluate("document.querySelector('a[href*=\"https://wa.me/\"]')?.getAttribute('href') || ''") or "")
                wa_url = captured_url or anchor_url
                report["wa_me_url_verified"] = wa_url
                report["opened_windows"] = cdp.opened_windows

                assert wa_url.startswith("https://wa.me/5514998765432?text="), f"Invalid wa.me link: {wa_url}"
                decoded_qs = urllib.parse.parse_qs(urllib.parse.urlsplit(wa_url).query)
                assert decoded_qs.get("text", [""])[0] == test_msg, "Message lost accents/emojis/characters in wa.me link"
                report["checks"]["wa_me_utf8_roundtrip_ok"] = True
                report["screenshots"].append(await cdp.screenshot(out_dir, "02_whatsapp_opened_result_desktop_dark.png"))

                # Clicar botão separado Registrar envio manual
                reg_clicked = await cdp.click_by_text("main button", "Registrar envio manual")
                report["checks"]["register_manual_sent_clicked"] = reg_clicked
                confirmed_msg = await cdp.wait_for_text("main", "Envio manual confirmado pelo usuário", timeout_s=10.0)
                report["checks"]["manual_sent_confirmed"] = confirmed_msg

                # Ir na aba Histórico e confirmar presença do registro completo
                await cdp.click_by_text('[role="tablist"] button', "Histórico")
                hist_ok = await cdp.wait_for_text("main", "Envio manual confirmado pelo usuário", timeout_s=10.0)
                await asyncio.sleep(0.4)
                report["checks"]["history_verified"] = hist_ok
                report["screenshots"].append(await cdp.screenshot(out_dir, "03_whatsapp_history_desktop_dark.png"))

                # Conferir Integrações -> botão Abrir Central WhatsApp
                await cdp.click_by_text("aside button", "Gestão")
                await asyncio.sleep(0.35)
                await cdp.click_by_text("aside button", "Integrações")
                intg_ok = await cdp.wait_for_text("main", "WhatsApp Business Cloud API", timeout_s=12.0)
                intg_btn_ok = await cdp.click_by_text("main button", "Abrir Central WhatsApp")
                back_ok = await cdp.wait_for_text("main", "1. Selecionar Contato", timeout_s=10.0)
                report["checks"]["integrations_to_whatsapp_shortcut"] = bool(intg_ok and intg_btn_ok and back_ok)

                # Viewports Desktop Light + Mobile Dark
                for vkey, vw, vh, is_mob, theme in [
                    ("desktop_1440_light", 1440, 900, False, "light"),
                    ("mobile_390_dark", 390, 844, True, "dark"),
                    ("mobile_360_light", 360, 800, True, "light"),
                ]:
                    await cdp.set_viewport(vw, vh, is_mob)
                    await cdp.evaluate(
                        f"window.scrollTo(0, 0); document.documentElement.classList.remove('dark','light'); document.documentElement.classList.add({json.dumps(theme)});"
                    )
                    await asyncio.sleep(0.45)
                    m = await cdp.evaluate(
                        "({innerWidth: window.innerWidth, scrollWidth: document.documentElement.scrollWidth, overflowX: document.documentElement.scrollWidth > window.innerWidth + 2})"
                    )
                    report["viewports"][vkey] = m
                    report["screenshots"].append(await cdp.screenshot(out_dir, f"04_{vkey}.png"))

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
    parser = argparse.ArgumentParser(description="UNION GROWTH OS v2.9.1 WhatsApp Recovery E2E")
    parser.add_argument("--base-url", default=os.getenv("E2E_BASE_URL", "https://automacao.projetosunion.cloud"))
    parser.add_argument("--chrome", default=os.getenv("CHROME_PATH", DEFAULT_CHROME))
    parser.add_argument("--out-dir", default=str(Path(tempfile.gettempdir()) / "ugos_v291_e2e"))
    args = parser.parse_args()

    rep = asyncio.run(run_e2e(args.base_url.rstrip("/"), args.chrome, Path(args.out_dir)))
    (Path(args.out_dir) / "v291_e2e_report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False))

    assert not rep["console_errors"], f"Console errors: {rep['console_errors']}"
    assert not rep["exceptions"], f"Exceptions: {rep['exceptions']}"
    assert not rep["unexpected_http_errors"], f"HTTP>=400 errors: {rep['unexpected_http_errors']}"
    assert not rep["url_token_leaks"], f"Token leaks: {rep['url_token_leaks']}"
    for vk, vm in rep["viewports"].items():
        assert not vm["overflowX"], f"Overflow on {vk}: {vm}"
    for ck, cv in rep["checks"].items():
        assert cv, f"Check failed: {ck}"


if __name__ == "__main__":
    main()
