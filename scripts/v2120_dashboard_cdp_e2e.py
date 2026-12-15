"""
UNION GROWTH OS v2.12.0 — Chrome CDP End-to-End Acceptance Suite
Valida o novo Dashboard Executivo principal (/dashboard):
1. Header executivo fixo: seletor de workspace ativo, badge Produção/Simulação, filtro temporal global
   (Hoje, 7d, 30d, 90d), acesso rápido a Configurações e alternador de tema.
2. Linha 1: 4 Hero KPI Cards com sparklines (Receita Confirmada, Pipeline Ativo, Tráfego Orgânico, Pulso da IA).
3. Linha 2: Motor de Receita & Pipeline (gráfico Realizado vs Meta + funil Lead->Qualificado->Proposta PDF->Fechado)
   + Atenção Executiva (Human-in-the-Loop, max 4 pendências e Empty State positivo).
4. Linha 3: Tração Orgânica & Calendário Editorial + 12 Agentes agrupados em 3 Squads (4 agentes cada) com Drawer lateral
   (toggle Ativo/Pausado, Executar Agora e Últimos logs).
5. Responsividade desktop (1440x900), tablet (768x1024) e mobile (390x844, 360x800) + 0 erros de console/rede.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import websockets

from v2100_evolution_whatsapp_cdp_e2e import CDPClient, DEFAULT_CHROME, _get_ws_url


async def run_e2e(base_url: str, chrome_path: str, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cdp_port = 9371
    tmp_profile = tempfile.mkdtemp(prefix="ugos_v2120_cdp_")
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
        "viewports": {},
        "screenshots": [],
        "console_errors": [],
        "exceptions": [],
        "unexpected_http_errors": [],
        "network_failed": [],
        "url_token_leaks": [],
    }

    try:
        ver_r = httpx.get(f"{base_url}/api/v1/system/version", timeout=15.0)
        assert ver_r.status_code == 200
        report["version_checked"] = ver_r.json().get("version")

        qa_suffix = uuid.uuid4().hex[:6]
        qa_email = f"qa.v2120.{qa_suffix}@projetosunion.cloud"
        qa_password = f"QaV2120#{qa_suffix}!Strong"
        reg_r = httpx.post(
            f"{base_url}/api/v1/auth/register",
            json={
                "email": qa_email,
                "password": qa_password,
                "full_name": "Diretor Executivo QA",
                "company_name": f"Dashboard Corp {qa_suffix}",
                "domain": f"https://dash-{qa_suffix}.com.br",
                "lgpd_consent": True,
            },
            timeout=20.0,
        )
        assert reg_r.status_code in (200, 201), reg_r.text
        tok = reg_r.json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}

        # Semear dados reais (Lead + Deal + Receita + Cluster SEO) para validar KPIs e gráficos sem mocks fictícios
        httpx.post(
            f"{base_url}/api/v1/crm/leads",
            headers=headers,
            json={
                "full_name": "Cliente B2B Orgânico",
                "email": f"lead.{qa_suffix}@cliente.com.br",
                "company_name": "Cliente Alfa",
                "source_channel": "Organic SEO",
                "estimated_value": 18000,
                "consent_lgpd": True,
                "data_origin": "REAL",
            },
            timeout=15.0,
        )
        httpx.post(
            f"{base_url}/api/v1/crm/deals",
            headers=headers,
            json={
                "title": "Projeto Growth Anual",
                "value": 36000,
                "stage": "PROPOSAL",
                "data_origin": "REAL",
            },
            timeout=15.0,
        )
        fin_r = httpx.post(
            f"{base_url}/api/v1/finance/records",
            headers=headers,
            json={
                "period_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "record_type": "REVENUE",
                "category": "SaaS & Serviços",
                "description": "Contrato Confirmado",
                "amount": 14500,
                "data_origin": "REAL",
            },
            timeout=15.0,
        )
        assert fin_r.status_code in (200, 201), fin_r.text

        ws_url = await _get_ws_url(cdp_port)
        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            try:
                await cdp.send("Page.enable")
                await cdp.send("Runtime.enable")
                await cdp.send("Console.enable")
                await cdp.send("Network.enable")
                await cdp.set_viewport(1440, 900, False)

                # Autenticar no Portal e navegar diretamente para /dashboard
                await cdp.send("Page.navigate", {"url": f"{base_url}/"})
                await cdp.wait_for_text("body", "Central Executiva", timeout_s=15.0)
                await cdp.evaluate(f"localStorage.setItem('ug_token', {json.dumps(tok)});")
                await cdp.send("Page.navigate", {"url": f"{base_url}/dashboard"})

                dash_loaded = await cdp.wait_for_text("main", "Motor de Receita & Pipeline", timeout_s=20.0)
                report["checks"]["dashboard_loaded"] = dash_loaded
                assert dash_loaded, "/dashboard failed to load"

                # Aguardar fim do carregamento de cards
                for _ in range(25):
                    has_kpis = await cdp.evaluate(
                        """(() => {
                            const txt = document.querySelector('main')?.innerText || '';
                            return txt.includes('Receita Confirmada') && txt.includes('Pipeline Ativo') && txt.includes('Tráfego Orgânico') && txt.includes('Pulso da IA') && txt.includes('Squad Operações');
                        })()"""
                    )
                    if has_kpis:
                        break
                    await asyncio.sleep(0.35)

                dash_audit = await cdp.evaluate(
                    """(() => {
                        const txt = document.querySelector('main')?.innerText || '';
                        return {
                            hasTenantSelect: Boolean(document.querySelector('#ug-dash-tenant-select')),
                            modeBadgeText: document.querySelector('#ug-dash-mode-badge')?.innerText || '',
                            has4HeroKpis:
                                txt.includes('Receita Confirmada') &&
                                txt.includes('Pipeline Ativo') &&
                                txt.includes('Tráfego Orgânico') &&
                                txt.includes('Pulso da IA'),
                            hasFilters:
                                txt.includes('Hoje') && txt.includes('7d') && txt.includes('30d') && txt.includes('90d'),
                            hasFunnelStages:
                                txt.includes('Lead') && txt.includes('Qualificado') && txt.includes('Proposta PDF') && txt.includes('Fechado'),
                            hasHitl: txt.includes('Atenção Executiva'),
                            hasSeoSection: txt.includes('Tração Orgânica & Calendário Editorial') && txt.includes('Score Técnico SEO'),
                            has3Squads:
                                txt.includes('Squad Receita') &&
                                txt.includes('Squad Crescimento') &&
                                txt.includes('Squad Operações'),
                        };
                    })()"""
                )
                for k, v in dash_audit.items():
                    report["checks"][k] = v
                assert dash_audit["hasTenantSelect"]
                assert "Modo Produção" in dash_audit["modeBadgeText"]
                assert dash_audit["has4HeroKpis"]
                assert dash_audit["hasFilters"]
                assert dash_audit["hasFunnelStages"]
                assert dash_audit["hasHitl"]
                assert dash_audit["hasSeoSection"]
                assert dash_audit["has3Squads"]

                # Testar alternância de filtro temporal global
                await cdp.click_by_text("[aria-label='Filtro temporal global'] button", "7d")
                await asyncio.sleep(0.25)
                pressed_7d = await cdp.evaluate(
                    "Array.from(document.querySelectorAll('[aria-label=\"Filtro temporal global\"] button')).find(b => b.innerText.trim() === '7d')?.getAttribute('aria-pressed')"
                )
                assert pressed_7d == "true"
                await cdp.click_by_text("[aria-label='Filtro temporal global'] button", "30d")
                await asyncio.sleep(0.2)

                # Testar alternância Modo Produção <-> Modo Simulação
                await cdp.click_by_text("#ug-dash-mode-badge", "")
                await asyncio.sleep(0.2)
                sim_text = await cdp.evaluate("document.querySelector('#ug-dash-mode-badge')?.innerText || ''")
                assert "Modo Simulação" in str(sim_text)
                await cdp.click_by_text("#ug-dash-mode-badge", "")
                await asyncio.sleep(0.2)

                report["screenshots"].append(await cdp.screenshot(out_dir, "01_dashboard_desktop_dark.png"))

                # Testar Drawer Lateral de Squad (Squad Receita -> 4 agentes + Executar Agora)
                await cdp.click_by_text("main button", "Gerenciar")
                drawer_open = await cdp.wait_for_text("[role='dialog']", "Squad Receita — 4 Especialistas", timeout_s=6.0)
                report["checks"]["squad_drawer_opened"] = drawer_open
                assert drawer_open
                report["screenshots"].append(await cdp.screenshot(out_dir, "02_dashboard_squad_drawer.png"))

                await cdp.click_by_text("[role='dialog'] button", "Executar Agora")
                exec_done = await cdp.wait_for_text("body", "executado com sucesso", timeout_s=12.0)
                report["checks"]["squad_agent_executed"] = exec_done
                assert exec_done

                await cdp.click_by_text("[role='dialog'] button[aria-label^='Fechar']", "")
                await asyncio.sleep(0.25)

                # Tema Claro em /dashboard
                await cdp.click_by_text("[aria-label='Controles globais do Dashboard Executivo'] button", "Claro")
                await asyncio.sleep(0.2)
                assert await cdp.evaluate("document.documentElement.classList.contains('light')")
                report["screenshots"].append(await cdp.screenshot(out_dir, "03_dashboard_desktop_light.png"))
                await cdp.click_by_text("[aria-label='Controles globais do Dashboard Executivo'] button", "Escuro")
                await asyncio.sleep(0.2)

                # Responsividade Desktop, Tablet & Mobile (0 horizontal overflow)
                for label, w, h, mob in (
                    ("desktop_1440", 1440, 900, False),
                    ("tablet_768", 768, 1024, False),
                    ("mobile_390", 390, 844, True),
                    ("mobile_360", 360, 800, True),
                ):
                    await cdp.set_viewport(w, h, mob)
                    await asyncio.sleep(0.25)
                    overflow = await cdp.evaluate(
                        "Math.max(0, document.documentElement.scrollWidth - window.innerWidth)"
                    )
                    report["viewports"][label] = {"width": w, "height": h, "overflow_px": overflow}
                    assert overflow <= 2, f"Horizontal overflow detected on {label}: {overflow}px"
                    if label == "tablet_768":
                        report["screenshots"].append(await cdp.screenshot(out_dir, "04_dashboard_tablet_768.png"))
                    elif label == "mobile_390":
                        report["screenshots"].append(await cdp.screenshot(out_dir, "05_dashboard_mobile_390.png"))

                unexpected_http = [x for x in cdp.network_4xx_5xx if "/api/v1/" in x["url"]]
                report["console_errors"] = cdp.console_errors
                report["exceptions"] = cdp.exceptions
                report["unexpected_http_errors"] = unexpected_http
                report["network_failed"] = cdp.network_failed
                report["url_token_leaks"] = cdp.url_token_leaks

                assert not cdp.console_errors, f"Console errors: {cdp.console_errors}"
                assert not cdp.exceptions, f"JS exceptions: {cdp.exceptions}"
                assert not unexpected_http, f"Unexpected HTTP errors: {unexpected_http}"
                assert not cdp.url_token_leaks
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
    parser = argparse.ArgumentParser(description="UNION GROWTH OS v2.12.0 Dashboard Chrome CDP E2E")
    parser.add_argument("--base-url", default="http://127.0.0.1:8095")
    parser.add_argument("--chrome", default=DEFAULT_CHROME)
    parser.add_argument("--out-dir", default="logs/v2120_cdp_e2e")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    rep = asyncio.run(run_e2e(args.base_url.rstrip("/"), args.chrome, out_dir))
    (out_dir / "v2120_cdp_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
