"""UNION GROWTH OS — Single Source of Truth for Executive Metrics & Provenance.

Centralizes financial, CRM, marketing, content, automation, AI health, approval
and official NPS calculations so Home, Dashboard, CRM, Pipeline, Financeiro,
Relatórios, AI CEO, Analytics and Ask Union always show identical, auditable numbers.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import (
    AIEngineExecutionRecord,
    AgentExecutionLog,
    ApprovalRequest,
    AutomationExecution,
    AutomationRule,
    CRMDeal,
    CRMLead,
    ContentFactoryItem,
    CopyItem,
    CreativeAsset,
    CustomerFeedback,
    EditorialCalendarItem,
    FinancialRecord,
    MarketingCampaign,
    MonitoringIncidentRecord,
    OperationalAlert,
    SEOArticle,
    SEOAuditReport,
)

NON_REAL_ORIGINS = {"TEST", "SIMULATION", "DEMO", "SANDBOX"}
PENDING_APPROVAL_STATES = {"PENDING", "PENDING_REVIEW", "AWAITING_APPROVAL"}

PROVENANCE_TAXONOMY: dict[str, dict[str, str]] = {
    "REAL": {
        "label": "Dado real",
        "description": "Medido ou lançado diretamente na operação confirmada do tenant.",
    },
    "IMPORTED": {
        "label": "Importado",
        "description": "Importado de sistema financeiro/planilha externa, validado pelo usuário.",
    },
    "MIXED": {
        "label": "Misto (Real + Importado)",
        "description": "Soma auditada de lançamentos diretos reais e registros importados.",
    },
    "ESTIMATED": {
        "label": "Estimativa",
        "description": "Derivado ou calculado a partir de médias/heurísticas operacionais.",
    },
    "PROJECTION": {
        "label": "Projeção",
        "description": "Pipeline ponderado por probabilidade de etapa; não representa caixa recebido.",
    },
    "GOAL": {
        "label": "Meta",
        "description": "Objetivo planejado ou orçamento previsto ainda não realizado.",
    },
    "SIMULATION": {
        "label": "Simulação",
        "description": "Registro de ambiente de teste/sandbox isolado da operação real.",
    },
    "NOT_AVAILABLE": {
        "label": "Indisponível",
        "description": "Integração ou amostra mínima ainda ausente para apuração confiável.",
    },
}


def format_brl_ptbr(value: float | int | None) -> str:
    val = float(value or 0.0)
    formatted = f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def format_pct_ptbr(value: float | int | None, decimals: int = 1) -> str:
    val = float(value or 0.0)
    formatted = f"{val:.{decimals}f}".replace(".", ",")
    return f"{formatted}%"


def calculate_nps_official(feedbacks: list[CustomerFeedback]) -> dict[str, Any]:
    """Calcula NPS oficial (-100 a +100): % Promotores (9-10) - % Detratores (0-6)."""
    total = len(feedbacks)
    if total == 0:
        return {
            "sample_size": 0,
            "nps_score": None,
            "nps_display": "Sem pesquisas",
            "promoters_count": 0,
            "passives_count": 0,
            "detractors_count": 0,
            "promoters_pct": 0.0,
            "detractors_pct": 0.0,
            "avg_score_0_10": None,
            "avg_csat": None,
            "low_sample": True,
            "sample_disclaimer": "Nenhuma pesquisa NPS respondida até o momento.",
            "formula": "NPS Oficial = % Promotores (9–10) − % Detratores (0–6), escala de −100 a +100.",
        }

    promoters = sum(1 for f in feedbacks if (f.nps_score or 0) >= 9)
    passives = sum(1 for f in feedbacks if 7 <= (f.nps_score or 0) <= 8)
    detractors = sum(1 for f in feedbacks if (f.nps_score or 0) <= 6)
    promoters_pct = round((promoters / total) * 100.0, 1)
    detractors_pct = round((detractors / total) * 100.0, 1)
    nps_score = int(round(((promoters - detractors) / total) * 100.0))
    avg_0_10 = round(sum(float(f.nps_score or 0) for f in feedbacks) / total, 1)
    avg_csat = round(sum(float(f.csat_score or 0) for f in feedbacks) / total, 1)
    low_sample = total < 5

    return {
        "sample_size": total,
        "nps_score": nps_score,
        "nps_display": str(nps_score),
        "promoters_count": promoters,
        "passives_count": passives,
        "detractors_count": detractors,
        "promoters_pct": promoters_pct,
        "detractors_pct": detractors_pct,
        "avg_score_0_10": avg_0_10,
        "avg_csat": avg_csat,
        "low_sample": low_sample,
        "sample_disclaimer": (
            f"Amostra insuficiente ({total} resposta{'s' if total != 1 else ''}; mínimo recomendado: 5 para leitura estatística)."
            if low_sample
            else f"Base apurada em {total} respostas auditadas."
        ),
        "formula": "NPS Oficial = % Promotores (9–10) − % Detratores (0–6), escala de −100 a +100.",
    }


def _period_cutoff_extended(period: str | None) -> tuple[datetime | None, str]:
    """Suporta 7D, 30D, 90D, MONTH (mês calendário UTC/BRT atual) e ALL."""
    norm = (period or "ALL").strip().upper()
    now = datetime.now(timezone.utc)
    if norm in ("MONTH", "CURRENT_MONTH", "MES_ATUAL"):
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return start, "MONTH"
    from app.agents.orchestrator import _period_cutoff

    cutoff = _period_cutoff(norm)
    return cutoff, (norm if norm in ("7D", "30D", "90D") else "ALL")


def get_unified_tenant_metrics(
    db: Session,
    tenant_id: int,
    *,
    period: str | None = "ALL",
    data_mode: str = "PRODUCTION",
) -> dict[str, Any]:
    """Fonte única de verdade para KPIs financeiros, CRM, marketing, conteúdo, automações, NPS e aprovações."""
    from app.agents.orchestrator import _within_period

    norm_mode = (data_mode or "PRODUCTION").strip().upper()
    if norm_mode not in ("PRODUCTION", "SIMULATION"):
        norm_mode = "PRODUCTION"
    cutoff, norm_period = _period_cutoff_extended(period)

    def _is_sim(origin: str | None) -> bool:
        return (origin or "REAL").strip().upper() in NON_REAL_ORIGINS

    # 1. Financeiro
    fin_raw = db.query(FinancialRecord).filter(FinancialRecord.tenant_id == tenant_id).all()
    fin_period = [r for r in fin_raw if _within_period(r, cutoff, prefer_period_date=True)]

    if norm_mode == "SIMULATION":
        fin_scoped = [r for r in fin_period if _is_sim(r.data_origin)]
        rev_direct = 0.0
        rev_imported = 0.0
        rev_total = round(sum(float(r.amount or 0.0) for r in fin_scoped if r.record_type == "REVENUE"), 2)
        expenses = round(sum(float(r.amount or 0.0) for r in fin_scoped if r.record_type == "EXPENSE"), 2)
        ad_spend = round(sum(float(r.amount or 0.0) for r in fin_scoped if r.record_type == "AD_SPEND"), 2)
        revenue_origin = "SIMULATION"
    else:
        fin_scoped = [r for r in fin_period if not _is_sim(r.data_origin)]
        rev_direct = round(
            sum(float(r.amount or 0.0) for r in fin_scoped if r.record_type == "REVENUE" and (r.data_origin or "REAL").upper() == "REAL"),
            2,
        )
        rev_imported = round(
            sum(float(r.amount or 0.0) for r in fin_scoped if r.record_type == "REVENUE" and (r.data_origin or "").upper() == "IMPORTED"),
            2,
        )
        rev_total = round(rev_direct + rev_imported, 2)
        expenses = round(
            sum(
                float(r.amount or 0.0)
                for r in fin_scoped
                if r.record_type == "EXPENSE" and (r.data_origin or "REAL").upper() in ("REAL", "IMPORTED")
            ),
            2,
        )
        ad_spend = round(
            sum(
                float(r.amount or 0.0)
                for r in fin_scoped
                if r.record_type == "AD_SPEND" and (r.data_origin or "REAL").upper() in ("REAL", "IMPORTED")
            ),
            2,
        )
        if rev_direct > 0 and rev_imported > 0:
            revenue_origin = "MIXED"
        elif rev_imported > 0 and rev_direct == 0:
            revenue_origin = "IMPORTED"
        else:
            revenue_origin = "REAL"

    rev_estimated = round(
        sum(float(r.amount or 0.0) for r in fin_period if r.record_type == "REVENUE" and (r.data_origin or "").upper() in ("ESTIMATED", "GOAL")),
        2,
    )
    total_costs = round(expenses + ad_spend, 2)
    real_profit = round(rev_total - total_costs, 2)
    margin_pct = round((real_profit / rev_total) * 100.0, 2) if rev_total > 0 else 0.0
    roi_pct = round(((rev_total - total_costs) / total_costs) * 100.0, 2) if total_costs > 0 else 0.0
    roas = round(rev_total / ad_spend, 2) if ad_spend > 0 else 0.0

    # 2. CRM & Pipeline (sempre mesmo recorte e mesma definição de win_rate vs conversion_rate)
    leads_raw = db.query(CRMLead).filter(CRMLead.tenant_id == tenant_id).all()
    deals_raw = db.query(CRMDeal).filter(CRMDeal.tenant_id == tenant_id).all()
    leads_period = [l for l in leads_raw if _within_period(l, cutoff)]
    deals_period = [d for d in deals_raw if _within_period(d, cutoff)]

    if norm_mode == "SIMULATION":
        leads_scoped = [l for l in leads_period if _is_sim(l.data_origin)]
        deals_scoped = [d for d in deals_period if _is_sim(d.data_origin)]
    else:
        leads_scoped = [l for l in leads_period if not _is_sim(l.data_origin)]
        deals_scoped = [d for d in deals_period if not _is_sim(d.data_origin)]

    def _is_won(d: CRMDeal) -> bool:
        return (d.status or "").upper() == "WON" or (d.stage or "").upper() == "CLOSED_WON"

    def _is_lost(d: CRMDeal) -> bool:
        return (d.status or "").upper() == "LOST" or (d.stage or "").upper() == "CLOSED_LOST"

    won_deals = [d for d in deals_scoped if _is_won(d)]
    lost_deals = [d for d in deals_scoped if _is_lost(d)]
    open_deals = [d for d in deals_scoped if not _is_won(d) and not _is_lost(d)]

    closed_total = len(won_deals) + len(lost_deals)
    # Definição explícita: Win Rate = ganhas / encerradas (ou abertas+ganhas se nenhuma perdida)
    win_rate_pct = (
        round((len(won_deals) / closed_total) * 100.0, 1)
        if closed_total > 0
        else (round((len(won_deals) / len(deals_scoped)) * 100.0, 1) if deals_scoped else 0.0)
    )
    # Taxa de conversão de leads = negócios ganhos / leads no mesmo recorte
    lead_conversion_rate_pct = round((len(won_deals) / len(leads_scoped)) * 100.0, 1) if leads_scoped else 0.0
    won_deals_revenue = round(sum(float(d.value or 0.0) for d in won_deals), 2)
    avg_ticket_brl = round(won_deals_revenue / len(won_deals), 2) if won_deals else 0.0
    pipeline_open_value_brl = round(sum(float(d.value or 0.0) for d in open_deals), 2)
    pipeline_weighted_brl = round(
        sum(float(d.value or 0.0) * (float(d.probability_pct or 0.0) / 100.0) for d in open_deals),
        2,
    )
    cac_brl = round(ad_spend / len(won_deals), 2) if won_deals and ad_spend > 0 else 0.0

    # 3. Marketing & Conteúdo (contagens padronizadas)
    campaigns = db.query(MarketingCampaign).filter(MarketingCampaign.tenant_id == tenant_id).all()
    campaigns_active = [c for c in campaigns if (c.status or "").upper() == "ACTIVE"]

    cf_items = db.query(ContentFactoryItem).filter(ContentFactoryItem.tenant_id == tenant_id).all()
    cf_published = [
        c
        for c in cf_items
        if (c.status or "").upper() == "PUBLISHED" or bool(getattr(c, "published_post_id", ""))
    ]
    cf_ready = [c for c in cf_items if c not in cf_published]
    cf_drafts = [c for c in cf_items if (c.status or "").upper() == "DRAFT" and c not in cf_published]

    cal_items = db.query(EditorialCalendarItem).filter(EditorialCalendarItem.tenant_id == tenant_id).all()
    cal_pending_approval = [
        c
        for c in cal_items
        if (getattr(c, "approval_status", "") or "").upper() in PENDING_APPROVAL_STATES
        and (c.publish_status or "").upper() != "PUBLISHED"
    ]
    cal_published = [c for c in cal_items if (c.publish_status or "").upper() == "PUBLISHED"]

    seo_articles_count = db.query(SEOArticle).filter(SEOArticle.tenant_id == tenant_id).count()
    creative_assets_count = db.query(CreativeAsset).filter(CreativeAsset.tenant_id == tenant_id).count()
    copy_items_count = db.query(CopyItem).filter(CopyItem.tenant_id == tenant_id).count()
    seo_audits_count = db.query(SEOAuditReport).filter(SEOAuditReport.tenant_id == tenant_id).count()

    # 4. Aprovações unificadas (Solicitações formais + itens do Calendário Editorial aguardando aprovação sem ApprovalRequest vinculado)
    app_reqs = db.query(ApprovalRequest).filter(ApprovalRequest.tenant_id == tenant_id).all()
    pending_app_reqs = [a for a in app_reqs if (a.status or "").upper() == "PENDING"]

    linked_cal_ids: set[int] = set()
    for a in pending_app_reqs:
        if a.action_type == "SOCIAL_PUBLISH" and a.payload_json:
            import json as _json

            try:
                pdata = _json.loads(a.payload_json)
                if "calendar_item_id" in pdata:
                    linked_cal_ids.add(int(pdata["calendar_item_id"]))
            except Exception:
                pass
    unlinked_cal_pending = [c for c in cal_pending_approval if c.id not in linked_cal_ids]

    # 5. Automações, Falhas & Saúde Operacional
    rules = db.query(AutomationRule).filter(AutomationRule.tenant_id == tenant_id).all()
    active_rules = [r for r in rules if r.is_active]
    failed_rules = [r for r in rules if (r.last_status or "").upper() == "FAILED"]
    exec_failures = (
        db.query(AutomationExecution)
        .filter(AutomationExecution.tenant_id == tenant_id, AutomationExecution.status == "FAILED")
        .count()
    )
    agent_blocked = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.tenant_id == tenant_id, AgentExecutionLog.status.in_(("BLOCKED", "FAILED")))
        .count()
    )
    open_alerts = (
        db.query(OperationalAlert)
        .filter(OperationalAlert.tenant_id == tenant_id, OperationalAlert.is_resolved == False)  # noqa: E712
        .count()
    )
    q_inc = db.query(MonitoringIncidentRecord).filter(MonitoringIncidentRecord.status != "RESOLVED")
    if int(tenant_id) == 1:
        q_inc = q_inc.filter(
            (MonitoringIncidentRecord.tenant_id == tenant_id) | (MonitoringIncidentRecord.tenant_id.is_(None))
        )
    else:
        q_inc = q_inc.filter(MonitoringIncidentRecord.tenant_id == tenant_id)
    open_incidents_count = q_inc.count()

    # Circuit breaker / AI failures
    from app.services.ai_engines_hub import AIRouter

    breaker_store = getattr(AIRouter, "_CIRCUIT_BREAKERS", {}) or {}
    import time as _time

    now_ts = _time.time()
    open_circuits = [
        k.split(":", 1)[1]
        for k, v in breaker_store.items()
        if str(k).startswith(f"{tenant_id}:") and isinstance(v, dict) and v.get("open_until", 0) > now_ts
    ]
    recent_ai_execs = (
        db.query(AIEngineExecutionRecord)
        .filter(AIEngineExecutionRecord.tenant_id == tenant_id)
        .order_by(AIEngineExecutionRecord.id.desc())
        .limit(100)
        .all()
    )
    ai_recent_errors = sum(1 for e in recent_ai_execs if (e.status or "").upper() != "SUCCESS")

    # 6. NPS Oficial
    feedbacks = db.query(CustomerFeedback).filter(CustomerFeedback.tenant_id == tenant_id).all()
    nps_pack = calculate_nps_official(feedbacks)

    return {
        "tenant_id": tenant_id,
        "period": norm_period,
        "data_mode": norm_mode,
        "calculated_at": datetime.now(timezone.utc).isoformat(),
        "finance": {
            "real_revenue": rev_total,
            "direct_real_revenue": rev_direct,
            "imported_revenue": rev_imported,
            "estimated_revenue": rev_estimated,
            "real_expenses": expenses,
            "real_ad_spend": ad_spend,
            "real_total_costs": total_costs,
            "real_profit": real_profit,
            "margin_pct": margin_pct,
            "roi_pct": roi_pct,
            "roas_multiplier": roas,
            "cac_brl": cac_brl,
            "revenue_origin": revenue_origin,
            "has_imported_revenue": rev_imported > 0,
            "avg_ticket_brl": avg_ticket_brl,
            "formula_revenue": "Soma de lançamentos financeiros do tipo Receita no período e modo ativos.",
        },
        "crm": {
            "leads_total": len(leads_scoped),
            "qualified_leads": sum(1 for l in leads_scoped if (l.qualification_status or "").upper() in ("QUALIFIED", "MQL", "SQL") or (l.lead_score or 0) >= 65),
            "open_deals_count": len(open_deals),
            "won_deals_count": len(won_deals),
            "lost_deals_count": len(lost_deals),
            "total_deals_count": len(deals_scoped),
            "win_rate_pct": win_rate_pct,
            "lead_conversion_rate_pct": lead_conversion_rate_pct,
            "won_revenue_brl": won_deals_revenue,
            "pipeline_open_value_brl": pipeline_open_value_brl,
            "pipeline_weighted_brl": pipeline_weighted_brl,
            "avg_ticket_brl": avg_ticket_brl,
            "formula_win_rate": "Negócios ganhos ÷ Negócios encerrados (ganhos + perdidos), ou total de negócios quando não há perdidos.",
            "formula_lead_conversion": "Negócios ganhos ÷ Total de leads no mesmo período e modo.",
            "formula_avg_ticket": "Valor somado dos negócios ganhos ÷ Quantidade de negócios ganhos.",
        },
        "marketing": {
            "campaigns_total": len(campaigns),
            "campaigns_active": len(campaigns_active),
            "content_factory_total": len(cf_items),
            "content_factory_drafts": len(cf_drafts),
            "content_factory_ready": len(cf_ready),
            "content_factory_published": len(cf_published),
            "calendar_total": len(cal_items),
            "calendar_pending_approval": len(cal_pending_approval),
            "calendar_published": len(cal_published),
            "seo_articles_count": seo_articles_count,
            "seo_audits_count": seo_audits_count,
            "creative_assets_count": creative_assets_count,
            "copy_items_count": copy_items_count,
            "total_content_pieces": len(cf_items) + len(cal_items),
            "total_marketing_artifacts": len(cf_items) + len(cal_items) + seo_articles_count + creative_assets_count + copy_items_count,
        },
        "approvals": {
            "pending_requests_count": len(pending_app_reqs),
            "pending_calendar_count": len(unlinked_cal_pending),
            "pending_total": len(pending_app_reqs) + len(unlinked_cal_pending),
        },
        "operations": {
            "automations_total": len(rules),
            "automations_active": len(active_rules),
            "automations_failed_rules": len(failed_rules),
            "failed_executions_count": exec_failures,
            "agent_blocked_or_failed_count": agent_blocked,
            "open_alerts_count": open_alerts,
            "open_incidents_count": open_incidents_count,
            "open_circuit_breakers": open_circuits,
            "ai_recent_errors_count": ai_recent_errors,
            "has_critical_incidents": bool(open_incidents_count or len(failed_rules) or open_circuits),
        },
        "nps": nps_pack,
    }
