"""
UNION GROWTH OS v2.10.0 — Chrome CDP End-to-End Acceptance Suite
Evolution API v2 QR Code WhatsApp Pairing + Regression Check:
- Desktop (1440x900) Dark & Light + Mobile (390x844 & 360x800)
- Opens Comercial -> Central de WhatsApp -> Tab "Conectar QR Code (Grátis)"
- Validates risk acknowledgement guard + form layout
- In live-qr mode (production): clicks "Gerar QR Code para Conectar", verifies real
  PNG Base64 QR Code image rendered (naturalWidth > 0) + cleans up test instance
- Validates zero console errors, zero JS exceptions, zero token leaks, zero horizontal overflow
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


async def run_e2e(base_url: str, chrome_path: str, out_dir: Path, test_live_qr: bool) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cdp_port = 9363
    tmp_profile = tempfile.mkdtemp(prefix="ugos_v2100_cdp_")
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
        "test_live_qr": test_live_qr,
        "checks": {},
        "qr_image_metrics": {},
        "viewports": {},
        "screenshots": [],
        "console_errors": [],
        "exceptions": [],
        "unexpected_http_errors": [],
        "network_failed": [],
        "url_token_leaks": [],
    }
    tok = ""

    try:
        qa_suffix = uuid.uuid4().hex[:6]
        qa_email = f"qa.v2100.{qa_suffix}@projetosunion.cloud"
        qa_password = f"QaV2100#{qa_suffix}!"
        reg_r = httpx.post(
            f"{base_url}/api/v1/auth/register",
            json={
                "email": qa_email,
                "password": qa_password,
                "full_name": "Operador Evolution v2.10.0",
                "company_name": f"QA Evolution {qa_suffix}",
                "lgpd_consent": True,
            },
            timeout=20.0,
        )
        assert reg_r.status_code in (200, 201), f"QA register failed: {reg_r.status_code} {reg_r.text}"
        tok = reg_r.json()["access_token"]
        report["qa_isolation"] = reg_r.json()["tenant"]["slug"]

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

                await cdp.click_by_text("aside button", "Comercial")
                await asyncio.sleep(0.35)
                await cdp.click_by_text("aside button", "Central de WhatsApp")
                wa_loaded = await cdp.wait_for_text("main", "Conectar QR Code (Grátis)", timeout_s=12.0)
                report["checks"]["whatsapp_central_loaded"] = wa_loaded
                assert wa_loaded, "Central de WhatsApp did not load"

                # Verificar aba Enviar WhatsApp menciona Modo Assistido (wa.me), QR Code gratuito e API Oficial da Meta
                main_txt = str(await cdp.evaluate("document.querySelector('main')?.innerText || ''"))
                report["checks"]["compose_shows_multi_provider"] = (
                    "Modo Assistido" in main_txt
                    and "QR Code" in main_txt
                    and "API Oficial da Meta" in main_txt
                )

                # Abrir aba Conectar QR Code (Grátis)
                await cdp.click_by_text('[role="tablist"] button', "Conectar QR Code (Grátis)")
                qr_tab_ok = await cdp.wait_for_text("main", "Gerar QR Code para Conectar", timeout_s=10.0)
                report["checks"]["evolution_qr_tab_loaded"] = qr_tab_ok
                assert qr_tab_ok, "Evolution QR tab did not load"

                # Garantir zero campos de senha ou URL expostos por padrão contra autopreenchimento do navegador
                pw_inputs = await cdp.evaluate("document.querySelectorAll('main form input[type=\"password\"], main form input[type=\"url\"]').length")
                report["checks"]["no_autofill_credential_inputs_in_default_form"] = int(pw_inputs or 0) == 0

                # Clicar sem marcar checkbox deve bloquear localmente e avisar claramente
                await cdp.click_by_text("main button", "Gerar QR Code para Conectar")
                risk_msg_ok = await cdp.wait_for_text(
                    "main",
                    "Marque a confirmação de ciência de risco",
                    timeout_s=5.0,
                )
                report["checks"]["risk_checkbox_guard_ui"] = risk_msg_ok
                report["screenshots"].append(await cdp.screenshot(out_dir, "01_evolution_qr_tab_desktop_dark.png"))

                # Marcar checkbox de ciência dos riscos
                checked_ok = await cdp.evaluate(
                    """(() => {
                        const cb = Array.from(document.querySelectorAll('main input[type="checkbox"]')).find(
                            c => (c.parentElement?.innerText || '').includes('Entendo os riscos')
                        );
                        if (!cb) return false;
                        if (!cb.checked) cb.click();
                        return true;
                    })()"""
                )
                report["checks"]["risk_checkbox_toggled"] = bool(checked_ok)
                await asyncio.sleep(0.25)

                if test_live_qr:
                    await cdp.click_by_text("main button", "Gerar QR Code para Conectar")
                    qr_img_ready = False
                    deadline = time.time() + 25.0
                    while time.time() < deadline:
                        img_info = await cdp.evaluate(
                            """(() => {
                                const img = document.querySelector('img[alt="QR Code WhatsApp Evolution API"]');
                                if (!img) return { present: false };
                                return {
                                    present: true,
                                    isDataPng: String(img.src || '').startsWith('data:image/png;base64,'),
                                    srcLen: String(img.src || '').length,
                                    complete: Boolean(img.complete),
                                    naturalWidth: Number(img.naturalWidth || 0),
                                    naturalHeight: Number(img.naturalHeight || 0),
                                };
                            })()"""
                        )
                        if img_info and img_info.get("present") and img_info.get("naturalWidth", 0) > 0:
                            report["qr_image_metrics"] = img_info
                            qr_img_ready = True
                            break
                        await asyncio.sleep(0.5)
                    report["checks"]["live_qr_png_rendered"] = qr_img_ready
                    report["screenshots"].append(await cdp.screenshot(out_dir, "02_evolution_live_qr_desktop_dark.png"))
                    assert qr_img_ready, "Live Evolution QR Code PNG did not render in UI"

                # Validar responsividade + Dark/Light na aba Evolution QR Code
                for vkey, vw, vh, is_mob, theme in [
                    ("desktop_1440_light", 1440, 900, False, "light"),
                    ("mobile_390_dark", 390, 844, True, "dark"),
                    ("mobile_360_light", 360, 800, True, "light"),
                ]:
                    await cdp.set_viewport(vw, vh, is_mob)
                    await cdp.evaluate(
                        f"window.scrollTo(0, 0); document.documentElement.classList.remove('dark','light'); document.documentElement.classList.add({json.dumps(theme)});"
                    )
                    await asyncio.sleep(0.4)
                    m = await cdp.evaluate(
                        "({innerWidth: window.innerWidth, scrollWidth: document.documentElement.scrollWidth, overflowX: document.documentElement.scrollWidth > window.innerWidth + 2})"
                    )
                    report["viewports"][vkey] = m
                    report["screenshots"].append(await cdp.screenshot(out_dir, f"03_{vkey}.png"))

                # Desconectar e remover instância Evolution temporária após teste live-qr
                if test_live_qr and tok:
                    disc_r = httpx.post(
                        f"{base_url}/api/v1/local-leads/whatsapp/evolution/disconnect",
                        headers={"Authorization": f"Bearer {tok}"},
                        timeout=20.0,
                    )
                    report["checks"]["live_qr_cleanup_disconnected"] = disc_r.status_code == 200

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
    parser = argparse.ArgumentParser(description="UNION GROWTH OS v2.10.0 Evolution QR WhatsApp E2E")
    parser.add_argument("--base-url", default=os.getenv("E2E_BASE_URL", "https://automacao.projetosunion.cloud"))
    parser.add_argument("--chrome", default=os.getenv("CHROME_PATH", DEFAULT_CHROME))
    parser.add_argument("--out-dir", default=str(Path(tempfile.gettempdir()) / "ugos_v2100_e2e"))
    parser.add_argument("--live-qr", action="store_true", help="Click Gerar QR Code and validate live PNG Base64 + cleanup")
    args = parser.parse_args()

    rep = asyncio.run(run_e2e(args.base_url.rstrip("/"), args.chrome, Path(args.out_dir), args.live_qr))
    (Path(args.out_dir) / "v2100_e2e_report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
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
