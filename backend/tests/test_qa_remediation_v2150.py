"""Suíte de regressão QA v2.15.0 cobrindo correções BUG-01 a BUG-27 e fonte única de métricas."""

from __future__ import annotations

import os
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.mkdtemp(prefix="ugos_qa_v2150_")) / "qa_v2150.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.as_posix()}")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "3000")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal
from app.main import app
from app.models.entities import (
    AICredentialRecord,
    AIEngineExecutionRecord,
    AuditLog,
    Competitor,
    ContentFactoryItem,
    CopyItem,
    CreativeAsset,
    CRMDeal,
    CRMLead,
    EditorialCalendarItem,
    FinancialRecord,
    MarketingCampaign,
    Tenant,
)
from app.services.ai_engines_hub import get_ai_engine_hub_overview
from app.services.seo_and_market_engine import analyze_competitor_public
from app.services.startup_hygiene import run_startup_hygiene_and_deduplication

RUN_SUFFIX = uuid.uuid4().hex[:6]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, tag: str, company_override: str | None = None) -> tuple[str, int, str]:
    email = f"{tag}.{RUN_SUFFIX}@projetosunion.cloud"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "QaV2150#Strong!Pass",
            "full_name": f"Diretor {tag}",
            "company_name": company_override or f"Empresa {tag} {RUN_SUFFIX}",
            "lgpd_consent": True,
        },
    )
    assert resp.status_code in (200, 201), resp.text
    data = resp.json()
    return data["access_token"], int(data["tenant"]["id"]), email


def test_bug01_content_factory_cross_tenant_quarantine_and_guard(client: TestClient):
    """BUG-01: Remove conteúdo contaminado por marca estrangeira e bloqueia injeção cross-tenant (403)."""
    tok_a, tid_a, _ = _register(client, "isoa", f"Union Alpha {RUN_SUFFIX}")
    _, _, _ = _register(client, "isob", f"TecnoAgro Inteligente {RUN_SUFFIX}")

    with SessionLocal() as db:
        leaked = ContentFactoryItem(
            tenant_id=tid_a,
            batch_id=f"batch_{RUN_SUFFIX}",
            channel="instagram",
            content_type="SINGLE_POST",
            title="Instagram • Post único — Nota 100/100",
            body_text=f"[Versão Aprofundada para TecnoAgro Inteligente {RUN_SUFFIX}] No mercado atual...",
            cta="Saiba mais",
            scheduled_for="2027-01-10 10:00",
            status="READY",
        )
        typo_copy = CopyItem(
            tenant_id=tid_a,
            title="Teste Eletrecista Bauru",
            copy_type="LANDING_PAGE",
            framework="AIDA",
            tone="Executivo",
            target_audience="Serviços",
            variant_a="Contrate Eletrecista em Bauru agora.",
            variant_b="Especialista Eletrecista certificado.",
            compliance_verified=True,
        )
        db.add(leaked)
        db.add(typo_copy)
        db.commit()
        summary = run_startup_hygiene_and_deduplication(db)
        assert summary["cross_tenant_items_removed"] >= 1
        assert summary["typos_fixed"] >= 1

        remaining_leaks = (
            db.query(ContentFactoryItem)
            .filter(
                ContentFactoryItem.tenant_id == tid_a,
                ContentFactoryItem.body_text.ilike(f"%TecnoAgro Inteligente {RUN_SUFFIX}%"),
            )
            .all()
        )
        assert remaining_leaks == []
        fixed_copy = db.query(CopyItem).filter(CopyItem.id == typo_copy.id).first()
        assert fixed_copy is not None
        assert "Eletrecista" not in fixed_copy.variant_a
        assert "Eletricista" in fixed_copy.variant_a

        audit = (
            db.query(AuditLog)
            .filter(AuditLog.tenant_id == tid_a, AuditLog.action == "CROSS_TENANT_CONTAMINATION_CLEANED")
            .first()
        )
        assert audit is not None

    blocked = client.post(
        "/api/v1/content-factory/generate-batch",
        headers=_h(tok_a),
        json={
            "company_name": f"TecnoAgro Inteligente {RUN_SUFFIX}",
            "niche": "SaaS",
            "target_audience": "Empresas",
            "count": 3,
        },
    )
    assert blocked.status_code == 403, blocked.text


def test_bug02_campaign_idempotence_and_dedup(client: TestClient):
    """BUG-02: Criar/gerar Plano Estratégico Mensal repetidas vezes mantém apenas 1 campanha e mescla duplicatas."""
    tok_a, tid_a, _ = _register(client, "campid")
    month_tag = datetime.now(timezone.utc).strftime("%Y-%m")

    with SessionLocal() as db:
        c1 = MarketingCampaign(
            tenant_id=tid_a,
            name=f"Plano Estratégico Mensal {month_tag}",
            campaign_type="ACQUISITION",
            channel="Organic",
            status="ACTIVE",
        )
        c2 = MarketingCampaign(
            tenant_id=tid_a,
            name=f"Plano Estratégico Mensal {month_tag}",
            campaign_type="ACQUISITION",
            channel="Organic",
            status="ACTIVE",
        )
        db.add_all([c1, c2])
        db.flush()
        art = CreativeAsset(
            tenant_id=tid_a,
            campaign_id=c2.id,
            title="Arte Teste Dedup",
            asset_type="CAROUSEL",
            platform="instagram",
        )
        db.add(art)
        db.commit()
        c1_id = c1.id
        art_id = art.id

        summary = run_startup_hygiene_and_deduplication(db)
        assert summary["duplicate_campaigns_removed"] >= 1
        surviving = (
            db.query(MarketingCampaign)
            .filter(MarketingCampaign.tenant_id == tid_a, MarketingCampaign.name == f"Plano Estratégico Mensal {month_tag}")
            .all()
        )
        assert len(surviving) == 1
        repointed = db.query(CreativeAsset).filter(CreativeAsset.id == art_id).first()
        assert repointed is not None and repointed.campaign_id in (surviving[0].id, c1_id)

    r_agent_1 = client.post("/api/v1/agents/AGENT_02_CMO/execute", headers=_h(tok_a), json={})
    r_agent_2 = client.post("/api/v1/agents/AGENT_02_CMO/execute", headers=_h(tok_a), json={})
    assert r_agent_1.status_code == 200 and r_agent_2.status_code == 200

    ov = client.get("/api/v1/marketing/overview", headers=_h(tok_a)).json()
    monthly = [c for c in ov["campaigns"] if str(c["name"]).startswith("Plano Estratégico Mensal")]
    assert len(monthly) == 1


def test_bug04_preferences_data_mode_and_p0_dismiss(client: TestClient):
    """BUG-04 / Section 6.5: Preferência data_mode (PRODUCTION padrão) e dismiss_p0_hours persistem no backend."""
    tok, _, _ = _register(client, "prefmode")
    me0 = client.get("/api/v1/auth/me", headers=_h(tok)).json()
    assert me0["user"]["data_mode"] == "PRODUCTION"

    upd = client.put(
        "/api/v1/auth/preferences",
        headers=_h(tok),
        json={"data_mode": "SIMULATION", "dismiss_p0_hours": 24},
    )
    assert upd.status_code == 200
    assert upd.json()["data_mode"] == "SIMULATION"
    assert upd.json()["dismissed_p0_until"] is not None

    me1 = client.get("/api/v1/auth/me", headers=_h(tok)).json()
    assert me1["user"]["data_mode"] == "SIMULATION"
    assert me1["user"]["dismissed_p0_until"] is not None

    cmd_sim = client.get("/api/v1/growth-os/command-center", headers=_h(tok)).json()
    assert cmd_sim["data_mode"] == "SIMULATION"

    client.put("/api/v1/auth/preferences", headers=_h(tok), json={"data_mode": "PRODUCTION"})
    me2 = client.get("/api/v1/auth/me", headers=_h(tok)).json()
    assert me2["user"]["data_mode"] == "PRODUCTION"


def test_bug05_unified_approvals_and_batch_decide(client: TestClient):
    """BUG-05: Aprovações unificam itens editoriais pendentes, isolam tenants e permitem decisão em lote."""
    tok_a, tid_a, _ = _register(client, "apva")
    tok_b, _, _ = _register(client, "apvb")

    with SessionLocal() as db:
        cal = EditorialCalendarItem(
            tenant_id=tid_a,
            platform="linkedin",
            content_format="POST",
            title="Artigo Editorial Pendente QA",
            caption="Conteúdo corporativo B2B aguardando aprovação.",
            scheduled_for="2027-01-10 10:00",
            approval_status="PENDING_REVIEW",
            publish_status="DRAFT",
        )
        db.add(cal)
        db.commit()
        cal_id = cal.id

    queue = client.get("/api/v1/approvals", headers=_h(tok_a)).json()
    ids = [str(item["id"]) for item in queue]
    assert f"cal-{cal_id}" in ids

    ov = client.get("/api/v1/dashboard/overview", headers=_h(tok_a)).json()
    assert ov["unified_metrics"]["approvals"]["pending_total"] >= 1

    cross = client.post(
        f"/api/v1/approvals/cal-{cal_id}/decide",
        headers=_h(tok_b),
        json={"decision": "APPROVE"},
    )
    assert cross.status_code in (403, 404)

    batch = client.post(
        "/api/v1/approvals/batch-decide",
        headers=_h(tok_a),
        json={"items": [{"item_id": f"cal-{cal_id}", "item_kind": "CALENDAR_ITEM"}], "decision": "APPROVE"},
    )
    assert batch.status_code == 200, batch.text
    assert batch.json()["processed_count"] == 1

    with SessionLocal() as db:
        updated = db.query(EditorialCalendarItem).filter(EditorialCalendarItem.id == cal_id).first()
        assert updated is not None and updated.approval_status == "APPROVED"


def test_bug06_07_09_metrics_single_source_and_finance_month(client: TestClient):
    """BUG-06 / 07 / 09: Ticket Médio calculado exclusivamente de negócios ganhos e Financeiro suporta period=MONTH."""
    tok, tid, _ = _register(client, "metric")
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    with SessionLocal() as db:
        db.add(
            FinancialRecord(
                tenant_id=tid,
                period_date=today_str,
                record_type="REVENUE",
                category="Assinatura",
                channel="Direct",
                amount=12000.0,
                data_origin="REAL",
                description="Receita direta confirmada",
            )
        )
        db.add(
            FinancialRecord(
                tenant_id=tid,
                period_date=today_str,
                record_type="REVENUE",
                category="ERP",
                channel="Import",
                amount=8000.0,
                data_origin="IMPORTED",
                description="Receita importada CSV",
            )
        )
        lead = CRMLead(
            tenant_id=tid,
            full_name="Cliente Ganho QA",
            email=f"ganho.{RUN_SUFFIX}@empresa.com",
            pipeline_stage="WON",
            data_origin="REAL",
            estimated_value=28500.0,
        )
        db.add(lead)
        db.flush()
        db.add(
            CRMDeal(
                tenant_id=tid,
                lead_id=lead.id,
                title="Contrato Enterprise",
                stage="CLOSED_WON",
                value=28500.0,
                status="WON",
            )
        )
        db.commit()

    ov = client.get("/api/v1/dashboard/overview?period=ALL&data_mode=PRODUCTION", headers=_h(tok)).json()
    fin = client.get("/api/v1/finance/overview?period=MONTH&data_mode=PRODUCTION", headers=_h(tok)).json()

    assert fin["period"] == "MONTH"
    assert fin["kpis"]["real_revenue"] == 20000.0
    assert fin["kpis"]["average_ticket_brl"] == 28500.0
    assert fin["kpis"]["revenue_origin"] == "MIXED"
    assert ov["unified_metrics"]["finance"]["avg_ticket_brl"] == 28500.0


def test_bug10_competitor_factual_html_separation(client: TestClient):
    """BUG-10: Inspeção de concorrente separa fatos HTML reais (incluindo ausência de meta) de hipóteses estratégicas."""
    _, tid, _ = _register(client, "comp")
    html_sample = "<html><head><title>Concorrente Alfa Soluções</title></head><body><h1>Planos B2B</h1></body></html>"

    with SessionLocal() as db:
        tenant = db.query(Tenant).filter(Tenant.id == tid).first()
        comp = Competitor(tenant_id=tid, name="Concorrente Alfa", website_url="https://concorrente-alfa.example.com")
        db.add(comp)
        db.flush()

        class _FakeResp:
            status_code = 200
            text = html_sample

        with (
            patch("app.services.seo_and_market_engine.validate_public_http_url", return_value="https://concorrente-alfa.example.com"),
            patch("app.services.seo_and_market_engine.check_robots_txt_permission", return_value=(True, True)),
            patch("app.services.seo_and_market_engine.safe_public_http_get", return_value=_FakeResp()),
        ):
            result = analyze_competitor_public(db, tenant, comp)
        assert "Meta description não identificada" in (result.positioning_summary or "")


def test_bug11_copywriter_grammar_typo_and_distinct_ab(client: TestClient):
    """BUG-11: Copywriter elimina redundância 'Brand da Brand', corrige Eletrecista e garante A != B únicas."""
    tok, _, _ = _register(client, "copyab", f"UnionSaaS {RUN_SUFFIX}")

    payload = {
        "title": "Oferta Eletrecista Cloud",
        "copy_type": "LANDING_PAGE",
        "framework": "AIDA",
        "tone": "Executivo",
        "target_audience": "Eletrecista autônomo",
        "product_or_offer": f"UnionSaaS {RUN_SUFFIX}",
        "key_benefit": "aumentar agendamentos locais",
    }
    r1 = client.post("/api/v1/copywriter/generate", headers=_h(tok), json=payload)
    r2 = client.post("/api/v1/copywriter/generate", headers=_h(tok), json=payload)
    assert r1.status_code == 201 and r2.status_code == 201
    d1, d2 = r1.json(), r2.json()
    assert f"UnionSaaS {RUN_SUFFIX} da UnionSaaS {RUN_SUFFIX}" not in d1["variant_a"]
    assert "Eletrecista" not in d1["variant_a"]
    assert d1["variant_a"] != d1["variant_b"]
    assert (d1["variant_a"], d1["variant_b"]) != (d2["variant_a"], d2["variant_b"])


def test_bug12_ai_engine_hub_circuit_open_health(client: TestClient):
    """BUG-12: AI Engine Hub reporta estado real CIRCUIT_OPEN / DEGRADED mesmo quando há chave configurada."""
    import time
    from app.services.ai_engines_hub import AIRouter

    _, tid, _ = _register(client, "aicb")
    with SessionLocal() as db:
        tenant = db.query(Tenant).filter(Tenant.id == tid).first()
        db.add(
            AICredentialRecord(
                tenant_id=tid,
                provider_key="gemini",
                encrypted_api_key="fake_enc_for_test",
                masked_key_preview="AIza...test",
                last_test_status="VALIDATED",
            )
        )
        for idx in range(4):
            db.add(
                AIEngineExecutionRecord(
                    tenant_id=tid,
                    execution_uuid=f"exec_{RUN_SUFFIX}_{idx}",
                    task_type="COPY_GENERATION",
                    requested_provider="gemini",
                    requested_model="gemini-2.0-flash",
                    executed_provider="gemini",
                    executed_model="gemini-2.0-flash",
                    status="FAILED_PROVIDER",
                    error_message="429 quota exceeded",
                )
            )
        db.commit()
        AIRouter._CIRCUIT_BREAKERS[f"{tid}:gemini"] = {"fails": 4, "open_until": time.time() + 180}
        try:
            overview = get_ai_engine_hub_overview(db, tenant)
            gem = [p for p in overview["providers"] if p["provider_key"] == "gemini"][0]
            assert gem["circuit_breaker_open"] is True
            assert gem["operational_health"] in ("CIRCUIT_OPEN", "DEGRADED")
        finally:
            AIRouter._CIRCUIT_BREAKERS.pop(f"{tid}:gemini", None)


def test_bug13_whatsapp_contact_eligibility(client: TestClient):
    """BUG-13: Lista de contatos WhatsApp identifica elegibilidade real (telefone E.164 + consentimento LGPD)."""
    tok, _, _ = _register(client, "waelig")

    l_no_phone = client.post(
        "/api/v1/crm/leads",
        headers=_h(tok),
        json={
            "full_name": "Sem Telefone QA",
            "email": f"semfone.{RUN_SUFFIX}@empresa.com",
            "phone": "",
            "lgpd_consent": False,
            "data_origin": "REAL",
        },
    )
    assert l_no_phone.status_code in (200, 201)

    l_valid = client.post(
        "/api/v1/local-leads/whatsapp/contacts/manual",
        headers=_h(tok),
        json={
            "business_name": "Contato Apto WA",
            "phone": "(14) 99988-7766",
            "country": "Brasil",
            "grant_consent": True,
            "consent_source": "Formulário Web",
            "consent_evidence": "Opt-in comprovado #55",
        },
    )
    assert l_valid.status_code in (200, 201), l_valid.text

    res = client.get("/api/v1/local-leads/whatsapp/contacts", headers=_h(tok))
    assert res.status_code == 200
    contacts = res.json()["items"]
    no_phone_c = [c for c in contacts if c["business_name"] == "Sem Telefone QA"][0]
    valid_c = [c for c in contacts if c["business_name"] == "Contato Apto WA"][0]
    assert no_phone_c["has_valid_phone"] is False
    assert no_phone_c["eligible_for_whatsapp"] is False
    assert valid_c["has_valid_phone"] is True
    assert valid_c["has_lgpd_consent"] is True
    assert valid_c["eligible_for_whatsapp"] is True


def test_bug14_nps_official_formula(client: TestClient):
    """BUG-14: Customer Success calcula NPS oficial (-100 a +100) com alerta explícito de amostra reduzida."""
    tok, _, _ = _register(client, "csnps")
    r1 = client.post(
        "/api/v1/customer-success/feedbacks",
        headers=_h(tok),
        json={"customer_name": "Promotor", "nps_score": 10, "csat_score": 5, "feedback_text": "Excelente plataforma"},
    )
    r2 = client.post(
        "/api/v1/customer-success/feedbacks",
        headers=_h(tok),
        json={"customer_name": "Detrator", "nps_score": 2, "csat_score": 2, "feedback_text": "Precisa melhorar onboarding"},
    )
    assert r1.status_code == 201 and r2.status_code == 201

    ov = client.get("/api/v1/customer-success/overview", headers=_h(tok)).json()
    summary = ov["summary"]
    assert summary["official_nps"] == 0.0
    assert summary["nps_scale"] == "-100 a +100"
    assert summary["low_sample"] is True
    assert "Amostra insuficiente" in (summary.get("sample_disclaimer") or "")


def test_bug17_26_ask_union_factual_and_validation(client: TestClient):
    """BUG-17 / 26: Ask Union valida pergunta mínima e responde perguntas factuais diretamente."""
    tok, _, _ = _register(client, "askqa")
    too_short = client.post("/api/v1/growth-os/ask-union", headers=_h(tok), json={"prompt": "?"})
    assert too_short.status_code in (400, 422)

    res = client.post(
        "/api/v1/growth-os/ask-union",
        headers=_h(tok),
        json={"prompt": "Qual é o meu Ticket Médio e taxa de conversão atuais?"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["intent"] == "FACTUAL_QUERY"
    assert body.get("intent_label") == "Consulta Direta de Dados"
    assert "Ticket" in body["diagnosis"] or "R$" in body["diagnosis"]


def test_bug20_security_headers_no_server(client: TestClient):
    """BUG-20: Respostas HTTP não devem expor header 'Server' nem omitir cabeçalhos de segurança."""
    res = client.get("/health")
    assert res.status_code == 200
    low_headers = {k.lower(): v for k, v in res.headers.items()}
    assert "server" not in low_headers
    assert "content-security-policy" in low_headers
    assert low_headers.get("x-frame-options") in ("DENY", "SAMEORIGIN")
    assert low_headers.get("x-content-type-options") == "nosniff"


def test_bug23_qa_tenant_hiding_in_production_and_disambiguation(client: TestClient):
    """BUG-23: Produção oculta tenants QA_AUTOMATED inativos e desambigua marcas duplicadas com (#id)."""
    from app.api.routes import _format_available_tenants
    from app.core.config import settings

    _, tid_main, email_main = _register(client, "qahide", f"Marca Duplicada {RUN_SUFFIX}")
    with SessionLocal() as db:
        t_main = db.query(Tenant).filter(Tenant.id == tid_main).first()
        t_dup = Tenant(
            name=f"Marca Duplicada {RUN_SUFFIX}",
            slug=f"marca-dup-{RUN_SUFFIX}",
            brand_name=f"Marca Duplicada {RUN_SUFFIX}",
            plan_tier="PRO",
            owner_email=email_main,
        )
        t_qa = Tenant(
            name=f"QA_AUTOMATED_{RUN_SUFFIX}",
            slug=f"qa-auto-{RUN_SUFFIX}",
            brand_name=f"QA_AUTOMATED_{RUN_SUFFIX}",
            plan_tier="PRO",
            owner_email=email_main,
        )
        db.add_all([t_dup, t_qa])
        db.commit()
        db.refresh(t_dup)
        db.refresh(t_qa)

        with patch.object(settings, "ENVIRONMENT", "production"):
            formatted = _format_available_tenants([t_main, t_dup, t_qa], active_tid=t_main.id, include_qa=False)
        names = [x["brand_name"] for x in formatted]
        assert not any("QA_AUTOMATED" in n for n in names)
        assert f"Marca Duplicada {RUN_SUFFIX} (#{t_main.id})" in names
        assert f"Marca Duplicada {RUN_SUFFIX} (#{t_dup.id})" in names
