"""Testes automatizados da refatoração UX, Auth, Wizard, /configuracoes e Isolamento Multi-Tenant (v2.11.0)."""

from __future__ import annotations

import csv
import io
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.mkdtemp(prefix="ugos_ux_v2110_")) / "ux_v2110.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.as_posix()}")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "3000")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models.entities import AuditLog, User

RUN_SUFFIX = uuid.uuid4().hex[:6]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, tag: str) -> tuple[str, int, str]:
    email = f"{tag}.{RUN_SUFFIX}@projetosunion.cloud"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "QaUx2110#Strong!Pass",
            "full_name": f"Diretor {tag}",
            "company_name": f"Empresa {tag} {RUN_SUFFIX}",
            "lgpd_consent": True,
        },
    )
    assert resp.status_code in (200, 201), resp.text
    data = resp.json()
    return data["access_token"], int(data["tenant"]["id"]), email


def test_01_forgot_password_anti_enumeration_and_audit(client: TestClient):
    """Garante resposta idêntica anti-enumeração e registro auditável apenas para usuários existentes."""
    _, tid, real_email = _register(client, "forgot")
    fake_email = f"naoexiste.{RUN_SUFFIX}@projetosunion.cloud"

    r_real = client.post("/api/v1/auth/forgot-password", json={"email": real_email})
    r_fake = client.post("/api/v1/auth/forgot-password", json={"email": fake_email})

    assert r_real.status_code == 200
    assert r_fake.status_code == 200
    assert r_real.json()["ok"] is True
    assert r_real.json()["message"] == r_fake.json()["message"]

    with SessionLocal() as db:
        logs = (
            db.query(AuditLog)
            .filter(
                AuditLog.tenant_id == tid,
                AuditLog.action == "PASSWORD_RESET_REQUESTED",
                AuditLog.actor == real_email,
            )
            .all()
        )
        assert len(logs) >= 1
        fake_logs = db.query(AuditLog).filter(AuditLog.actor == fake_email).all()
        assert len(fake_logs) == 0


def test_02_me_safe_fallbacks_and_wizard_settings_persistence(client: TestClient):
    """Confirma fallbacks seguros em /auth/me e persistência do Wizard 3 passos via /tenants/current."""
    tok, tid, _ = _register(client, "wizard")

    me_initial = client.get("/api/v1/auth/me", headers=_h(tok))
    assert me_initial.status_code == 200, me_initial.text
    at = me_initial.json()["active_tenant"]
    assert at["id"] == tid
    assert at["timezone"] == "America/Sao_Paulo"
    assert isinstance(at["data_retention_days"], int)
    assert at["enabled_modules"] == {"crm": True, "seo": True, "editorial": True}
    assert at["cost_preset"] in ("ECONOMIC_FREE", "BALANCED", "HIGH_PERFORMANCE")
    assert isinstance(at["agent_settings"], dict)
    assert "AGENT_01_CEO" in at["agent_settings"]

    # Salva dados parciais (como Passo 1 + Passo 3 do Wizard) sem quebrar campos opcionais
    up1 = client.put(
        "/api/v1/tenants/current",
        headers=_h(tok),
        json={
            "domain": "https://empresa-wizard.com.br",
            "niche": "Serviços B2B",
            "timezone": "America/Manaus",
            "lgpd_dpo_email": f"dpo.{RUN_SUFFIX}@projetosunion.cloud",
            "data_retention_days": 730,
            "enabled_modules": {"crm": True, "seo": True, "editorial": False},
            "onboarding_step": 3,
            "onboarding_state": {"primary_objective": "Gerar Leads", "quick_wizard_completed": True},
        },
    )
    assert up1.status_code == 200, up1.text

    # Segundo update parcial de onboarding_state deve fazer merge sem apagar chaves anteriores
    up2 = client.put(
        "/api/v1/tenants/current",
        headers=_h(tok),
        json={"onboarding_state": {"last_reviewed_tab": "workspace"}},
    )
    assert up2.status_code == 200, up2.text

    me_after = client.get("/api/v1/auth/me", headers=_h(tok)).json()["active_tenant"]
    assert me_after["domain"] == "https://empresa-wizard.com.br"
    assert me_after["timezone"] == "America/Manaus"
    assert me_after["lgpd_dpo_email"] == f"dpo.{RUN_SUFFIX}@projetosunion.cloud"
    assert me_after["data_retention_days"] == 730
    assert me_after["enabled_modules"] == {"crm": True, "seo": True, "editorial": False}
    assert me_after["onboarding_state"]["primary_objective"] == "Gerar Leads"
    assert me_after["onboarding_state"]["quick_wizard_completed"] is True
    assert me_after["onboarding_state"]["last_reviewed_tab"] == "workspace"


def test_03_agent_config_persistence_and_autonomy_preservation(client: TestClient):
    """Valida PATCH /agents/{id}/config, parâmetros técnicos avançados e preservação ao salvar /tenants/current."""
    tok, _, _ = _register(client, "agentscfg")

    p_res = client.patch(
        "/api/v1/agents/AGENT_01_CEO/config",
        headers=_h(tok),
        json={
            "enabled": True,
            "autonomy_mode": "AUTO",
            "temperature": 0.35,
            "top_p": 0.85,
            "cron_interval_seconds": 1800,
            "max_retries": 4,
        },
    )
    assert p_res.status_code == 200, p_res.text
    assert p_res.json()["settings"]["temperature"] == pytest.approx(0.35)
    assert p_res.json()["settings"]["autonomy_mode"] == "AUTO"

    pause_res = client.patch(
        "/api/v1/agents/AGENT_03_SEO/config",
        headers=_h(tok),
        json={"enabled": False, "autonomy_mode": "PAUSED"},
    )
    assert pause_res.status_code == 200, pause_res.text
    assert pause_res.json()["settings"]["enabled"] is False
    assert pause_res.json()["settings"]["autonomy_mode"] == "PAUSED"

    # Salvar agent_autonomy em /tenants/current não deve apagar _agent_settings técnicos
    t_res = client.put(
        "/api/v1/tenants/current",
        headers=_h(tok),
        json={"agent_autonomy": {"AGENT_02_CMO": 3}},
    )
    assert t_res.status_code == 200, t_res.text

    ag_list = client.get("/api/v1/agents", headers=_h(tok))
    assert ag_list.status_code == 200, ag_list.text
    agents_payload = ag_list.json().get("agents", [])
    by_id = {(a.get("agent_id") or a.get("id")): a for a in agents_payload}
    assert by_id["AGENT_01_CEO"]["autonomy_mode"] == "AUTO"
    assert by_id["AGENT_01_CEO"]["advanced_settings"]["temperature"] == pytest.approx(0.35)
    assert by_id["AGENT_01_CEO"]["advanced_settings"]["cron_interval_seconds"] == 1800
    assert by_id["AGENT_03_SEO"]["enabled"] is False
    assert by_id["AGENT_03_SEO"]["autonomy_mode"] == "PAUSED"

    missing = client.patch(
        "/api/v1/agents/AGENT_DOES_NOT_EXIST/config",
        headers=_h(tok),
        json={"enabled": True},
    )
    assert missing.status_code == 404


def test_04_team_management_rbac_plan_limit_and_cross_tenant_isolation(client: TestClient):
    """Valida convite de equipe, limite de usuários do plano FREE, bloqueio de leitura e isolamento cross-tenant."""
    tok_a, tid_a, email_a = _register(client, "teama")
    tok_b, tid_b, _ = _register(client, "teamb")
    assert tid_a != tid_b

    list_a = client.get("/api/v1/team/users", headers=_h(tok_a))
    assert list_a.status_code == 200, list_a.text
    body_a = list_a.json()
    assert body_a["tenant_id"] == tid_a
    assert len(body_a["members"]) == 1
    assert "hashed_password" not in body_a["members"][0]

    # Define plano FREE explicitamente (limite = 2 usuários) para testar controle de capacidade
    set_free = client.put(
        "/api/v1/tenants/current",
        headers=_h(tok_a),
        json={"plan_tier": "FREE"},
    )
    assert set_free.status_code == 200, set_free.text

    # Plano FREE permite até 2 usuários: convida 1o colaborador (2o usuário do tenant A)
    inv_email = f"operador.{RUN_SUFFIX}@projetosunion.cloud"
    inv1 = client.post(
        "/api/v1/team/invite",
        headers=_h(tok_a),
        json={"email": inv_email, "full_name": "Operador Comercial", "role": "manager"},
    )
    assert inv1.status_code == 201, inv1.text
    member_id = inv1.json()["member"]["id"]

    # 3o usuário no plano FREE deve respeitar entitlement (402 Payment Required)
    inv2 = client.post(
        "/api/v1/team/invite",
        headers=_h(tok_a),
        json={"email": f"extra.{RUN_SUFFIX}@projetosunion.cloud", "full_name": "Extra", "role": "viewer"},
    )
    assert inv2.status_code == 402, inv2.text

    # Rebaixamento do owner deve ser recusado
    owner_id = body_a["members"][0]["id"]
    own_patch = client.patch(
        f"/api/v1/team/users/{owner_id}",
        headers=_h(tok_a),
        json={"role": "viewer"},
    )
    assert own_patch.status_code == 400

    # Cross-tenant: Admin do Tenant B não pode listar nem alterar membros do Tenant A
    cross_patch = client.patch(
        f"/api/v1/team/users/{member_id}",
        headers=_h(tok_b),
        json={"is_active": False},
    )
    assert cross_patch.status_code == 404
    members_b = [m["email"] for m in client.get("/api/v1/team/users", headers=_h(tok_b)).json()["members"]]
    assert email_a not in members_b
    assert inv_email not in members_b

    # Altera colaborador do Tenant A para viewer e verifica bloqueio RBAC nas rotas administrativas
    with SessionLocal() as db:
        u_inv = db.query(User).filter(User.id == member_id, User.tenant_id == tid_a).first()
        assert u_inv is not None
        u_inv.hashed_password = hash_password("Viewer#2110Pass!Strong")
        u_inv.preferences_json = "{}"
        db.commit()

    up_role = client.patch(
        f"/api/v1/team/users/{member_id}",
        headers=_h(tok_a),
        json={"role": "viewer"},
    )
    assert up_role.status_code == 200
    assert up_role.json()["role"] == "viewer"

    tok_viewer = client.post(
        "/api/v1/auth/login",
        json={"email": inv_email, "password": "Viewer#2110Pass!Strong"},
    ).json()["access_token"]

    assert client.get("/api/v1/team/users", headers=_h(tok_viewer)).status_code == 403
    assert client.get("/api/v1/audit-logs/export", headers=_h(tok_viewer)).status_code == 403


def test_05_audit_logs_csv_export_formula_safety_and_isolation(client: TestClient):
    """Confirma exportação CSV com BOM UTF-8, sanitização contra fórmulas e isolamento estrito entre tenants."""
    tok_a, tid_a, email_a = _register(client, "csva")
    tok_b, _, email_b = _register(client, "csvb")

    with SessionLocal() as db:
        db.add(
            AuditLog(
                tenant_id=tid_a,
                actor="=cmd|' /C calc'!A0",
                action="+SENSITIVE_TEST",
                resource_type="test_formula",
                resource_id="@123",
                ip_address="127.0.0.1",
            )
        )
        db.commit()

    res_a = client.get("/api/v1/audit-logs/export", headers=_h(tok_a))
    assert res_a.status_code == 200, res_a.text
    assert "text/csv" in res_a.headers.get("content-type", "")
    raw_csv = res_a.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(raw_csv)))
    assert rows[0] == ["ID", "Data_UTC", "Ator", "Acao", "Recurso", "Recurso_ID", "IP"]
    actors = [r[2] for r in rows[1:]]
    assert "'=cmd|' /C calc'!A0" in actors
    assert email_b not in raw_csv

    res_b = client.get("/api/v1/audit-logs/export", headers=_h(tok_b))
    assert res_b.status_code == 200
    assert email_a not in res_b.content.decode("utf-8-sig")


def test_06_ai_cost_presets_preserve_guardrails(client: TestClient):
    """Assegura que os presets Econômico, Equilibrado e Alta Performance preservam FREE_ONLY vs OWNER_APPROVED."""
    tok, _, _ = _register(client, "presets")

    for preset, expected_policy in (
        ("ECONOMIC_FREE", "FREE_ONLY"),
        ("BALANCED", "FREE_ONLY"),
        ("HIGH_PERFORMANCE", "OWNER_APPROVED"),
    ):
        r = client.put(
            "/api/v1/tenants/current",
            headers=_h(tok),
            json={"cost_preset": preset},
        )
        assert r.status_code == 200, r.text
        hub = client.get("/api/v1/ai-engines/config", headers=_h(tok)).json()["configuration"]
        assert hub["cost_preset"] == preset
        assert hub["cost_policy_mode"] == expected_policy


def test_07_configuracoes_static_route_served(client: TestClient):
    """Confirma que a rota /configuracoes responde 200 servindo configuracoes.html quando o export existe."""
    out_cfg = BACKEND_DIR.parent / "frontend" / "out" / "configuracoes.html"
    if out_cfg.exists():
        resp = client.get("/configuracoes")
        assert resp.status_code == 200
        assert "UNION GROWTH OS" in resp.text


def test_08_dashboard_static_route_served(client: TestClient):
    """Confirma que rotas unificadas /visao-geral, /dashboard-executivo e /dashboard respondem 200 quando export existe."""
    for path in ("/visao-geral", "/dashboard-executivo", "/dashboard"):
        fname = path.strip("/") + ".html"
        out_file = BACKEND_DIR.parent / "frontend" / "out" / fname
        if out_file.exists():
            resp = client.get(path)
            assert resp.status_code == 200
            assert "UNION GROWTH OS" in resp.text


def test_09_growth_score_p0_penalty_and_agents_executions_today(client: TestClient):
    """Confirma desconto no Growth Score quando há Pendência P0 ativa e presença de executions_today em /agents."""
    tok, tid, email = _register(client, "gsp0")
    cc_before = client.get("/api/v1/growth-os/command-center", headers=_h(tok))
    assert cc_before.status_code == 200
    gs_before = cc_before.json()["growth_score"]

    # Ativa flag P0 no usuário do tenant e confirma desconto proporcional de -10 pontos
    with SessionLocal() as db:
        u = db.query(User).filter(User.tenant_id == tid, User.email == email).first()
        assert u is not None
        prefs = json.loads(u.preferences_json or "{}")
        prefs["must_change_password"] = True
        prefs["enforce_password_change_block"] = False
        u.preferences_json = json.dumps(prefs)
        db.commit()

    cc_p0_res = client.get("/api/v1/growth-os/command-center", headers=_h(tok))
    assert cc_p0_res.status_code == 200, cc_p0_res.text
    cc_p0 = cc_p0_res.json()["growth_score"]
    assert cc_p0["score"] <= gs_before["score"] - 10
    assert any(p.get("code") == "P0_SECURITY" for p in cc_p0.get("penalties", []))
    assert cc_p0.get("status_label") in ("Atenção", "Crítico")
    assert len(cc_p0.get("missing_to_100", [])) > 0

    ag_res = client.get("/api/v1/agents", headers=_h(tok))
    assert ag_res.status_code == 200
    agents = ag_res.json()["agents"]
    assert len(agents) == 12
    assert all("executions_today" in ag for ag in agents)



