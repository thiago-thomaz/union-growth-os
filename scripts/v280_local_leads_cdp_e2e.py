"""E2E Completo v2.8.0 (UNION LOCAL LEADS AI + Home v2.8.0) via Chrome DevTools Protocol."""
import asyncio
import base64
import json
import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

import httpx
import websockets

ROOT = Path(__file__).resolve().parent.parent
_MANIFEST = json.loads((ROOT / "release_manifest.json").read_text(encoding="utf-8"))
EXPECTED_VERSION = str(_MANIFEST.get("current_version", "2.8.1"))
CHROME = os.environ.get("CHROME_BIN", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PRIMARY_URL = os.environ.get("UG_PROD_URL", "https://automacao.projetosunion.cloud").rstrip("/")
ALT_URL = os.environ.get("UG_ALT_URL", "https://uniongrowth.72.62.13.62.sslip.io").rstrip("/")
ARENA_URL = "https://arena.projetosunion.cloud"
CDP_PORT = int(os.environ.get("V280_CDP_PORT", "9385"))
SHOT_DIR = Path(os.environ.get("V280_SHOT_DIR", str(ROOT / "logs" / "v280_e2e_shots")))
REPORT_PATH = Path(os.environ.get("V280_REPORT_JSON", str(ROOT / "logs" / "v280_e2e_report.json")))
SHOT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)


def _get_admin_credentials():
    email = os.environ.get("UG_TEST_EMAIL", "").strip()
    pwd = os.environ.get("UG_TEST_PASSWORD", "").strip()
    if email and pwd:
        return email, pwd
    p27 = ROOT / "scripts" / "phase27_cdp_e2e.py"
    if p27.exists():
        txt = p27.read_text(encoding="utf-8")
        m_e = re.search(r"setVal\.call\(e,\s*'([^']+)'\)", txt)
        m_p = re.search(r"setVal\.call\(p,\s*'([^']+)'\)", txt)
        if m_e and m_p:
            return m_e.group(1), m_p.group(1)
    raise RuntimeError("Defina UG_TEST_EMAIL e UG_TEST_PASSWORD para executar a suíte v2.8.0.")


CONTRAST_JS = r"""
(() => {
  function parseRgb(str) {
    const m = (str || '').match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([0-9.]+))?\)/);
    if (!m) return null;
    return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
  }
  function blend(fg, bg) {
    const a = fg[3];
    return [fg[0]*a + bg[0]*(1-a), fg[1]*a + bg[1]*(1-a), fg[2]*a + bg[2]*(1-a), 1];
  }
  function lum(rgb) {
    const c = rgb.slice(0, 3).map(v => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  }
  function ratio(a, b) {
    const l1 = lum(a), l2 = lum(b);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }
  function getBg(el) {
    const stack = [];
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const bg = parseRgb(getComputedStyle(cur).backgroundColor);
      if (bg && bg[3] > 0) stack.unshift(bg);
      cur = cur.parentElement;
    }
    let out = document.documentElement.classList.contains('light') ? [246, 248, 251, 1] : [9, 10, 15, 1];
    for (const c of stack) out = blend(c, out);
    return out;
  }
  const fails = [];
  let microtext = 0;
  for (const el of document.querySelectorAll('body *')) {
    if (el.children.length > 0 && Array.from(el.childNodes).every(n => n.nodeType !== 3 || !n.textContent.trim())) continue;
    const txt = (el.innerText || '').trim();
    if (!txt) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) < 0.1) continue;
    if (cs.position === 'absolute' && cs.clip === 'rect(0px, 0px, 0px, 0px)') continue;
    const rc = el.getBoundingClientRect();
    if (rc.width < 2 || rc.height < 2) continue;
    const fs = parseFloat(cs.fontSize);
    if (fs < 11.9) microtext++;
    const fg = parseRgb(cs.color);
    if (!fg) continue;
    const bg = getBg(el);
    const cr = ratio(fg[3] < 1 ? blend(fg, bg) : fg, bg);
    const req = (fs >= 18 || (fs >= 14 && parseInt(cs.fontWeight, 10) >= 700)) ? 3.0 : 4.5;
    if (cr < req) {
      fails.push({ txt: txt.slice(0, 40), ratio: Number(cr.toFixed(2)), req, tag: el.tagName });
    }
  }
  return { failCount: fails.length, microtext, samples: fails.slice(0, 5) };
})()
"""


class CDPClient:
    def __init__(self, ws):
        self.ws = ws
        self._id = 0
        self.pending = {}
        self.console_errors = []
        self.exceptions = []
        self.net_errors = []
        self._task = asyncio.create_task(self._loop())

    async def _loop(self):
        try:
            async for raw in self.ws:
                msg = json.loads(raw)
                if "id" in msg:
                    fut = self.pending.pop(msg["id"], None)
                    if fut and not fut.done():
                        fut.set_result(msg)
                else:
                    m = msg.get("method", "")
                    p = msg.get("params", {})
                    if m == "Runtime.exceptionThrown":
                        self.exceptions.append(str(p)[:240])
                    elif m == "Console.messageAdded":
                        if p.get("message", {}).get("level") == "error":
                            self.console_errors.append(str(p["message"].get("text", ""))[:200])
                    elif m == "Network.responseReceived":
                        resp = p.get("response", {})
                        url = resp.get("url", "")
                        if resp.get("status", 0) >= 400 and "favicon" not in url:
                            self.net_errors.append({"status": resp.get("status"), "url": url[:160]})
        except Exception:
            pass

    async def send(self, method, params=None):
        self._id += 1
        cid = self._id
        fut = asyncio.get_running_loop().create_future()
        self.pending[cid] = fut
        await self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        res = await asyncio.wait_for(fut, timeout=40)
        if "error" in res:
            raise RuntimeError(res["error"])
        return res.get("result", {})

    async def ev(self, expr):
        r = await self.send("Runtime.evaluate", {"expression": f"({expr})", "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in r:
            raise RuntimeError(str(r["exceptionDetails"])[:240])
        return r.get("result", {}).get("value")

    async def key(self, key, code=None, ctrl=False):
        code = code or (f"Key{key.upper()}" if len(key) == 1 and key.isalpha() else key)
        mods = 2 if ctrl else 0
        await self.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code, "modifiers": mods, "text": key if len(key) == 1 and not ctrl else ""})
        await self.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "modifiers": mods})
        await asyncio.sleep(0.25)

    async def shot(self, name):
        res = await self.send("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
        p = SHOT_DIR / f"{name}.png"
        p.write_bytes(base64.b64decode(res["data"]))
        return str(p)

    async def close(self):
        self._task.cancel()


def check_live_apis_and_real_osm_discovery(admin_email, admin_pwd):
    out = {"endpoints": {}, "live_osm_discovery": {}, "arena_play": {}}
    with httpx.Client(timeout=45.0, follow_redirects=True) as client:
        for name, url in [("primary", PRIMARY_URL), ("alt", ALT_URL)]:
            h = client.get(f"{url}/health")
            r = client.get(f"{url}/ready")
            d = client.get(f"{url}/docs")
            v = client.get(f"{url}/api/v1/system/version")
            h_json = h.json()
            out["endpoints"][name] = {
                "health": h.status_code,
                "ready": r.status_code,
                "docs": d.status_code,
                "version": v.json().get("version"),
                "commit": v.json().get("short_commit"),
                "scheduler_running": h_json.get("scheduler", {}).get("running"),
                "scheduler_jobs": h_json.get("scheduler", {}).get("jobs_count"),
            }
            assert h.status_code == 200 and r.status_code == 200 and d.status_code == 200
            assert out["endpoints"][name]["version"] == EXPECTED_VERSION, out["endpoints"][name]

        arena = client.get(ARENA_URL)
        out["arena_play"] = {"url": ARENA_URL, "status": arena.status_code}
        assert arena.status_code == 200, f"Arena Play check failed: {arena.status_code}"

        # Registrar tenant QA isolado para E2E completo sem poluir Tenant 1 com consentimentos sintéticos
        qa_suffix = uuid.uuid4().hex[:6]
        reg = client.post(
            f"{PRIMARY_URL}/api/v1/auth/register",
            json={
                "email": f"qa.localleads.{qa_suffix}@union.test",
                "password": f"QaLocalLeads#{qa_suffix}!",
                "full_name": "QA Local Leads E2E",
                "company_name": f"QA Prospeccao {qa_suffix}",
            },
        )
        reg.raise_for_status()
        qa_tok = reg.json()["access_token"]
        qh = {"Authorization": f"Bearer {qa_tok}"}

        # Executar coleta REAL ao vivo em OpenStreetMap (Campinas - SP - Mecânicos)
        live_search = client.post(
            f"{PRIMARY_URL}/api/v1/local-leads/search",
            headers=qh,
            json={
                "city": "Campinas",
                "state": "SP",
                "category": "Mecânicos",
                "radius_km": 12,
                "max_results": 20,
                "sources": ["openstreetmap"],
            },
        )
        live_search.raise_for_status()
        ls_json = live_search.json()
        out["live_osm_discovery"] = {
            "search_id": ls_json.get("search_id"),
            "status": ls_json.get("status"),
            "found_count": ls_json.get("found_count"),
            "new_count": ls_json.get("new_count"),
            "valid_phone_count": ls_json.get("valid_phone_count"),
            "connector": ls_json.get("connectors", {}).get("openstreetmap"),
            "sample_businesses": [
                {
                    "business_name": l.get("business_name"),
                    "city": l.get("city"),
                    "phone_e164": l.get("phone_e164"),
                    "whatsapp_status": l.get("whatsapp_status"),
                    "source_name": l.get("source_name"),
                    "source_url": l.get("source_url"),
                    "qualification_score": l.get("qualification_score"),
                }
                for l in (ls_json.get("leads") or [])[:5]
            ],
            "errors": ls_json.get("errors", []),
        }
        assert ls_json.get("found_count", 0) >= 1, f"Busca real OpenStreetMap não retornou empresas: {ls_json}"

        # Login do administrador Tenant 1 também verificado
        login_adm = client.post(f"{PRIMARY_URL}/api/v1/auth/login", json={"email": admin_email, "password": admin_pwd})
        login_adm.raise_for_status()
        adm_tok = login_adm.json()["access_token"]
        return qa_tok, adm_tok, out


async def run_browser_e2e(qa_tok, adm_tok):
    tmp = tempfile.mkdtemp(prefix="ug_v280_e2e_")
    proc = subprocess.Popen(
        [CHROME, f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tmp}", "--headless=new", "--disable-gpu", "--no-first-run", "--window-size=1440,900", "about:blank"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    rep = {"viewports": {}, "contrast": {}, "ui_flows": {}, "errors": {}}
    try:
        ws_url = None
        for _ in range(30):
            try:
                t = httpx.get(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=1.5).json()
                pg = [x for x in t if x.get("type") == "page"]
                if pg:
                    ws_url = pg[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                await asyncio.sleep(0.3)

        async with websockets.connect(ws_url, max_size=2**24) as ws:
            c = CDPClient(ws)
            await c.send("Page.enable")
            await c.send("Runtime.enable")
            await c.send("Console.enable")
            await c.send("Network.enable")

            # 1. Validar Home executiva limpa (Tenant 1 Admin)
            await c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            await c.send("Page.navigate", {"url": PRIMARY_URL})
            for _ in range(30):
                if await c.ev("document.readyState === 'complete'"):
                    break
                await asyncio.sleep(0.25)

            await c.ev(f"""(() => {{
                localStorage.setItem('ug_token', {json.dumps(adm_tok)});
                localStorage.setItem('ug_theme_mode', 'dark');
                localStorage.setItem('ug_ui_mode', 'SIMPLE');
                return true;
            }})()""")
            await c.send("Page.reload")
            for _ in range(40):
                ok = await c.ev("Boolean(document.querySelector('main h1')?.innerText?.includes('Visão geral'))")
                if ok:
                    break
                await asyncio.sleep(0.35)
            await asyncio.sleep(0.6)
            ver_badge = await c.ev("document.querySelector('#ug-version-badge-btn')?.innerText || ''")
            assert EXPECTED_VERSION in ver_badge, f"Badge versão esperada {EXPECTED_VERSION}, obtido: {ver_badge}"
            rep["ui_flows"]["home_version_badge"] = ver_badge
            await c.shot("01_home_v280_dark")

            # 2. Mudar para Tenant QA (com dados reais OpenStreetMap recém-buscados) e navegar para Prospecção Local IA
            await c.ev(f"""(() => {{
                localStorage.setItem('ug_token', {json.dumps(qa_tok)});
                localStorage.setItem('ug_theme_mode', 'dark');
                return true;
            }})()""")
            await c.send("Page.reload")
            for _ in range(40):
                ok = await c.ev("Boolean(document.querySelector('main h1'))")
                if ok:
                    break
                await asyncio.sleep(0.35)
            await asyncio.sleep(0.5)

            # Expandir Comercial e clicar Prospecção Local IA
            await c.ev("""(() => {
                const comBtn = Array.from(document.querySelectorAll('aside nav button')).find(el => (el.innerText || '').includes('Comercial'));
                comBtn?.click();
                return true;
            })()""")
            await asyncio.sleep(0.3)
            clicked_ll = await c.ev("""(() => {
                const llBtn = Array.from(document.querySelectorAll('aside nav button')).find(el => (el.innerText || '').includes('Prospecção Local IA'));
                if (!llBtn) return false;
                llBtn.click();
                return true;
            })()""")
            assert clicked_ll, "Botão Prospecção Local IA não encontrado na sidebar Comercial"

            for _ in range(40):
                ok = await c.ev("(document.querySelector('main h1')?.innerText || '').includes('Union Local Leads AI') && (document.body.innerText || '').includes('Mecânicos')")
                if ok:
                    break
                await asyncio.sleep(0.35)
            await asyncio.sleep(0.7)

            rep["ui_flows"]["workspace_loaded"] = True
            rep["ui_flows"]["pending_whatsapp_notice"] = await c.ev("(document.body.innerText || '').includes('Pendente de configuração oficial')")
            assert rep["ui_flows"]["pending_whatsapp_notice"], "Aviso WhatsApp Oficial Pendente não exibido"

            # Viewports Dark
            for vp, w, h, mob in [
                ("02_local_leads_1440x900_dark", 1440, 900, False),
                ("03_local_leads_1366x768_dark", 1366, 768, False),
                ("04_local_leads_390x844_dark", 390, 844, True),
                ("05_local_leads_360x800_dark", 360, 800, True),
            ]:
                await c.send("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mob})
                await asyncio.sleep(0.5)
                ov = await c.ev("({overflow: document.documentElement.scrollWidth > window.innerWidth, scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth})")
                rep["viewports"][vp] = ov
                assert not ov["overflow"], f"Overflow horizontal em {vp}: {ov}"
                await c.shot(vp)

            # Contraste Dark & Light na tela Union Local Leads AI
            await c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            await asyncio.sleep(0.4)
            rep["contrast"]["dark"] = await c.ev(CONTRAST_JS)
            assert rep["contrast"]["dark"]["failCount"] == 0 and rep["contrast"]["dark"]["microtext"] == 0, rep["contrast"]["dark"]

            await c.ev("(() => { document.querySelector('aside button[aria-label=\"Ativar Modo Claro\"]')?.click(); return true; })()")
            await asyncio.sleep(0.6)
            rep["contrast"]["light"] = await c.ev(CONTRAST_JS)
            assert rep["contrast"]["light"]["failCount"] == 0 and rep["contrast"]["light"]["microtext"] == 0, rep["contrast"]["light"]
            await c.shot("06_local_leads_1440x900_light")
            await c.ev("(() => { document.querySelector('aside button[aria-label=\"Ativar Modo Escuro\"]')?.click(); return true; })()")
            await asyncio.sleep(0.4)

            # Abrir Drawer do primeiro lead, registrar consentimento via UI e preparar link manual WhatsApp
            opened_drawer = await c.ev("""(() => {
                const btn = Array.from(document.querySelectorAll('table button')).find(b => (b.innerText || '').includes('Abrir & Consentimento'));
                if (!btn) return false;
                btn.click();
                return true;
            })()""")
            assert opened_drawer, "Não encontrou botão Abrir & Consentimento na tabela"
            for _ in range(30):
                if await c.ev("(document.body.innerText || '').includes('Registro Auditável de Consentimento LGPD')"):
                    break
                await asyncio.sleep(0.25)
            await c.shot("07_lead_drawer_consent")

            await c.ev("""(() => {
                const form = Array.from(document.querySelectorAll('[role="dialog"] form')).find(f => (f.innerText || '').includes('Salvar Consentimento'));
                form?.querySelector('button[type="submit"]')?.click();
                return true;
            })()""")
            for _ in range(30):
                if await c.ev("(document.querySelector('[role=\"dialog\"]')?.innerText || '').includes('Consentimento registrado')"):
                    break
                await asyncio.sleep(0.25)

            await c.ev("""(() => {
                const btn = Array.from(document.querySelectorAll('[role="dialog"] button')).find(b => (b.innerText || '').includes('Preparar Link WhatsApp Manual'));
                btn?.click();
                return true;
            })()""")
            await asyncio.sleep(0.6)
            has_manual = await c.ev("(document.querySelector('[role=\"dialog\"]')?.innerText || '').includes('Link manual preparado') || (document.querySelector('[role=\"dialog\"]')?.innerText || '').includes('wa.me') || Boolean(document.querySelector('[role=\"dialog\"] a[href*=\"wa.me\"]'))")
            rep["ui_flows"]["consent_and_manual_link_ok"] = has_manual
            await c.key("Escape", "Escape")
            await asyncio.sleep(0.3)

            # Visitar Abas Modelos, Comunicação e Automações (8 rotinas)
            for tab_lbl, shot_name in [
                ("Modelos Comerciais", "08_tab_templates"),
                ("Comunicação & WhatsApp", "09_tab_communication"),
                ("Automações & LGPD", "10_tab_governance_routines"),
            ]:
                await c.ev(f"""(() => {{
                    const t = Array.from(document.querySelectorAll('[role="tab"]')).find(el => (el.innerText || '').includes({json.dumps(tab_lbl)}));
                    t?.click();
                    return true;
                }})()""")
                await asyncio.sleep(0.5)
                await c.shot(shot_name)

            routines_ok = await c.ev("(document.body.innerText || '').includes('Processamento da Fila') && (document.body.innerText || '').includes('Auditoria de Retenção')")
            assert routines_ok, "Rotinas APScheduler não visíveis na aba Automações & LGPD"
            rep["ui_flows"]["routines_tab_ok"] = routines_ok

            rep["errors"] = {
                "console_errors": c.console_errors,
                "exceptions": c.exceptions,
                "net_errors": c.net_errors,
            }
            assert not c.console_errors and not c.exceptions and not c.net_errors, rep["errors"]
            await c.close()
    finally:
        proc.terminate()
    return rep


def main():
    email, pwd = _get_admin_credentials()
    qa_tok, adm_tok, live_info = check_live_apis_and_real_osm_discovery(email, pwd)
    browser_rep = asyncio.run(run_browser_e2e(qa_tok, adm_tok))
    out = {**live_info, **browser_rep}
    REPORT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
