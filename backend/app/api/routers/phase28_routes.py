"""Modular FastAPI sub-router for Phase 28 capabilities — UNION GROWTH OS v2.5.0."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_active_tenant_id, get_current_user, require_roles
from app.models.entities import MarketingAutonomousCycleRecord, Tenant, User
from app.services.ai_engines_hub import get_ai_engines_telemetry_service
from app.services.integrations_and_social_engine import (
    get_integrations_granular_matrix_service,
    list_free_connectors_service,
    list_integration_audit_events_service,
    test_free_public_connectors_service,
)
from app.services.phase28_maturity_and_ops_engine import (
    auto_resolve_all_pendencies_service,
    execute_pendency_service,
    list_pendencies_service,
    run_complete_autonomous_marketing_cycle_service,
    run_phase28_maturity_audit_service,
    toggle_automation_rule_service,
)
from app.services.monitoring_service import (
    get_monitoring_dashboard_payload,
    run_continuous_monitoring_cycle,
)

phase28_router = APIRouter()


class FreeConnectorsTestInput(BaseModel):
    target_url: str = Field(default="")
    rss_url: str = Field(default="")
    wp_url: str = Field(default="")


class AutomationToggleInput(BaseModel):
    is_active: bool | None = Field(default=None)


class AutonomousCycleInput(BaseModel):
    niche: str = Field(default="")
    target_url: str = Field(default="")
    platforms: list[str] | None = Field(default=None)
    force_new: bool = Field(default=False)


def _tenant_or_404(db: Session, tid: int) -> Tenant:
    t = db.query(Tenant).filter(Tenant.id == tid).first()
    if not t:
        raise HTTPException(status_code=404, detail="Empresa (Tenant) não encontrada.")
    return t


@phase28_router.get("/system/maturity")
def get_system_maturity(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Scorecard de Maturidade em 31 Pilares (A..AE) e 7 Dimensões Separadas sobre evidência real."""
    tid = get_active_tenant_id(user)
    return run_phase28_maturity_audit_service(db, tenant=_tenant_or_404(db, tid), actor=user.email)


@phase28_router.post("/system/maturity/run")
def run_system_maturity_audit(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Recalcula e retorna o Scorecard de Maturidade em 31 Pilares e 7 Dimensões."""
    tid = get_active_tenant_id(user)
    return run_phase28_maturity_audit_service(db, tenant=_tenant_or_404(db, tid), actor=user.email)


@phase28_router.get("/system/pendencies")
def get_system_pendencies(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista Central Acionável de Pendências classificada por tipo de dependência/execução."""
    tid = get_active_tenant_id(user)
    return list_pendencies_service(db, tenant_id=tid)


@phase28_router.post("/system/pendencies/{pendency_key}/execute")
def execute_single_pendency(
    pendency_key: str,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Executa uma pendência autoexecutável real ou informa honestamente o bloqueio externo."""
    tid = get_active_tenant_id(user)
    try:
        return execute_pendency_service(db, tenant=_tenant_or_404(db, tid), pendency_key=pendency_key, actor=user.email)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))


@phase28_router.post("/system/pendencies/auto-resolve")
def auto_resolve_system_pendencies(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Executa em lote todas as pendências autoexecutáveis com custo R$ 0,00 e valida no PostgreSQL."""
    tid = get_active_tenant_id(user)
    return auto_resolve_all_pendencies_service(db, tenant=_tenant_or_404(db, tid), actor=user.email)


@phase28_router.get("/integrations/free-connectors")
def list_free_public_connectors(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista os 5 conectores públicos gratuitos reais sem credenciais."""
    tid = get_active_tenant_id(user)
    return list_free_connectors_service(db, tenant_id=tid)


@phase28_router.post("/integrations/free-connectors/test")
def test_free_public_connectors(
    payload: FreeConnectorsTestInput | None = None,
    user: User = Depends(require_roles("owner", "admin", "manager", "operator")),
    db: Session = Depends(get_db),
):
    """Testa ao vivo os 5 conectores públicos gratuitos e persiste eventos de auditoria."""
    tid = get_active_tenant_id(user)
    body = payload or FreeConnectorsTestInput()
    try:
        return test_free_public_connectors_service(
            db,
            tenant=_tenant_or_404(db, tid),
            target_url=body.target_url,
            rss_url=body.rss_url,
            wp_url=body.wp_url,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))


@phase28_router.get("/integrations/matrix")
def get_integrations_matrix(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Matriz granular completa de conectores (18 catálogo + conectores gratuitos)."""
    tid = get_active_tenant_id(user)
    return get_integrations_granular_matrix_service(db, tenant_id=tid)


@phase28_router.get("/integrations/audit-logs")
def get_integrations_audit_logs(
    limit: int = 40,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Histórico persistido de eventos e saúde dos conectores."""
    tid = get_active_tenant_id(user)
    return list_integration_audit_events_service(db, tenant_id=tid, limit=max(1, min(100, limit)))


@phase28_router.get("/ai/engines-telemetry")
def get_ai_engines_telemetry(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Telemetria por motor de IA (latência, circuit breaker, fallback e custos reais R$ 0)."""
    tid = get_active_tenant_id(user)
    return get_ai_engines_telemetry_service(db, tenant_id=tid)


@phase28_router.patch("/automations/{rule_id}/toggle")
def toggle_automation_rule(
    rule_id: int,
    payload: AutomationToggleInput | None = None,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Pausa ou retoma regra de automação no banco com sincronização real do APScheduler."""
    tid = get_active_tenant_id(user)
    target_state = payload.is_active if payload else None
    try:
        return toggle_automation_rule_service(
            db, tenant=_tenant_or_404(db, tid), rule_id=rule_id, is_active=target_state, actor=user.email
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))


@phase28_router.post("/marketing/autonomous-cycle", status_code=status.HTTP_200_OK)
def run_autonomous_marketing_cycle(
    payload: AutonomousCycleInput | None = None,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Executa ciclo autônomo completo de marketing em 10 etapas idempotentes com trilha no banco."""
    tid = get_active_tenant_id(user)
    body = payload or AutonomousCycleInput()
    return run_complete_autonomous_marketing_cycle_service(
        db,
        tenant=_tenant_or_404(db, tid),
        actor=user.email,
        niche=body.niche,
        target_url=body.target_url,
        platforms=body.platforms,
        force_new=body.force_new,
    )


@phase28_router.get("/marketing/autonomous-cycles")
def list_autonomous_marketing_cycles(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Lista execuções recentes do ciclo autônomo completo de marketing."""
    tid = get_active_tenant_id(user)
    rows = (
        db.query(MarketingAutonomousCycleRecord)
        .filter(MarketingAutonomousCycleRecord.tenant_id == tid)
        .order_by(MarketingAutonomousCycleRecord.id.desc())
        .limit(15)
        .all()
    )
    return {
        "total": len(rows),
        "cycles": [
            {
                "cycle_key": r.cycle_key,
                "niche": r.niche,
                "target_url": r.target_url,
                "status": r.status,
                "distribution_mode": r.distribution_mode,
                "total_duration_ms": r.total_duration_ms,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


class MonitoringRunInput(BaseModel):
    check_public_urls: bool = Field(default=False)


@phase28_router.get("/system/monitoring")
def get_system_monitoring(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Painel nativo de monitoramento contínuo, latência, backups, APScheduler e incidentes."""
    tid = get_active_tenant_id(user)
    return get_monitoring_dashboard_payload(db, tenant_id=tid)


@phase28_router.post("/system/monitoring/run")
def run_system_monitoring_check(
    payload: MonitoringRunInput | None = None,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Executa ciclo imediato de monitoramento contínuo e autorrecuperação segura."""
    check_urls = bool(payload.check_public_urls) if payload else False
    return run_continuous_monitoring_cycle(db, source="API", check_public_urls=check_urls)


@phase28_router.get("/system/backups/history")
def get_system_backups_history(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Lista backups persistidos em banco e arquivos locais ativos."""
    from app.core.database import get_latest_backup_audit_summary
    from app.models.entities import BackupAuditRecord

    summary = get_latest_backup_audit_summary(db)
    records = db.query(BackupAuditRecord).order_by(BackupAuditRecord.id.desc()).limit(25).all()
    return {
        "summary": summary,
        "records": [
            {
                "id": b.id,
                "tenant_id": b.tenant_id,
                "backup_file": b.backup_file,
                "size_bytes": b.size_bytes,
                "sha256": b.sha256,
                "total_records": b.total_records,
                "tables_count": b.tables_count,
                "engine_source": b.engine_source,
                "restore_verified": b.restore_verified,
                "restore_verified_at": b.restore_verified_at.isoformat() if b.restore_verified_at else None,
                "error_message": b.error_message,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in records
        ],
    }


@phase28_router.get("/system/backups/{backup_file}/verify")
def verify_persisted_backup_endpoint(
    backup_file: str,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Valida existência física em disco, estrutura JSON e SHA-256 de um backup específico."""
    from pathlib import Path
    from app.core.config import settings
    from app.core.database import verify_backup_integrity
    from app.models.entities import BackupAuditRecord

    _ = get_active_tenant_id(user)
    safe_name = Path(backup_file).name
    if safe_name != backup_file or not safe_name.endswith(".json") or ".." in backup_file:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nome de arquivo de backup inválido.")

    backup_dir = Path(settings.BACKUP_DIR).resolve()
    target = (backup_dir / safe_name).resolve()
    if target.parent != backup_dir or not target.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup físico não encontrado no armazenamento.")

    audit_rec = (
        db.query(BackupAuditRecord)
        .filter(BackupAuditRecord.backup_file == safe_name)
        .order_by(BackupAuditRecord.id.desc())
        .first()
    )
    expected_sha = audit_rec.sha256 if audit_rec and audit_rec.sha256 else None
    report = verify_backup_integrity(target, expected_sha256=expected_sha)
    return {
        **report,
        "audit_record_found": audit_rec is not None,
        "expected_sha256": expected_sha,
    }
