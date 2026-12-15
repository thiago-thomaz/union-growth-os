"""
UNION GROWTH OS v2.13.0 — Chrome CDP End-to-End QA Acceptance Suite
Valida todas as entregas cirurgicas da v2.13.0:
1. Avatar / Iniciais "TT" para "Thiago Thomaz — Diretor Executivo" (nao "TE").
2. Growth Score realista (<100 com "Atenção" quando P0/credenciais pendentes) + Tooltip "O que falta para atingir 100/100".
3. Unificacao de Visao geral e Dashboard Executivo (/dashboard-executivo -> /visao-geral, sem link duplicado na sidebar).
4. Menu usuario consolidado (Tema + Sair dentro do dropdown "TT Thiago v") e rodape sidebar discreto -> Configuracoes ("Thiago Thomaz • Proprietário • v2.13.0").
5. Badge de agentes ativos ("12/12", depois "11/12" ao pausar 1 agente) na sidebar ao lado de "Inteligência Artificial".
6. Bloco compacto horizontal "Operação Autônoma (12 Agentes)" logo abaixo de Prioridades com Drawer Lateral de 3 Squads.
7. Modal rapido de alteracao de senha no Banner P0 (remove banner + toast + recalcula Growth Score) e Modal de execucao em tempo real nas Prioridades.
8. Responsividade (1440x900, 1366x768, 390x844, 360x800) e 0 erros de console/rede.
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
from pathlib import Path
from typing import Any

import httpx
import websockets

sys.path.insert(0, str(Path(__file__).resolve().parent))
from v2100_evolution_whatsapp_cdp_e2e import CDPClient, DEFAULT_CHROME, _get_ws_url


async def run_e2e(base_url: str, chrome_path: str, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cdp_port = 9382
    tmp_profile = tempfile.mkdtemp(prefix="ugos_v2130_cdp_")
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
        assert report["version_checked"] == "2.13.0", f"Expected 2.13.0, got {report['version_checked']}"

        # Criar empresa + usuario com "Thiago Thomaz — Diretor Executivo" e leads para testar Prioridades + P0
        qa_suffix = uuid.uuid4().hex[:6]
        qa_email = f"thiago.{qa_suffix}@projetosunion.cloud"
        initial_pwd = f"InitPass#{qa_suffix}!2130"
        new_pwd = f"RotatedPass#{qa_suffix}!2130"

        reg_r = httpx.post(
            f"{base_url}/api/v1/auth/register",
            json={
                "email": qa_email,
                "password": initial_pwd,
                "full_name": "Thiago Thomaz — Diretor Executivo",
                "company_name": f"Union QA {qa_suffix}",
                "domain": f"https://unionqa-{qa_suffix}.com.br",
                "lgpd_consent": True,
            },
            timeout=20.0,
        )
        assert reg_r.status_code in (200, 201), reg_r.text
        tok = reg_r.json()["access_token"]
        tid = reg_r.json()["tenant"]["id"]
        headers = {"Authorization": f"Bearer {tok}"}

        # Ativar flag P0 must_change_password no banco para reproduzir cenario real de Pendencia P0
        repo_root = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(repo_root / "backend"))
        from app.core.database import SessionLocal
        from app.models.entities import User

        with SessionLocal() as db:
            u = db.query(User).filter(User.tenant_id == tid, User.email == qa_email).first()
            assert u is not None
            prefs = json.loads(u.preferences_json or "{}")
            prefs["must_change_password"] = True
            prefs["enforce_password_change_block"] = False
            u.preferences_json = json.dumps(prefs)
            db.commit()

        # Semear 2 leads reais + deal + receita + campanha + persona + lote de conteudo para testar Growth Score 70-89 ("Atenção") e Prioridades
        httpx.put(
            f"{base_url}/api/v1/tenants/current",
            headers=headers,
            json={
                "domain": f"https://unionqa-{qa_suffix}.com.br",
                "niche": "SaaS B2B e Automação Comercial",
                "brand_voice": "Executivo direto e consultivo",
            },
            timeout=15.0,
        )
        httpx.post(
            f"{base_url}/api/v1/marketing/personas",
            headers=headers,
            json={
                "name": "Diretor Comercial B2B",
                "role_segment": "Diretoria",
                "value_proposition": "Escalar receita previsível com IA",
            },
            timeout=15.0,
        )
        httpx.post(
            f"{base_url}/api/v1/marketing/campaigns",
            headers=headers,
            json={
                "name": "Campanha Orgânica Growth",
                "channel": "LinkedIn & SEO",
                "objective": "Geração de Leads B2B",
                "budget_planned": 0,
                "spend_real": 0,
            },
            timeout=15.0,
        )
        httpx.post(
            f"{base_url}/api/v1/content-factory/generate-batch",
            headers=headers,
            json={"count": 30},
            timeout=20.0,
        )
        httpx.post(
            f"{base_url}/api/v1/seo/keywords",
            headers=headers,
            json={"seed_keyword": "automação comercial b2b"},
            timeout=15.0,
        )
        httpx.post(
            f"{base_url}/api/v1/crm/deals",
            headers=headers,
            json={
                "title": "Contrato Enterprise QA",
                "value": 42000,
                "stage": "PROPOSAL",
                "data_origin": "REAL",
            },
            timeout=15.0,
        )
        httpx.post(
            f"{base_url}/api/v1/finance/records",
            headers=headers,
            json={
                "period_date": "2026-12-15",
                "record_type": "REVENUE",
                "category": "SaaS",
                "description": "Receita Realizada QA",
                "amount": 19500,
                "data_origin": "REAL",
            },
            timeout=15.0,
        )
        for idx in (1, 2):
            httpx.post(
                f"{base_url}/api/v1/crm/leads",
                headers=headers,
                json={
                    "full_name": f"Lead Real {idx}",
                    "email": f"lead{idx}.{qa_suffix}@cliente.com.br",
                    "company_name": f"Empresa Cliente {idx}",
                    "source_channel": "Organic SEO",
                    "estimated_value": 12000 * idx,
                    "consent_lgpd": True,
                    "data_origin": "REAL",
                },
                timeout=15.0,
            )

        ws_url = await _get_ws_url(cdp_port)
        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            try:
                await cdp.send("Page.enable")
                await cdp.send("Runtime.enable")
                await cdp.send("Console.enable")
                await cdp.send("Network.enable")
                await cdp.set_viewport(1440, 900, False)

                # Autenticar e testar redirecionamento de /dashboard-executivo -> /visao-geral
                await cdp.send("Page.navigate", {"url": f"{base_url}/"})
                await cdp.wait_for_text("body", "Central Executiva", timeout_s=15.0)
                await cdp.evaluate(f"localStorage.setItem('ug_token', {json.dumps(tok)});")
                await cdp.send("Page.navigate", {"url": f"{base_url}/dashboard-executivo"})

                # Caso o QuickOnboardingWizard abra no primeiro acesso, pular para focar na Visao geral
                for _ in range(10):
                    has_main = await cdp.evaluate("(document.querySelector('main')?.innerText || '').includes('Operação Autônoma (12 Agentes)')")
                    if has_main:
                        break
                    await asyncio.sleep(0.4)
                await cdp.evaluate(
                    """(() => {
                        const skipBtn = Array.from(document.querySelectorAll('main button')).find(b => b.innerText.includes('Pular e configurar depois'));
                        if (skipBtn) skipBtn.click();
                    })()"""
                )
                loaded = await cdp.wait_for_text("main", "Operação Autônoma (12 Agentes)", timeout_s=20.0)
                report["checks"]["unified_home_loaded"] = loaded
                assert loaded, "Unified Visao geral failed to load"
                await asyncio.sleep(1.0)

                current_path = await cdp.evaluate("window.location.pathname")
                report["checks"]["redirect_to_visao_geral"] = current_path == "/visao-geral"
                assert current_path == "/visao-geral", f"Expected /visao-geral, got {current_path}"

                # 1. Avatar / Iniciais TT + Dropdown consolidado + Sidebar limpa + Badge IA
                shell_audit = await cdp.evaluate(
                    """(() => {
                        const profileBtn = document.querySelector('#ug-profile-menu-btn');
                        const avatarCircle = profileBtn?.querySelector('span')?.innerText?.trim();
                        const profileLabel = profileBtn?.innerText?.trim() || '';
                        const aside = document.querySelector('aside');
                        const asideText = aside?.innerText || '';
                        const footerCard = document.querySelector('#ug-sidebar-profile-card')?.innerText || '';
                        const mainText = document.querySelector('main')?.innerText || '';
                        return {
                            avatarCircle,
                            profileLabel,
                            hasDuplicateDashboardNav: asideText.includes('Dashboard Executivo'),
                            hasAiBadge12: asideText.includes('12/12'),
                            footerHasThemeOrLogout: Boolean(document.querySelector('#ug-sidebar-profile-card')?.parentElement?.querySelector('[aria-label*="Sair"], [aria-label*="Modo Claro"], [aria-label*="Modo Escuro"]')),
                            footerCard,
                            hasP0Banner: mainText.includes('Pendência de Segurança P0'),
                            hasRealisticAttentionScore: mainText.includes('Atenção') && mainText.includes('/100'),
                            hasSquadsPanel: mainText.includes('Operação Autônoma (12 Agentes)') && mainText.includes('Squad Receita') && mainText.includes('Squad Crescimento') && mainText.includes('Squad Operações'),
                        };
                    })()"""
                )
                for k, v in shell_audit.items():
                    report["checks"][k] = v
                assert shell_audit["avatarCircle"] == "TT", f"Expected TT, got {shell_audit['avatarCircle']}"
                assert not shell_audit["hasDuplicateDashboardNav"], "Sidebar still contains Dashboard Executivo"
                assert shell_audit["hasAiBadge12"], "Sidebar missing 12/12 AI badge"
                assert not shell_audit["footerHasThemeOrLogout"], "Sidebar footer still contains theme or logout"
                assert "Thiago Thomaz" in shell_audit["footerCard"] and "v2.13.0" in shell_audit["footerCard"], shell_audit["footerCard"]
                assert shell_audit["hasP0Banner"], "Missing P0 Banner"
                assert shell_audit["hasRealisticAttentionScore"], "Growth Score did not reflect Atenção"
                assert shell_audit["hasSquadsPanel"], "Missing 3 Squads panel"

                # 2. Tooltip do Growth Score ("O que falta para atingir 100/100")
                await cdp.evaluate("document.querySelector('#ug-growth-score-tooltip-btn')?.click()")
                await asyncio.sleep(0.25)
                tooltip_text = await cdp.evaluate("document.querySelector('[role=\"tooltip\"]')?.innerText || ''")
                report["checks"]["growth_score_tooltip_ok"] = "100/100" in tooltip_text
                assert report["checks"]["growth_score_tooltip_ok"], tooltip_text
                await cdp.evaluate("document.querySelector('#ug-growth-score-tooltip-btn')?.click()")
                await asyncio.sleep(0.15)

                shot_home = await cdp.screenshot(out_dir, "01_visao_geral_unificada_p0.png")
                report["screenshots"].append(str(shot_home))

                # 3. Dropdown do usuario contem Tema e Sair da Conta
                await cdp.evaluate("document.querySelector('#ug-profile-menu-btn')?.click()")
                await asyncio.sleep(0.25)
                dropdown_audit = await cdp.evaluate(
                    """(() => {
                        const dlg = document.querySelector('[aria-label="Menu de perfil e preferências"]');
                        const t = dlg?.innerText || '';
                        return {
                            hasTheme: t.includes('Tema Claro') || t.includes('Tema Escuro'),
                            hasLogout: t.includes('Sair da Conta'),
                        };
                    })()"""
                )
                report["checks"]["dropdown_has_theme_and_logout"] = dropdown_audit["hasTheme"] and dropdown_audit["hasLogout"]
                assert report["checks"]["dropdown_has_theme_and_logout"], dropdown_audit
                shot_dropdown = await cdp.screenshot(out_dir, "02_header_dropdown_consolidado.png")
                report["screenshots"].append(str(shot_dropdown))
                await cdp.evaluate("document.querySelector('#ug-profile-menu-btn')?.click()")
                await asyncio.sleep(0.2)

                # 4. Clicar em Squad Receita -> Drawer -> Pausar 1 agente (badge muda para 11/12) -> Executar Agora
                await cdp.evaluate("document.querySelector('button[aria-label=\"Gerenciar Squad Receita\"]')?.click()")
                drawer_open = await cdp.wait_for_text("[role='dialog']", "Squad Receita — 4 Especialistas", timeout_s=10.0)
                report["checks"]["squad_drawer_opened"] = drawer_open
                assert drawer_open
                await asyncio.sleep(0.35)

                await cdp.evaluate("document.querySelector('[role=\"dialog\"] button[role=\"switch\"]')?.click()")
                badge_11 = await cdp.wait_for_text("aside", "11/12", timeout_s=8.0)
                report["checks"]["ai_badge_updated_11_12"] = badge_11
                assert badge_11, "Expected 11/12 badge in sidebar after pausing 1 agent"

                await cdp.click_by_text("[role='dialog'] button", "Executar Agora")
                await asyncio.sleep(1.0)
                shot_squad = await cdp.screenshot(out_dir, "03_squad_drawer_visao_geral.png")
                report["screenshots"].append(str(shot_squad))

                # Reativar agente e fechar drawer
                await cdp.evaluate("document.querySelector('[role=\"dialog\"] button[role=\"switch\"]')?.click()")
                await cdp.wait_for_text("aside", "12/12", timeout_s=8.0)
                await cdp.evaluate("document.querySelector('[role=\"dialog\"] button[aria-label^=\"Fechar\"]')?.click()")
                await asyncio.sleep(0.3)

                # 5. Clicar "Executar" em Prioridades -> Modal de Execucao em Tempo Real
                exec_btn_clicked = await cdp.evaluate(
                    """(() => {
                        const sec = document.querySelector('section[aria-label="Prioridades"]');
                        if (!sec) return false;
                        const rows = Array.from(sec.querySelectorAll('button')).filter(b => b.innerText.trim() === 'Executar');
                        const target = rows[rows.length - 1] || rows[0];
                        if (!target) return false;
                        target.click();
                        return true;
                    })()"""
                )
                report["checks"]["priority_exec_clicked"] = exec_btn_clicked
                assert exec_btn_clicked, "No Executar button found inside Prioridades"
                modal_done = await cdp.wait_for_text("[role='dialog']", "Execução concluída", timeout_s=12.0)
                report["checks"]["priority_exec_modal_done"] = modal_done
                assert modal_done, "Priority Execution Modal did not complete"
                shot_exec = await cdp.screenshot(out_dir, "04_priority_execution_modal.png")
                report["screenshots"].append(str(shot_exec))
                await cdp.click_by_text("[role='dialog'] button", "Concluir")
                await asyncio.sleep(0.3)

                # 6. Banner P0 -> Abrir Modal rapido de senha -> Salvar -> Banner some + Score sobe
                score_before_p0 = await cdp.evaluate(
                    """(() => {
                        const m = (document.querySelector('main')?.innerText || '').match(/Growth Score[\\s\\S]{0,120}?(\\d+)\\/100/);
                        return m ? Number(m[1]) : 0;
                    })()"""
                )
                await cdp.click_by_text("main button", "Atualizar senha")
                pwd_modal_ok = await cdp.wait_for_text("[role='dialog']", "Atualizar Senha", timeout_s=8.0)
                assert pwd_modal_ok
                await cdp.set_input_value("#ug-modal-cur-pwd", initial_pwd)
                await cdp.set_input_value("#ug-modal-new-pwd", new_pwd)
                await cdp.set_input_value("#ug-modal-confirm-pwd", new_pwd)
                await cdp.click_by_text("[role='dialog'] button[type='submit']", "Salvar")
                post_p0 = {"bannerStillVisible": True, "scoreAfter": 0}
                for _ in range(20):
                    await asyncio.sleep(0.4)
                    post_p0 = await cdp.evaluate(
                        """(() => {
                            const t = document.querySelector('main')?.innerText || '';
                            const m = t.match(/Growth Score[\\s\\S]{0,120}?(\\d+)\\/100/);
                            return {
                                bannerStillVisible: t.includes('Pendência de Segurança P0'),
                                scoreAfter: m ? Number(m[1]) : 0,
                            };
                        })()"""
                    )
                    if not post_p0["bannerStillVisible"] and post_p0["scoreAfter"] > score_before_p0:
                        break
                report["checks"]["p0_banner_dismissed_after_save"] = not post_p0["bannerStillVisible"]
                report["checks"]["growth_score_restored_pts"] = post_p0["scoreAfter"] > score_before_p0
                assert not post_p0["bannerStillVisible"], "P0 banner still visible after password update"
                assert post_p0["scoreAfter"] > score_before_p0, (score_before_p0, post_p0["scoreAfter"])

                shot_after_p0 = await cdp.screenshot(out_dir, "05_visao_geral_pos_p0_resolvido.png")
                report["screenshots"].append(str(shot_after_p0))

                # 7. Rodape da sidebar clicavel -> Configuracoes (/configuracoes)
                await cdp.evaluate("document.querySelector('#ug-sidebar-profile-card')?.click()")
                cfg_ok = await cdp.wait_for_text("main", "Workspace & Empresa", timeout_s=10.0)
                report["checks"]["sidebar_footer_navigates_settings"] = cfg_ok
                assert cfg_ok, "Sidebar profile card did not open Configuracoes"

                # Retornar para Visao geral e testar Viewports + Tema Claro
                await cdp.send("Page.navigate", {"url": f"{base_url}/visao-geral"})
                await cdp.wait_for_text("main", "Operação Autônoma (12 Agentes)", timeout_s=15.0)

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
                    assert int(ov) == 0, f"Viewport {vp_name} overflow={ov}px"
                    if vp_name == "mobile_390":
                        shot_mob = await cdp.screenshot(out_dir, "06_visao_geral_mobile_390.png")
                        report["screenshots"].append(str(shot_mob))

                await cdp.set_viewport(1440, 900, False)
                await asyncio.sleep(0.25)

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

    report_path = out_dir / "v2130_cdp_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8096")
    parser.add_argument("--chrome", default=DEFAULT_CHROME)
    parser.add_argument("--out-dir", default="logs/v2130_cdp_e2e")
    parser.add_argument("--with-local-server", action="store_true")
    args = parser.parse_args()

    server_proc: subprocess.Popen[bytes] | None = None
    tmp_db_dir = ""
    try:
        if args.with_local_server:
            tmp_db_dir = tempfile.mkdtemp(prefix="ugos_v2130_srv_")
            db_url = f"sqlite:///{(Path(tmp_db_dir) / 'e2e_v2130.db').as_posix()}"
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
