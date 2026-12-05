"""Wave 2 (v2.7.0) Real Browser E2E, Contrast, Keyboard Shortcuts, Journey & Responsive Suite via Chrome CDP."""
import asyncio
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import httpx
import websockets

ROOT = Path(__file__).resolve().parent.parent
CHROME = os.environ.get("CHROME_BIN", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
BASE_URL = os.environ.get("UG_PROD_URL", "https://automacao.projetosunion.cloud").rstrip("/")
CDP_PORT = int(os.environ.get("WAVE2_CDP_PORT", "9363"))
SHOT_DIR = Path(os.environ.get("WAVE2_SHOT_DIR", str(ROOT / "logs" / "wave2_e2e_shots")))
REPORT_PATH = Path(os.environ.get("WAVE2_REPORT_JSON", str(ROOT / "logs" / "wave2_e2e_report.json")))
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
    raise RuntimeError("Defina UG_TEST_EMAIL e UG_TEST_PASSWORD para executar a suíte E2E.")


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

    async def js(self, expr):
        wrapped = f"(async () => {{ return ({expr}); }})()"
        r = await self.send(
            "Runtime.evaluate",
            {"expression": wrapped, "returnByValue": True, "awaitPromise": True},
        )
        if "exceptionDetails" in r:
            raise RuntimeError(f"JS exception: {r['exceptionDetails']}")
        return r.get("result", {}).get("value")

    async def set_viewport(self, w, h, mobile=False):
        await self.send(
            "Emulation.setDeviceMetricsOverride",
            {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": mobile},
        )
        await asyncio.sleep(0.3)

    async def shot(self, name):
        res = await self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        (SHOT_DIR / f"{name}.png").write_bytes(base64.b64decode(res["data"]))

    async def wait_for_text(self, text, timeout_s=12.0):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout_s:
            has = await self.js(f"document.body.innerText.includes({json.dumps(text)})")
            if has:
                return True
            await asyncio.sleep(0.25)
        return False

    async def navigate_sidebar(self, label):
        found = await self.js(f"""(() => {{
          const sel = 'aside button, nav[aria-label*="Submenus"] button';
          const target = Array.from(document.querySelectorAll(sel)).find(b => b.innerText.trim().startsWith({json.dumps(label)}));
          if (target) {{ target.click(); return true; }}
          return false;
        }})()""")
        if not found:
            await self.js("""(() => {
              for (const g of Array.from(document.querySelectorAll('aside button[aria-expanded="false"]'))) {
                g.click();
              }
              return true;
            })()""")
            await asyncio.sleep(0.35)
            found = await self.js(f"""(() => {{
              const sel = 'aside button, nav[aria-label*="Submenus"] button';
              const target = Array.from(document.querySelectorAll(sel)).find(b => b.innerText.trim().startsWith({json.dumps(label)}));
              if (target) {{ target.click(); return true; }}
              return false;
            }})()""")
        assert found, f"Navegação não encontrou item '{label}'"
        await asyncio.sleep(0.9)
        return found

    async def dispatch_key(self, key, code=None, shift=False):
        code = code or (f"Key{key.upper()}" if key.isalpha() else key)
        await self.send(
            "Input.dispatchKeyEvent",
            {"type": "keyDown", "key": key, "code": code, "modifiers": 8 if shift else 0, "text": key if len(key) == 1 else ""},
        )
        await self.send(
            "Input.dispatchKeyEvent",
            {"type": "keyUp", "key": key, "code": code, "modifiers": 8 if shift else 0},
        )
        await asyncio.sleep(0.25)

    async def close(self):
        self._task.cancel()


CONTRAST_HELPER_JS = r"""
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
    let cur = el;
    const layers = [];
    while (cur && cur.nodeType === 1) {
      const bg = parseRgb(getComputedStyle(cur).backgroundColor);
      if (bg && bg[3] > 0.01) layers.push(bg);
      cur = cur.parentElement;
    }
    const isLight = document.documentElement.classList.contains('light');
    let res = isLight ? [248, 250, 252, 1] : [9, 10, 15, 1];
    for (let i = layers.length - 1; i >= 0; i--) res = blend(layers[i], res);
    return res;
  }
  let ugBadgeRatio = null;
  let unSwatchRatio = null;
  const failures = [];
  for (const el of document.querySelectorAll('h1,h2,h3,p,span,div,button,a,label')) {
    const txt = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(' ').trim();
    if (!txt) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) < 0.1) continue;
    const rc = el.getBoundingClientRect();
    if (rc.width < 2 || rc.height < 2) continue;
    const fg = parseRgb(cs.color);
    if (!fg) continue;
    const bg = getBg(el);
    const cr = ratio(fg[3] < 1 ? blend(fg, bg) : fg, bg);
    if (txt === 'UG') ugBadgeRatio = Number(cr.toFixed(2));
    if (txt === 'UN') unSwatchRatio = Number(cr.toFixed(2));
    const fs = parseFloat(cs.fontSize);
    const req = (fs >= 18 || (fs >= 14 && parseInt(cs.fontWeight, 10) >= 700)) ? 3.0 : 4.5;
    if (cr < req) {
      failures.push({ txt: txt.slice(0, 30), ratio: Number(cr.toFixed(2)), req });
    }
  }
  return { ugBadgeRatio, unSwatchRatio, failCount: failures.length, sampleFailures: failures.slice(0, 5) };
})()
"""


async def main():
    email, pwd = _get_credentials()
    tmp_dir = tempfile.mkdtemp(prefix="ug_w2_e2e_")
    proc = subprocess.Popen(
        [CHROME, f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={tmp_dir}", "--headless=new", "--disable-gpu", "--no-sandbox", "--window-size=1440,900", "about:blank"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    results = {"version": None, "checks": {}, "viewports": {}}
    try:
        ws_url = None
        async with httpx.AsyncClient() as h:
            for _ in range(40):
                try:
                    targets = (await h.get(f"http://127.0.0.1:{CDP_PORT}/json/list")).json()
                    page = next((t for t in targets if t.get("type") == "page"), None)
                    if page:
                        ws_url = page["webSocketDebuggerUrl"]
                        break
                except Exception:
                    pass
                await asyncio.sleep(0.25)
        if not ws_url:
            raise RuntimeError("Chrome CDP não inicializou")

        async with websockets.connect(ws_url, max_size=20 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            await cdp.send("Page.enable")
            await cdp.send("Runtime.enable")
            await cdp.send("Console.enable")
            await cdp.send("Network.enable")
            await cdp.set_viewport(1440, 900)

            t_start = time.monotonic()
            await cdp.send("Page.navigate", {"url": f"{BASE_URL}/"})
            await cdp.wait_for_text("Acessar", 15)
            for _ in range(30):
                rs = await cdp.js("document.readyState === 'complete' && Boolean(document.querySelector('input[type=\"email\"]'))")
                if rs:
                    break
                await asyncio.sleep(0.25)
            await asyncio.sleep(1.5)
            await cdp.js(f"""(() => {{
              const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
              const e = document.querySelector('input[type="email"]');
              const p = document.querySelector('input[type="password"]');
              if (!e || !p) throw new Error('Campos de login nao encontrados');
              s.call(e, {json.dumps(email)}); e.dispatchEvent(new Event('input', {{ bubbles: true }}));
              s.call(p, {json.dumps(pwd)}); p.dispatchEvent(new Event('input', {{ bubbles: true }}));
              document.querySelector('button[type="submit"]').click();
            }})()""")
            ok_home = await cdp.wait_for_text("Growth Score", 22)
            if not ok_home:
                await cdp.shot("login_failed_debug")
                dbg = await cdp.js("document.body.innerText.slice(0, 300)")
                raise AssertionError(f"Falha ao carregar Home após login. body={dbg!r} net={cdp.net_errors} exc={cdp.exceptions}")
            login_to_home_s = round(time.monotonic() - t_start, 2)
            await asyncio.sleep(1.0)

            # dismiss P0 banner if present so contrast check matches standard workspace
            await cdp.js("Array.from(document.querySelectorAll('button')).find(b => b.innerText.trim() === 'Mais tarde')?.click() || true")
            await asyncio.sleep(0.3)

            ver_txt = await cdp.js("document.getElementById('ug-version-badge-btn')?.innerText || ''")
            results["version"] = ver_txt.strip()
            assert "2.7.0" in ver_txt, f"Versão esperada v2.7.0 no badge, obtido: {ver_txt}"

            # 1. Home Dark: Pulse pills, delta badges, KPI info icon, header truncation at 1366x768
            await cdp.set_viewport(1366, 768)
            home_check = await cdp.js("""(() => {
              const txt = document.body.innerText;
              const hv = document.getElementById('ug-header-view-title');
              return {
                hasPulseAuto: txt.includes('Automações:'),
                hasPulseIntg: txt.includes('Integrações:'),
                hasPulseIa: txt.includes('IA pronta:'),
                kpiInfoCount: document.querySelectorAll('section[aria-label="Resumo inteligente do negócio"] [title]').length,
                headerTruncated1366: hv ? hv.scrollWidth > hv.clientWidth + 2 : false,
                hasFavorites: txt.includes('Favoritos:'),
              };
            })()""")
            results["checks"]["home_1366"] = {**home_check, "login_to_home_s": login_to_home_s}
            assert home_check["hasPulseAuto"] and home_check["hasPulseIntg"], f"Pulse bar ausente: {home_check}"
            assert home_check["kpiInfoCount"] >= 4, f"Explicação Info dos KPIs insuficiente: {home_check}"
            assert not home_check["headerTruncated1366"], f"Header truncado em 1366px: {home_check}"
            await cdp.set_viewport(1440, 900)
            await cdp.shot("01_home_dark")

            # Pin toggle check
            pin_before = await cdp.js("document.getElementById('ug-header-pin-btn')?.getAttribute('aria-label')")
            await cdp.js("document.getElementById('ug-header-pin-btn')?.click()")
            await asyncio.sleep(0.2)
            pin_after = await cdp.js("document.getElementById('ug-header-pin-btn')?.getAttribute('aria-label')")
            assert pin_before != pin_after, "Botão de favorito no Header não alternou estado"
            await cdp.js("document.getElementById('ug-header-pin-btn')?.click()")
            await asyncio.sleep(0.2)
            results["checks"]["header_pin_toggle"] = True

            # 2. Keyboard Shortcuts (?, /, Esc, g+l, g+p, g+i) & Global Search (Deals / Plano / Alertas)
            await cdp.dispatch_key("?", "Slash", shift=True)
            await cdp.wait_for_text("g + i", 12)
            help_has_g = await cdp.js("document.body.innerText.includes('g + i') && document.body.innerText.includes('Atalhos')")
            assert help_has_g, "Atalho '?' não abriu Central de Ajuda na aba Atalhos"
            await cdp.dispatch_key("Escape", "Escape")
            await asyncio.sleep(0.25)

            await cdp.dispatch_key("/", "Slash")
            await cdp.wait_for_text("Ações Rápidas", 12)
            cmd_open = await cdp.js("Boolean(document.querySelector('[role=\"dialog\"][aria-label*=\"Busca Global\"]'))")
            assert cmd_open, "Atalho '/' não abriu CommandCenter"
            await cdp.js("""(() => {
              const inp = document.querySelector('[role="dialog"] input');
              const s = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
              s.call(inp, 'Negociação'); inp.dispatchEvent(new Event('input', { bubbles: true }));
            })()""")
            await asyncio.sleep(0.3)
            cmd_has_deal = await cdp.js("document.querySelector('[role=\"dialog\"]').innerText.includes('Pipeline') || document.querySelector('[role=\"dialog\"]').innerText.includes('Negociação')")
            assert cmd_has_deal, "Busca por Negociação não retornou resultados no CommandCenter"
            await cdp.shot("02_command_center_search")
            await cdp.dispatch_key("Escape", "Escape")
            await asyncio.sleep(0.25)

            await cdp.dispatch_key("g", "KeyG")
            await cdp.dispatch_key("l", "KeyL")
            await cdp.wait_for_text("Base de Leads Qualificados", 12)
            crm_ok = await cdp.js("document.body.innerText.includes('Base de Leads Qualificados')")
            assert crm_ok, "Atalho g+l não navegou para CRM & Leads"

            # 3. CRM Stage Filter Tabs + Criar Negociação 1-click check
            crm_ux = await cdp.js("""(() => {
              const txt = document.body.innerText;
              const criarBtns = Array.from(document.querySelectorAll('button')).filter(b => b.innerText.includes('Criar Negociação'));
              return {
                hasTabs: txt.includes('Todos') && txt.includes('Qualificação') && txt.includes('Prioritários'),
                criarDealBtnsCount: criarBtns.length,
              };
            })()""")
            assert crm_ux["hasTabs"], f"Abas de estágio ausentes no CRM: {crm_ux}"
            results["checks"]["crm_ux"] = crm_ux
            await cdp.shot("03_crm_stage_tabs")

            # g+p -> Pipeline Comercial Kanban check
            await cdp.dispatch_key("g", "KeyG")
            await cdp.dispatch_key("p", "KeyP")
            await cdp.wait_for_text("Pipeline Comercial", 12)
            pipe_ux = await cdp.js("""(() => {
              const txt = document.body.innerText;
              const advBtns = Array.from(document.querySelectorAll('button')).filter(b => b.innerText.includes('Avançar:'));
              return {
                hasPipelineTitle: txt.includes('Pipeline Comercial'),
                advButtons: advBtns.length,
                hasNextCue: txt.includes('Próxima ação') || txt.includes('Negociação encerrada'),
              };
            })()""")
            assert pipe_ux["hasPipelineTitle"], f"Atalho g+p não abriu Pipeline: {pipe_ux}"
            results["checks"]["pipeline_ux"] = pipe_ux

            # 4. SEO Tabs & Social Calendar Filters + Table Mode + Pagination
            await cdp.dispatch_key("g", "KeyG")
            await cdp.dispatch_key("s", "KeyS")
            await cdp.wait_for_text("Auditoria & Inteligência SEO", 12)
            seo_ux = await cdp.js("""(() => {
              const txt = document.body.innerText;
              return {
                hasTabs: txt.includes('Diagnóstico & Prioridades') && txt.includes('Palavras-chave & Clusters') && txt.includes('Artigos SEO'),
                hasAuditBtn: txt.includes('Executar Auditoria Técnica Real'),
              };
            })()""")
            assert seo_ux["hasTabs"] and seo_ux["hasAuditBtn"], f"Abas ou botão SEO ausentes: {seo_ux}"
            await cdp.js("Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('Palavras-chave & Clusters'))?.click()")
            await asyncio.sleep(0.3)
            kw_tab_ok = await cdp.js("document.body.innerText.includes('Descobrir Cauda Longa & Clusters')")
            assert kw_tab_ok, "Aba SEO Palavras-chave não exibiu painel de busca"
            results["checks"]["seo_ux"] = seo_ux
            await cdp.shot("04_seo_tabs")

            await cdp.navigate_sidebar("Calendário & Redes")
            cal_cards = await cdp.js("""(() => {
              const txt = document.body.innerText;
              const cards = document.querySelectorAll('main .ug-card').length;
              return {
                hasStatusTabs: txt.includes('Rascunhos') && txt.includes('Aguardando Aprovação') && txt.includes('Agendadas'),
                hasTableToggle: txt.includes('Lista / Tabela'),
                cardsCount: cards,
              };
            })()""")
            assert cal_cards["hasStatusTabs"] and cal_cards["hasTableToggle"], f"Controles do Calendário Social ausentes: {cal_cards}"
            assert cal_cards["cardsCount"] <= 16, f"Cards no Calendário não paginados (obtido {cal_cards['cardsCount']})"
            await cdp.js("Array.from(document.querySelectorAll('button')).find(b => b.innerText.trim() === 'Lista / Tabela')?.click()")
            await asyncio.sleep(0.3)
            cal_table_ok = await cdp.js("Boolean(document.querySelector('main table.ug-table'))")
            assert cal_table_ok, "Modo Lista / Tabela do Calendário não renderizou tabela"
            await cdp.shot("05_calendar_table")
            results["checks"]["calendar_ux"] = {**cal_cards, "tableModeOk": cal_table_ok}

            # 5. Finance Period Filter + Reports (unlblB=0, nest=0) + Integrations Groups + AI Team Simple
            await cdp.dispatch_key("g", "KeyG")
            await cdp.dispatch_key("f", "KeyF")
            await cdp.wait_for_text("Mês atual", 12)
            fin_ok = await cdp.js("document.body.innerText.includes('Mês atual') && document.body.innerText.includes('Últimos 30 dias')")
            assert fin_ok, "Filtro de período ausente no Financeiro"
            results["checks"]["finance_period_filter"] = fin_ok

            await cdp.navigate_sidebar("Relatórios")
            await cdp.wait_for_text("Analytics, Funil", 12)
            rep_audit = await cdp.js("""(() => {
              const unlabeled = Array.from(document.querySelectorAll('button,a[href]')).filter(b => {
                const s = getComputedStyle(b);
                if (s.display === 'none' || s.visibility === 'hidden') return false;
                const al = (b.getAttribute('aria-label') || b.getAttribute('title') || b.innerText || '').trim();
                return !al;
              }).length;
              let maxNest = 0;
              for (const c of document.querySelectorAll('.ug-card')) {
                let d = 0, p = c.parentElement;
                while (p) { if (p.classList?.contains('ug-card')) d++; p = p.parentElement; }
                if (d > maxNest) maxNest = d;
              }
              return { unlabeled, maxNest };
            })()""")
            assert rep_audit["unlabeled"] == 0, f"Botões sem label em Relatórios: {rep_audit}"
            assert rep_audit["maxNest"] == 0, f"Cards aninhados restantes em Relatórios: {rep_audit}"
            results["checks"]["reports_audit"] = rep_audit
            await cdp.shot("06_reports_clean")

            await cdp.navigate_sidebar("Integrações")
            await cdp.wait_for_text("Conectar Ferramentas Externas", 12)
            intg_ux = await cdp.js(r"""(() => {
              const txt = document.body.innerText;
              const sc = (txt.match(/\b[A-Z0-9]+_[A-Z0-9_]+\b/g) || []).filter(t => !['FREE_ONLY','HMAC_SHA256','OAuth_2'].includes(t));
              return {
                hasGroups: txt.includes('Redes Sociais & Conteúdo') && txt.includes('Anúncios & Performance') && txt.includes('Analytics & SEO'),
                snakeTokensSample: sc.slice(0, 6),
              };
            })()""")
            assert intg_ux["hasGroups"], f"Agrupamento de integrações ausente: {intg_ux}"
            results["checks"]["integrations_ux"] = intg_ux

            await cdp.dispatch_key("g", "KeyG")
            await cdp.dispatch_key("a", "KeyA")
            await cdp.wait_for_text("Equipe Digital de Agentes", 12)
            was_advanced = await cdp.js("document.getElementById('ug-ui-mode-toggle')?.getAttribute('aria-pressed') === 'true'")
            if was_advanced:
                await cdp.js("document.getElementById('ug-ui-mode-toggle')?.click()")
                await asyncio.sleep(0.5)
            ai_ux = await cdp.js(r"""(() => {
              const txt = document.body.innerText;
              const listTxt = document.getElementById('ug-ai-agents-list')?.innerText || '';
              const freeLeaks = (txt.match(/\bFREE_ONLY\b/g) || []);
              const cardRawLeaks = (listTxt.match(/\b(FREE_ONLY|HYBRID|DETERMINISTIC)\b/g) || []);
              return {
                hasClarity: txt.includes('Recomendações & Rascunhos') && txt.includes('Ações Executadas'),
                hasTranslatedBadges: listTxt.includes('Automático (Regras)') && listTxt.includes('IA + Regras'),
                rawLeaks: [...freeLeaks, ...cardRawLeaks],
              };
            })()""")
            assert ai_ux["hasClarity"] and ai_ux["hasTranslatedBadges"], f"Blocos de clareza da IA ausentes: {ai_ux}"
            assert len(ai_ux["rawLeaks"]) == 0, f"Termos técnicos crus no Modo Simples da IA: {ai_ux['rawLeaks']}"
            results["checks"]["ai_team_simple_ux"] = ai_ux
            await cdp.shot("07_ai_team_clarity")
            if was_advanced:
                await cdp.js("document.getElementById('ug-ui-mode-toggle')?.click()")
                await asyncio.sleep(0.3)

            # 6. Light Mode WCAG 2.2 AA Contrast Check (UG Sidebar/Header + UN Swatch in Settings)
            await cdp.js("document.querySelector('button[aria-label*=\"Modo Claro\"]')?.click() || true")
            await asyncio.sleep(0.4)
            await cdp.dispatch_key("g", "KeyG")
            await cdp.dispatch_key("f", "KeyF")
            await cdp.wait_for_text("Configurações & Planos", 10)
            await cdp.navigate_sidebar("Configurações & Planos")
            await cdp.wait_for_text("Identidade Visual", 12)
            await asyncio.sleep(0.5)
            light_contrast = await cdp.js(CONTRAST_HELPER_JS)
            await cdp.shot("08_settings_light_contrast")
            results["checks"]["light_contrast"] = light_contrast
            assert light_contrast["ugBadgeRatio"] is None or light_contrast["ugBadgeRatio"] >= 4.5, f"UG badge contrast < 4.5: {light_contrast}"
            assert light_contrast["unSwatchRatio"] is None or light_contrast["unSwatchRatio"] >= 4.5, f"UN swatch contrast < 4.5: {light_contrast}"
            assert light_contrast["failCount"] == 0, f"Falhas de contraste no Tema Claro (Settings): {light_contrast}"

            # Return to Dark + Home and validate all 8 viewports zero horizontal overflow
            await cdp.js("document.querySelector('button[aria-label*=\"Modo Escuro\"]')?.click() || true")
            await asyncio.sleep(0.3)
            await cdp.dispatch_key("g", "KeyG")
            await cdp.dispatch_key("i", "KeyI")
            await asyncio.sleep(0.6)

            for label, w, h, mob in [
                ("mobile_360", 360, 800, True),
                ("mobile_390", 390, 844, True),
                ("tablet_768", 768, 1024, False),
                ("laptop_1024", 1024, 768, False),
                ("laptop_1280", 1280, 800, False),
                ("laptop_1366", 1366, 768, False),
                ("desktop_1440", 1440, 900, False),
                ("desktop_1920", 1920, 1080, False),
            ]:
                await cdp.set_viewport(w, h, mobile=mob)
                ov = await cdp.js("({ scrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth, overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 2 })")
                results["viewports"][label] = ov
                assert not ov["overflow"], f"Overflow horizontal em {label}: {ov}"
            await cdp.set_viewport(360, 800, mobile=True)
            await cdp.shot("09_home_mobile_360")

            results["runtime"] = {
                "console_errors": cdp.console_errors,
                "exceptions": cdp.exceptions,
                "net_errors": cdp.net_errors,
            }
            assert len(cdp.console_errors) == 0, f"Console errors: {cdp.console_errors}"
            assert len(cdp.exceptions) == 0, f"JS exceptions: {cdp.exceptions}"
            assert len(cdp.net_errors) == 0, f"Network >=400 errors: {cdp.net_errors}"
            results["passed"] = True
            REPORT_PATH.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps(results, indent=2, ensure_ascii=False))
            await cdp.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    asyncio.run(main())
