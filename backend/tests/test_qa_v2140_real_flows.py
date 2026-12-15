"""Testes automatizados QA v2.14.0: Funcionamento real, filtros backend, Configuração Fácil e Growth Score 100/100."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.mkdtemp(prefix="ugos_qa_v2140_")) / "qa_v2140.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.as_posix()}")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "3000")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal
from app.main import app
from app.models.entities import (
    AuditLog,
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
            "password": "QaV2140#Strong!Pass",
            "full_name": f"Diretor {tag}",
            "company_name": f"Empresa {tag} {RUN_SUFFIX}",
            "lgpd_consent": True,
        },
    )
    assert resp.status_code in (200, 201), resp.text
    data = resp.json()
    return data["access_token"], int(data["tenant"]["id"]), email


def test_01_data_mode_production_vs_simulation_and_period_recalculation(client: TestClient):
    """Garante recálculo real de Receita e Pipeline no backend por período (7D/ALL) e modo (PRODUCTION/SIMULATION)."""
    tok_a, tid_a, email_a = _register(client, "fmodea")
    tok_b, _, _ = _register(client, "fmodeb")

    now = datetime.now(timezone.utc)
    recent_str = (now - timedelta(days=2)).strftime("%Y-%m-%d")
    old_str = (now - timedelta(days=20)).strftime("%Y-%m-%d")

    assert client.post(
        "/api/v1/finance/records",
        headers=_h(tok_a),
        json={
            "period_date": recent_str,
            "record_type": "REVENUE",
            "category": "Contrato",
            "channel": "Direct",
            "amount": 10000.0,
            "data_origin": "REAL",
            "description": "Receita recente 7d",
        },
    ).status_code == 201
    assert client.post(
        "/api/v1/finance/records",
        headers=_h(tok_a),
        json={
            "period_date": old_str,
            "record_type": "REVENUE",
            "category": "Contrato",
            "channel": "Direct",
            "amount": 25000.0,
            "data_origin": "REAL",
            "description": "Receita 20d atrás",
        },
    ).status_code == 201
    assert client.post(
        "/api/v1/finance/records",
        headers=_h(tok_a),
        json={
            "period_date": recent_str,
            "record_type": "REVENUE",
            "category": "Simulacao",
            "channel": "Sandbox",
            "amount": 99999.0,
            "data_origin": "SIMULATION",
            "description": "Receita simulada",
        },
    ).status_code == 201

    with SessionLocal() as db:
        lead_real = CRMLead(
            tenant_id=tid_a,
            full_name="Lead Real Recente",
            email=f"real.{RUN_SUFFIX}@cliente.com.br",
            pipeline_stage="PROPOSAL",
            qualification_status="QUALIFIED",
            lead_score=85,
            data_origin="REAL",
            consent_lgpd=True,
        )
        lead_sim = CRMLead(
            tenant_id=tid_a,
            full_name="Lead Simulado Sandbox",
            email=f"sim.{RUN_SUFFIX}@cliente.com.br",
            pipeline_stage="NEW_LEAD",
            qualification_status="NEW",
            lead_score=50,
            data_origin="SIMULATION",
            consent_lgpd=True,
        )
        db.add_all([lead_real, lead_sim])
        db.flush()
        db.add_all([
            CRMDeal(
                tenant_id=tid_a,
                lead_id=lead_real.id,
                title="Deal Real 5k",
                stage="PROPOSAL",
                value=5000.0,
                probability_pct=50.0,
                status="OPEN",
                data_origin="REAL",
            ),
            CRMDeal(
                tenant_id=tid_a,
                lead_id=lead_sim.id,
                title="Deal Simulado 77k",
                stage="PROPOSAL",
                value=77000.0,
                probability_pct=50.0,
                status="OPEN",
                data_origin="SIMULATION",
            ),
            AuditLog(
                tenant_id=tid_a,
                actor=email_a,
                action="PILOT_7D_SIMULATION_RUN",
                resource_type="sandbox",
                resource_id="sim-1",
                ip_address="127.0.0.1",
            ),
        ])
        db.commit()

    fin_all = client.get("/api/v1/finance/overview?period=ALL&data_mode=PRODUCTION", headers=_h(tok_a)).json()
    fin_7d = client.get("/api/v1/finance/overview?period=7D&data_mode=PRODUCTION", headers=_h(tok_a)).json()
    fin_sim = client.get("/api/v1/finance/overview?period=ALL&data_mode=SIMULATION", headers=_h(tok_a)).json()

    assert fin_all["kpis"]["real_revenue"] == pytest.approx(35000.0)
    assert fin_7d["kpis"]["real_revenue"] == pytest.approx(10000.0)
    assert fin_sim["kpis"]["real_revenue"] == pytest.approx(99999.0)
    assert all(r["data_origin"] == "SIMULATION" for r in fin_sim["records"])

    crm_prod = client.get("/api/v1/crm/overview?period=ALL&data_mode=PRODUCTION", headers=_h(tok_a)).json()
    crm_sim = client.get("/api/v1/crm/overview?period=ALL&data_mode=SIMULATION", headers=_h(tok_a)).json()
    assert crm_prod["commercial_summary"]["total_leads"] == 1
    assert len(crm_prod["deals"]) == 1
    assert crm_prod["deals"][0]["value"] == pytest.approx(5000.0)
    assert crm_sim["commercial_summary"]["total_leads"] == 1
    assert len(crm_sim["deals"]) == 1
    assert crm_sim["deals"][0]["value"] == pytest.approx(77000.0)

    boot_7d = client.get("/api/v1/growth-os/bootstrap?period=7D&data_mode=PRODUCTION", headers=_h(tok_a)).json()
    boot_sim = client.get("/api/v1/growth-os/bootstrap?period=ALL&data_mode=SIMULATION", headers=_h(tok_a)).json()
    assert boot_7d["overview"]["kpis"]["real_revenue"] == pytest.approx(10000.0)
    assert boot_sim["overview"]["kpis"]["real_revenue"] == pytest.approx(99999.0)

    logs_prod = client.get("/api/v1/audit-logs?data_mode=PRODUCTION", headers=_h(tok_a)).json()
    logs_sim = client.get("/api/v1/audit-logs?data_mode=SIMULATION", headers=_h(tok_a)).json()
    assert any(l["action"] == "PILOT_7D_SIMULATION_RUN" for l in logs_sim["audit_logs"])
    assert not any(l["action"] == "PILOT_7D_SIMULATION_RUN" for l in logs_prod["audit_logs"])

    # Isolamento multi-tenant
    crm_b = client.get("/api/v1/crm/overview?period=ALL&data_mode=PRODUCTION", headers=_h(tok_b)).json()
    assert crm_b["commercial_summary"]["total_leads"] == 0


def test_02_brand_voice_and_easy_settings_persistence(client: TestClient):
    """Verifica Tom de Voz (Executivo/Consultivo/Dinâmico) na auditoria de marca e switch de aprovação."""
    tok, _, _ = _register(client, "brandtone")

    for tone in ("Executivo", "Consultivo", "Dinâmico"):
        r = client.put(
            "/api/v1/tenants/current",
            headers=_h(tok),
            json={
                "domain": "https://empresatone.com.br",
                "niche": "Automação B2B",
                "brand_voice": tone,
                "autonomy_default_level": 3,
            },
        )
        assert r.status_code == 200, r.text
        assert client.get("/api/v1/auth/me", headers=_h(tok)).json()["active_tenant"]["brand_voice"] == tone
        audit_res = client.post(
            "/api/v1/growth-os/actions/decide",
            headers=_h(tok),
            json={"action_id": "act-brand-audit", "decision": "EXECUTE"},
        )
        assert audit_res.status_code == 200, audit_res.text
        assert audit_res.json()["result"]["brand_voice"] == tone


def test_03_growth_score_resolves_to_100_after_p0_and_credentials(client: TestClient):
    """Confirma Score 85/100 Atenção com P0 + Credenciais pendentes e retorno automático para 100/100 Saudável."""
    tok, tid, email = _register(client, "gs100")

    # Preenche todos os 5 pilares (raw_score = 100) + ativa P0 + cria alerta SOCIAL_API
    up = client.put(
        "/api/v1/tenants/current",
        headers=_h(tok),
        json={"domain": "https://gs100.com.br", "niche": "Tecnologia", "brand_voice": "Executivo"},
    )
    assert up.status_code == 200

    with SessionLocal() as db:
        u = db.query(User).filter(User.tenant_id == tid, User.email == email).first()
        assert u is not None
        prefs = json.loads(u.preferences_json or "{}")
        prefs["must_change_password"] = True
        prefs["enforce_password_change_block"] = False
        u.preferences_json = json.dumps(prefs)

        db.add_all([
            MarketingPersona(tenant_id=tid, name="Diretor", role_segment="Decisor", value_proposition="Escala B2B"),
            SEOAuditReport(tenant_id=tid, target_url="https://gs100.com.br", overall_score=88, data_origin="REAL"),
            SEOKeywordCluster(tenant_id=tid, seed_keyword="tecnologia b2b"),
            MarketingCampaign(tenant_id=tid, name="Campanha Principal", status="ACTIVE", data_origin="REAL"),
            CopyItem(tenant_id=tid, title="Copy A", copy_type="LANDING_PAGE", variant_a="Texto A", variant_b="Texto B"),
            CRMLead(tenant_id=tid, full_name="Lead A", email=f"la.{RUN_SUFFIX}@emp.com", lead_score=80, qualification_status="QUALIFIED", data_origin="REAL", consent_lgpd=True),
            CRMDeal(tenant_id=tid, title="Deal A", stage="CLOSED_WON", status="WON", value=15000.0, data_origin="REAL"),
            FinancialRecord(tenant_id=tid, period_date="2026-12-10", record_type="REVENUE", category="Venda", channel="Direct", amount=15000.0, data_origin="REAL"),
            AutomationRule(tenant_id=tid, name="Rotina Growth Ativa", code_key=f"qa_auto_{RUN_SUFFIX}", trigger_type="CRON", cron_expression="0 9 * * *", action_agent="AGENT_01_CEO", action_task="generate_ceo_daily_briefing", is_active=True),
            OperationalAlert(tenant_id=tid, severity="HIGH", category="SOCIAL_API", title="Credenciais Oficiais de Redes Sociais Pendentes", message="Pendente"),
        ])
        for idx in range(5):
            db.add(
                ContentFactoryItem(
                    tenant_id=tid,
                    batch_id=f"qa_batch_{RUN_SUFFIX}",
                    channel="instagram",
                    content_type="POST",
                    title=f"Peça {idx}",
                    body_text="https://gs100.com.br",
                    cta="CTA",
                    scheduled_for="2026-12-20",
                    status="PUBLISHED",
                )
            )
        db.commit()

    gs_85 = client.get("/api/v1/growth-os/command-center", headers=_h(tok)).json()["growth_score"]
    assert gs_85["score"] == 85
    assert gs_85["status_label"] == "Atenção"
    codes = {p["code"] for p in gs_85["penalties"]}
    assert codes == {"P0_SECURITY", "PENDING_CREDENTIALS"}

    # Resolve P0 trocando senha -> sobe para 95
    ch = client.post(
        "/api/v1/auth/change-password",
        headers=_h(tok),
        json={"current_password": "QaV2140#Strong!Pass", "new_password": "QaV2140#Rotated!99"},
    )
    assert ch.status_code == 200, ch.text
    tok_new = ch.json()["new_access_token"]
    gs_95 = client.get("/api/v1/growth-os/command-center", headers=_h(tok_new)).json()["growth_score"]
    assert gs_95["score"] == 95

    # Resolve Credenciais confirmando Modo Assistido -> alerta SOCIAL_API resolvido e score = 100 Saudável
    res_conn = client.put(
        "/api/v1/tenants/current",
        headers=_h(tok_new),
        json={"onboarding_state": {"social_assisted_mode_confirmed": True}},
    )
    assert res_conn.status_code == 200
    gs_100 = client.get("/api/v1/growth-os/command-center", headers=_h(tok_new)).json()["growth_score"]
    assert gs_100["score"] == 100
    assert gs_100["status_label"] == "Saudável"


def test_04_team_owner_invite_and_conversational_automation_endpoint(client: TestClient):
    """Valida convite com os 3 papéis simples (Proprietário, Operador, Visualizador) e endpoint de automação."""
    tok, _, _ = _register(client, "ownroles")
    assert client.put("/api/v1/tenants/current", headers=_h(tok), json={"plan_tier": "PRO"}).status_code == 200

    for role_val, idx in (("owner", 1), ("manager", 2), ("viewer", 3)):
        r = client.post(
            "/api/v1/team/invite",
            headers=_h(tok),
            json={
                "email": f"membro.{role_val}.{idx}.{RUN_SUFFIX}@projetosunion.cloud",
                "full_name": f"Membro {role_val}",
                "role": role_val,
            },
        )
        assert r.status_code == 201, r.text
        assert r.json()["member"]["role"] == role_val

    auto_r = client.post(
        "/api/v1/automations/conversational-build",
        headers=_h(tok),
        json={
            "prompt": "Todo dia às 08h consolidar métricas do CRM e enviar briefing diário ao CEO",
            "dry_run": False,
            "approve_create": True,
        },
    )
    assert auto_r.status_code == 200, auto_r.text
    assert auto_r.json()["status"] in ("ACTIVATED", "CREATED", "ALREADY_EXISTS")
