from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import (
    LocalCommunicationQueue,
    LocalDiscoveryCache,
    LocalLead,
    LocalLeadConsent,
    LocalLeadSuppression,
    LocalProspectingConfig,
    LocalProspectingSearch,
    LocalSchedulerRun,
    Tenant,
)
from app.services.local_leads.engine import (
    _utc_naive_now,
    get_local_leads_metrics,
    get_or_create_local_config,
    process_communication_queue,
    run_local_discovery_search,
)
from app.services.local_leads.phone_and_scoring import (
    build_dedupe_fingerprint,
    calculate_local_lead_quality_score,
    normalize_br_phone,
)
from app.services.plans_and_audit import record_audit_log

logger = logging.getLogger("union_growth_os.local_leads.scheduler")

LOCAL_LEADS_ROUTINE_CATALOG: list[dict[str, Any]] = [
    {
        "key": "local_leads_scheduled_searches",
        "name": "Coleta Agendada Responsável",
        "description": "Executa buscas locais ativas com agendamento configurado respeitando cache e rate limit.",
        "interval_label": "A cada 6 horas",
        "apscheduler_job_id": "local_leads_scheduled_and_lgpd_6h",
    },
    {
        "key": "local_leads_responsible_refresh",
        "name": "Processamento da Fila de Comunicação",
        "description": "Processa fila autorizada respeitando horário comercial, consentimento e limite diário.",
        "interval_label": "A cada 15 minutos",
        "apscheduler_job_id": "local_leads_queue_and_refresh_15m",
    },
    {
        "key": "local_leads_deduplication",
        "name": "Deduplicação de Base Local",
        "description": "Normaliza E.164/fingerprint e sinaliza eventuais registros duplicados sem perder consentimento.",
        "interval_label": "A cada 1 hora",
        "apscheduler_job_id": "local_leads_maintenance_1h",
    },
    {
        "key": "local_leads_requalification",
        "name": "Requalificação Verificável",
        "description": "Recalcula score de completude (0-100) conforme telefone, endereço, site, fonte e atualidade.",
        "interval_label": "A cada 1 hora",
        "apscheduler_job_id": "local_leads_maintenance_1h",
    },
    {
        "key": "local_leads_consistency_check",
        "name": "Auditoria de Consistência & Opt-out",
        "description": "Garante alinhamento entre lista de supressão, consentimentos e cancelamento imediato na fila.",
        "interval_label": "A cada 1 hora",
        "apscheduler_job_id": "local_leads_maintenance_1h",
    },
    {
        "key": "local_leads_cache_cleanup",
        "name": "Limpeza de Cache de Descoberta",
        "description": "Remove entradas expiradas do cache local de conectores públicos.",
        "interval_label": "A cada 1 hora",
        "apscheduler_job_id": "local_leads_maintenance_1h",
    },
    {
        "key": "local_leads_prospecting_report",
        "name": "Relatório Consolidado de Prospecção",
        "description": "Registra retrato operacional auditável dos KPIs por tenant.",
        "interval_label": "A cada 6 horas",
        "apscheduler_job_id": "local_leads_scheduled_and_lgpd_6h",
    },
    {
        "key": "local_leads_consent_audit",
        "name": "Auditoria de Retenção & Consentimento LGPD",
        "description": "Verifica prazos de retenção LGPD e integridade de consentimentos ativos/revogados.",
        "interval_label": "A cada 6 horas",
        "apscheduler_job_id": "local_leads_scheduled_and_lgpd_6h",
    },
]

_ROUTINE_KEYS = {item["key"] for item in LOCAL_LEADS_ROUTINE_CATALOG}


def _target_tenant_ids(db: Session, tenant_id: int | None) -> list[int]:
    if tenant_id is not None:
        return [int(tenant_id)]
    return [t.id for t in db.query(Tenant).all()]


def _exec_scheduled_searches(db: Session, tenant_id: int | None) -> tuple[int, str]:
    now = _utc_naive_now()
    processed = 0
    for tid in _target_tenant_ids(db, tenant_id):
        q = (
            db.query(LocalProspectingSearch)
            .filter(
                LocalProspectingSearch.tenant_id == tid,
                LocalProspectingSearch.status == "ACTIVE",
                LocalProspectingSearch.schedule_cron != "",
            )
            .all()
        )
        for job in q:
            if job.last_run_at and (now - job.last_run_at) < timedelta(hours=5):
                continue
            import json as _json

            try:
                sources = _json.loads(job.sources_json or '["openstreetmap"]')
            except Exception:
                sources = ["openstreetmap"]
            res = run_local_discovery_search(
                db,
                tenant_id=tid,
                actor="scheduler:local_leads_scheduled_searches",
                city=job.city,
                state=job.state,
                category=job.category,
                subcategory=job.subcategory,
                radius_km=job.radius_km,
                max_results=job.max_results,
                sources=sources,
                schedule_cron=job.schedule_cron,
                search_id=job.id,
            )
            processed += int(res.get("found_count") or 0)
    return processed, f"Buscas agendadas verificadas; {processed} leads processados."


def _exec_responsible_refresh(db: Session, tenant_id: int | None) -> tuple[int, str]:
    total_processed = 0
    sent = 0
    blocked = 0
    for tid in _target_tenant_ids(db, tenant_id):
        res = process_communication_queue(db, tenant_id=tid, actor="scheduler:local_leads_responsible_refresh")
        total_processed += int(res.get("processed") or 0)
        sent += int(res.get("sent") or 0)
        blocked += int(res.get("blocked") or 0)
    return total_processed, f"Fila processada: {total_processed} itens ({sent} enviados, {blocked} bloqueados)."


def _exec_deduplication(db: Session, tenant_id: int | None) -> tuple[int, str]:
    fixed = 0
    for tid in _target_tenant_ids(db, tenant_id):
        leads = db.query(LocalLead).filter(LocalLead.tenant_id == tid).order_by(LocalLead.id.asc()).all()
        seen_phones: set[str] = set()
        for lead in leads:
            if not lead.dedupe_fingerprint:
                lead.dedupe_fingerprint = build_dedupe_fingerprint(lead.business_name, lead.city, lead.state)
                fixed += 1
            if lead.phone_original and not lead.phone_e164:
                p = normalize_br_phone(lead.phone_original, "BR")
                if p["phone_valid"] and p["phone_e164"] and p["phone_e164"] not in seen_phones:
                    lead.phone_e164 = p["phone_e164"]
                    lead.phone_country = p["phone_country"]
                    lead.phone_type = p["phone_type"]
                    lead.phone_valid = True
                    fixed += 1
            if lead.phone_e164:
                seen_phones.add(lead.phone_e164)
        db.commit()
    return fixed, f"Deduplicação/normalização executada: {fixed} registros ajustados."


def _exec_requalification(db: Session, tenant_id: int | None) -> tuple[int, str]:
    import json as _json

    updated = 0
    for tid in _target_tenant_ids(db, tenant_id):
        leads = db.query(LocalLead).filter(LocalLead.tenant_id == tid).all()
        for lead in leads:
            score, bd = calculate_local_lead_quality_score(
                business_name=lead.business_name,
                category=lead.category,
                phone_valid=bool(lead.phone_valid),
                address=lead.address,
                city=lead.city,
                website=lead.website,
                source_name=lead.source_name,
                source_url=lead.source_url,
                discovered_at=lead.discovered_at,
            )
            if score != lead.qualification_score:
                lead.qualification_score = score
                lead.score_breakdown_json = _json.dumps(bd)
                updated += 1
            if lead.status == "NEW" and not lead.phone_valid:
                lead.status = "INCOMPLETE"
                updated += 1
            elif lead.status in ("NEW", "INCOMPLETE") and lead.phone_valid and score >= 60:
                lead.status = "QUALIFIED"
                updated += 1
        db.commit()
    return updated, f"Requalificação concluída: {updated} leads atualizados."


def _exec_consistency_check(db: Session, tenant_id: int | None) -> tuple[int, str]:
    corrected = 0
    for tid in _target_tenant_ids(db, tenant_id):
        sup_phones = {
            s.phone_e164
            for s in db.query(LocalLeadSuppression).filter(LocalLeadSuppression.tenant_id == tid).all()
            if s.phone_e164
        }
        if sup_phones:
            leads = (
                db.query(LocalLead)
                .filter(LocalLead.tenant_id == tid, LocalLead.phone_e164.in_(list(sup_phones)))
                .all()
            )
            for lead in leads:
                if lead.whatsapp_status != "OPT_OUT" or lead.status != "OPT_OUT":
                    lead.whatsapp_status = "OPT_OUT"
                    lead.status = "OPT_OUT"
                    corrected += 1
                cancelled = (
                    db.query(LocalCommunicationQueue)
                    .filter(
                        LocalCommunicationQueue.tenant_id == tid,
                        LocalCommunicationQueue.lead_id == lead.id,
                        LocalCommunicationQueue.status.in_(["QUEUED", "PENDING_CONFIGURATION"]),
                    )
                    .update({"status": "CANCELLED", "last_error": "Consistência opt-out"}, synchronize_session=False)
                )
                corrected += int(cancelled or 0)
        db.commit()
    return corrected, f"Auditoria de consistência concluída: {corrected} ajustes aplicados."


def _exec_cache_cleanup(db: Session, _tenant_id: int | None) -> tuple[int, str]:
    now = _utc_naive_now()
    removed = (
        db.query(LocalDiscoveryCache)
        .filter(LocalDiscoveryCache.expires_at < now)
        .delete(synchronize_session=False)
    )
    db.commit()
    return int(removed or 0), f"Limpeza de cache: {int(removed or 0)} entradas expiradas removidas."


def _exec_prospecting_report(db: Session, tenant_id: int | None) -> tuple[int, str]:
    reported = 0
    for tid in _target_tenant_ids(db, tenant_id):
        metrics = get_local_leads_metrics(db, tid)
        record_audit_log(
            db,
            tenant_id=tid,
            user_id=None,
            actor="scheduler:local_leads_prospecting_report",
            action="LOCAL_LEADS_CONSOLIDATED_REPORT",
            resource_type="local_leads_metrics",
            details=metrics.get("kpis", {}),
        )
        reported += 1
    return reported, f"Relatório consolidado gerado para {reported} tenant(s)."


def _exec_consent_audit(db: Session, tenant_id: int | None) -> tuple[int, str]:
    now = _utc_naive_now()
    audited = 0
    for tid in _target_tenant_ids(db, tenant_id):
        cfg = get_or_create_local_config(db, tid)
        retention_days = max(30, int(cfg.retention_days or 180))
        leads = db.query(LocalLead).filter(LocalLead.tenant_id == tid).all()
        for lead in leads:
            if not lead.retention_until and lead.discovered_at:
                lead.retention_until = lead.discovered_at + timedelta(days=retention_days)
                audited += 1
            if lead.whatsapp_status == "CONSENT_RECORDED":
                has_active_consent = (
                    db.query(LocalLeadConsent)
                    .filter(
                        LocalLeadConsent.tenant_id == tid,
                        LocalLeadConsent.lead_id == lead.id,
                        LocalLeadConsent.consent_status == "GRANTED",
                        LocalLeadConsent.revoked_at.is_(None),
                    )
                    .first()
                )
                if not has_active_consent:
                    lead.whatsapp_status = "UNVERIFIED"
                    if lead.status == "AUTHORIZED":
                        lead.status = "AWAITING_CONSENT"
                    audited += 1
            if lead.retention_until and lead.retention_until < now:
                # Termos Google Maps Platform: após 30 dias limpa coordenadas/cache mantendo apenas Place ID
                if getattr(lead, "retention_policy_type", "") == "GOOGLE_MAPS_PLATFORM_LIMITED" and lead.latitude is not None:
                    lead.latitude = None
                    lead.longitude = None
                    audited += 1
                elif lead.status in ("NEW", "INCOMPLETE"):
                    lead.status = "NOT_INTERESTED"
                    audited += 1
        db.commit()
    return audited, f"Auditoria de consentimento/retenção LGPD: {audited} verificações aplicadas."


_ROUTINE_HANDLERS = {
    "local_leads_scheduled_searches": _exec_scheduled_searches,
    "local_leads_responsible_refresh": _exec_responsible_refresh,
    "local_leads_deduplication": _exec_deduplication,
    "local_leads_requalification": _exec_requalification,
    "local_leads_consistency_check": _exec_consistency_check,
    "local_leads_cache_cleanup": _exec_cache_cleanup,
    "local_leads_prospecting_report": _exec_prospecting_report,
    "local_leads_consent_audit": _exec_consent_audit,
}


def run_local_leads_routine(
    db: Session,
    routine_key: str,
    *,
    tenant_id: int | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    if routine_key not in _ROUTINE_KEYS:
        raise ValueError(f"Rotina desconhecida: {routine_key}")

    # Se chamado pelo scheduler global sem tenant_id (exceto limpeza de cache público), isola uma execução por tenant
    if tenant_id is None and routine_key != "local_leads_cache_cleanup":
        tids = _target_tenant_ids(db, None)
        per_tenant_results = [
            run_local_leads_routine(
                db,
                routine_key,
                tenant_id=t_id,
                idempotency_key=f"{idempotency_key}:t{t_id}" if idempotency_key else None,
            )
            for t_id in tids
        ]
        return {
            "routine_key": routine_key,
            "status": "COMPLETED",
            "tenants_processed": len(per_tenant_results),
            "records_processed": sum(int(r.get("records_processed") or 0) for r in per_tenant_results),
            "summary": f"Execução isolada em {len(per_tenant_results)} tenant(s).",
        }

    idem = (idempotency_key or f"{routine_key}:{uuid.uuid4().hex[:12]}")[:120]
    if idempotency_key:
        q_ex = db.query(LocalSchedulerRun).filter(
            LocalSchedulerRun.routine_key == routine_key,
            LocalSchedulerRun.idempotency_key == idem,
        )
        if tenant_id is not None:
            q_ex = q_ex.filter(LocalSchedulerRun.tenant_id == tenant_id)
        else:
            q_ex = q_ex.filter(LocalSchedulerRun.tenant_id.is_(None))
        existing = q_ex.first()
        if existing:
            return {
                "id": existing.id,
                "routine_key": existing.routine_key,
                "status": "SKIPPED",
                "idempotent_replay": True,
                "records_processed": existing.records_processed,
                "summary": existing.summary,
            }

    run_row = LocalSchedulerRun(
        tenant_id=tenant_id,
        routine_key=routine_key,
        status="RUNNING",
        idempotency_key=idem,
        started_at=_utc_naive_now(),
    )
    db.add(run_row)
    db.commit()
    db.refresh(run_row)

    t0 = time.perf_counter()
    retries_used = 0
    error_count = 0
    processed = 0
    summary = ""
    status = "COMPLETED"

    handler = _ROUTINE_HANDLERS[routine_key]
    for attempt in range(2):
        try:
            processed, summary = handler(db, tenant_id)
            break
        except Exception as exc:
            error_count += 1
            if attempt == 0:
                retries_used += 1
                logger.warning("LocalLeads routine %s retry after error: %s", routine_key, type(exc).__name__)
                db.rollback()
                continue
            status = "FAILED"
            summary = f"Falha controlada: {type(exc).__name__}"
            logger.error("LocalLeads routine %s failed: %s", routine_key, type(exc).__name__)

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    run_row.status = status
    run_row.duration_ms = duration_ms
    run_row.records_processed = processed
    run_row.error_count = error_count
    run_row.retries_used = retries_used
    run_row.summary = summary[:1000]
    run_row.finished_at = _utc_naive_now()
    db.commit()

    return {
        "id": run_row.id,
        "tenant_id": run_row.tenant_id,
        "routine_key": run_row.routine_key,
        "status": run_row.status,
        "duration_ms": run_row.duration_ms,
        "records_processed": run_row.records_processed,
        "error_count": run_row.error_count,
        "retries_used": run_row.retries_used,
        "summary": run_row.summary,
    }


def get_local_leads_routines_status(db: Session, tenant_id: int | None = None) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in LOCAL_LEADS_ROUTINE_CATALOG:
        q = db.query(LocalSchedulerRun).filter(LocalSchedulerRun.routine_key == item["key"])
        if tenant_id is not None:
            q = q.filter(LocalSchedulerRun.tenant_id == tenant_id)
        else:
            q = q.filter(LocalSchedulerRun.tenant_id.is_(None))
        latest = q.order_by(LocalSchedulerRun.id.desc()).first()
        result.append(
            {
                **item,
                "latest_run": (
                    {
                        "id": latest.id,
                        "status": latest.status,
                        "duration_ms": latest.duration_ms,
                        "records_processed": latest.records_processed,
                        "error_count": latest.error_count,
                        "retries_used": latest.retries_used,
                        "summary": latest.summary,
                        "started_at": latest.started_at.isoformat() if latest.started_at else None,
                        "finished_at": latest.finished_at.isoformat() if latest.finished_at else None,
                    }
                    if latest
                    else None
                ),
            }
        )
    return result


def run_scheduler_tick_group(routine_keys: list[str], slot_prefix: str) -> None:
    """Callback seguro executado pelo APScheduler nativo dentro do processo principal."""
    from app.core.database import SessionLocal

    if not settings.SCHEDULER_ENABLED:
        return
    slot_tag = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    db = SessionLocal()
    try:
        for rk in routine_keys:
            run_local_leads_routine(
                db,
                rk,
                tenant_id=None,
                idempotency_key=f"{slot_prefix}:{rk}:{slot_tag}",
            )
    except Exception as exc:
        logger.warning("LocalLeads APScheduler group %s error: %s", slot_prefix, exc)
    finally:
        db.close()
