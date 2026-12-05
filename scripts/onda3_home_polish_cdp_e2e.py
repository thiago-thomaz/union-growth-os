"""Onda 3 (v2.7.2) Real Browser E2E, Visual Hierarchy, Responsive, Contrast & Navigation Suite via Chrome CDP."""
import asyncio
import base64
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
import httpx
import websockets

ROOT = Path(__file__).resolve().parent.parent
CHROME = os.environ.get("CHROME_BIN", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PRIMARY_URL = os.environ.get("UG_PROD_URL", "https://automacao.projetosunion.cloud").rstrip("/")
ALT_URL = os.environ.get("UG_ALT_URL", "https://uniongrowth.72.62.13.62.sslip.io").rstrip("/")
ARENA_URL = "https://arena.projetosunion.cloud"
CDP_PORT = int(os.environ.get("ONDA3_CDP_PORT", "9381"))
SHOT_DIR = Path(os.environ.get("ONDA3_SHOT_DIR", str(ROOT / "logs" / "onda3_e2e_shots")))
REPORT_PATH = Path(os.environ.get("ONDA3_REPORT_JSON", str(ROOT / "logs" / "onda3_e2e_report.json")))
SHOT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)


def _get_credentials():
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
    raise RuntimeError("Defina UG_TEST_EMAIL e UG_TEST_PASSWORD para executar a suíte Onda 3.")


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
      fails.push({ txt: txt.slice(0, 35), ratio: Number(cr.toFixed(2)), req, tag: el.tagName });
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
                        if resp.get("status", 0) >= 400 and "favicon" not in resp.get("url", ""):
                            self.net_errors.append({"status": resp.get("status"), "url": resp.get("url", "")[:140]})
        except Exception:
            pass

    async def send(self, method, params=None):
        self._id += 1
        cid = self._id
        fut = asyncio.get_running_loop().create_future()
        self.pending[cid] = fut
        await self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        res = await asyncio.wait_for(fut, timeout=25)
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


def check_endpoints(email, pwd):
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        out = {}
        for name, url in [("primary", PRIMARY_URL), ("alt", ALT_URL)]:
            h = client.get(f"{url}/health")
            r = client.get(f"{url}/ready")
            v = client.get(f"{url}/api/v1/system/version")
            out[name] = {
                "health": h.status_code,
                "ready": r.status_code,
                "version": v.json().get("version"),
                "commit": v.json().get("short_commit"),
                "scheduler_jobs": v.json().get("health", {}).get("scheduler_jobs"),
            }
            assert out[name]["health"] == 200 and out[name]["ready"] == 200
            assert out[name]["version"] == "2.7.2", f"{name} version expected 2.7.2, got {out[name]}"
        arena = client.get(ARENA_URL)
        out["arena_play_status"] = arena.status_code
        login = client.post(f"{PRIMARY_URL}/api/v1/auth/login", json={"email": email, "password": pwd})
        login.raise_for_status()
        tok = login.json()["access_token"]
        me = client.get(f"{PRIMARY_URL}/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
        out["tenant1_ui_mode"] = me.get("active_tenant", {}).get("ui_mode")
        return tok, out


async def run_browser_e2e(tok):
    tmp = tempfile.mkdtemp(prefix="ug_onda3_e2e_")
    proc = subprocess.Popen(
        [CHROME, f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tmp}", "--headless=new", "--disable-gpu", "--no-first-run", "--window-size=1440,900", "about:blank"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    report = {"viewports": {}, "checks": {}, "contrast": {}, "modules": {}, "errors": {}}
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
            await c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            await c.send("Page.navigate", {"url": PRIMARY_URL})
            for _ in range(30):
                if await c.ev("document.readyState === 'complete'"):
                    break
                await asyncio.sleep(0.25)

            await c.ev(f"""(() => {{
                localStorage.setItem('ug_token', {json.dumps(tok)});
                localStorage.setItem('ug_theme_mode', 'dark');
                localStorage.setItem('ug_ui_mode', 'SIMPLE');
                localStorage.removeItem('ug_sidebar_collapsed');
                localStorage.removeItem('ug_favorites');
                return true;
            }})()""")
            await c.send("Page.reload")
            for _ in range(50):
                ready = await c.ev(
                    "Boolean(document.querySelector('main h1')?.innerText?.includes('Visão geral')) && (document.querySelector('section[aria-label=\"Indicadores principais\"]')?.innerText || '').includes('Importado')"
                )
                if ready:
                    break
                await asyncio.sleep(0.35)
            await asyncio.sleep(0.8)

            # Validate Onda 3 Polish Contracts
            checks = await c.ev("""(() => {
                const bodyTxt = document.body.innerText || '';
                const secBanner = document.querySelector('main [role="status"]');
                const secDismissBtn = secBanner ? secBanner.querySelector('button[aria-label*="Dispensar"], button[aria-label*="Fechar"]') : null;
                const secHeight = secBanner ? Math.round(secBanner.getBoundingClientRect().height) : 0;
                const headerBtns = Array.from(document.querySelectorAll('header button')).filter(b => getComputedStyle(b).display !== 'none' && b.getBoundingClientRect().width > 0);
                const headerBrandDuplicated = (document.querySelector('header')?.innerText || '').includes('UNION GROWTH OS');
                const kpis = document.querySelectorAll('section[aria-label="Indicadores principais"] button');
                const kpiText = document.querySelector('section[aria-label="Indicadores principais"]')?.innerText || '';
                const priItems = document.querySelectorAll('section[aria-label="Prioridades"] > div > div');
                const firstPriHasPrimary = (priItems[0]?.innerText || '').includes('Principal');
                const sidebarDupFavorites = Array.from(document.querySelectorAll('aside nav button')).filter(b => (b.innerText || '').includes('Leads & CRM')).length;
                const verTxt = document.querySelector('#ug-version-badge-btn')?.innerText || '';
                return {
                    h1: document.querySelector('main h1')?.innerText?.trim() || '',
                    secBannerExists: Boolean(secBanner),
                    secCannotDismiss: secBanner ? !secDismissBtn : true,
                    secBannerCompact: secHeight > 0 && secHeight <= 42,
                    secHeight,
                    headerBtnCount: headerBtns.length,
                    headerBrandNotDuplicated: !headerBrandDuplicated,
                    kpiCount: kpis.length,
                    hasImportedOrigin: kpiText.includes('Importado'),
                    priorityCount: priItems.length,
                    firstPriorityHighlighted: firstPriHasPrimary,
                    chartCount: document.querySelectorAll('section[aria-label="Análise principal do período"] [role="region"]').length,
                    noDupDefaultFavorites: sidebarDupFavorites === 0,
                    versionBadge272: verTxt.includes('2.7.2'),
                };
            })()""")
            report["checks"]["onda3_contracts"] = checks
            assert checks["kpiCount"] == 3, checks
            assert checks["hasImportedOrigin"], checks
            assert checks["priorityCount"] <= 3 and checks["firstPriorityHighlighted"], checks
            assert checks["chartCount"] == 1, checks
            assert checks["secCannotDismiss"] and checks["secBannerCompact"], checks
            assert checks["headerBtnCount"] == 3 and checks["headerBrandNotDuplicated"], checks
            assert checks["noDupDefaultFavorites"] and checks["versionBadge272"], checks

            # Multi-viewport shots Dark
            for name, w, h, mob in [
                ("1440x900_dark", 1440, 900, False),
                ("1366x768_dark", 1366, 768, False),
                ("1920x1080_dark", 1920, 1080, False),
                ("390x844_dark", 390, 844, True),
                ("360x800_dark", 360, 800, True),
            ]:
                await c.send("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mob})
                await asyncio.sleep(0.55)
                await c.ev("(() => { window.scrollTo(0,0); const m=document.querySelector('main'); if(m) m.scrollTop=0; return true; })()")
                await asyncio.sleep(0.2)
                await c.shot(name)
                ov = await c.ev("({overflow: document.documentElement.scrollWidth > window.innerWidth, scrollW: document.documentElement.scrollWidth, innerW: window.innerWidth})")
                report["viewports"][name] = ov
                assert not ov["overflow"], f"Overflow em {name}: {ov}"

            # Contrast Dark
            await c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            await asyncio.sleep(0.3)
            report["contrast"]["dark"] = await c.ev(CONTRAST_JS)
            assert report["contrast"]["dark"]["failCount"] == 0 and report["contrast"]["dark"]["microtext"] == 0, report["contrast"]["dark"]

            # Light mode shot + contrast
            await c.ev("(() => { document.querySelector('aside button[aria-label=\"Ativar Modo Claro\"]')?.click(); return true; })()")
            await asyncio.sleep(0.6)
            await c.shot("1440x900_light")
            report["contrast"]["light"] = await c.ev(CONTRAST_JS)
            assert report["contrast"]["light"]["failCount"] == 0 and report["contrast"]["light"]["microtext"] == 0, report["contrast"]["light"]
            await c.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True})
            await asyncio.sleep(0.4)
            await c.shot("390x844_light")
            await c.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
            await c.ev("(() => { document.querySelector('aside button[aria-label=\"Ativar Modo Escuro\"]')?.click(); return true; })()")
            await asyncio.sleep(0.4)

            # Interactive flows: Period filter, Ask Union drawer, Profile popover, Sidebar collapse, Ctrl+K, g+l, navigation sweep
            await c.ev("(() => { Array.from(document.querySelectorAll('div[aria-label=\"Selecionar período\"] button')).find(b => b.innerText.includes('30 dias'))?.click(); return true; })()")
            await asyncio.sleep(0.25)
            await c.ev("(() => { Array.from(document.querySelectorAll('div[aria-label=\"Selecionar período\"] button')).find(b => b.innerText.includes('Acumulado'))?.click(); return true; })()")
            await asyncio.sleep(0.25)

            await c.ev("(() => { document.querySelector('#ug-profile-menu-btn')?.click(); return true; })()")
            await asyncio.sleep(0.2)
            prof_ok = await c.ev("Boolean(document.querySelector('#ug-ui-mode-toggle'))")
            await c.key("Escape", "Escape")

            await c.ev("""(() => {
                const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                const inp = document.querySelector('#ug-ask-union-input');
                s.call(inp, 'Quero vender mais');
                inp.dispatchEvent(new Event('input', {bubbles:true}));
                document.querySelector('section[aria-label*="Ask Union"] button[type="submit"]').click();
                return true;
            })()""")
            for _ in range(30):
                if await c.ev("(document.body.innerText || '').includes('Diagnóstico') && (document.body.innerText || '').includes('Próximos passos')"):
                    break
                await asyncio.sleep(0.35)
            ask_ok = await c.ev("(document.body.innerText || '').includes('Diagnóstico') && (document.body.innerText || '').includes('Próximos passos')")
            assert ask_ok, "Ask Union Drawer não exibiu Diagnóstico"
            await c.key("Escape", "Escape")
            await asyncio.sleep(0.2)

            await c.ev("(() => { document.querySelector('aside button[aria-label=\"Recolher barra lateral\"]')?.click(); return true; })()")
            await asyncio.sleep(0.2)
            col_ok = await c.ev("document.querySelector('aside')?.className.includes('w-16')")
            await c.ev("(() => { document.querySelector('aside button[aria-label=\"Expandir barra lateral\"]')?.click(); return true; })()")

            await c.key("k", "KeyK", ctrl=True)
            await asyncio.sleep(0.25)
            cmd_ok = await c.ev("Boolean(document.querySelector('[role=\"dialog\"] input'))")
            await c.key("Escape", "Escape")

            await c.key("g", "KeyG")
            await c.key("l", "KeyL")
            await asyncio.sleep(0.5)
            crm_ok = await c.ev("(document.querySelector('#ug-header-view-title')?.innerText || '').includes('Leads')")
            await c.key("g", "KeyG")
            await c.key("i", "KeyI")
            await asyncio.sleep(0.5)

            for nav_label in ["Trabalho", "Comercial", "Marketing", "Inteligência Artificial", "Gestão", "Todos os recursos", "Início"]:
                ok = await c.ev(f"""(() => {{
                    const b = Array.from(document.querySelectorAll('aside nav button')).find(el => (el.innerText || '').trim().split('\\n')[0] === {json.dumps(nav_label)});
                    if (!b) return false; b.click(); return true;
                }})()""")
                await asyncio.sleep(0.6)
                report["modules"][nav_label] = ok
                assert ok, f"Falha ao navegar para {nav_label}"

            report["checks"]["interactive"] = {
                "profile_menu_ok": prof_ok,
                "ask_union_drawer_ok": ask_ok,
                "sidebar_collapse_ok": col_ok,
                "ctrl_k_ok": cmd_ok,
                "shortcut_gl_ok": crm_ok,
            }
            report["errors"] = {
                "console_errors": c.console_errors,
                "exceptions": c.exceptions,
                "net_errors": c.net_errors,
            }
            assert not c.console_errors and not c.exceptions and not c.net_errors, report["errors"]
            await c.close()
    finally:
        proc.terminate()
    return report


def main():
    email, pwd = _get_credentials()
    tok, ep = check_endpoints(email, pwd)
    rep = asyncio.run(run_browser_e2e(tok))
    out = {"endpoints": ep, **rep}
    REPORT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
