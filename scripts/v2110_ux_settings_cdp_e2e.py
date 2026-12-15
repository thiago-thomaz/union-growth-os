"""
UNION GROWTH OS v2.11.0 — Chrome CDP End-to-End Acceptance Suite
Valida os 4 pilares da refatoração UX, QA & Configurações Unificadas:
1. Login/Cadastro multi-tenant sem FOUC, sem repetições de título/jargões, 3 cards,
   toggle de senha, modal Esqueci minha senha, indicador de força e aceite LGPD.
2. Wizard rápido de Onboarding em 3 passos (autoexibido no primeiro acesso) + badge Produção/Simulação.
3. Área /configuracoes consolidada em 4 abas + Progressive Disclosure + modal/drawer de agentes.
4. Empty States, Light & Dark, zero erros de console/rede e responsividade desktop + mobile (390x844 & 360x800).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any

import httpx
import websockets

from v2100_evolution_whatsapp_cdp_e2e import CDPClient, DEFAULT_CHROME, _get_ws_url


async def run_e2e(base_url: str, chrome_path: str, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cdp_port = 9367
    tmp_profile = tempfile.mkdtemp(prefix="ugos_v2110_cdp_")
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
        qa_email = f"qa.v2110.{qa_suffix}@projetosunion.cloud"
        qa_password = f"QaV2110#{qa_suffix}!Strong"
        qa_company = f"Union UX {qa_suffix} Ltda"

        ws_url = await _get_ws_url(cdp_port)
        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            try:
                await cdp.send("Page.enable")
                await cdp.send("Runtime.enable")
                await cdp.send("Console.enable")
                await cdp.send("Network.enable")
                await cdp.set_viewport(1440, 900, False)

                # 1. Login screen check (anti-FOUC, hierarchy, jargon-free, 3 cards, password eye, forgot modal)
                await cdp.send("Page.navigate", {"url": f"{base_url}/"})
                await cdp.wait_for_text("body", "Central Executiva para Escalar Receita", timeout_s=15.0)
                for _ in range(30):
                    hydrated = await cdp.evaluate(
                        "Boolean(document.querySelector('#ug-email') && Object.keys(document.querySelector('#ug-email')).some(k => k.startsWith('__react')))"
                    )
                    if hydrated:
                        break
                    await asyncio.sleep(0.25)

                login_audit = await cdp.evaluate(
                    """(() => {
                        const txt = document.body.innerText || '';
                        const titleMatches = (txt.match(/UNION GROWTH OS/g) || []).length;
                        const hasJargon = /nativas em Python|trava gratuita|sem dados fict/i.test(txt);
                        const has3Cards =
                            txt.includes('Receita & Pipeline') &&
                            txt.includes('Marketing & SEO Inteligente') &&
                            txt.includes('Agentes Autônomos & Governança');
                        const hasMicrocopy = txt.includes('Ambiente multi-tenant isolado com criptografia ponta a ponta.');
                        return { titleMatches, hasJargon, has3Cards, hasMicrocopy };
                    })()"""
                )
                report["checks"]["login_single_brand_header"] = login_audit["titleMatches"] == 1
                report["checks"]["login_no_tech_jargon"] = not login_audit["hasJargon"]
                report["checks"]["login_three_cards"] = bool(login_audit["has3Cards"])
                report["checks"]["login_microcopy_ok"] = bool(login_audit["hasMicrocopy"])
                assert login_audit["titleMatches"] == 1, f"Unexpected title repetitions: {login_audit}"
                assert not login_audit["hasJargon"], f"Unexpected technical jargon: {login_audit}"
                assert login_audit["has3Cards"] and login_audit["hasMicrocopy"]

                # Password visibility toggle
                pwd_type_before = await cdp.evaluate("document.querySelector('#ug-password')?.type")
                await cdp.click_by_text("button[aria-label='Visualizar senha']", "")
                await asyncio.sleep(0.15)
                pwd_type_after = await cdp.evaluate("document.querySelector('#ug-password')?.type")
                report["checks"]["password_eye_toggle"] = pwd_type_before == "password" and pwd_type_after == "text"
                assert report["checks"]["password_eye_toggle"]
                await cdp.click_by_text("button[aria-label='Ocultar senha']", "")

                # Esqueci minha senha modal
                await cdp.click_by_text("button", "Esqueci minha senha")
                modal_ok = await cdp.wait_for_text("body", "Recuperar Senha de Acesso", timeout_s=6.0)
                assert modal_ok
                await cdp.set_input_value("#ug-forgot-email", f"reset.{qa_suffix}@projetosunion.cloud")
                await cdp.click_by_text("form button[type='submit']", "Solicitar Redefinição")
                forgot_sent = await cdp.wait_for_text("body", "solicitação foi registrada", timeout_s=8.0)
                report["checks"]["forgot_password_modal"] = forgot_sent
                assert forgot_sent
                await cdp.click_by_text("button", "Fechar")
                await asyncio.sleep(0.2)

                # Theme switch + anti-FOUC persistence on reload
                await cdp.click_by_text("button", "Modo Claro")
                await asyncio.sleep(0.2)
                is_light_1 = await cdp.evaluate("document.documentElement.classList.contains('light')")
                assert is_light_1
                await cdp.send("Page.reload", {})
                await cdp.wait_for_text("body", "Central Executiva para Escalar Receita", timeout_s=15.0)
                for _ in range(30):
                    hydrated = await cdp.evaluate(
                        "Boolean(document.querySelector('#ug-email') && Object.keys(document.querySelector('#ug-email')).some(k => k.startsWith('__react')))"
                    )
                    if hydrated:
                        break
                    await asyncio.sleep(0.2)
                await asyncio.sleep(0.15)
                is_light_reloaded = await cdp.evaluate("document.documentElement.classList.contains('light')")
                report["checks"]["theme_persists_no_fouc"] = bool(is_light_reloaded)
                assert is_light_reloaded
                report["screenshots"].append(await cdp.screenshot(out_dir, "01_login_light.png"))
                await cdp.click_by_text("button", "Modo Escuro")
                await asyncio.sleep(0.2)
                report["screenshots"].append(await cdp.screenshot(out_dir, "02_login_dark.png"))

                # 2. Switch to Register Tab + Strength Bar + LGPD Checkbox -> Register new tenant
                await cdp.click_by_text("button", "Nova Empresa (Multi-Tenant)")
                await cdp.wait_for_text("body", "Nome da Empresa", timeout_s=5.0)
                await cdp.set_input_value("#ug-company", qa_company)
                await cdp.set_input_value("#ug-fullname", "Thiago QA v2110")
                await cdp.set_input_value("#ug-email", qa_email)
                await cdp.set_input_value("#ug-password", qa_password)
                strength_ok = await cdp.wait_for_text("body", "Força:", timeout_s=4.0)
                report["checks"]["password_strength_bar"] = strength_ok
                assert strength_ok
                await cdp.evaluate("document.querySelector('#ug-register-lgpd')?.click()")
                await asyncio.sleep(0.1)
                await cdp.evaluate("document.querySelector('form button[type=\"submit\"]')?.click()")

                # 3. Verify Home + Quick 3-Step Onboarding Wizard + Environment Badge
                wiz_opened = await cdp.wait_for_text("main", "Perfil do Negócio", timeout_s=20.0)
                report["checks"]["quick_wizard_auto_opened"] = wiz_opened
                assert wiz_opened, "QuickOnboardingWizard did not auto-open for newly registered tenant"
                env_badge_txt = str(await cdp.evaluate("document.querySelector('#ug-env-mode-badge')?.innerText || ''"))
                report["checks"]["env_mode_badge"] = ("Modo Produção" in env_badge_txt) or ("Modo Simulação" in env_badge_txt)
                assert report["checks"]["env_mode_badge"], f"Badge missing: {env_badge_txt}"
                report["screenshots"].append(await cdp.screenshot(out_dir, "03_home_wizard_step1.png"))

                # Step 1 -> Step 2 -> Step 3 -> Complete
                await cdp.set_input_value("#ug-qw-domain", f"https://qa-{qa_suffix}.com.br")
                await cdp.set_input_value("#ug-qw-niche", "Engenharia e Consultoria B2B")
                await cdp.click_by_text("button", "Continuar para Motor de IA")
                step2_ok = await cdp.wait_for_text("main", "Motor de IA & Custos", timeout_s=6.0)
                assert step2_ok
                await cdp.click_by_text("button", "Equilibrado")
                await cdp.click_by_text("button", "Continuar para Módulos")
                step3_ok = await cdp.wait_for_text("main", "Ativação de Módulos", timeout_s=6.0)
                assert step3_ok
                await cdp.click_by_text("button", "Acessar Central Executiva")
                await asyncio.sleep(1.0)
                main_after_wiz = str(await cdp.evaluate("document.querySelector('main')?.innerText || ''"))
                report["checks"]["wizard_completed_home_visible"] = (
                    "Visão geral" in main_after_wiz and "Passo 3 de 3" not in main_after_wiz
                )
                assert report["checks"]["wizard_completed_home_visible"]
                report["screenshots"].append(await cdp.screenshot(out_dir, "04_home_executive_clean.png"))

                # 4. Direct navigation to /configuracoes & inspect all 4 tabs
                await cdp.send("Page.navigate", {"url": f"{base_url}/configuracoes"})
                settings_ok = await cdp.wait_for_text("main", "Workspace & Empresa", timeout_s=15.0)
                report["checks"]["configuracoes_route_loaded"] = settings_ok
                assert settings_ok, "/configuracoes route failed to load"
                report["screenshots"].append(await cdp.screenshot(out_dir, "05_settings_workspace.png"))

                await cdp.click_by_text("[role='tablist'] button", "Motores de IA & Integrações")
                tab2_ok = await cdp.wait_for_text("main", "Preset Global de Custos", timeout_s=6.0)
                assert tab2_ok
                await cdp.click_by_text("button", "Testar Conexão")
                await asyncio.sleep(0.5)
                report["checks"]["settings_ai_integrations_tab"] = True
                report["screenshots"].append(await cdp.screenshot(out_dir, "06_settings_ai_integrations.png"))

                await cdp.click_by_text("[role='tablist'] button", "Agentes & Automações")
                tab3_ok = await cdp.wait_for_text("main", "Gestão Simplificada dos", timeout_s=6.0)
                assert tab3_ok
                ceo_visible = await cdp.wait_for_text("main", "AI CEO (Estratégia)", timeout_s=6.0)
                assert ceo_visible, "Agent friendly names missing in Agentes & Automações"
                await cdp.click_by_text("button", "Avançado")
                adv_modal_ok = await cdp.wait_for_text("[role='dialog']", "AI CEO (Estratégia)", timeout_s=5.0)
                report["checks"]["settings_agents_advanced_modal"] = adv_modal_ok
                assert adv_modal_ok
                await cdp.click_by_text("[role='dialog'] button[aria-label^='Fechar']", "")
                await asyncio.sleep(0.25)
                dialog_closed = not await cdp.evaluate("Boolean(document.querySelector('[role=\"dialog\"]'))")
                assert dialog_closed, "Advanced modal did not close"
                report["screenshots"].append(await cdp.screenshot(out_dir, "07_settings_agents.png"))

                await cdp.click_by_text("[role='tablist'] button", "Equipe & Segurança")
                tab4_ok = await cdp.wait_for_text("main", "Equipe & Permissões por Empresa", timeout_s=8.0)
                assert tab4_ok
                await cdp.set_input_value("#ug-invite-name", "Mariana Operadora QA")
                await cdp.set_input_value("#ug-invite-email", f"mariana.{qa_suffix}@projetosunion.cloud")
                await cdp.click_by_text("form button[type='submit']", "Convidar")
                invited_ok = await cdp.wait_for_text("main", "Mariana Operadora QA", timeout_s=8.0)
                report["checks"]["settings_team_invite_ok"] = invited_ok
                assert invited_ok
                report["checks"]["settings_team_security_tab"] = True
                report["screenshots"].append(await cdp.screenshot(out_dir, "08_settings_team_security.png"))

                # 5. SEO Empty State validation
                await cdp.click_by_text("aside button", "Marketing")
                await asyncio.sleep(0.25)
                await cdp.click_by_text("aside button", "SEO & Artigos")
                seo_empty_ok = await cdp.wait_for_text("main", "Nenhuma auditoria de SEO realizada", timeout_s=8.0)
                report["checks"]["seo_empty_state_ok"] = seo_empty_ok
                assert seo_empty_ok

                # 6. Responsive horizontal overflow checks across all required viewports
                for label, w, h, mob in (
                    ("desktop_1440", 1440, 900, False),
                    ("desktop_1366", 1366, 768, False),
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
                    if label == "mobile_390":
                        report["screenshots"].append(await cdp.screenshot(out_dir, "09_mobile_390x844.png"))

                # Filter out intentional negative test 4xx if any (none in happy-path E2E)
                unexpected_http = [x for x in cdp.network_4xx_5xx if "/api/v1/" in x["url"]]
                report["console_errors"] = cdp.console_errors
                report["exceptions"] = cdp.exceptions
                report["unexpected_http_errors"] = unexpected_http
                report["network_failed"] = cdp.network_failed
                report["url_token_leaks"] = cdp.url_token_leaks

                assert not cdp.console_errors, f"Console errors: {cdp.console_errors}"
                assert not cdp.exceptions, f"JS exceptions: {cdp.exceptions}"
                assert not unexpected_http, f"Unexpected HTTP errors: {unexpected_http}"
                assert not cdp.url_token_leaks, f"Token leaks in URL: {cdp.url_token_leaks}"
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
    parser = argparse.ArgumentParser(description="UNION GROWTH OS v2.11.0 Chrome CDP E2E")
    parser.add_argument("--base-url", default="http://127.0.0.1:8095")
    parser.add_argument("--chrome", default=DEFAULT_CHROME)
    parser.add_argument("--out-dir", default="logs/v2110_cdp_e2e")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    rep = asyncio.run(run_e2e(args.base_url.rstrip("/"), args.chrome, out_dir))
    report_path = out_dir / "v2110_cdp_report.json"
    report_path.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
