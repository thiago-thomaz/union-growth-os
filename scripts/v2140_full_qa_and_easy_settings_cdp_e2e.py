"""
UNION GROWTH OS v2.14.0 — Suite Chrome CDP End-to-End Completa (Etapas 1, 2 e 3)
Valida:
1. Header Global & Isolamento Multi-Tenant (#ug-tenant-select, Toggle Modo Produção vs Simulação, Ctrl+K, Sino, Perfil TT).
2. Filtros temporais (7 dias, 30 dias, Acumulado) recalculando Receita & Pipeline no backend.
3. Growth Score 85/100 Atenção + Tooltip -> Resolução P0 + Conexões/Modo Assistido -> 100/100 Saudável.
4. Botão "Verificar" em "Credenciais Oficiais de Redes Sociais Pendentes" abrindo direto Aba 2 Conexões.
5. Configuração Fácil (/configuracoes): Setup Rápido (X/4 -> 4/4), Aba 1 Tom de Voz, Aba 2 Cards + Modo Assistido,
   Aba 3 Perfis de IA + Switch Aprovação + Modo Avançado recolhido, Aba 4 Troca de Senha + Convite (Proprietário/Operador/Visualizador) + Logs.
6. Auditoria de 100% das rotas e sub-menus da sidebar (Trabalho, Comercial, Marketing, Inteligência Artificial, Gestão) + Template Automação 1-Clique (zero 404/500/tela branca).
7. Responsividade (1440x900, 1366x768, 390x844, 360x800) com zero console errors ou HTTP >= 400 inesperados.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
import websockets

sys.path.insert(0, str(Path(__file__).resolve().parent))
from v2100_evolution_whatsapp_cdp_e2e import CDPClient, DEFAULT_CHROME, _get_ws_url


async def run_e2e(base_url: str, chrome_path: str, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cdp_port = 9394
    tmp_profile = tempfile.mkdtemp(prefix="ugos_v2140_cdp_")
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
        "routes_audited": {},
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
        assert report["version_checked"] == "2.14.0", f"Expected 2.14.0, got {report['version_checked']}"

        qa_suffix = uuid.uuid4().hex[:6]
        qa_email = f"thiago.qa.{qa_suffix}@projetosunion.cloud"
        initial_pwd = f"InitPass#{qa_suffix}!2140"
        new_pwd = f"RotatedPass#{qa_suffix}!2140"

        reg_r = httpx.post(
            f"{base_url}/api/v1/auth/register",
            json={
                "email": qa_email,
                "password": initial_pwd,
                "full_name": "Thiago Thomaz — Diretor Executivo",
                "company_name": f"Union Enterprise {qa_suffix}",
                "domain": f"https://unionqa-{qa_suffix}.com.br",
                "lgpd_consent": True,
            },
            timeout=20.0,
        )
        assert reg_r.status_code in (200, 201), reg_r.text
        tok = reg_r.json()["access_token"]
        tid_a = reg_r.json()["tenant"]["id"]
        headers = {"Authorization": f"Bearer {tok}"}

        # Promover para PRO para permitir criação de 2a empresa (multi-tenant switch) e convite
        httpx.put(
            f"{base_url}/api/v1/tenants/current",
            headers=headers,
            json={
                "plan_tier": "PRO",
                "domain": f"https://unionqa-{qa_suffix}.com.br",
                "niche": "Automação Comercial B2B",
                "brand_voice": "Executivo",
            },
            timeout=15.0,
        )
        t2_r = httpx.post(
            f"{base_url}/api/v1/tenants",
            headers=headers,
            json={
                "name": f"Filial Isolada {qa_suffix}",
                "brand_name": f"Filial {qa_suffix}",
                "domain": f"https://filial-{qa_suffix}.com.br",
                "niche": "Varejo",
            },
            timeout=15.0,
        )
        assert t2_r.status_code in (200, 201), t2_r.text
        tid_b = t2_r.json()["id"]

        # Semear todos os 5 pilares no Tenant A + P0 ativa + alerta SOCIAL_API -> 85/100 Atenção
        repo_root = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(repo_root / "backend"))
        from app.core.database import SessionLocal
        from app.models.entities import (
            AutomationRule,
            CRMDeal,
            CRMLead,
            ContentFactoryItem,
            CopyItem,
            FinancialRecord,
            MarketingCampaign,
            MarketingPersona,
            OperationalAlert,
            SEOAuditReport,
            SEOKeywordCluster,
            User,
        )

        now = datetime.now(timezone.utc)
        recent_str = (now - timedelta(days=2)).strftime("%Y-%m-%d")
        old_str = (now - timedelta(days=20)).strftime("%Y-%m-%d")

        with SessionLocal() as db:
            u = db.query(User).filter(User.tenant_id == tid_a, User.email == qa_email).first()
            assert u is not None
            prefs = json.loads(u.preferences_json or "{}")
            prefs["must_change_password"] = True
            prefs["enforce_password_change_block"] = False
            u.preferences_json = json.dumps(prefs)

            db.add_all([
                MarketingPersona(tenant_id=tid_a, name="Diretor B2B", role_segment="Decisor", value_proposition="ROI real"),
                SEOAuditReport(tenant_id=tid_a, target_url=f"https://unionqa-{qa_suffix}.com.br", overall_score=86, data_origin="REAL"),
                SEOKeywordCluster(tenant_id=tid_a, seed_keyword="automacao b2b"),
                MarketingCampaign(tenant_id=tid_a, name="Campanha Core", status="ACTIVE", data_origin="REAL"),
                CopyItem(tenant_id=tid_a, title="Copy Core", copy_type="LANDING_PAGE", variant_a="Variant A", variant_b="Variant B"),
                CRMLead(tenant_id=tid_a, full_name="Lead Real QA", email=f"lr.{qa_suffix}@cli.com", pipeline_stage="NEW_LEAD", lead_score=75, qualification_status="QUALIFIED", data_origin="REAL", consent_lgpd=True),
                CRMLead(tenant_id=tid_a, full_name="Lead Simulado QA", email=f"ls.{qa_suffix}@cli.com", pipeline_stage="PROPOSAL", lead_score=60, qualification_status="NEW", data_origin="SIMULATION", consent_lgpd=True),
                CRMDeal(tenant_id=tid_a, title="Deal Real 42k", stage="PROPOSAL", value=42000.0, probability_pct=60.0, status="OPEN", data_origin="REAL"),
                CRMDeal(tenant_id=tid_a, title="Deal Simulado 77k", stage="PROPOSAL", value=77000.0, probability_pct=80.0, status="OPEN", data_origin="SIMULATION"),
                FinancialRecord(tenant_id=tid_a, period_date=recent_str, record_type="REVENUE", category="SaaS", channel="Direct", amount=19500.0, data_origin="REAL", description="Receita 7d"),
                FinancialRecord(tenant_id=tid_a, period_date=old_str, record_type="REVENUE", category="SaaS", channel="Direct", amount=15000.0, data_origin="REAL", description="Receita 20d"),
                FinancialRecord(tenant_id=tid_a, period_date=recent_str, record_type="REVENUE", category="Sim", channel="Sandbox", amount=88000.0, data_origin="SIMULATION", description="Receita Simulada"),
                AutomationRule(tenant_id=tid_a, name="Rotina Core QA", code_key=f"qa_core_{qa_suffix}", trigger_type="CRON", cron_expression="0 9 * * *", action_agent="AGENT_01_CEO", action_task="generate_ceo_daily_briefing", is_active=True),
                OperationalAlert(tenant_id=tid_a, severity="HIGH", category="SOCIAL_API", title="Credenciais Oficiais de Redes Sociais Pendentes", message="Conecte ou confirme Modo Assistido."),
            ])
            for i in range(6):
                db.add(
                    ContentFactoryItem(
                        tenant_id=tid_a,
                        batch_id=f"qa_b_{qa_suffix}",
                        channel="instagram",
                        content_type="POST",
                        title=f"Peça {i}",
                        body_text=f"https://unionqa-{qa_suffix}.com.br",
                        cta="Saiba mais",
                        scheduled_for="2026-12-20",
                        status="PUBLISHED",
                    )
                )
            db.commit()

        ws_url = await _get_ws_url(cdp_port)
        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            try:
                await cdp.send("Page.enable")
                await cdp.send("Runtime.enable")
                await cdp.send("Console.enable")
                await cdp.send("Network.enable")
                await cdp.set_viewport(1440, 900, False)

                # Autenticar e carregar /visao-geral
                await cdp.send("Page.navigate", {"url": f"{base_url}/"})
                await cdp.wait_for_text("body", "Central Executiva", timeout_s=15.0)
                await cdp.evaluate(f"localStorage.setItem('ug_token', {json.dumps(tok)});")
                await cdp.send("Page.navigate", {"url": f"{base_url}/visao-geral"})

                for _ in range(12):
                    ready = await cdp.evaluate("(document.querySelector('main')?.innerText || '').includes('Operação Autônoma (12 Agentes)')")
                    if ready:
                        break
                    await asyncio.sleep(0.4)
                await cdp.evaluate(
                    """(() => {
                        const skipBtn = Array.from(document.querySelectorAll('main button')).find(b => b.innerText.includes('Pular e configurar depois'));
                        if (skipBtn) skipBtn.click();
                    })()"""
                )
                assert await cdp.wait_for_text("main", "Operação Autônoma (12 Agentes)", timeout_s=20.0)
                await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "42.000", timeout_s=12.0)
                await cdp.wait_for_text('section[aria-label="Prioridades"]', "Credenciais Oficiais de Redes Sociais Pendentes", timeout_s=12.0)
                await asyncio.sleep(0.4)

                # 1. Growth Score inicial = 85/100 • Atenção + Tooltip
                initial_gs = await cdp.evaluate("document.querySelector('section[aria-label=\"Indicadores principais\"]')?.innerText || ''")
                report["checks"]["initial_growth_score_85"] = "85/100" in initial_gs and "Atenção" in initial_gs
                assert report["checks"]["initial_growth_score_85"], initial_gs

                await cdp.evaluate("document.querySelector('#ug-growth-score-tooltip-btn')?.click()")
                await asyncio.sleep(0.25)
                tt = await cdp.evaluate("document.querySelector('[role=\"tooltip\"]')?.innerText || ''")
                report["checks"]["tooltip_lists_both_items"] = "P0" in tt and "Credenciais" in tt
                assert report["checks"]["tooltip_lists_both_items"], tt
                await cdp.evaluate("document.querySelector('#ug-growth-score-tooltip-btn')?.click()")

                # 2. Filtro Temporal (Acumulado 34.500 vs 7 dias 19.500 no backend!)
                assert "34.500" in initial_gs, f"Expected R$ 34.500 in initial ALL view: {initial_gs}"
                await cdp.click_by_text('div[aria-label="Selecionar período"] button', "7 dias")
                ok_7d = await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "19.500", timeout_s=10.0)
                report["checks"]["period_7d_recalculates_backend"] = ok_7d
                assert ok_7d, "7 dias did not recalculate Receita to 19.500 from backend"
                await cdp.click_by_text('div[aria-label="Selecionar período"] button', "Acumulado")
                await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "34.500", timeout_s=10.0)

                # 3. Toggle Modo Produção vs Modo Simulação no Header
                await cdp.evaluate("document.querySelector('#ug-env-mode-badge')?.click()")
                ok_sim_badge = await cdp.wait_for_text("#ug-env-mode-badge", "Modo Simulação", timeout_s=8.0)
                ok_sim_kpi = await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "88.000", timeout_s=10.0)
                report["checks"]["toggle_simulation_filters_backend"] = ok_sim_badge and ok_sim_kpi
                assert report["checks"]["toggle_simulation_filters_backend"], (ok_sim_badge, ok_sim_kpi)
                shot_sim = await cdp.screenshot(out_dir, "01_home_modo_simulacao.png")
                report["screenshots"].append(str(shot_sim))

                await cdp.evaluate("document.querySelector('#ug-env-mode-badge')?.click()")
                await cdp.wait_for_text("#ug-env-mode-badge", "Modo Produção", timeout_s=8.0)
                await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "34.500", timeout_s=10.0)

                # 4. Seletor de Workspace Multi-Tenant (#ug-tenant-select -> Tenant B isolado -> volta Tenant A)
                await cdp.evaluate(
                    f"""(() => {{
                        const sel = document.querySelector('#ug-tenant-select');
                        sel.value = {json.dumps(str(tid_b))};
                        sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }})()"""
                )
                iso_ok = False
                for _ in range(25):
                    await asyncio.sleep(0.35)
                    txt_b = await cdp.evaluate("document.querySelector('section[aria-label=\"Indicadores principais\"]')?.innerText || ''")
                    if "0,00" in txt_b and "0 leads" in txt_b:
                        iso_ok = True
                        break
                report["checks"]["workspace_switch_isolated"] = iso_ok
                assert iso_ok, "Workspace switch did not isolate Tenant B"
                await cdp.evaluate(
                    f"""(() => {{
                        const sel = document.querySelector('#ug-tenant-select');
                        sel.value = {json.dumps(str(tid_a))};
                        sel.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }})()"""
                )
                assert await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "34.500", timeout_s=12.0)
                await cdp.wait_for_text('section[aria-label="Prioridades"]', "Verificar", timeout_s=12.0)

                # 5. Botao "Verificar" em Credenciais Pendentes abre DIRETO Aba 2 (Conexoes & Redes Sociais)
                clicked_verify = await cdp.evaluate(
                    """(() => {
                        const sec = document.querySelector('section[aria-label="Prioridades"]');
                        if (!sec) return false;
                        const btn = Array.from(sec.querySelectorAll('button')).find(b => b.innerText.includes('Verificar'));
                        if (!btn) return false;
                        btn.click();
                        return true;
                    })()"""
                )
                report["checks"]["clicked_verify_credentials"] = clicked_verify
                assert clicked_verify, "Could not find Verificar button on Credentials alert"
                opened_conn_tab = await cdp.wait_for_text("main", "Instagram Business", timeout_s=10.0)
                report["checks"]["verify_opens_connections_tab"] = opened_conn_tab
                assert opened_conn_tab, "Verificar did not open Aba 2 Conexões & Redes Sociais directly"

                shot_conn = await cdp.screenshot(out_dir, "02_configuracao_facil_aba2_conexoes.png")
                report["screenshots"].append(str(shot_conn))

                # Confirmar Modo Assistido em 1 clique dentro da Aba 2 -> resolve alerta SOCIAL_API
                await cdp.evaluate("document.querySelector('#ug-confirm-assisted-social-btn')?.click()")
                assert await cdp.wait_for_text("main", "Modo Assistido Ativo", timeout_s=10.0)

                # 6. Validar Configuração Fácil (Barra X/4 + Abas 1, 3 e 4 + Rotação Senha P0 -> 4/4)
                assert await cdp.wait_for_text("#ug-setup-progress-bar", "Setup Rápido do Workspace", timeout_s=8.0)

                # Aba 1: Empresa & Marca + Tom de Voz
                await cdp.click_by_text('div[role="tablist"] button', "Empresa & Marca")
                await cdp.wait_for_text("main", "Tom de Voz da Marca", timeout_s=8.0)
                await cdp.click_by_text("main button", "Dinâmico")
                await cdp.click_by_text("main button", "Salvar Empresa & Marca")
                await asyncio.sleep(0.8)
                shot_aba1 = await cdp.screenshot(out_dir, "03_configuracao_facil_aba1_marca.png")
                report["screenshots"].append(str(shot_aba1))

                # Aba 3: IA & Custos + Switch Aprovação + Modo Avançado recolhido
                await cdp.click_by_text('div[role="tablist"] button', "Inteligência Artificial & Custos")
                await cdp.wait_for_text("main", "Exigir minha aprovação antes de enviar propostas", timeout_s=8.0)
                adv_closed = await cdp.evaluate("!document.querySelector('#ug-ai-advanced-accordion')?.open")
                report["checks"]["ai_advanced_collapsed_by_default"] = adv_closed
                assert adv_closed, "Modo Avançado should be collapsed by default"
                await cdp.click_by_text("main button", "Equilibrado")
                await asyncio.sleep(0.5)
                shot_aba3 = await cdp.screenshot(out_dir, "04_configuracao_facil_aba3_ia_custos.png")
                report["screenshots"].append(str(shot_aba3))

                # Aba 4: Equipe & Segurança (Papéis Proprietário/Operador/Visualizador + Troca de Senha P0)
                await cdp.click_by_text('div[role="tablist"] button', "Equipe & Segurança")
                await cdp.wait_for_text("main", "Troca Rápida de Senha", timeout_s=8.0)
                roles_ok = await cdp.evaluate(
                    """(() => {
                        const opts = Array.from(document.querySelectorAll('#ug-invite-role option')).map(o => o.textContent.trim());
                        return opts.includes('Proprietário') && opts.includes('Operador') && opts.includes('Visualizador');
                    })()"""
                )
                report["checks"]["team_3_simple_roles_ok"] = roles_ok
                assert roles_ok

                await cdp.set_input_value("#ug-invite-name", "Novo Sócio QA")
                await cdp.set_input_value("#ug-invite-email", f"socio.{qa_suffix}@projetosunion.cloud")
                await cdp.evaluate("const s=document.querySelector('#ug-invite-role'); s.value='owner'; s.dispatchEvent(new Event('change', {bubbles:true}));")
                await cdp.click_by_text("main button", "Convidar")
                assert await cdp.wait_for_text("main", "Novo Sócio QA", timeout_s=10.0)

                await cdp.set_input_value("#ug-sec-cur-pwd", initial_pwd)
                await cdp.set_input_value("#ug-sec-new-pwd", new_pwd)
                await cdp.set_input_value("#ug-sec-conf-pwd", new_pwd)
                await cdp.evaluate(
                    """(() => {
                        const inp = document.querySelector('#ug-sec-cur-pwd');
                        const form = inp ? inp.closest('form') : null;
                        const btn = form ? form.querySelector('button[type="submit"]') : null;
                        if (btn) btn.click();
                    })()"""
                )
                setup_4_4 = await cdp.wait_for_text("#ug-setup-progress-bar", "4 de 4 passos concluídos", timeout_s=12.0)
                report["checks"]["setup_progress_reached_4_of_4"] = setup_4_4
                assert setup_4_4, "Setup Rápido did not reach 4/4 after resolving P0 and Connections"
                shot_aba4 = await cdp.screenshot(out_dir, "05_configuracao_facil_aba4_equipe.png")
                report["screenshots"].append(str(shot_aba4))

                # 7. Retornar para Visão geral -> confirmar 100/100 Saudável!
                await cdp.click_by_text("aside button", "Início")
                score_100 = await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "100/100", timeout_s=12.0)
                healthy_lbl = await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "Saudável", timeout_s=6.0)
                no_adjust_hint = await cdp.wait_for_text('section[aria-label="Indicadores principais"]', "Diagnóstico em 12 dimensões", timeout_s=6.0)
                report["checks"]["growth_score_updated_to_100_saudavel"] = score_100 and healthy_lbl and no_adjust_hint
                assert report["checks"]["growth_score_updated_to_100_saudavel"], "Growth Score did not cleanly show 100/100 Saudável without pending adjustment hint"
                shot_100 = await cdp.screenshot(out_dir, "06_visao_geral_100_saudavel.png")
                report["screenshots"].append(str(shot_100))

                # 7.5 Busca Global, Sino de Notificacoes, 3 Squads Drawer, Executar Prioridade & Tema Claro
                await cdp.evaluate("document.querySelector('button[aria-label=\"Abrir busca global (Ctrl+K)\"]')?.click()")
                cmd_ok = await cdp.wait_for_text("[role='dialog']", "Leads & CRM", timeout_s=6.0)
                report["checks"]["command_palette_opens"] = cmd_ok
                assert cmd_ok
                await cdp.evaluate("document.querySelector('[role=\"dialog\"] button[aria-label^=\"Fechar\"]')?.click() || window.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape'}))")
                await asyncio.sleep(0.2)

                await cdp.evaluate("document.querySelector('button[aria-label^=\"Notificações e pendências\"]')?.click()")
                notif_ok = await cdp.wait_for_text("header", "Notificações", timeout_s=6.0)
                report["checks"]["notifications_menu_opens"] = notif_ok
                assert notif_ok
                await cdp.evaluate("document.querySelector('button[aria-label^=\"Notificações e pendências\"]')?.click()")
                await asyncio.sleep(0.2)

                await cdp.evaluate("document.querySelector('button[aria-label=\"Gerenciar Squad Receita\"]')?.click()")
                sq_ok = await cdp.wait_for_text("[role='dialog']", "Squad Receita — 4 Especialistas", timeout_s=8.0)
                report["checks"]["squad_drawer_opens"] = sq_ok
                assert sq_ok
                await cdp.evaluate("document.querySelector('[role=\"dialog\"] button[role=\"switch\"]')?.click()")
                await cdp.wait_for_text("aside", "11/12", timeout_s=8.0)
                await cdp.evaluate("document.querySelector('[role=\"dialog\"] button[role=\"switch\"]')?.click()")
                await cdp.wait_for_text("aside", "12/12", timeout_s=8.0)
                await cdp.evaluate("document.querySelector('[role=\"dialog\"] button[aria-label^=\"Fechar\"]')?.click()")
                await asyncio.sleep(0.25)

                await cdp.click_by_text('section[aria-label="Prioridades"] button', "Executar")
                pr_modal_ok = await cdp.wait_for_text("[role='dialog']", "Execução concluída", timeout_s=12.0)
                report["checks"]["priority_execute_runs_agent"] = pr_modal_ok
                assert pr_modal_ok
                await cdp.click_by_text("[role='dialog'] button", "Concluir")
                await asyncio.sleep(0.25)

                await cdp.evaluate("document.querySelector('#ug-profile-menu-btn')?.click()")
                await cdp.wait_for_text('[aria-label="Menu de perfil e preferências"]', "Tema Claro", timeout_s=5.0)
                await cdp.click_by_text('[aria-label="Menu de perfil e preferências"] button', "Tema Claro")
                light_ok = await cdp.evaluate("document.documentElement.classList.contains('light')")
                report["checks"]["light_theme_toggle_works"] = bool(light_ok)
                assert light_ok
                await cdp.click_by_text('[aria-label="Menu de perfil e preferências"] button', "Tema Escuro")
                await asyncio.sleep(0.2)
                await cdp.evaluate("document.querySelector('#ug-profile-menu-btn')?.click()")
                await asyncio.sleep(0.2)

                # 8. Varrer TODOS os 5 menus laterais e TODAS as 24 sub-rotas (Zero 404/500/tela branca)
                await cdp.evaluate("document.querySelector('#ug-profile-menu-btn')?.click()")
                await asyncio.sleep(0.25)
                await cdp.evaluate("document.querySelector('#ug-ui-mode-toggle')?.click()")
                await asyncio.sleep(0.45)

                areas_and_checks = [
                    ("Trabalho", ["Caixa de Ações", "Central de Aprovações", "Plano Diário"]),
                    ("Comercial", ["Leads & CRM", "Prospecção Inteligente", "Central de WhatsApp", "Pipeline & Vendas", "Propostas, Contratos & 3 Unidades", "Relacionamento & CS", "Concorrentes"]),
                    ("Marketing", ["Campanhas & Personas", "Fábrica de Conteúdo", "Calendário & Redes", "SEO & Artigos", "Criativos", "Copywriting A/B", "Growth & Testes"]),
                    ("Inteligência Artificial", ["Visão & Agentes", "Modelos & Provedores", "AI CEO & Estratégia", "Automações 24/7", "Monitoramento & Alertas", "Piloto 7 Dias"]),
                    ("Gestão", ["Financeiro & ROI", "Relatórios", "Integrações", "Configurações & Planos", "Auditoria & Logs"]),
                ]
                for area_label, expected_subs in areas_and_checks:
                    await cdp.click_by_text("aside button", area_label)
                    await asyncio.sleep(0.45)
                    for sub_lbl in expected_subs:
                        clicked = await cdp.evaluate(
                            f"""(() => {{
                                const navBtns = Array.from(document.querySelectorAll('aside button, header button'));
                                const match = navBtns.find(b => (b.innerText || '').trim().includes({json.dumps(sub_lbl)}));
                                if (!match) return false;
                                match.click();
                                return true;
                            }})()"""
                        )
                        main_len = 0
                        for _ in range(16):
                            await asyncio.sleep(0.35)
                            main_len = await cdp.evaluate("(document.querySelector('main')?.innerText || '').trim().length")
                            if main_len > 80:
                                break
                        report["routes_audited"][f"{area_label} > {sub_lbl}"] = {"clicked": clicked, "content_chars": main_len}
                        assert clicked and main_len > 80, f"Sub-route empty/broken: {area_label} > {sub_lbl} (clicked={clicked}, len={main_len})"

                        # Validar Template 1-Clique em Automações 24/7 (antigo 404 corrigido!)
                        if sub_lbl == "Automações 24/7":
                            await cdp.click_by_text("main button", "Ativar Preset em 1 Clique")
                            await asyncio.sleep(0.9)

                # Restaurar Modo Executivo (SIMPLE)
                await cdp.evaluate("document.querySelector('#ug-profile-menu-btn')?.click()")
                await asyncio.sleep(0.25)
                await cdp.evaluate("document.querySelector('#ug-ui-mode-toggle')?.click()")
                await asyncio.sleep(0.4)

                # 9. Viewports Desktop + Mobile (0px overflow)
                await cdp.click_by_text("aside button", "Início")
                await asyncio.sleep(0.4)
                for vp_name, w, h, mob in (
                    ("desktop_1440", 1440, 900, False),
                    ("desktop_1366", 1366, 768, False),
                    ("mobile_390", 390, 844, True),
                    ("mobile_360", 360, 800, True),
                ):
                    await cdp.set_viewport(w, h, mob)
                    await asyncio.sleep(0.35)
                    ov = await cdp.evaluate("Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
                    report["viewports"][vp_name] = {"width": w, "height": h, "overflow_px": int(ov)}
                    assert int(ov) == 0, f"Overflow in {vp_name}: {ov}px"

                report["console_errors"] = cdp.console_errors
                report["exceptions"] = cdp.exceptions
                report["unexpected_http_errors"] = cdp.network_4xx_5xx
                report["network_failed"] = cdp.network_failed
                report["url_token_leaks"] = cdp.url_token_leaks

                assert not cdp.console_errors, cdp.console_errors
                assert not cdp.exceptions, cdp.exceptions
                assert not cdp.network_4xx_5xx, cdp.network_4xx_5xx
                assert not cdp.network_failed, cdp.network_failed
                assert not cdp.url_token_leaks, cdp.url_token_leaks

            finally:
                await cdp.close()
    finally:
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=4)
        except Exception:
            chrome_proc.kill()

    report_path = out_dir / "v2140_cdp_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8097")
    parser.add_argument("--chrome", default=DEFAULT_CHROME)
    parser.add_argument("--out-dir", default="logs/v2140_cdp_e2e")
    parser.add_argument("--with-local-server", action="store_true")
    args = parser.parse_args()

    server_proc: subprocess.Popen[bytes] | None = None
    tmp_db_dir = ""
    try:
        if args.with_local_server:
            tmp_db_dir = tempfile.mkdtemp(prefix="ugos_v2140_srv_")
            db_url = f"sqlite:///{(Path(tmp_db_dir) / 'e2e_v2140.db').as_posix()}"
            __import__("os").environ["DATABASE_URL"] = db_url
            __import__("os").environ["FALLBACK_SQLITE_URL"] = db_url
            env = dict(**__import__("os").environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parent.parent / "backend")
            env["ENVIRONMENT"] = "development"
            env["SCHEDULER_ENABLED"] = "false"
            port = int(args.base_url.rsplit(":", 1)[-1].split("/")[0])
            server_proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                cwd=str(Path(__file__).resolve().parent.parent / "backend"),
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            deadline = time.time() + 25.0
            while time.time() < deadline:
                try:
                    with urllib.request.urlopen(f"{args.base_url}/health", timeout=2) as r:
                        if r.status == 200:
                            break
                except Exception:
                    time.sleep(0.4)

        result = asyncio.run(run_e2e(args.base_url, args.chrome, Path(args.out_dir)))
        print(json.dumps(result, indent=2, ensure_ascii=False))
    finally:
        if server_proc is not None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except Exception:
                server_proc.kill()


if __name__ == "__main__":
    main()
