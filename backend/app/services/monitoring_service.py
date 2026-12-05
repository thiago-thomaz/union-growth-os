"""UNION GROWTH OS — CONTINUOUS NATIVE MONITORING, TELEMETRY & SAFE SELF-RECOVERY."""

from __future__ import annotations

import json
import os
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import load_release_manifest, settings
from app.core.database import (
    check_db_health,
    create_database_backup,
    enforce_backup_retention,
    get_latest_backup_audit_summary,
    verify_backup_integrity,
)
from app.models.entities import (
    AutomationExecution,
    AutomationRule,
    BackupAuditRecord,
    MonitoringCheckRecord,
    MonitoringIncidentRecord,
    ReleaseRecord,
    SchedulerHeartbeat,
)

PROCESS_STARTED_AT = datetime.now(timezone.utc)
_TELEMETRY_LOCK = threading.Lock()
_HTTP_EVENTS: deque[dict[str, Any]] = deque(maxlen=1500)
_MONITORING_CYCLE_LOCK = threading.Lock()

INCIDENT_SEVERITY_POLICY = {
    "INFO": {"escalate": False, "cooldown_minutes": 30, "max_recovery_attempts": 1},
    "WARNING": {"escalate": False, "cooldown_minutes": 15, "max_recovery_attempts": 2},
    "ERROR": {"escalate": True, "cooldown_minutes": 10, "max_recovery_attempts": 3},
    "CRITICAL": {"escalate": True, "cooldown_minutes": 10, "max_recovery_attempts": 3},
}

ALLOWED_SAFE_RECOVERY_ACTIONS = (
    "sync_apscheduler_cron_jobs",
    "recover_missed_idempotent_runs",
    "release_stale_rule_concurrency_lock",
    "pause_chronically_failing_rule",
    "enforce_backup_retention_and_baseline_snapshot",
    "prune_monitoring_history",
)

PROHIBITED_RECOVERY_ACTIONS = (
    "restart_vps_or_docker_host",
    "delete_business_records",
    "downgrade_database_schema",
    "alter_external_projects_or_arena_play",
    "mutate_credentials_or_dns",
)


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def record_http_telemetry(path: str, status_code: int, latency_ms: float) -> None:
    """Registra telemetria HTTP em memória (janela deslizante sem armazenar tokens/PII)."""
    clean_path = (path or "/").split("?")[0][:120]
    with _TELEMETRY_LOCK:
        _HTTP_EVENTS.append(
            {
                "ts": time.time(),
                "path": clean_path,
                "status_code": int(status_code),
                "latency_ms": round(float(latency_ms), 2),
            }
        )


def get_http_telemetry_stats(window_minutes: int = 15) -> dict[str, Any]:
    """Calcula latência média/p95 e taxas 4xx/5xx na janela recente."""
    cutoff = time.time() - (window_minutes * 60)
    with _TELEMETRY_LOCK:
        events = list(_HTTP_EVENTS)
    recent = [e for e in events if e["ts"] >= cutoff]
    if not recent:
        return {
            "window_minutes": window_minutes,
            "requests_total": 0,
            "errors_5xx": 0,
            "errors_4xx": 0,
            "avg_latency_ms": 0.0,
            "p95_latency_ms": 0.0,
            "recent_5xx_paths": [],
        }

    latencies = sorted(e["latency_ms"] for e in recent)
    p95_idx = min(len(latencies) - 1, max(0, int(len(latencies) * 0.95) - 1))
    errs_5xx = [e for e in recent if e["status_code"] >= 500]
    errs_4xx = [e for e in recent if 400 <= e["status_code"] < 500]
    return {
        "window_minutes": window_minutes,
        "requests_total": len(recent),
        "errors_5xx": len(errs_5xx),
        "errors_4xx": len(errs_4xx),
        "avg_latency_ms": round(sum(latencies) / len(latencies), 2),
        "p95_latency_ms": round(latencies[p95_idx], 2),
        "recent_5xx_paths": [
            {"path": e["path"], "status_code": e["status_code"], "latency_ms": e["latency_ms"]}
            for e in errs_5xx[-5:]
        ],
    }


def _record_check(
    db: Session,
    *,
    service_name: str,
    status: str,
    severity: str,
    latency_ms: float,
    source: str,
    error_message: str = "",
    details: dict[str, Any] | None = None,
) -> MonitoringCheckRecord:
    rec = MonitoringCheckRecord(
        service_name=service_name[:80],
        status=status[:30],
        severity=severity[:20],
        latency_ms=round(float(latency_ms), 2),
        source=source[:40],
        version=settings.APP_VERSION,
        git_commit=os.getenv("SOURCE_COMMIT", "local")[:80],
        error_message=(error_message or "")[:1000],
        details_json=json.dumps(details or {}, ensure_ascii=False),
    )
    db.add(rec)
    return rec


def _open_or_update_incident(
    db: Session,
    *,
    incident_key: str,
    service_name: str,
    severity: str,
    title: str,
    description: str,
    error_text: str = "",
) -> tuple[MonitoringIncidentRecord, bool]:
    """Deduplica incidente por chave, respeita cooldown e limita tentativas máximas."""
    now = _utcnow_naive()
    policy = INCIDENT_SEVERITY_POLICY.get(severity, INCIDENT_SEVERITY_POLICY["WARNING"])
    inc = db.query(MonitoringIncidentRecord).filter(MonitoringIncidentRecord.incident_key == incident_key).first()

    if inc:
        inc.last_seen_at = now
        inc.version = settings.APP_VERSION
        inc.git_commit = os.getenv("SOURCE_COMMIT", "local")[:80]
        inc.last_error = (error_text or description)[:1000]
        if inc.status == "RESOLVED":
            # Reabertura após novo evento
            inc.status = "OPEN"
            inc.severity = severity
            inc.occurrences = (inc.occurrences or 0) + 1
            inc.recovery_attempts = 0
            inc.resolved_at = None
            inc.resolution_note = ""
            inc.cooldown_until = now + timedelta(minutes=policy["cooldown_minutes"])
            return inc, True

        # Ainda aberto: não spammar dentro do cooldown
        inc.occurrences = (inc.occurrences or 0) + 1
        inc.severity = severity
        can_recover = (
            (inc.recovery_attempts or 0) < (inc.max_recovery_attempts or policy["max_recovery_attempts"])
            and (inc.cooldown_until is None or now >= inc.cooldown_until)
        )
        return inc, can_recover

    inc = MonitoringIncidentRecord(
        incident_key=incident_key[:120],
        service_name=service_name[:80],
        severity=severity[:20],
        status="OPEN",
        title=title[:255],
        description=description[:1500],
        occurrences=1,
        recovery_attempts=0,
        max_recovery_attempts=policy["max_recovery_attempts"],
        cooldown_until=now + timedelta(minutes=policy["cooldown_minutes"]),
        last_error=(error_text or "")[:1000],
        version=settings.APP_VERSION,
        git_commit=os.getenv("SOURCE_COMMIT", "local")[:80],
        first_seen_at=now,
        last_seen_at=now,
    )
    db.add(inc)
    db.flush()
    return inc, True


def _resolve_incident_if_open(db: Session, incident_key: str, resolution_note: str) -> bool:
    inc = (
        db.query(MonitoringIncidentRecord)
        .filter(
            MonitoringIncidentRecord.incident_key == incident_key,
            MonitoringIncidentRecord.status != "RESOLVED",
        )
        .first()
    )
    if not inc:
        return False
    inc.status = "RESOLVED"
    inc.resolved_at = _utcnow_naive()
    inc.resolution_note = resolution_note[:1000]
    return True


def prune_monitoring_history(
    db: Session,
    check_retention_days: int = 14,
    incident_retention_days: int = 30,
    min_checks_kept: int = 200,
) -> dict[str, int]:
    """Limita crescimento das tabelas de monitoramento preservando sempre trilha mínima."""
    total_checks = db.query(MonitoringCheckRecord).count()
    removed_checks = 0
    if total_checks > min_checks_kept:
        cutoff_checks = _utcnow_naive() - timedelta(days=check_retention_days)
        keep_ids = [
            row[0]
            for row in db.query(MonitoringCheckRecord.id)
            .order_by(MonitoringCheckRecord.id.desc())
            .limit(min_checks_kept)
            .all()
        ]
        q = db.query(MonitoringCheckRecord).filter(MonitoringCheckRecord.created_at < cutoff_checks)
        if keep_ids:
            q = q.filter(~MonitoringCheckRecord.id.in_(keep_ids))
        removed_checks = q.delete(synchronize_session=False)

    cutoff_inc = _utcnow_naive() - timedelta(days=incident_retention_days)
    removed_incidents = (
        db.query(MonitoringIncidentRecord)
        .filter(
            MonitoringIncidentRecord.status == "RESOLVED",
            MonitoringIncidentRecord.resolved_at != None,  # noqa: E711
            MonitoringIncidentRecord.resolved_at < cutoff_inc,
        )
        .delete(synchronize_session=False)
    )
    return {"pruned_checks": int(removed_checks or 0), "pruned_incidents": int(removed_incidents or 0)}


def _probe_public_targets() -> list[dict[str, Any]]:
    targets = [settings.PUBLIC_URL]
    alt = "https://uniongrowth.72.62.13.62.sslip.io"
    if alt.rstrip("/") not in {t.rstrip("/") for t in targets if t}:
        targets.append(alt)

    results = []
    with httpx.Client(timeout=4.5, follow_redirects=True) as client:
        for base in targets:
            if not base:
                continue
            item: dict[str, Any] = {"url": base, "healthy": False, "status_code": 0, "latency_ms": 0.0, "version": "", "git_commit": ""}
            t0 = time.perf_counter()
            try:
                r = client.get(f"{base.rstrip('/')}/health")
                item["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                item["status_code"] = r.status_code
                if r.status_code == 200:
                    payload = r.json()
                    item["version"] = str(payload.get("version") or "")
                    item["git_commit"] = str(payload.get("git_commit") or "")
                    item["healthy"] = payload.get("status") == "ok" and payload.get("database", {}).get("is_fallback") is False
            except Exception as exc:
                item["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
                item["error"] = str(exc)[:200]
            results.append(item)
    return results


def run_continuous_monitoring_cycle(
    db: Session,
    *,
    source: str = "SCHEDULER",
    check_public_urls: bool = False,
) -> dict[str, Any]:
    """Executa ciclo de monitoramento contínuo, detecção de anomalias e autorrecuperação segura."""
    from app.services.automation_scheduler import (
        get_scheduler_detailed_metrics,
        recover_missed_runs,
        release_stale_rule_locks,
        sync_cron_jobs,
    )

    if not _MONITORING_CYCLE_LOCK.acquire(blocking=False):
        return {"status": "SKIPPED_CONCURRENT", "checked_at": datetime.now(timezone.utc).isoformat()}

    try:
        actions_taken: list[dict[str, Any]] = []
        checks_recorded: list[dict[str, Any]] = []
        now_utc = datetime.now(timezone.utc)
        now_naive = _utcnow_naive()

        # 1. PostgreSQL & Fallback
        t0 = time.perf_counter()
        db_info = check_db_health()
        db_latency = round((time.perf_counter() - t0) * 1000, 2)
        if db_info.get("status") != "healthy":
            _record_check(
                db, service_name="postgresql", status="ERROR", severity="CRITICAL", latency_ms=db_latency,
                source=source, error_message=str(db_info.get("error", "Database unreachable")), details=db_info,
            )
            _open_or_update_incident(
                db, incident_key="db_unreachable", service_name="postgresql", severity="CRITICAL",
                title="PostgreSQL indisponível", description="Falha de conectividade em check SELECT 1.", error_text=str(db_info.get("error", "")),
            )
        elif db_info.get("is_fallback") and settings.ENVIRONMENT.lower() == "production":
            _record_check(
                db, service_name="postgresql", status="DEGRADED", severity="ERROR", latency_ms=db_latency,
                source=source, error_message="SQLite fallback ativo em produção", details=db_info,
            )
            _open_or_update_incident(
                db, incident_key="db_unexpected_fallback", service_name="postgresql", severity="ERROR",
                title="Banco operando em fallback SQLite inesperado", description="PostgreSQL primário não assumiu conexão.",
            )
        else:
            _record_check(db, service_name="postgresql", status="OK", severity="INFO", latency_ms=db_latency, source=source, details=db_info)
            _resolve_incident_if_open(db, "db_unreachable", "PostgreSQL respondeu normalmente ao SELECT 1.")
            _resolve_incident_if_open(db, "db_unexpected_fallback", "PostgreSQL primário ativo (is_fallback=false).")
        checks_recorded.append({"service": "postgresql", "status": db_info.get("status"), "latency_ms": db_latency})

        # 2. APScheduler & Jobs + Autorrecuperação Segura
        t0 = time.perf_counter()
        released_locks = release_stale_rule_locks(max_age_seconds=300)
        if released_locks:
            actions_taken.append({"action": "release_stale_rule_concurrency_lock", "released_rule_ids": released_locks})

        sched_metrics = get_scheduler_detailed_metrics(db)
        sched_latency = round((time.perf_counter() - t0) * 1000, 2)
        sched_ok = bool(sched_metrics.get("running")) if settings.SCHEDULER_ENABLED else True
        duplicate_jobs = sched_metrics.get("duplicate_job_ids", [])
        delayed_jobs = sched_metrics.get("delayed_jobs", [])
        recent_failed = sched_metrics.get("failed_executions_last_hour", 0)
        cron_sync_mismatch = sched_metrics.get("cron_sync_mismatch", False)

        sched_status = "OK"
        sched_severity = "INFO"
        if not sched_ok or duplicate_jobs or recent_failed >= 5 or cron_sync_mismatch:
            sched_status = "DEGRADED"
            sched_severity = "ERROR" if (not sched_ok or recent_failed >= 5) else "WARNING"

        _record_check(
            db, service_name="apscheduler", status=sched_status, severity=sched_severity, latency_ms=sched_latency,
            source=source, details=sched_metrics,
        )

        if cron_sync_mismatch and sched_metrics.get("running"):
            inc, should_heal = _open_or_update_incident(
                db, incident_key="scheduler_sync_mismatch", service_name="apscheduler", severity="WARNING",
                title="Descompasso entre regras CRON no banco e jobs APScheduler",
                description="Regras ativas não estavam sincronizadas integralmente no scheduler.",
            )
            if should_heal:
                synced = sync_cron_jobs(db)
                inc.recovery_attempts = (inc.recovery_attempts or 0) + 1
                inc.status = "RECOVERING"
                inc.cooldown_until = now_naive + timedelta(minutes=10)
                actions_taken.append({"action": "sync_apscheduler_cron_jobs", "synced_jobs": synced})
        else:
            _resolve_incident_if_open(db, "scheduler_sync_mismatch", "Jobs CRON do APScheduler sincronizados.")

        if delayed_jobs and sched_metrics.get("running"):
            inc, should_heal = _open_or_update_incident(
                db, incident_key="scheduler_delayed_jobs", service_name="apscheduler", severity="WARNING",
                title=f"{len(delayed_jobs)} job(s) com janela em atraso detectada",
                description=f"Jobs atrasados: {', '.join(d['id'] for d in delayed_jobs[:5])}",
            )
            if should_heal:
                recovered = recover_missed_runs(db, lookback_hours=24)
                inc.recovery_attempts = (inc.recovery_attempts or 0) + 1
                inc.cooldown_until = now_naive + timedelta(minutes=15)
                actions_taken.append({"action": "recover_missed_idempotent_runs", "recovered_count": len(recovered)})
        else:
            _resolve_incident_if_open(db, "scheduler_delayed_jobs", "Nenhum job atrasado além do limite.")

        # Auto-pausa segura apenas para regra isolada falhando repetidamente (>= 5 falhas em 30min)
        noisy_cutoff = now_naive - timedelta(minutes=30)
        failed_execs = (
            db.query(AutomationExecution)
            .filter(AutomationExecution.status == "FAILED", AutomationExecution.finished_at >= noisy_cutoff)
            .all()
        )
        failures_by_rule: dict[int, int] = {}
        for ex in failed_execs:
            failures_by_rule[ex.rule_id] = failures_by_rule.get(ex.rule_id, 0) + 1
        for rid, fail_cnt in failures_by_rule.items():
            if fail_cnt >= 5:
                rule = db.query(AutomationRule).filter(AutomationRule.id == rid, AutomationRule.is_active == True).first()  # noqa: E712
                if rule and rule.code_key not in ("daily_ceo_briefing_08h", "weekly_database_backup_sun"):
                    inc, should_heal = _open_or_update_incident(
                        db, incident_key=f"rule_storm_{rid}", service_name="apscheduler", severity="ERROR",
                        title=f"Automação '{rule.code_key}' em falha recorrente ({fail_cnt}x / 30min)",
                        description="Pausa preventiva segura aplicada para interromper cascata de falhas.",
                    )
                    if should_heal:
                        rule.is_active = False
                        rule.last_status = "AUTO_PAUSED_BY_MONITOR"
                        sync_cron_jobs(db)
                        inc.recovery_attempts = (inc.recovery_attempts or 0) + 1
                        inc.status = "RESOLVED"
                        inc.resolved_at = now_naive
                        inc.resolution_note = f"Regra #{rid} pausada com segurança até inspeção."
                        actions_taken.append({"action": "pause_chronically_failing_rule", "rule_id": rid, "failures": fail_cnt})

        checks_recorded.append({"service": "apscheduler", "status": sched_status, "jobs_count": sched_metrics.get("jobs_count", 0)})

        # 3. Paridade SemVer / Release Manifest
        manifest = load_release_manifest()
        manifest_ver = str(manifest.get("current_version") or "")
        version_match = manifest_ver == settings.APP_VERSION
        active_release = db.query(ReleaseRecord).filter(ReleaseRecord.version == settings.APP_VERSION).first()
        parity_status = "OK" if version_match and active_release else "DEGRADED"
        _record_check(
            db,
            service_name="version_parity",
            status=parity_status,
            severity="INFO" if parity_status == "OK" else "WARNING",
            latency_ms=1.0,
            source=source,
            details={"app_version": settings.APP_VERSION, "manifest_version": manifest_ver, "release_synced": bool(active_release)},
        )
        if not version_match:
            _open_or_update_incident(
                db, incident_key="version_manifest_mismatch", service_name="version_parity", severity="WARNING",
                title="Divergência SemVer entre APP_VERSION e release_manifest.json",
                description=f"APP_VERSION={settings.APP_VERSION} vs manifest={manifest_ver}",
            )
        else:
            _resolve_incident_if_open(db, "version_manifest_mismatch", f"Paridade SemVer confirmada em v{settings.APP_VERSION}.")
        checks_recorded.append({"service": "version_parity", "status": parity_status, "version": settings.APP_VERSION})

        # 4. Telemetria HTTP (5xx & Latência)
        http_stats = get_http_telemetry_stats(window_minutes=15)
        err5xx = http_stats["errors_5xx"]
        http_status = "ERROR" if err5xx >= 3 else "OK"
        http_sev = "CRITICAL" if err5xx >= 10 else ("ERROR" if err5xx >= 3 else "INFO")
        _record_check(
            db,
            service_name="api_http",
            status=http_status,
            severity=http_sev,
            latency_ms=http_stats["avg_latency_ms"],
            source=source,
            details=http_stats,
        )
        if err5xx >= 3:
            _open_or_update_incident(
                db, incident_key="http_5xx_spike", service_name="api_http", severity=http_sev,
                title=f"Pico de erros HTTP 500 detectado ({err5xx} nos últimos 15 min)",
                description=json.dumps(http_stats.get("recent_5xx_paths", []), ensure_ascii=False),
            )
        else:
            _resolve_incident_if_open(db, "http_5xx_spike", "Taxa de erros HTTP 5xx normalizada (<3/15m).")
        checks_recorded.append({"service": "api_http", "status": http_status, "errors_5xx_15m": err5xx})

        # 5. Backups & Retenção Segura Configurável + Notificação de Falhas
        purged = (
            enforce_backup_retention(
                retention_days=settings.BACKUP_RETENTION_DAYS,
                min_backups_kept=settings.BACKUP_MIN_KEPT,
            )
            if settings.BACKUP_AUTO_PURGE_ENABLED
            else []
        )
        if purged:
            actions_taken.append({"action": "enforce_backup_retention", "purged": purged})
        latest_bkp = get_latest_backup_audit_summary(db, include_paths=True)
        backup_error_detail = ""
        if not latest_bkp.get("local_file_exists") and source in ("SCHEDULER", "API"):
            try:
                snap = create_database_backup(db, tenant_id=None)
                actions_taken.append({"action": "create_missing_baseline_backup", "backup_file": snap.get("backup_file")})
                latest_bkp = get_latest_backup_audit_summary(db, include_paths=True)
            except Exception as bkp_exc:
                backup_error_detail = f"Falha ao criar snapshot automático: {type(bkp_exc).__name__}"

        bkp_ok = False if backup_error_detail else bool(latest_bkp.get("local_file_exists"))
        if latest_bkp.get("local_file_exists") and latest_bkp.get("local_latest_path"):
            try:
                latest_name = latest_bkp.get("local_latest_file")
                audit_row = (
                    db.query(BackupAuditRecord)
                    .filter(BackupAuditRecord.backup_file == latest_name)
                    .order_by(BackupAuditRecord.id.desc())
                    .first()
                )
                expected_sha = audit_row.sha256 if audit_row and audit_row.sha256 else None
                verif = verify_backup_integrity(latest_bkp["local_latest_path"], expected_sha256=expected_sha)
                bkp_ok = bool(verif.get("valid"))
                if not bkp_ok:
                    backup_error_detail = str(verif.get("error") or "Falha de integridade no backup.")
            except Exception as ver_exc:
                bkp_ok = False
                backup_error_detail = f"Erro de validação do backup: {type(ver_exc).__name__}"
        _record_check(
            db,
            service_name="backups",
            status="OK" if bkp_ok else "DEGRADED",
            severity="INFO" if bkp_ok else "ERROR",
            latency_ms=2.0,
            source=source,
            error_message=backup_error_detail,
            details={
                "local_files_count": latest_bkp.get("local_files_count", 0),
                "persistent_storage_detected": latest_bkp.get("persistent_storage_detected", False),
            },
        )
        if bkp_ok:
            _resolve_incident_if_open(db, "backup_missing_or_corrupt", "Snapshot e integridade SHA-256 verificados.")
            _resolve_incident_if_open(db, "backup_creation_failed", "Novo snapshot validado com sucesso.")
        else:
            from app.services.plans_and_audit import record_audit_log

            _open_or_update_incident(
                db,
                incident_key="backup_missing_or_corrupt",
                service_name="backups",
                severity="ERROR",
                title="Snapshot de backup local ausente, divergente no SHA-256 ou corrompido",
                description=backup_error_detail or "Verifique volume persistente /app/data/backups ou execute POST /api/v1/system/backup.",
            )
            record_audit_log(
                db,
                tenant_id=1,
                user_id=None,
                actor="system:monitoring_backups",
                action="SYSTEM_BACKUP_FAILURE_ALERT",
                resource_type="backup",
                details={"error": backup_error_detail or "Backup ausente ou inválido"},
            )
        checks_recorded.append({"service": "backups", "status": "OK" if bkp_ok else "DEGRADED"})

        # 6. Probe Público Dual-URL Opcional (on-demand)
        public_probes: list[dict[str, Any]] = []
        if check_public_urls:
            public_probes = _probe_public_targets()
            for pr in public_probes:
                pr_ok = bool(pr.get("healthy"))
                _record_check(
                    db,
                    service_name=f"endpoint:{pr['url'].replace('https://', '')[:45]}",
                    status="OK" if pr_ok else "ERROR",
                    severity="INFO" if pr_ok else "ERROR",
                    latency_ms=float(pr.get("latency_ms") or 0.0),
                    source=source,
                    error_message=str(pr.get("error") or ""),
                    details=pr,
                )

        # 7. Retenção segura dos logs de monitoramento
        prune_stats = prune_monitoring_history(db)
        db.commit()

        open_incidents = (
            db.query(MonitoringIncidentRecord)
            .filter(MonitoringIncidentRecord.status != "RESOLVED")
            .count()
        )
        overall_status = "OPERATIONAL"
        if db_info.get("status") != "healthy" or db_info.get("is_fallback") is True:
            overall_status = "DEGRADED"
        elif any(c["status"] in ("ERROR", "DEGRADED") for c in checks_recorded):
            overall_status = "ATTENTION"

        return {
            "checked_at": now_utc.isoformat(),
            "source": source,
            "overall_status": overall_status,
            "version": settings.APP_VERSION,
            "git_commit": os.getenv("SOURCE_COMMIT", "local"),
            "checks": checks_recorded,
            "public_probes": public_probes,
            "self_recovery_actions": actions_taken,
            "open_incidents_count": open_incidents,
            "prune_stats": prune_stats,
        }
    finally:
        _MONITORING_CYCLE_LOCK.release()


def get_monitoring_dashboard_payload(
    db: Session,
    tenant_id: int | None = None,
    include_platform_details: bool = False,
) -> dict[str, Any]:
    """
    Retorna visão consolidada de monitoramento separando estritamente:
    - Disponibilidade global de infraestrutura (não confidencial: status DB, scheduler engine, versão)
    - Dados isolados do tenant autenticado (backups, incidentes e regras do próprio tenant).
    Detalhes de infraestrutura global e incidentes de plataforma são restritos a include_platform_details=True.
    """
    from app.services.automation_scheduler import get_scheduler_detailed_metrics

    db_info = check_db_health()
    sched_metrics = get_scheduler_detailed_metrics(
        db,
        tenant_id=None if include_platform_details else tenant_id,
        include_platform_details=include_platform_details,
    )
    http_stats = get_http_telemetry_stats(window_minutes=15)
    if not include_platform_details:
        http_stats = {
            "window_minutes": http_stats.get("window_minutes", 15),
            "requests_total": http_stats.get("requests_total", 0),
            "errors_5xx": http_stats.get("errors_5xx", 0),
            "errors_4xx": http_stats.get("errors_4xx", 0),
            "avg_latency_ms": http_stats.get("avg_latency_ms", 0.0),
            "p95_latency_ms": http_stats.get("p95_latency_ms", 0.0),
        }

    latest_bkp = get_latest_backup_audit_summary(db, tenant_id=tenant_id, include_paths=False)

    recent_checks = (
        db.query(MonitoringCheckRecord)
        .order_by(MonitoringCheckRecord.id.desc())
        .limit(40)
        .all()
    )
    ok_checks = sum(1 for c in recent_checks if c.status == "OK")
    observed_uptime_pct = round((ok_checks / len(recent_checks)) * 100, 1) if recent_checks else 100.0

    q_inc = db.query(MonitoringIncidentRecord)
    if include_platform_details and tenant_id is not None:
        q_inc = q_inc.filter((MonitoringIncidentRecord.tenant_id == tenant_id) | (MonitoringIncidentRecord.tenant_id.is_(None)))
    elif tenant_id is not None:
        q_inc = q_inc.filter(MonitoringIncidentRecord.tenant_id == tenant_id)
    incidents = q_inc.order_by(MonitoringIncidentRecord.last_seen_at.desc()).limit(25).all()
    open_incidents = [i for i in incidents if i.status != "RESOLVED"]

    uptime_seconds = int((datetime.now(timezone.utc) - PROCESS_STARTED_AT).total_seconds())
    has_critical_open = any(i.severity in ("CRITICAL", "ERROR") for i in open_incidents)
    overall_status = "DEGRADED" if (db_info.get("status") != "healthy" or db_info.get("is_fallback") or has_critical_open) else (
        "ATTENTION" if open_incidents else "OPERATIONAL"
    )

    q_bkp = db.query(BackupAuditRecord)
    if tenant_id is not None:
        q_bkp = q_bkp.filter(BackupAuditRecord.tenant_id == tenant_id)
    recent_backups = q_bkp.order_by(BackupAuditRecord.id.desc()).limit(10).all()

    return {
        "scope": "PLATFORM_GLOBAL" if include_platform_details else "TENANT_ISOLATED",
        "tenant_id": tenant_id,
        "overall_status": overall_status,
        "observed_uptime_pct": observed_uptime_pct,
        "process_uptime_seconds": uptime_seconds,
        "last_check_at": recent_checks[0].created_at.isoformat() if recent_checks and recent_checks[0].created_at else None,
        "version": settings.APP_VERSION,
        "git_tag": f"v{settings.APP_VERSION}",
        "git_commit": os.getenv("SOURCE_COMMIT", "local"),
        "environment": settings.ENVIRONMENT,
        "database": db_info,
        "scheduler": sched_metrics,
        "http_telemetry": http_stats,
        "backups": {
            **latest_bkp,
            "recent_audits": [
                {
                    "id": b.id,
                    "tenant_id": b.tenant_id,
                    "backup_file": b.backup_file,
                    "size_bytes": b.size_bytes,
                    "sha256": b.sha256,
                    "total_records": b.total_records,
                    "tables_count": b.tables_count,
                    "restore_verified": b.restore_verified,
                    "restore_verified_at": b.restore_verified_at.isoformat() if b.restore_verified_at else None,
                    "created_at": b.created_at.isoformat() if b.created_at else None,
                }
                for b in recent_backups
            ],
        },
        "incidents": [
            {
                "id": i.id,
                "incident_key": i.incident_key,
                "service_name": i.service_name,
                "severity": i.severity,
                "status": i.status,
                "title": i.title,
                "description": i.description,
                "occurrences": i.occurrences,
                "recovery_attempts": i.recovery_attempts,
                "max_recovery_attempts": i.max_recovery_attempts,
                "resolution_note": i.resolution_note,
                "first_seen_at": i.first_seen_at.isoformat() if i.first_seen_at else None,
                "last_seen_at": i.last_seen_at.isoformat() if i.last_seen_at else None,
                "resolved_at": i.resolved_at.isoformat() if i.resolved_at else None,
            }
            for i in incidents
        ],
        "open_incidents_count": len(open_incidents),
        "recent_checks": (
            [
                {
                    "id": c.id,
                    "service_name": c.service_name,
                    "status": c.status,
                    "severity": c.severity,
                    "latency_ms": c.latency_ms,
                    "source": c.source,
                    "version": c.version,
                    "error_message": c.error_message if include_platform_details else "",
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                }
                for c in recent_checks[:20]
            ]
            if include_platform_details
            else [
                {
                    "id": c.id,
                    "service_name": c.service_name,
                    "status": c.status,
                    "severity": c.severity,
                    "latency_ms": c.latency_ms,
                    "version": c.version,
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                }
                for c in recent_checks[:10]
                if c.service_name in ("postgresql", "apscheduler", "version_parity")
            ]
        ),
        "recovery_policy": {
            "severity_levels": INCIDENT_SEVERITY_POLICY,
            "allowed_actions": list(ALLOWED_SAFE_RECOVERY_ACTIONS),
            "prohibited_actions": list(PROHIBITED_RECOVERY_ACTIONS),
        },
        "separation_disclaimer": (
            "Disponibilidade operacional (health/uptime/DB/scheduler) mede saúde em execução e NÃO se confunde com o "
            "Scorecard de Maturidade (OAuths, BYO LLM e billing) nem com IA generativa."
        ),
    }
