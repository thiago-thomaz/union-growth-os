import hashlib
import json
import logging
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger("union_growth_os.database")

_SENSITIVE_COL_MARKERS = (
    "password",
    "hashed_password",
    "secret",
    "encrypted_",
    "access_token",
    "permanent_access_token",
    "refresh_token",
    "api_key",
    "private_key",
    "token_hash",
    "client_secret",
)


def _is_backup_dir_persistent(backup_dir: Path) -> bool:
    """Detecta se o diretório de backups está apoiado por um volume/mount dedicado em produção."""
    if ACTIVE_DB_URL.startswith("sqlite"):
        return True
    try:
        resolved = str(backup_dir.resolve())
        proc_mounts = Path("/proc/mounts")
        if proc_mounts.exists():
            mounts: list[str] = []
            for line in proc_mounts.read_text(encoding="utf-8", errors="ignore").splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    mnt = parts[1].rstrip("/") or "/"
                    if mnt != "/" and (resolved == mnt or resolved.startswith(mnt + "/")):
                        mounts.append(mnt)
            return len(mounts) > 0
    except Exception:
        pass
    return False


def _configure_sqlite_pragmas(eng) -> None:
    @event.listens_for(eng, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()


class Base(DeclarativeBase):
    pass


def _build_engine():
    db_url = settings.normalized_database_url
    try:
        if db_url.startswith("sqlite"):
            engine = create_engine(
                db_url,
                connect_args={"check_same_thread": False, "timeout": 30},
                pool_pre_ping=True,
            )
            _configure_sqlite_pragmas(engine)
        else:
            engine = create_engine(
                db_url,
                pool_pre_ping=True,
                pool_size=10,
                max_overflow=20,
                connect_args={"connect_timeout": 5},
            )
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        return engine, db_url, False
    except Exception as exc:
        logger.warning(
            "Primary database (%s) unreachable (%s). Activating automatic SQLite fallback.",
            db_url.split("@")[-1] if "@" in db_url else db_url,
            exc,
        )
        fallback_engine = create_engine(
            settings.FALLBACK_SQLITE_URL,
            connect_args={"check_same_thread": False, "timeout": 30},
            pool_pre_ping=True,
        )
        _configure_sqlite_pragmas(fallback_engine)
        return fallback_engine, settings.FALLBACK_SQLITE_URL, True


engine, ACTIVE_DB_URL, IS_FALLBACK_DB = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_health() -> dict:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        backend_type = "sqlite" if ACTIVE_DB_URL.startswith("sqlite") else "postgresql"
        return {
            "status": "healthy",
            "engine": backend_type,
            "is_fallback": IS_FALLBACK_DB,
        }
    except Exception as exc:
        return {
            "status": "unhealthy",
            "error": str(exc),
            "is_fallback": IS_FALLBACK_DB,
        }


def run_automatic_schema_migrations(engine_instance=None):
    """
    Executa migrações DDL seguras e idempotentes para garantir compatibilidade
    regressiva entre versões sem perda de dados na VPS (Fase 15).
    """
    eng = engine_instance or engine
    dialect_name = eng.dialect.name
    migrations = [
        ("agent_execution_logs", "model_used", "VARCHAR(100) DEFAULT 'rule-based-v1'"),
        ("agent_execution_logs", "processing_type", "VARCHAR(120) DEFAULT 'DETERMINISTIC_PYTHON_ENGINE'"),
        ("agent_execution_logs", "tokens_consumed", "INTEGER DEFAULT 0"),
        ("agent_execution_logs", "estimated_cost_brl", "FLOAT DEFAULT 0.0"),
        ("content_factory_items", "responsible_agent", "VARCHAR(80) DEFAULT 'AGENT_04_SOCIAL'"),
        ("content_factory_items", "change_history_json", "TEXT DEFAULT '[]'"),
        ("content_factory_items", "business_unit_code", "VARCHAR(50) DEFAULT 'UNION_TECH'"),
        ("content_factory_items", "utm_campaign", "VARCHAR(120) DEFAULT ''"),
        ("content_factory_items", "approval_status", "VARCHAR(40) DEFAULT 'PENDING_REVIEW'"),
        ("marketing_campaigns", "business_unit_code", "VARCHAR(50) DEFAULT 'UNION_TECH'"),
        ("editorial_calendar_items", "business_unit_code", "VARCHAR(50) DEFAULT 'UNION_TECH'"),
        ("crm_leads", "business_unit_code", "VARCHAR(50) DEFAULT 'UNION_TECH'"),
        ("crm_leads", "funnel_stage", "VARCHAR(50) DEFAULT 'LEAD'"),
        ("crm_leads", "legal_basis", "VARCHAR(80) DEFAULT 'CONSENTIMENTO_OPT_IN'"),
        ("crm_leads", "purpose_description", "VARCHAR(255) DEFAULT 'Atendimento comercial e envio de proposta solicitada'"),
        ("crm_leads", "campaign_attribution", "VARCHAR(120) DEFAULT ''"),
        ("crm_leads", "contact_blocked", "BOOLEAN DEFAULT FALSE"),
        ("crm_deals", "business_unit_code", "VARCHAR(50) DEFAULT 'UNION_TECH'"),
        ("crm_deals", "offer_id", "INTEGER"),
        ("crm_deals", "proposal_id", "INTEGER"),
        ("crm_deals", "recurring_mrr_brl", "FLOAT DEFAULT 0.0"),
        ("crm_deals", "one_time_setup_brl", "FLOAT DEFAULT 0.0"),
        ("financial_records", "business_unit_code", "VARCHAR(50) DEFAULT 'UNION_TECH'"),
        ("financial_records", "revenue_status", "VARCHAR(40) DEFAULT 'RECEIVED'"),
        ("financial_records", "is_recurring", "BOOLEAN DEFAULT FALSE"),
        ("automation_rules", "business_unit_code", "VARCHAR(50) DEFAULT 'ALL'"),
        # Fase 18 — Ativação Comercial Real
        ("crm_leads", "lost_reason", "VARCHAR(255) DEFAULT ''"),
        ("crm_leads", "reactivation_count", "INTEGER DEFAULT 0"),
        ("product_services", "client_requirements_json", "TEXT DEFAULT '[]'"),
        ("product_services", "direct_cost_brl", "FLOAT DEFAULT 0.0"),
        ("product_services", "indirect_cost_brl", "FLOAT DEFAULT 0.0"),
        ("product_services", "minimum_margin_pct", "FLOAT DEFAULT 30.0"),
        ("product_services", "billing_model", "VARCHAR(50) DEFAULT 'SETUP_PLUS_MRR'"),
        ("product_services", "recurrence_eligible", "BOOLEAN DEFAULT TRUE"),
        ("product_services", "scope_limits", "TEXT DEFAULT 'Escopo restrito aos entregáveis listados.'"),
        ("market_opportunities", "opportunity_score", "INTEGER DEFAULT 85"),
        ("market_opportunities", "problem_campaign_theme", "VARCHAR(160) DEFAULT 'Automação de Atendimento & IA'"),
        ("commercial_proposals", "diagnosis_summary", "TEXT DEFAULT ''"),
        ("commercial_proposals", "version_number", "INTEGER DEFAULT 1"),
        ("commercial_proposals", "version_history_json", "TEXT DEFAULT '[]'"),
        ("commercial_proposals", "contract_terms", "TEXT DEFAULT 'Cláusulas padrão de prestação de serviços B2B.'"),
        ("commercial_proposals", "contract_status", "VARCHAR(50) DEFAULT 'DRAFT'"),
        ("commercial_proposals", "acceptance_evidence", "VARCHAR(300) DEFAULT ''"),
        # Fase 18.1 — Primeiro Cliente Real & Validação Financeira
        ("crm_leads", "outreach_draft_message", "TEXT DEFAULT ''"),
        ("crm_leads", "outreach_approved_by_owner", "BOOLEAN DEFAULT FALSE"),
        ("crm_leads", "last_outreach_at", "TIMESTAMP"),
        ("product_services", "scope_included_json", "TEXT DEFAULT '[]'"),
        ("product_services", "scope_excluded_json", "TEXT DEFAULT '[]'"),
        ("product_services", "approval_criteria", "TEXT DEFAULT 'Validação de escopo técnico, margem mínima >= 30% e aprovação expressa do proprietário.'"),
        ("service_delivery_projects", "execution_evidence", "TEXT DEFAULT ''"),
        # Fase 23 — UX Simples/Avançado, Brand Intelligence & Onboarding Progressivo
        ("tenants", "ui_mode", "VARCHAR(20) DEFAULT 'SIMPLE'"),
        ("tenants", "brand_voice", "VARCHAR(160) DEFAULT 'Consultivo, claro e orientado a resultados'"),
        ("tenants", "brand_fonts", "VARCHAR(160) DEFAULT 'Inter + Plus Jakarta Sans'"),
        ("tenants", "brand_differentials", "TEXT DEFAULT ''"),
        ("tenants", "brand_allowed_terms", "TEXT DEFAULT ''"),
        ("tenants", "brand_forbidden_terms", "TEXT DEFAULT 'lucro garantido, milagre financeiro, ganhe dinheiro fácil'"),
        ("tenants", "brand_examples", "TEXT DEFAULT ''"),
        ("tenants", "brand_country", "VARCHAR(80) DEFAULT 'Brasil'"),
        ("tenants", "brand_description", "TEXT DEFAULT ''"),
        ("tenants", "growth_goals_json", "TEXT DEFAULT '[]'"),
        ("tenants", "onboarding_step", "INTEGER DEFAULT 1"),
        ("tenants", "onboarding_state_json", "TEXT DEFAULT '{}'"),
        # Fase 28.3 — Isolamento Multi-Tenant estrito para incidentes e execuções de rotinas
        ("monitoring_incidents", "tenant_id", "INTEGER"),
        ("local_scheduler_runs", "tenant_id", "INTEGER"),
        # v2.9.0 — WhatsApp Experience 2.0 + Lead Discovery 2.0
        ("crm_leads", "assigned_to_email", "VARCHAR(255) DEFAULT ''"),
        ("local_leads", "email", "VARCHAR(255) DEFAULT ''"),
        ("local_leads", "country", "VARCHAR(80) DEFAULT 'Brasil'"),
        ("local_leads", "google_place_id", "VARCHAR(160)"),
        ("local_leads", "external_source_id", "VARCHAR(160) DEFAULT ''"),
        ("local_leads", "domain_normalized", "VARCHAR(180) DEFAULT ''"),
        ("local_leads", "phone_verification_status", "VARCHAR(40) DEFAULT 'PHONE_MISSING'"),
        ("local_leads", "duplicate_status", "VARCHAR(40) DEFAULT 'UNIQUE'"),
        ("local_leads", "duplicate_of_lead_id", "INTEGER"),
        ("local_leads", "duplicate_similarity_score", "FLOAT DEFAULT 0.0"),
        ("local_leads", "duplicate_reason", "VARCHAR(255) DEFAULT ''"),
        ("local_leads", "google_maps_url", "VARCHAR(500) DEFAULT ''"),
        ("local_leads", "retention_policy_type", "VARCHAR(40) DEFAULT 'OPEN_SOURCE_STANDARD'"),
        ("local_leads", "assigned_to_email", "VARCHAR(255) DEFAULT ''"),
        ("lead_interactions", "delivery_status", "VARCHAR(40) DEFAULT 'PREPARED'"),
        ("lead_interactions", "direction", "VARCHAR(20) DEFAULT 'OUTBOUND'"),
        ("lead_interactions", "external_message_id", "VARCHAR(180) DEFAULT ''"),
        ("lead_interactions", "provider_accepted_at", "TIMESTAMP"),
        ("lead_interactions", "delivered_at", "TIMESTAMP"),
        ("lead_interactions", "read_at", "TIMESTAMP"),
        ("lead_interactions", "failed_at", "TIMESTAMP"),
        ("lead_interactions", "confirmed_by_operator", "BOOLEAN DEFAULT FALSE"),
        ("local_prospecting_configs", "default_country", "VARCHAR(80) DEFAULT 'Brasil'"),
        ("local_prospecting_configs", "auto_send_enabled", "BOOLEAN DEFAULT FALSE"),
        ("local_prospecting_configs", "auto_followup_enabled", "BOOLEAN DEFAULT FALSE"),
        ("local_prospecting_configs", "auto_followup_daily_limit", "INTEGER DEFAULT 10"),
        ("local_prospecting_configs", "auto_followup_delay_hours", "INTEGER DEFAULT 24"),
        ("local_prospecting_searches", "query_text", "VARCHAR(255) DEFAULT ''"),
        ("local_prospecting_searches", "country", "VARCHAR(80) DEFAULT 'Brasil'"),
        ("local_prospecting_searches", "incomplete_count", "INTEGER DEFAULT 0"),
        ("local_prospecting_searches", "possible_duplicate_count", "INTEGER DEFAULT 0"),
        ("local_prospecting_searches", "email_found_count", "INTEGER DEFAULT 0"),
        ("local_prospecting_searches", "execution_time_ms", "FLOAT DEFAULT 0.0"),
        ("local_prospecting_searches", "source_summary_json", "TEXT DEFAULT '{}'"),
    ]

    with eng.connect() as conn:
        if dialect_name == "postgresql":
            for widen_sql in (
                "ALTER TABLE agent_execution_logs ALTER COLUMN provider_used TYPE VARCHAR(180);",
                "ALTER TABLE agent_execution_logs ALTER COLUMN processing_type TYPE VARCHAR(120);",
            ):
                try:
                    conn.execute(text(widen_sql))
                    conn.commit()
                except Exception as e:
                    logger.debug("Alter column opcional ignorado: %s", e)
        for table, col, col_def in migrations:
            try:
                if dialect_name == "postgresql":
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {col_def};"))
                    conn.commit()
                elif dialect_name == "sqlite":
                    pragma = conn.execute(text(f"PRAGMA table_info({table});")).fetchall()
                    existing_cols = {row[1] for row in pragma}
                    if col not in existing_cols:
                        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_def};"))
            except Exception as e:
                logger.debug("Migração idempotente para %s.%s ignorada: %s", table, col, e)


def create_database_backup(db: Session, tenant_id: int | None = None) -> dict:
    """Create a portable JSON + SQLite file backup of tenant or system data."""
    from app.models.entities import (
        Tenant,
        User,
        StrategicGoal,
        CEODailyBriefing,
        MarketingCampaign,
        SEOAuditReport,
        SEOArticle,
        EditorialCalendarItem,
        CreativeAsset,
        CopyItem,
        GrowthExperiment,
        CRMLead,
        CRMDeal,
        Competitor,
        FinancialRecord,
        CustomerFeedback,
        AutomationRule,
        IntegrationConnection,
        ContentFactoryItem,
        CEODelegatedTask,
        BusinessUnit,
        ProductService,
        CommercialOffer,
        MarketOpportunity,
        LandingPage,
        CommercialProposal,
        AgencyClientAccount,
        AffiliateProgram,
        AffiliateProduct,
        AffiliateClick,
        AffiliateConversion,
        PaymentTransaction,
        ServiceDeliveryProject,
        AIProviderRecord,
        AIModelRecord,
        AICredentialRecord,
        AIEngineConfigurationRecord,
        AIEngineExecutionRecord,
        AIFallbackRecord,
        AICampaignPackageRecord,
        AIMediaGenerationRecord,
        AuditLog,
        BackupAuditRecord,
        GrowthPlanRecord,
        GrowthPlanStepRecord,
        MonitoringIncidentRecord,
        PendencyResolutionRecord,
        ReleaseRecord,
        SystemAuditSnapshot,
        LocalLead,
        LocalLeadConsent,
        LocalLeadInteraction,
        LocalLeadSuppression,
        LocalProspectingConfig,
        LocalProspectingSearch,
        LocalMessageTemplate,
        LocalCommunicationQueue,
        LocalSchedulerRun,
    )

    backup_dir = Path(settings.BACKUP_DIR)
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    suffix = f"tenant_{tenant_id}" if tenant_id else "full"
    backup_file = backup_dir / f"backup_{suffix}_{ts}_{uuid.uuid4().hex[:6]}.json"
    while backup_file.exists():
        backup_file = backup_dir / f"backup_{suffix}_{ts}_{uuid.uuid4().hex[:6]}.json"

    def _serialize_rows(model_cls):
        q = db.query(model_cls)
        if tenant_id is not None and hasattr(model_cls, "tenant_id"):
            q = q.filter(model_cls.tenant_id == tenant_id)
        elif tenant_id is not None and model_cls is Tenant:
            q = q.filter(Tenant.id == tenant_id)
        rows = []
        for obj in q.all():
            item = {}
            for col in obj.__table__.columns:
                cname_low = col.name.lower()
                if any(marker in cname_low for marker in _SENSITIVE_COL_MARKERS):
                    continue
                val = getattr(obj, col.name)
                if isinstance(val, datetime):
                    val = val.isoformat()
                item[col.name] = val
            rows.append(item)
        return rows

    try:
        payload = {
            "metadata": {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "version": settings.APP_VERSION,
                "tenant_id": tenant_id,
                "engine": "sqlite" if ACTIVE_DB_URL.startswith("sqlite") else "postgresql",
            },
            "data": {
                "tenants": _serialize_rows(Tenant),
                "users_count": len(_serialize_rows(User)),
                "strategic_goals": _serialize_rows(StrategicGoal),
                "ceo_briefings": _serialize_rows(CEODailyBriefing),
                "marketing_campaigns": _serialize_rows(MarketingCampaign),
                "seo_audits": _serialize_rows(SEOAuditReport),
                "seo_articles": _serialize_rows(SEOArticle),
                "editorial_calendar": _serialize_rows(EditorialCalendarItem),
                "creative_assets": _serialize_rows(CreativeAsset),
                "copy_items": _serialize_rows(CopyItem),
                "growth_experiments": _serialize_rows(GrowthExperiment),
                "crm_leads": _serialize_rows(CRMLead),
                "crm_deals": _serialize_rows(CRMDeal),
                "competitors": _serialize_rows(Competitor),
                "financial_records": _serialize_rows(FinancialRecord),
                "customer_feedbacks": _serialize_rows(CustomerFeedback),
                "automation_rules": _serialize_rows(AutomationRule),
                "content_factory_items": _serialize_rows(ContentFactoryItem),
                "ceo_delegated_tasks": _serialize_rows(CEODelegatedTask),
                "business_units": _serialize_rows(BusinessUnit),
                "product_services": _serialize_rows(ProductService),
                "commercial_offers": _serialize_rows(CommercialOffer),
                "market_opportunities": _serialize_rows(MarketOpportunity),
                "landing_pages": _serialize_rows(LandingPage),
                "commercial_proposals": _serialize_rows(CommercialProposal),
                "agency_client_accounts": _serialize_rows(AgencyClientAccount),
                "affiliate_programs": _serialize_rows(AffiliateProgram),
                "affiliate_products": _serialize_rows(AffiliateProduct),
                "affiliate_clicks": _serialize_rows(AffiliateClick),
                "affiliate_conversions": _serialize_rows(AffiliateConversion),
                "payment_transactions": _serialize_rows(PaymentTransaction),
                "service_delivery_projects": _serialize_rows(ServiceDeliveryProject),
                "system_audit_snapshots": _serialize_rows(SystemAuditSnapshot),
                "growth_plans": _serialize_rows(GrowthPlanRecord),
                "growth_plan_steps": _serialize_rows(GrowthPlanStepRecord),
                "pendency_resolutions": _serialize_rows(PendencyResolutionRecord),
                "ai_engine_configs": _serialize_rows(AIEngineConfigurationRecord),
                "monitoring_incidents": _serialize_rows(MonitoringIncidentRecord) if tenant_id is None else [],
                "release_records": _serialize_rows(ReleaseRecord) if tenant_id is None else [],
                "local_leads": _serialize_rows(LocalLead),
                "lead_consents": _serialize_rows(LocalLeadConsent),
                "lead_interactions": _serialize_rows(LocalLeadInteraction),
                "lead_suppression": _serialize_rows(LocalLeadSuppression),
                "local_prospecting_configs": _serialize_rows(LocalProspectingConfig),
                "local_prospecting_searches": _serialize_rows(LocalProspectingSearch),
                "local_message_templates": _serialize_rows(LocalMessageTemplate),
                "local_communication_queue": _serialize_rows(LocalCommunicationQueue),
                "local_scheduler_runs": _serialize_rows(LocalSchedulerRun) if tenant_id is None else [],
                "audit_logs_count": len(_serialize_rows(AuditLog)),
                "integrations_count": len(_serialize_rows(IntegrationConnection)),
            },
        }

        raw_json = json.dumps(payload, ensure_ascii=False, indent=2)
        backup_file.write_text(raw_json, encoding="utf-8")
        computed_sha256 = hashlib.sha256(raw_json.encode("utf-8")).hexdigest()
        integrity_check = verify_backup_integrity(backup_file, expected_sha256=computed_sha256)
        if not integrity_check.get("valid"):
            raise ValueError(f"Falha na validação imediata do backup: {integrity_check.get('error')}")

        purged_files = (
            enforce_backup_retention(
                retention_days=settings.BACKUP_RETENTION_DAYS,
                min_backups_kept=settings.BACKUP_MIN_KEPT,
            )
            if settings.BACKUP_AUTO_PURGE_ENABLED
            else []
        )

        if ACTIVE_DB_URL.startswith("sqlite:///"):
            sqlite_path = Path(ACTIVE_DB_URL.replace("sqlite:///", ""))
            if sqlite_path.exists():
                shutil.copy2(sqlite_path, backup_dir / f"sqlite_snapshot_{ts}.db")

        total_recs = sum(len(v) for v in payload["data"].values() if isinstance(v, list))
        list_tables_cnt = sum(1 for v in payload["data"].values() if isinstance(v, list))
        file_size = backup_file.stat().st_size

        try:
            db.add(
                BackupAuditRecord(
                    tenant_id=tenant_id,
                    backup_file=backup_file.name,
                    size_bytes=file_size,
                    sha256=computed_sha256,
                    total_records=total_recs,
                    tables_count=list_tables_cnt,
                    engine_source=payload["metadata"]["engine"],
                    restore_verified=False,
                )
            )
            db.commit()
        except Exception:
            db.rollback()

        return {
            "backup_file": backup_file.name,
            "path": str(backup_file),
            "persistent_storage_detected": _is_backup_dir_persistent(backup_dir),
            "size_bytes": file_size,
            "sha256": computed_sha256,
            "integrity_verified": True,
            "total_records": total_recs,
            "tables_count": list_tables_cnt,
            "purged_old_backups": purged_files,
            "created_at": payload["metadata"]["created_at"],
            "tenant_id": tenant_id,
        }
    except Exception as exc:
        logger.error("Falha ao criar/validar backup em %s: %s", backup_dir.name, type(exc).__name__)
        try:
            db.rollback()
            now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
            db.add(
                BackupAuditRecord(
                    tenant_id=tenant_id,
                    backup_file=backup_file.name,
                    size_bytes=0,
                    sha256="",
                    total_records=0,
                    tables_count=0,
                    engine_source="sqlite" if ACTIVE_DB_URL.startswith("sqlite") else "postgresql",
                    restore_verified=False,
                    error_message=str(exc)[:500],
                )
            )
            inc = (
                db.query(MonitoringIncidentRecord)
                .filter(MonitoringIncidentRecord.incident_key == "backup_creation_failed")
                .first()
            )
            if inc:
                inc.status = "OPEN"
                inc.severity = "CRITICAL"
                inc.occurrences = int(inc.occurrences or 0) + 1
                inc.last_error = str(exc)[:400]
                inc.last_seen_at = now_naive
            else:
                db.add(
                    MonitoringIncidentRecord(
                        incident_key="backup_creation_failed",
                        service_name="backups",
                        severity="CRITICAL",
                        status="OPEN",
                        title="Falha crítica na criação ou validação de backup",
                        description=f"Erro ao gerar/validar snapshot: {type(exc).__name__}",
                        last_error=str(exc)[:400],
                        first_seen_at=now_naive,
                        last_seen_at=now_naive,
                    )
                )
            db.commit()
        except Exception:
            db.rollback()
        raise


def mark_backup_restore_verified(
    db: Session,
    backup_file: str,
    restore_report: dict[str, Any],
) -> None:
    """Registra evidência persistente no banco de que o backup foi restaurado e validado."""
    from app.models.entities import BackupAuditRecord

    rec = (
        db.query(BackupAuditRecord)
        .filter(BackupAuditRecord.backup_file == backup_file)
        .order_by(BackupAuditRecord.id.desc())
        .first()
    )
    if rec:
        rec.restore_verified = restore_report.get("status") == "RESTORE_SUCCESS"
        rec.restore_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
        rec.restore_target = str(restore_report.get("target_engine") or "sqlite:///:memory:")[:120]
        rec.total_records = int(restore_report.get("total_restored_records") or rec.total_records or 0)
        db.commit()


def get_latest_backup_audit_summary(
    db: Session,
    tenant_id: int | None = None,
    include_paths: bool = False,
) -> dict[str, Any]:
    """Retorna estado real de backups em disco + histórico persistido no banco isolado por tenant."""
    from app.models.entities import BackupAuditRecord

    backup_dir = Path(settings.BACKUP_DIR)
    pattern = f"backup_tenant_{int(tenant_id)}_*.json" if tenant_id is not None else "backup_*.json"
    local_files = (
        sorted(list(backup_dir.glob(pattern)), key=lambda p: p.stat().st_mtime, reverse=True)
        if backup_dir.exists()
        else []
    )
    q_rec = db.query(BackupAuditRecord)
    q_ver = db.query(BackupAuditRecord).filter(BackupAuditRecord.restore_verified == True)  # noqa: E712
    if tenant_id is not None:
        q_rec = q_rec.filter(BackupAuditRecord.tenant_id == int(tenant_id))
        q_ver = q_ver.filter(BackupAuditRecord.tenant_id == int(tenant_id))
    latest_rec = q_rec.order_by(BackupAuditRecord.id.desc()).first()
    latest_verified = q_ver.order_by(BackupAuditRecord.id.desc()).first()
    persistent_ok = _is_backup_dir_persistent(backup_dir)
    out: dict[str, Any] = {
        "scope": "TENANT_ISOLATED" if tenant_id is not None else "PLATFORM",
        "tenant_id": int(tenant_id) if tenant_id is not None else None,
        "has_record": latest_rec is not None,
        "local_files_count": len(local_files),
        "local_file_exists": len(local_files) > 0,
        "local_latest_file": local_files[0].name if local_files else None,
        "local_total_size_bytes": sum(f.stat().st_size for f in local_files),
        "persistent_storage_detected": persistent_ok,
        "ephemeral_container_warning": (not ACTIVE_DB_URL.startswith("sqlite")) and settings.ENVIRONMENT.lower() == "production" and not persistent_ok,
        "retention_policy": {
            "retention_days": settings.BACKUP_RETENTION_DAYS,
            "min_backups_kept": settings.BACKUP_MIN_KEPT,
            "auto_purge_enabled": settings.BACKUP_AUTO_PURGE_ENABLED,
        },
        "latest_audit": {
            "backup_file": latest_rec.backup_file,
            "sha256": latest_rec.sha256,
            "size_bytes": latest_rec.size_bytes,
            "total_records": latest_rec.total_records,
            "tables_count": latest_rec.tables_count,
            "restore_verified": latest_rec.restore_verified,
            "error_message": latest_rec.error_message,
            "created_at": latest_rec.created_at.isoformat() if latest_rec.created_at else None,
        }
        if latest_rec
        else None,
        "latest_verified_restore_at": (
            latest_verified.restore_verified_at.isoformat()
            if latest_verified and latest_verified.restore_verified_at
            else None
        ),
    }
    if include_paths:
        out["local_latest_path"] = str(local_files[0]) if local_files else None
        out["backup_dir"] = str(backup_dir)
    return out


def verify_backup_integrity(backup_path: str | Path, expected_sha256: str | None = None) -> dict[str, Any]:
    """Valida integridade estrutural, parse JSON, contagem de tabelas e checksum SHA-256 de um backup."""
    path = Path(backup_path)
    if not path.exists():
        raise FileNotFoundError(f"Arquivo de backup não encontrado: {path}")

    raw = path.read_text(encoding="utf-8")
    sha256 = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    sha256_match = True if not expected_sha256 else (sha256 == expected_sha256.strip().lower())
    if not sha256_match:
        return {
            "valid": False,
            "error": "Divergência de checksum SHA-256 no arquivo de backup.",
            "sha256": sha256,
            "expected_sha256": expected_sha256,
            "sha256_match": False,
        }
    try:
        data = json.loads(raw)
    except Exception as exc:
        return {"valid": False, "error": f"JSON inválido ou corrompido: {exc}", "sha256": sha256, "sha256_match": sha256_match}

    meta = data.get("metadata", {})
    tables = data.get("data", {})
    if not isinstance(tables, dict):
        return {"valid": False, "error": "Chave 'data' ausente ou inválida no backup", "sha256": sha256, "sha256_match": sha256_match}

    total_records = 0
    table_counts: dict[str, int] = {}
    for tname, items in tables.items():
        if isinstance(items, list):
            c = len(items)
            table_counts[tname] = c
            total_records += c
        elif isinstance(items, int):
            table_counts[tname] = items

    return {
        "valid": True,
        "backup_file": path.name,
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "sha256": sha256,
        "sha256_match": sha256_match,
        "created_at": meta.get("created_at"),
        "version": meta.get("version"),
        "tenant_id": meta.get("tenant_id"),
        "engine_source": meta.get("engine"),
        "tables_count": sum(1 for v in tables.values() if isinstance(v, list)),
        "total_records": total_records,
        "table_counts": table_counts,
    }


def restore_database_from_backup(
    backup_path: str | Path,
    target_engine_url: str | None = None,
    allow_production_overwrite: bool = False,
) -> dict[str, Any]:
    """
    Restaura os dados do backup em um banco de dados isolado (ou no banco de destino especificado).
    Garante proteção estrita: impede restauração acidental sobre o banco de produção em execução
    a menos que allow_production_overwrite=True seja explicitamente informado.
    """
    from app.models.entities import (
        Tenant,
        User,
        StrategicGoal,
        CEODailyBriefing,
        MarketingCampaign,
        SEOAuditReport,
        SEOArticle,
        EditorialCalendarItem,
        CreativeAsset,
        CopyItem,
        GrowthExperiment,
        CRMLead,
        CRMDeal,
        Competitor,
        FinancialRecord,
        CustomerFeedback,
        AutomationRule,
        ContentFactoryItem,
        CEODelegatedTask,
        BusinessUnit,
        ProductService,
        CommercialOffer,
        MarketOpportunity,
        LandingPage,
        CommercialProposal,
        AgencyClientAccount,
        AffiliateProgram,
        AffiliateProduct,
        AffiliateClick,
        AffiliateConversion,
        PaymentTransaction,
        ServiceDeliveryProject,
        AIProviderRecord,
        AIModelRecord,
        AICredentialRecord,
        AIEngineConfigurationRecord,
        AIEngineExecutionRecord,
        AIFallbackRecord,
        AICampaignPackageRecord,
        AIMediaGenerationRecord,
        AuditLog,
        BackupAuditRecord,
        GrowthPlanRecord,
        GrowthPlanStepRecord,
        MonitoringIncidentRecord,
        PendencyResolutionRecord,
        ReleaseRecord,
        SystemAuditSnapshot,
        LocalLead,
        LocalLeadConsent,
        LocalLeadInteraction,
        LocalLeadSuppression,
        LocalProspectingConfig,
        LocalProspectingSearch,
        LocalMessageTemplate,
        LocalCommunicationQueue,
        LocalSchedulerRun,
    )

    path = Path(backup_path)
    integrity = verify_backup_integrity(path)
    if not integrity.get("valid"):
        raise ValueError(f"Backup corrompido ou inválido: {integrity.get('error')}")

    target_url = target_engine_url or "sqlite:///:memory:"

    # Trava de segurança para proteção do banco de produção
    if target_url == ACTIVE_DB_URL and not allow_production_overwrite:
        raise ValueError(
            "Segurança Ativa: Restauração direta sobre o banco de produção ativo bloqueada por segurança. "
            "Para testes, utilize um banco isolado ou sqlite:///:memory:."
        )

    # Criar engine isolada
    if target_url.startswith("sqlite"):
        test_engine = create_engine(target_url, connect_args={"check_same_thread": False})
    else:
        test_engine = create_engine(target_url)

    # Criar todas as tabelas no banco de destino
    Base.metadata.create_all(bind=test_engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestSession()

    restored_counts: dict[str, int] = {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))["data"]

        model_map = [
            ("tenants", Tenant),
            ("strategic_goals", StrategicGoal),
            ("ceo_briefings", CEODailyBriefing),
            ("marketing_campaigns", MarketingCampaign),
            ("seo_audits", SEOAuditReport),
            ("seo_articles", SEOArticle),
            ("editorial_calendar", EditorialCalendarItem),
            ("creative_assets", CreativeAsset),
            ("copy_items", CopyItem),
            ("growth_experiments", GrowthExperiment),
            ("crm_leads", CRMLead),
            ("crm_deals", CRMDeal),
            ("competitors", Competitor),
            ("financial_records", FinancialRecord),
            ("customer_feedbacks", CustomerFeedback),
            ("automation_rules", AutomationRule),
            ("content_factory_items", ContentFactoryItem),
            ("ceo_delegated_tasks", CEODelegatedTask),
            ("business_units", BusinessUnit),
            ("product_services", ProductService),
            ("commercial_offers", CommercialOffer),
            ("market_opportunities", MarketOpportunity),
            ("landing_pages", LandingPage),
            ("commercial_proposals", CommercialProposal),
            ("agency_client_accounts", AgencyClientAccount),
            ("affiliate_programs", AffiliateProgram),
            ("affiliate_products", AffiliateProduct),
            ("affiliate_clicks", AffiliateClick),
            ("affiliate_conversions", AffiliateConversion),
            ("payment_transactions", PaymentTransaction),
            ("service_delivery_projects", ServiceDeliveryProject),
            ("system_audit_snapshots", SystemAuditSnapshot),
            ("growth_plans", GrowthPlanRecord),
            ("growth_plan_steps", GrowthPlanStepRecord),
            ("pendency_resolutions", PendencyResolutionRecord),
            ("ai_engine_configs", AIEngineConfigurationRecord),
            ("monitoring_incidents", MonitoringIncidentRecord),
            ("release_records", ReleaseRecord),
            ("local_prospecting_configs", LocalProspectingConfig),
            ("local_prospecting_searches", LocalProspectingSearch),
            ("local_leads", LocalLead),
            ("lead_consents", LocalLeadConsent),
            ("lead_interactions", LocalLeadInteraction),
            ("lead_suppression", LocalLeadSuppression),
            ("local_message_templates", LocalMessageTemplate),
            ("local_communication_queue", LocalCommunicationQueue),
            ("local_scheduler_runs", LocalSchedulerRun),
        ]

        for key, model_cls in model_map:
            rows = data.get(key, [])
            restored = 0
            for r in rows:
                row_dict = dict(r)
                # Converter strings ISO em datetimes para colunas DateTime
                for col in model_cls.__table__.columns:
                    cname = col.name
                    if cname in row_dict and isinstance(row_dict[cname], str) and ("datetime" in str(col.type).lower() or "date" in str(col.type).lower()):
                        try:
                            row_dict[cname] = datetime.fromisoformat(row_dict[cname].replace("Z", "+00:00"))
                        except Exception:
                            row_dict[cname] = None
                instance = model_cls(**{k: v for k, v in row_dict.items() if hasattr(model_cls, k)})
                session.merge(instance)
                restored += 1
            session.commit()
            restored_counts[key] = restored

        return {
            "status": "RESTORE_SUCCESS",
            "target_engine": target_url.split("@")[-1] if "@" in target_url else target_url,
            "backup_file": path.name,
            "sha256_verified": integrity["sha256"],
            "restored_tables": restored_counts,
            "total_restored_records": sum(restored_counts.values()),
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        session.close()


def enforce_backup_retention(retention_days: int = 30, min_backups_kept: int = 5) -> list[str]:
    """Exclui backups apenas quando política configurada é válida, preservando no mínimo min_backups_kept."""
    if not settings.BACKUP_AUTO_PURGE_ENABLED or retention_days < 1 or min_backups_kept < 1:
        return []
    backup_dir = Path(settings.BACKUP_DIR)
    if not backup_dir.exists():
        return []

    files = sorted(list(backup_dir.glob("backup_*.json")), key=lambda p: p.stat().st_mtime, reverse=True)
    if len(files) <= min_backups_kept:
        return []

    cutoff = time.time() - (retention_days * 86400)
    purged = []
    # Manter os min_backups_kept mais recentes incondicionalmente
    for f in files[min_backups_kept:]:
        if f.stat().st_mtime < cutoff:
            f.unlink(missing_ok=True)
            purged.append(f.name)
    return purged


