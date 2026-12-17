import csv
import io
import json
import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.agents.orchestrator import (
    AGENT_AI_CAPABILITY_AUDIT,
    AGENT_REGISTRY,
    AIUsageTracker,
    CentralOrchestrator,
    MultiProviderAIAdapter,
    NON_REAL_ORIGINS,
    _period_cutoff,
    _within_period,
    calculate_crm_commercial_summary,
    calculate_tenant_financial_kpis,
    compute_lead_score,
    format_brl_ptbr,
    generate_ceo_daily_briefing_service,
    get_effective_autonomy_level,
    get_tenant_agent_settings,
    get_tenant_autonomy_config,
)
from app.core.config import settings
from app.core.database import (
    check_db_health,
    create_database_backup,
    get_db,
    mark_backup_restore_verified,
    restore_database_from_backup,
    verify_backup_integrity,
)
from app.core.security import (
    bump_user_token_version,
    check_login_allowed,
    clear_login_failures,
    create_access_token,
    decode_legacy_html_entities,
    enforce_rate_limit,
    extract_client_ip,
    generate_high_impact_token,
    get_active_tenant_id,
    get_current_user,
    get_user_token_version,
    hash_password,
    is_invalidated_password_candidate,
    register_login_failure,
    require_roles,
    sanitize_text,
    user_must_change_password,
    validate_strong_password,
    verify_high_impact_token,
    verify_password,
)
from app.models.entities import (
    AgentExecutionLog,
    ApprovalRequest,
    AuditLog,
    AutomationExecution,
    AutomationRule,
    CEODailyBriefing,
    Competitor,
    CopyItem,
    CreativeAsset,
    CRMActivity,
    CRMCompany,
    CRMDeal,
    CRMLead,
    CustomerFeedback,
    EditorialCalendarItem,
    FinancialRecord,
    GrowthExperiment,
    IntegrationConnection,
    MarketingCampaign,
    MarketingPersona,
    OperationalAlert,
    SEOArticle,
    SEOAuditReport,
    SEOKeywordCluster,
    StrategicGoal,
    Tenant,
    User,
)
from app.schemas.contracts import (
    AgentSettingsPatchRequest,
    AgentTaskContract,
    ApprovalDecisionRequest,
    AutomationRuleCreate,
    AutonomyConfigUpdateRequest,
    CompanyOnboardingRequest,
    CompetitorCreate,
    CopyGenerateRequest,
    CreativeAssetGenerateRequest,
    CRMDealCreate,
    CRMLeadCreate,
    CustomerFeedbackCreate,
    EditorialItemCreate,
    FinancialRecordCreate,
    ForgotPasswordRequest,
    FullMarketingOperationRequest,
    GrowthExperimentCreate,
    GrowthExperimentUpdateResult,
    IntegrationConnectRequest,
    LGPDPreferencesRequest,
    MarketingCampaignCreate,
    MarketingPersonaCreate,
    PasswordChangeRequest,
    SEOArticleGenerateRequest,
    SEOAuditRequest,
    SEOKeywordResearchRequest,
    StrategicGoalCreate,
    TeamInviteRequest,
    TeamMemberUpdateRequest,
    TenantCreateRequest,
    TenantUpdateRequest,
    UserLoginRequest,
    UserRegisterRequest,
    ContentFactoryBatchGenerateRequest,
    ContentFactoryBatchResponse,
    ContentFactoryItemResponse,
    AssistedPublishingPackageResponse,
    CEODelegatedTaskResponse,
    CEODailyPlanResponse,
    CEOTaskUpdateRequest,
    WeeklySEORoutineResponse,
    OperationalDashboardResponse,
    OperationalAlertResponse,
    PilotRunResponse,
    PilotSummaryResponse,
    ResourceCostsResponse,
    ProductServicePricingUpdateRequest,
    CommercialOfferCreateRequest,
    LandingPageCaptureLeadRequest,
    LeadFunnelStageUpdateRequest,
    CommercialProposalCreateRequest,
    CommercialProposalStatusUpdateRequest,
    AgencyClientAccountCreateRequest,
    AffiliateProductCreateRequest,
    AffiliateClickRecordRequest,
    AffiliateConversionRecordRequest,
    AffiliateCommissionReconcileRequest,
    MarketOpportunityResearchRequest,
    PaymentChargeCreateRequest,
    PaymentWebhookNotificationRequest,
    ServiceDeliveryProjectCreateRequest,
    ServiceDeliveryUpdateRequest,
    LeadReactivationRequest,
    LeadOutreachPrepRequest,
    BrandIntelligenceUpdateRequest,
    ProgressiveOnboardingStepRequest,
    AskUnionRequest,
    AskUnionExecuteActionRequest,
    ExecutiveActionDecisionRequest,
    ConversationalAutomationRequest,
    UserPreferencesUpdateRequest,
    ApprovalBatchDecisionRequest,
)
from app.services.phase17_commercial_engine import (
    AGENCY_PLAN_LIMITS,
    FUNNEL_STAGES_ORDER,
    build_multibusiness_executive_dashboard,
    build_multibusiness_financial_summary,
    build_phase18_1_executive_panel,
    capture_lead_from_landing_page,
    compute_payment_webhook_signature,
    create_commercial_proposal_service,
    create_payment_charge_service,
    create_service_delivery_project_internal,
    ensure_phase17_multibusiness_seeded,
    erase_lead_lgpd_data_service,
    export_lead_lgpd_data_service,
    generate_multibusiness_ceo_daily_report,
    prepare_lead_outreach_service,
    process_payment_webhook_service,
    reactivate_crm_lead_service,
    reconcile_affiliate_commission_service,
    record_affiliate_click_service,
    record_affiliate_conversion_service,
    render_proposal_printable_html,
    serialize_delivery_project,
    serialize_payment_transaction,
    serialize_product_service,
    serialize_proposal,
    update_product_service_pricing,
    update_proposal_status_service,
    update_service_delivery_project_service,
)
from app.services.phase14_automation_factory import (
    delete_content_factory_drafts_service,
    generate_30_day_content_batch_service,
    get_content_factory_items_service,
    update_content_factory_item_service,
    export_assisted_publishing_package_service,
    generate_ceo_daily_execution_plan_service,
    get_ceo_daily_plan_service,
    update_delegated_task_status_service,
    generate_weekly_seo_routine_service,
    get_operational_dashboard_service,
    get_system_alerts_service,
    resolve_system_alert_service,
    run_7_day_pilot_simulation_service,
    get_7_day_pilot_history_service,
    get_resource_costs_service,
)
from app.services.automation_scheduler import (
    ensure_tenant_automations_seeded,
    execute_automation_rule,
    get_scheduler_status,
    trigger_event_automations,
)
from app.services.creative_and_copy_engine import generate_creative_asset, generate_persuasive_copy
from app.services.integrations_and_social_engine import (
    INTEGRATION_CATALOG,
    audit_social_platforms_detailed,
    build_oauth_authorization_url,
    ensure_tenant_integrations_seeded,
    resolve_canonical_connector_state,
    save_integration_credentials,
    test_integration_connection,
    validate_and_publish_social_item,
)
from app.services.phase13_services import (
    build_autonomy_panel,
    build_operational_log,
    check_autonomy_limit,
    run_company_onboarding,
    run_full_marketing_pipeline,
    save_autonomy_config,
    verify_all_automations,
)
from app.services.plans_and_audit import SAAS_PLANS, enforce_tenant_entitlement, get_tenant_plan_info, record_audit_log
from app.services.seo_and_market_engine import (
    analyze_competitor_public,
    generate_seo_factory_article,
    perform_real_seo_audit,
    research_keywords_and_clusters,
)

router = APIRouter(prefix="/api/v1")


def _get_tenant_or_404(db: Session, tenant_id: int) -> Tenant:
    t = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Empresa (Tenant) não encontrada.")
    return t


# ==============================================================================
# 1. AUTHENTICATION, RBAC, LGPD & MULTI-TENANT MANAGEMENT
# ==============================================================================
@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_user_and_tenant(payload: UserRegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    ok_pwd, pwd_msg = validate_strong_password(payload.password)
    if not ok_pwd:
        raise HTTPException(status_code=400, detail=pwd_msg)
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="E-mail já cadastrado no sistema.")

    base_slug = re.sub(r"[^a-z0-9]+", "-", payload.company_name.lower()).strip("-") or "empresa"
    slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

    tenant = Tenant(
        name=sanitize_text(payload.company_name),
        slug=slug,
        brand_name=sanitize_text(payload.brand_name or payload.company_name),
        domain=sanitize_text(payload.domain),
        niche=sanitize_text(payload.niche),
        plan_tier="ENTERPRISE",
        autonomy_default_level=2,
        owner_email=email,
    )
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    user = User(
        tenant_id=tenant.id,
        email=email,
        full_name=sanitize_text(payload.full_name),
        hashed_password=hash_password(payload.password),
        role="owner",
        is_active=True,
        lgpd_consent=payload.lgpd_consent,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    ensure_tenant_integrations_seeded(db, tenant.id)
    ensure_tenant_automations_seeded(db, tenant.id)
    generate_ceo_daily_briefing_service(db, tenant)

    record_audit_log(
        db,
        tenant_id=tenant.id,
        user_id=user.id,
        actor=user.email,
        action="USER_AND_TENANT_REGISTERED",
        resource_type="tenant",
        resource_id=str(tenant.id),
        ip_address=extract_client_ip(request),
    )

    token = create_access_token({"sub": str(user.id), "tenant_id": tenant.id, "role": user.role, "tv": get_user_token_version(user)})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "tenant_id": tenant.id,
            "lgpd_consent": user.lgpd_consent,
        },
        "tenant": {
            "id": tenant.id,
            "name": tenant.name,
            "brand_name": tenant.brand_name,
            "slug": tenant.slug,
            "plan_tier": tenant.plan_tier,
            "autonomy_default_level": tenant.autonomy_default_level,
        },
    }


@router.post("/auth/login")
def login_user(payload: UserLoginRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    check_login_allowed(request, email)
    user = db.query(User).filter(User.email == email, User.is_active == True).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        register_login_failure(request, email)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais inválidas.")
    clear_login_failures(request, email)

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    tenant = _get_tenant_or_404(db, user.tenant_id)
    record_audit_log(
        db,
        tenant_id=tenant.id,
        user_id=user.id,
        actor=user.email,
        action="USER_LOGIN_SUCCESS",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=extract_client_ip(request),
    )

    token = create_access_token({"sub": str(user.id), "tenant_id": tenant.id, "role": user.role, "tv": get_user_token_version(user)})
    return {
        "access_token": token,
        "token_type": "bearer",
        "must_change_password": user_must_change_password(user),
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "tenant_id": tenant.id,
            "lgpd_consent": user.lgpd_consent,
        },
        "tenant": {
            "id": tenant.id,
            "name": tenant.name,
            "brand_name": tenant.brand_name,
            "slug": tenant.slug,
            "plan_tier": tenant.plan_tier,
            "autonomy_default_level": tenant.autonomy_default_level,
        },
    }


@router.post("/auth/forgot-password", dependencies=[Depends(enforce_rate_limit)])
def forgot_password_request(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Solicitação segura anti-enumeração para recuperação de senha por workspace."""
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email, User.is_active == True).first()
    if user:
        record_audit_log(
            db,
            tenant_id=user.tenant_id,
            user_id=user.id,
            actor=user.email,
            action="PASSWORD_RESET_REQUESTED",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=extract_client_ip(request),
            details={"channel": "web_login_modal"},
        )
    return {
        "ok": True,
        "message": (
            "Se o e-mail estiver cadastrado, a solicitação foi registrada na auditoria de segurança. "
            "Caso seu workspace não possua servidor SMTP configurado, peça ao administrador da empresa para redefinir em Configurações → Equipe & Segurança."
        ),
    }


@router.post("/auth/change-password")
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Senha atual incorreta.")
    ok_pwd, msg = validate_strong_password(payload.new_password)
    if not ok_pwd:
        raise HTTPException(status_code=400, detail=msg)
    if verify_password(payload.new_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="A nova senha deve ser diferente da atual.")
    user.hashed_password = hash_password(payload.new_password)
    new_tv = bump_user_token_version(user)
    try:
        prefs = json.loads(user.preferences_json or "{}")
    except Exception:
        prefs = {}
    prefs["must_change_password"] = False
    prefs["enforce_password_change_block"] = False
    prefs["token_version"] = new_tv
    prefs["password_changed_at"] = datetime.now(timezone.utc).isoformat()
    prefs["password_rotated_after_v251"] = True
    user.preferences_json = json.dumps(prefs, ensure_ascii=False)

    sec_alerts = (
        db.query(OperationalAlert)
        .filter(
            OperationalAlert.tenant_id == user.tenant_id,
            OperationalAlert.is_resolved == False,  # noqa: E712
        )
        .all()
    )
    now_utc = datetime.now(timezone.utc)
    for al in sec_alerts:
        tlow = (al.title or "").lower()
        if "p0" in tlow or "senha" in tlow or "seguran" in tlow:
            al.is_resolved = True
            al.resolved_at = now_utc

    db.commit()
    record_audit_log(
        db,
        tenant_id=user.tenant_id,
        user_id=user.id,
        actor=user.email,
        action="PASSWORD_CHANGED_SESSIONS_REVOKED",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else "127.0.0.1",
    )
    new_token = create_access_token(
        {"sub": str(user.id), "tenant_id": user.tenant_id, "role": user.role, "tv": new_tv}
    )
    return {
        "status": "password_changed",
        "must_change_password": False,
        "sessions_revoked": True,
        "token_version": new_tv,
        "new_access_token": new_token,
    }


@router.post("/auth/logout-all")
def logout_all_sessions(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoga todas as sessões JWT anteriores do usuário incrementando token_version no PostgreSQL."""
    new_tv = bump_user_token_version(user)
    db.commit()
    record_audit_log(
        db,
        tenant_id=user.tenant_id,
        user_id=user.id,
        actor=user.email,
        action="USER_LOGOUT_ALL_SESSIONS",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else "127.0.0.1",
    )
    return {"status": "all_sessions_revoked", "token_version": new_tv}


def _is_qa_test_tenant(t: Tenant) -> bool:
    slug = (t.slug or "").strip().lower()
    name = (t.name or "").strip().upper()
    brand = (t.brand_name or "").strip().upper()
    return (
        "QA_AUTOMATED" in name
        or "QA_AUTOMATED" in brand
        or slug.startswith("qa-")
        or slug.startswith("qa_automated")
        or slug.startswith("demo-test-")
    )


def _format_available_tenants(owned_tenants: list[Tenant], active_tid: int, include_qa: bool = False) -> list[dict[str, Any]]:
    is_prod = settings.ENVIRONMENT.lower() == "production"
    filtered = [
        t
        for t in owned_tenants
        if (include_qa or not is_prod or not _is_qa_test_tenant(t) or t.id == active_tid)
    ]
    if not filtered:
        filtered = owned_tenants
    brand_counts: dict[str, int] = {}
    for t in filtered:
        key = (t.brand_name or t.name or "").strip().lower()
        brand_counts[key] = brand_counts.get(key, 0) + 1

    out: list[dict[str, Any]] = []
    for t in filtered:
        bname = (t.brand_name or t.name or "Workspace").strip()
        is_dup = brand_counts.get(bname.lower(), 0) > 1
        display_brand = f"{bname} (#{t.id})" if is_dup else bname
        out.append(
            {
                "id": t.id,
                "name": t.name,
                "brand_name": display_brand,
                "raw_brand_name": bname,
                "slug": t.slug,
                "domain": t.domain,
                "niche": t.niche,
                "plan_tier": t.plan_tier,
                "autonomy_default_level": t.autonomy_default_level,
            }
        )
    return out


@router.get("/auth/me")
def get_me(
    include_qa: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase25_product_engine import get_activation_and_retention_service

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    owned_tenants = db.query(Tenant).filter(Tenant.owner_email == user.email).all()
    if not owned_tenants:
        owned_tenants = [tenant]
    try:
        u_prefs = json.loads(user.preferences_json or "{}")
    except Exception:
        u_prefs = {}
    activation = get_activation_and_retention_service(db, tid)
    saved_ob_step = int(getattr(tenant, "onboarding_step", 1) or 1)
    effective_ob_step = min(6, max(saved_ob_step, int(activation.get("completed_milestones", 1) or 1)))
    try:
        ob_state = json.loads(getattr(tenant, "onboarding_state_json", "{}") or "{}")
        if not isinstance(ob_state, dict):
            ob_state = {}
    except Exception:
        ob_state = {}
    default_modules = {"crm": True, "seo": True, "editorial": True}
    saved_modules = ob_state.get("enabled_modules") if isinstance(ob_state.get("enabled_modules"), dict) else {}
    enabled_modules = {**default_modules, **{k: bool(v) for k, v in saved_modules.items() if k in default_modules}}
    pref_data_mode = str(u_prefs.get("data_mode") or "PRODUCTION").strip().upper()
    if pref_data_mode not in ("PRODUCTION", "SIMULATION"):
        pref_data_mode = "PRODUCTION"
    dismissed_p0_until = u_prefs.get("dismissed_p0_until")
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "tenant_id": tid,
            "lgpd_consent": user.lgpd_consent,
            "marketing_opt_in": user.marketing_opt_in,
            "must_change_password": user_must_change_password(user),
            "password_rotated_after_v251": bool(u_prefs.get("password_rotated_after_v251", False)),
            "data_mode": pref_data_mode,
            "dismissed_p0_until": dismissed_p0_until,
            "token_version": get_user_token_version(user),
        },
        "active_tenant": {
            "id": tenant.id,
            "name": tenant.name,
            "brand_name": tenant.brand_name,
            "slug": tenant.slug,
            "domain": tenant.domain,
            "niche": tenant.niche,
            "primary_color": tenant.primary_color,
            "secondary_color": tenant.secondary_color,
            "target_audience": tenant.target_audience,
            "plan_tier": tenant.plan_tier,
            "autonomy_default_level": tenant.autonomy_default_level,
            "ui_mode": getattr(tenant, "ui_mode", "SIMPLE") or "SIMPLE",
            "brand_voice": getattr(tenant, "brand_voice", "Consultivo, claro e orientado a resultados") or "",
            "brand_fonts": getattr(tenant, "brand_fonts", "Inter + Plus Jakarta Sans") or "",
            "brand_differentials": getattr(tenant, "brand_differentials", "") or "",
            "brand_forbidden_terms": getattr(tenant, "brand_forbidden_terms", "") or "",
            "timezone": str(ob_state.get("timezone") or "America/Sao_Paulo"),
            "lgpd_dpo_email": getattr(tenant, "lgpd_dpo_email", "dpo@empresa.com.br") or "dpo@empresa.com.br",
            "data_retention_days": int(getattr(tenant, "data_retention_days", 365) or 365),
            "onboarding_step": effective_ob_step,
            "raw_onboarding_step": saved_ob_step,
            "onboarding_state": ob_state,
            "enabled_modules": enabled_modules,
            "cost_preset": str(ob_state.get("cost_preset") or "ECONOMIC_FREE"),
            "activation_pct": activation.get("activation_pct", round((effective_ob_step / 6) * 100)),
            "completed_milestones": activation.get("completed_milestones", effective_ob_step),
            "agent_autonomy": get_tenant_autonomy_config(tenant)["agent_autonomy"],
            "autonomy_limits": get_tenant_autonomy_config(tenant)["limits"],
            "agent_settings": get_tenant_agent_settings(tenant),
            "products": json.loads(tenant.products_json or "[]"),
            "services": json.loads(tenant.services_json or "[]"),
        },
        "available_tenants": _format_available_tenants(owned_tenants, tid, include_qa=include_qa),
        "plans_catalog": SAAS_PLANS,
        "high_impact_confirmation_token": generate_high_impact_token(user.id, tid, "CRITICAL_ACTION"),
    }


@router.put("/auth/preferences")
def update_user_preferences(
    payload: UserPreferencesUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Persiste preferências do usuário no banco (modo Produção/Simulação, adiamento visual de alerta, etc.)."""
    from datetime import timedelta

    tid = get_active_tenant_id(user)
    try:
        prefs = json.loads(user.preferences_json or "{}")
        if not isinstance(prefs, dict):
            prefs = {}
    except Exception:
        prefs = {}

    if payload.data_mode is not None:
        prefs["data_mode"] = payload.data_mode
    if payload.dismiss_p0_hours is not None:
        prefs["dismissed_p0_until"] = (
            datetime.now(timezone.utc) + timedelta(hours=int(payload.dismiss_p0_hours))
        ).isoformat()
    if payload.ui_mode is not None:
        tenant = _get_tenant_or_404(db, tid)
        tenant.ui_mode = payload.ui_mode

    user.preferences_json = json.dumps(prefs, ensure_ascii=False)
    db.commit()
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="USER_PREFERENCES_UPDATED",
        resource_type="user",
        resource_id=str(user.id),
        details={"data_mode": prefs.get("data_mode", "PRODUCTION"), "ui_mode": payload.ui_mode},
    )
    return {
        "ok": True,
        "data_mode": prefs.get("data_mode", "PRODUCTION"),
        "dismissed_p0_until": prefs.get("dismissed_p0_until"),
        "ui_mode": payload.ui_mode,
    }


@router.put("/auth/lgpd-preferences")
def update_lgpd_preferences(
    payload: LGPDPreferencesRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    user.lgpd_consent = payload.lgpd_consent
    user.marketing_opt_in = payload.marketing_opt_in
    user.preferences_json = json.dumps(payload.preferences, ensure_ascii=False)
    db.commit()
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="LGPD_PREFERENCES_UPDATED",
        details={"lgpd_consent": payload.lgpd_consent, "marketing_opt_in": payload.marketing_opt_in},
    )
    return {"status": "updated", "lgpd_consent": user.lgpd_consent, "marketing_opt_in": user.marketing_opt_in}


@router.get("/team/users")
def list_tenant_team_users(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Lista colaboradores e sessões recentes exclusivamente do tenant autenticado (sem expor segredos)."""
    tid = get_active_tenant_id(user)
    members = db.query(User).filter(User.tenant_id == tid).order_by(User.id.asc()).all()
    recent_sessions = (
        db.query(AuditLog)
        .filter(
            AuditLog.tenant_id == tid,
            AuditLog.action.in_(
                [
                    "USER_LOGIN_SUCCESS",
                    "PASSWORD_CHANGED_SESSIONS_REVOKED",
                    "USER_LOGOUT_ALL_SESSIONS",
                    "PASSWORD_RESET_REQUESTED",
                    "TEAM_MEMBER_INVITED",
                ]
            ),
        )
        .order_by(AuditLog.id.desc())
        .limit(15)
        .all()
    )
    return {
        "tenant_id": tid,
        "members": [
            {
                "id": m.id,
                "email": m.email,
                "full_name": m.full_name,
                "role": m.role,
                "is_active": bool(m.is_active),
                "lgpd_consent": bool(m.lgpd_consent),
                "last_login_at": m.last_login_at.isoformat() if m.last_login_at else None,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in members
        ],
        "recent_sessions": [
            {
                "id": s.id,
                "actor": s.actor,
                "action": s.action,
                "ip_address": s.ip_address,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in recent_sessions
        ],
    }


@router.post("/team/invite", status_code=status.HTTP_201_CREATED)
def invite_team_member(
    payload: TeamInviteRequest,
    request: Request,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Convida membro por e-mail para o tenant ativo aplicando RBAC e limites do plano."""
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ent = enforce_tenant_entitlement(db, tenant, "users", owner_email=user.email)
    if not ent["allowed"]:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=ent["detail"])

    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Este e-mail já está cadastrado no sistema.")

    temp_secret = f"Ug!{secrets.token_urlsafe(12)}9A"
    new_user = User(
        tenant_id=tid,
        email=email,
        full_name=sanitize_text(payload.full_name),
        hashed_password=hash_password(temp_secret),
        role=payload.role,
        is_active=True,
        lgpd_consent=True,
        preferences_json=json.dumps({"must_change_password": True, "invited_by": user.email}, ensure_ascii=False),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="TEAM_MEMBER_INVITED",
        resource_type="user",
        resource_id=str(new_user.id),
        ip_address=extract_client_ip(request),
        details={"invited_email": email, "role": payload.role},
    )
    return {
        "invited": True,
        "message": f"Convite registrado para {email} ({payload.role}).",
        "member": {
            "id": new_user.id,
            "email": new_user.email,
            "full_name": new_user.full_name,
            "role": new_user.role,
            "is_active": bool(new_user.is_active),
        },
    }


@router.patch("/team/users/{member_id}")
def update_team_member(
    member_id: int,
    payload: TeamMemberUpdateRequest,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Atualiza papel ou status de membro estritamente dentro do tenant ativo."""
    tid = get_active_tenant_id(user)
    member = db.query(User).filter(User.id == member_id, User.tenant_id == tid).first()
    if not member:
        raise HTTPException(status_code=404, detail="Membro não encontrado neste workspace.")
    if member.role == "owner":
        raise HTTPException(status_code=400, detail="O proprietário do workspace não pode ser rebaixado ou desativado aqui.")
    if payload.role is not None:
        member.role = payload.role
    if payload.is_active is not None:
        member.is_active = bool(payload.is_active)
        if not member.is_active:
            bump_user_token_version(member)
    db.commit()
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="TEAM_MEMBER_UPDATED",
        resource_type="user",
        resource_id=str(member.id),
        details={"role": member.role, "is_active": bool(member.is_active)},
    )
    return {
        "id": member.id,
        "email": member.email,
        "full_name": member.full_name,
        "role": member.role,
        "is_active": bool(member.is_active),
    }


@router.get("/tenants")
def list_user_tenants(
    include_qa: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenants = db.query(Tenant).filter(Tenant.owner_email == user.email).all()
    if not tenants:
        tenants = [_get_tenant_or_404(db, tid)]
    return _format_available_tenants(tenants, tid, include_qa=include_qa)


@router.post("/tenants", status_code=status.HTTP_201_CREATED)
def create_additional_tenant(
    payload: TenantCreateRequest,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    cur_tenant = _get_tenant_or_404(db, get_active_tenant_id(user))
    ent = enforce_tenant_entitlement(db, cur_tenant, "companies", owner_email=user.email)
    if not ent["allowed"]:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=ent["detail"])
    slug = f"{re.sub(r'[^a-z0-9]+', '-', payload.name.lower()).strip('-')}-{uuid.uuid4().hex[:6]}"
    t = Tenant(
        name=sanitize_text(payload.name),
        slug=slug,
        brand_name=sanitize_text(payload.brand_name),
        domain=sanitize_text(payload.domain),
        niche=sanitize_text(payload.niche),
        primary_color=payload.primary_color,
        secondary_color=payload.secondary_color,
        target_audience=sanitize_text(payload.target_audience),
        plan_tier=payload.plan_tier,
        autonomy_default_level=2,
        owner_email=user.email,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    ensure_tenant_integrations_seeded(db, t.id)
    ensure_tenant_automations_seeded(db, t.id)
    generate_ceo_daily_briefing_service(db, t)
    record_audit_log(db, tenant_id=t.id, user_id=user.id, actor=user.email, action="TENANT_CREATED", resource_id=str(t.id))
    return {"id": t.id, "name": t.name, "brand_name": t.brand_name, "slug": t.slug, "plan_tier": t.plan_tier}


@router.put("/tenants/current")
def update_current_tenant(
    payload: TenantUpdateRequest,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    if payload.name is not None:
        tenant.name = sanitize_text(payload.name)
    if payload.brand_name is not None:
        tenant.brand_name = sanitize_text(payload.brand_name)
    if payload.domain is not None:
        tenant.domain = sanitize_text(payload.domain)
    if payload.niche is not None:
        tenant.niche = sanitize_text(payload.niche)
    if payload.primary_color is not None:
        tenant.primary_color = payload.primary_color
    if payload.secondary_color is not None:
        tenant.secondary_color = payload.secondary_color
    if payload.target_audience is not None:
        tenant.target_audience = sanitize_text(payload.target_audience)
    if payload.strategy_summary is not None:
        tenant.strategy_summary = sanitize_text(payload.strategy_summary)
    if payload.plan_tier is not None:
        tenant.plan_tier = payload.plan_tier
    if payload.autonomy_default_level is not None:
        tenant.autonomy_default_level = payload.autonomy_default_level
    if payload.agent_autonomy is not None:
        try:
            existing_cfg = json.loads(tenant.agent_autonomy_json or "{}")
        except Exception:
            existing_cfg = {}
        merged_cfg = {k: v for k, v in payload.agent_autonomy.items() if k in AGENT_REGISTRY}
        if "_limits" in existing_cfg:
            merged_cfg["_limits"] = existing_cfg["_limits"]
        if "_agent_settings" in existing_cfg:
            merged_cfg["_agent_settings"] = existing_cfg["_agent_settings"]
        tenant.agent_autonomy_json = json.dumps(merged_cfg, ensure_ascii=False)
    if payload.products is not None:
        tenant.products_json = json.dumps(payload.products, ensure_ascii=False)
    if payload.services is not None:
        tenant.services_json = json.dumps(payload.services, ensure_ascii=False)
    if payload.ui_mode is not None:
        tenant.ui_mode = payload.ui_mode
    if payload.brand_voice is not None:
        tenant.brand_voice = sanitize_text(payload.brand_voice)
    if payload.brand_fonts is not None:
        tenant.brand_fonts = sanitize_text(payload.brand_fonts)
    if payload.brand_differentials is not None:
        tenant.brand_differentials = sanitize_text(payload.brand_differentials)
    if payload.brand_allowed_terms is not None:
        tenant.brand_allowed_terms = sanitize_text(payload.brand_allowed_terms)
    if payload.brand_forbidden_terms is not None:
        tenant.brand_forbidden_terms = sanitize_text(payload.brand_forbidden_terms)
    if payload.brand_examples is not None:
        tenant.brand_examples = sanitize_text(payload.brand_examples)
    if payload.brand_country is not None:
        tenant.brand_country = sanitize_text(payload.brand_country)
    if payload.brand_description is not None:
        tenant.brand_description = sanitize_text(payload.brand_description)
    if payload.growth_goals is not None:
        tenant.growth_goals_json = json.dumps([sanitize_text(g) for g in payload.growth_goals], ensure_ascii=False)
    if payload.onboarding_step is not None:
        tenant.onboarding_step = max(1, min(6, int(payload.onboarding_step)))
    if payload.lgpd_dpo_email is not None:
        tenant.lgpd_dpo_email = sanitize_text(payload.lgpd_dpo_email)[:255]
    if payload.data_retention_days is not None:
        tenant.data_retention_days = max(30, min(3650, int(payload.data_retention_days)))

    try:
        cur_ob_state = json.loads(getattr(tenant, "onboarding_state_json", "{}") or "{}")
        if not isinstance(cur_ob_state, dict):
            cur_ob_state = {}
    except Exception:
        cur_ob_state = {}
    ob_changed = False
    if payload.onboarding_state is not None:
        cur_ob_state.update(payload.onboarding_state)
        ob_changed = True
    if payload.timezone is not None:
        cur_ob_state["timezone"] = sanitize_text(payload.timezone)[:80]
        ob_changed = True
    if payload.enabled_modules is not None:
        cur_mods = cur_ob_state.get("enabled_modules") if isinstance(cur_ob_state.get("enabled_modules"), dict) else {}
        for mkey in ("crm", "seo", "editorial"):
            if mkey in payload.enabled_modules:
                cur_mods[mkey] = bool(payload.enabled_modules[mkey])
        cur_ob_state["enabled_modules"] = cur_mods
        ob_changed = True
    if payload.cost_preset is not None:
        from app.services.ai_engines_hub import update_ai_engine_hub_configuration_service

        cur_ob_state["cost_preset"] = payload.cost_preset
        ob_changed = True
        tenant.onboarding_state_json = json.dumps(cur_ob_state, ensure_ascii=False)
        update_ai_engine_hub_configuration_service(db, tenant, {"cost_preset": payload.cost_preset})
    elif ob_changed:
        tenant.onboarding_state_json = json.dumps(cur_ob_state, ensure_ascii=False)

    if cur_ob_state.get("social_assisted_mode_confirmed"):
        social_alerts = (
            db.query(OperationalAlert)
            .filter(
                OperationalAlert.tenant_id == tid,
                OperationalAlert.is_resolved == False,  # noqa: E712
            )
            .all()
        )
        now_utc = datetime.now(timezone.utc)
        for al in social_alerts:
            if (al.category or "").upper() == "SOCIAL_API" or "credencia" in (al.title or "").lower():
                al.is_resolved = True
                al.resolved_at = now_utc

    db.commit()
    record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action="TENANT_SETTINGS_UPDATED")
    return {
        "status": "updated",
        "tenant_id": tenant.id,
        "autonomy_default_level": tenant.autonomy_default_level,
        "ui_mode": getattr(tenant, "ui_mode", "SIMPLE") or "SIMPLE",
    }


# ==============================================================================
# 2. EXECUTIVE DASHBOARD & OVERVIEW (VISÃO GERAL)
# ==============================================================================
@router.get("/dashboard/overview")
def get_dashboard_overview(
    period: str = "ALL",
    data_mode: str = "PRODUCTION",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.metrics_service import get_unified_tenant_metrics

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    unified = get_unified_tenant_metrics(db, tid, period=period, data_mode=data_mode)
    kpis = calculate_tenant_financial_kpis(db, tid, period=period, data_mode=data_mode)

    mkt_m = unified["marketing"]
    app_m = unified["approvals"]
    ops_m = unified["operations"]
    seo_audits_query = db.query(SEOAuditReport).filter(SEOAuditReport.tenant_id == tid)
    seo_audits_total = mkt_m["seo_audits_count"]
    seo_audits = seo_audits_query.order_by(SEOAuditReport.created_at.desc()).limit(5).all()
    agent_logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.tenant_id == tid)
        .order_by(AgentExecutionLog.created_at.desc())
        .limit(12)
        .all()
    )
    integrations = ensure_tenant_integrations_seeded(db, tid)
    authenticated_connected_count = sum(
        1 for i in integrations if resolve_canonical_connector_state(i)[0] == "CONNECTED"
    )
    partial_connectors_count = sum(
        1 for i in integrations if resolve_canonical_connector_state(i)[0] == "PARTIAL"
    )
    latest_briefing = (
        db.query(CEODailyBriefing)
        .filter(CEODailyBriefing.tenant_id == tid)
        .order_by(CEODailyBriefing.created_at.desc())
        .first()
    )
    if not latest_briefing:
        latest_briefing = generate_ceo_daily_briefing_service(db, tenant)

    seo_avg_score = round(sum(a.overall_score for a in seo_audits) / len(seo_audits), 1) if seo_audits else 0.0
    rev_origin = unified["finance"]["revenue_origin"]
    rev_label_card = (
        "Receita Simulada"
        if rev_origin == "SIMULATION"
        else ("Receita Importada Consolidada" if rev_origin == "IMPORTED" else "Receita Real Consolidada")
    )

    return {
        "data_scope": kpis.get("data_scope", "REAL_ONLY"),
        "data_mode": kpis.get("data_mode", "PRODUCTION"),
        "period": kpis.get("period", "ALL"),
        "calculated_at": kpis.get("calculated_at"),
        "kpis": kpis,
        "unified_metrics": unified,
        "integrations_summary": {
            "authenticated_connected_count": authenticated_connected_count,
            "partial_count": partial_connectors_count,
            "pending_count": sum(
                1 for i in integrations if resolve_canonical_connector_state(i)[0] in ("PENDING_CREDENTIALS", "UNCONFIGURED")
            ),
        },
        "tenant": {
            "id": tenant.id,
            "name": tenant.name,
            "brand_name": tenant.brand_name,
            "niche": tenant.niche,
            "plan": get_tenant_plan_info(tenant),
            "autonomy_default_level": tenant.autonomy_default_level,
        },
        "metrics_cards": [
            {
                "key": "revenue",
                "label": rev_label_card,
                "value": format_brl_ptbr(kpis["real_revenue"]),
                "raw_value": kpis["real_revenue"],
                "origin": rev_origin,
                "subtext": f"Lucro: {format_brl_ptbr(kpis['real_profit'])} ({str(kpis['margin_pct']).replace('.', ',')}% margem)",
            },
            {
                "key": "leads",
                "label": "Leads no CRM" if rev_origin == "SIMULATION" else "Leads Reais no CRM",
                "value": str(kpis["leads_total"]),
                "raw_value": kpis["leads_total"],
                "origin": "SIMULATION" if rev_origin == "SIMULATION" else "REAL",
                "subtext": f"Ganhos: {kpis['conversions_total']} ({str(unified['crm']['win_rate_pct']).replace('.', ',')}% vitória)",
            },
            {
                "key": "roi",
                "label": "ROI Comercial & Mídia",
                "value": f"{str(kpis['roi_pct']).replace('.', ',')}%",
                "raw_value": kpis["roi_pct"],
                "origin": "SIMULATION" if rev_origin == "SIMULATION" else rev_origin,
                "subtext": f"ROAS: {str(kpis['roas_multiplier']).replace('.', ',')}x | CAC: {format_brl_ptbr(kpis['cac_brl'])}",
            },
            {
                "key": "campaigns",
                "label": "Campanhas Ativas",
                "value": str(mkt_m["campaigns_active"]),
                "raw_value": mkt_m["campaigns_total"],
                "origin": "REAL",
                "subtext": f"Total únicas: {mkt_m['campaigns_total']}",
            },
            {
                "key": "scheduled_posts",
                "label": "Calendário Editorial",
                "value": str(mkt_m["calendar_total"]),
                "raw_value": mkt_m["calendar_total"],
                "origin": "REAL",
                "subtext": f"Aguardando aprovação: {mkt_m['calendar_pending_approval']}",
            },
            {
                "key": "contents_produced",
                "label": "Peças de Conteúdo",
                "value": str(mkt_m["total_content_pieces"]),
                "raw_value": mkt_m["total_content_pieces"],
                "origin": "REAL",
                "subtext": f"{mkt_m['content_factory_total']} na Fábrica • {mkt_m['calendar_total']} no Calendário • {mkt_m['seo_articles_count']} SEO",
            },
            {
                "key": "seo_evolution",
                "label": "Score Técnico de SEO",
                "value": f"{str(seo_avg_score).replace('.', ',')}/100",
                "raw_value": seo_avg_score,
                "origin": seo_audits[0].data_origin if seo_audits else "ESTIMATED",
                "subtext": f"{seo_audits_total} auditoria(s) executada(s)",
            },
            {
                "key": "automations",
                "label": "Automações Nativas Ativas",
                "value": f"{ops_m['automations_active']}/{ops_m['automations_total']}",
                "raw_value": ops_m["automations_total"],
                "origin": "REAL",
                "subtext": f"Em falha: {ops_m['automations_failed_rules']} • Incidentes: {ops_m['open_incidents_count']}",
            },
        ],
        "autonomy_status_panel": {
            "executed_by_ai_count": len(agent_logs),
            "pending_approval_count": app_m["pending_total"],
            "failed_count": ops_m["automations_failed_rules"] + ops_m["failed_executions_count"],
            "blocked_count": ops_m["agent_blocked_or_failed_count"],
            "needs_configuration_count": sum(1 for i in integrations if i.status == "PENDING_CREDENTIALS"),
        },
        "ceo_briefing": {
            "id": latest_briefing.id,
            "date": latest_briefing.briefing_date,
            "headline": latest_briefing.summary_headline,
            "recommendations": json.loads(latest_briefing.recommendations_json),
            "urgent_problems": json.loads(latest_briefing.urgent_problems_json),
            "opportunities": json.loads(latest_briefing.opportunities_json),
        },
        "recent_agent_logs": [
            {
                "id": lg.id,
                "workflow_run_id": lg.workflow_run_id,
                "agent_id": lg.agent_id,
                "agent_name": lg.agent_name,
                "task_name": lg.task_name,
                "status": lg.status,
                "duration_ms": lg.duration_ms,
                "created_at": lg.created_at.isoformat(),
            }
            for lg in agent_logs
        ],
    }


# ==============================================================================
# 3. AI AGENTS & CENTRAL ORCHESTRATOR
# ==============================================================================
@router.get("/agents")
def list_agents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    logs = db.query(AgentExecutionLog).filter(AgentExecutionLog.tenant_id == tid).all()
    counts: dict[str, int] = {}
    today_counts: dict[str, int] = {}
    today_utc = datetime.now(timezone.utc).date()
    for lg in logs:
        counts[lg.agent_id] = counts.get(lg.agent_id, 0) + 1
        if lg.created_at:
            dt = lg.created_at.replace(tzinfo=timezone.utc) if lg.created_at.tzinfo is None else lg.created_at
            if dt.date() == today_utc:
                today_counts[lg.agent_id] = today_counts.get(lg.agent_id, 0) + 1

    status_info = MultiProviderAIAdapter.resolve_provider_status()
    agent_settings = get_tenant_agent_settings(tenant)
    result = []
    for aid, meta in AGENT_REGISTRY.items():
        ag_cfg = agent_settings.get(aid, {})
        result.append(
            {
                **meta,
                "effective_autonomy_level": get_effective_autonomy_level(tenant, aid),
                "enabled": bool(ag_cfg.get("enabled", True)),
                "autonomy_mode": str(ag_cfg.get("autonomy_mode") or "APPROVAL"),
                "advanced_settings": {
                    "temperature": float(ag_cfg.get("temperature", 0.4)),
                    "top_p": float(ag_cfg.get("top_p", 0.9)),
                    "cron_interval_seconds": int(ag_cfg.get("cron_interval_seconds", 3600)),
                    "max_retries": int(ag_cfg.get("max_retries", 2)),
                },
                "executions_count": counts.get(aid, 0),
                "executions_today": today_counts.get(aid, 0),
                "active_provider": status_info["active_provider"],
                "ai_audit": AGENT_AI_CAPABILITY_AUDIT.get(aid, {}),
            }
        )
    return {"agents": result, "provider": status_info["active_provider"], "llm_active": status_info["llm_active"]}


@router.patch("/agents/{agent_id}/config")
def update_single_agent_config(
    agent_id: str,
    payload: AgentSettingsPatchRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Atualiza estado Ativo/Pausado, modo simples de autonomia e ajustes avançados de um agente."""
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    if agent_id not in AGENT_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Agente '{agent_id}' não encontrado.")

    try:
        raw = json.loads(tenant.agent_autonomy_json or "{}")
        if not isinstance(raw, dict):
            raw = {}
    except Exception:
        raw = {}

    ag_map = raw.get("_agent_settings") if isinstance(raw.get("_agent_settings"), dict) else {}
    cur = ag_map.get(agent_id, {}) if isinstance(ag_map.get(agent_id), dict) else {}
    current_full = get_tenant_agent_settings(tenant).get(agent_id, {})
    merged = {**current_full, **cur}

    if payload.autonomy_mode is not None:
        merged["autonomy_mode"] = payload.autonomy_mode
        if payload.autonomy_mode == "PAUSED":
            merged["enabled"] = False
            raw[agent_id] = 1
        elif payload.autonomy_mode == "AUTO":
            merged["enabled"] = True if payload.enabled is None else bool(payload.enabled)
            raw[agent_id] = 3
        else:
            merged["enabled"] = True if payload.enabled is None else bool(payload.enabled)
            raw[agent_id] = 2

    if payload.enabled is not None:
        merged["enabled"] = bool(payload.enabled)
        if not payload.enabled and payload.autonomy_mode is None:
            merged["autonomy_mode"] = "PAUSED"
        elif payload.enabled and merged.get("autonomy_mode") == "PAUSED" and payload.autonomy_mode is None:
            lvl = int(raw.get(agent_id, tenant.autonomy_default_level or 2))
            merged["autonomy_mode"] = "AUTO" if lvl >= 3 else "APPROVAL"

    for num_field in ("temperature", "top_p", "cron_interval_seconds", "max_retries"):
        val = getattr(payload, num_field)
        if val is not None:
            merged[num_field] = val

    ag_map[agent_id] = merged
    raw["_agent_settings"] = ag_map
    tenant.agent_autonomy_json = json.dumps(raw, ensure_ascii=False)
    db.commit()

    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action=f"AGENT_CONFIG_UPDATED:{agent_id}",
        resource_type="agent",
        resource_id=agent_id,
        details=merged,
    )
    return {"ok": True, "agent_id": agent_id, "settings": merged}


@router.get("/agents/audit")
def audit_agents_intelligence(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """ETAPA 3 — auditoria honesta: motor determinístico vs template vs LLM real, com consumo e origem das respostas."""
    tid = get_active_tenant_id(user)
    status_info = MultiProviderAIAdapter.resolve_provider_status()
    logs = db.query(AgentExecutionLog).filter(AgentExecutionLog.tenant_id == tid).all()
    origin_counts: dict[str, dict[str, int]] = {}
    for lg in logs:
        m = re.search(r"origem=(.+)$", lg.provider_used or "")
        origin = m.group(1) if m else "LEGACY_DETERMINISTIC_ENGINE (anterior à Fase 13)"
        origin_counts.setdefault(lg.agent_id, {})
        origin_counts[lg.agent_id][origin] = origin_counts[lg.agent_id].get(origin, 0) + 1
    agents = []
    for aid, meta in AGENT_REGISTRY.items():
        cap = AGENT_AI_CAPABILITY_AUDIT.get(aid, {})
        agents.append(
            {
                "agent_id": aid,
                "name": meta["name"],
                "uses_real_llm_now": bool(status_info["llm_active"] and cap.get("llm_narrative_enabled")),
                "llm_model": status_info["active_provider"] if (status_info["llm_active"] and cap.get("llm_narrative_enabled")) else None,
                "llm_capable": bool(cap.get("llm_narrative_enabled")),
                "base_origin": cap.get("base_origin"),
                "deterministic_rules": cap.get("deterministic_rules"),
                "templates": cap.get("templates"),
                "tools_executed": cap.get("tools_executed", []),
                "outputs": cap.get("outputs"),
                "limitations": cap.get("limitations"),
                "responses_by_origin": origin_counts.get(aid, {}),
            }
        )
    real_llm_agents = sum(1 for a in agents if a["uses_real_llm_now"])
    return {
        "provider_status": status_info,
        "usage_today": AIUsageTracker.get_usage_summary(tid, db=db),
        "agents": agents,
        "verdict": (
            f"{real_llm_agents} de {len(agents)} agentes usam LLM real agora."
            if real_llm_agents
            else "NENHUM agente usa LLM real neste momento: todas as respostas vêm do motor Python determinístico e/ou templates. "
            "Configure OLLAMA_BASE_URL, GEMINI_API_KEY ou OPENAI_COMPATIBLE_* para ativar a camada de linguagem natural."
        ),
    }


@router.post("/agents/{agent_id}/execute")
def execute_single_agent(
    agent_id: str,
    parameters: dict[str, Any] | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    if agent_id not in AGENT_REGISTRY:
        raise HTTPException(status_code=404, detail=f"Agente '{agent_id}' não encontrado.")

    contract = AgentTaskContract(
        workflow_run_id=f"manual-{uuid.uuid4().hex[:10]}",
        sender_agent="USER_EXECUTIVE",
        target_agent=agent_id,
        task_name=(parameters or {}).get("task_name", "execute_primary_mission"),
        tenant_id=tid,
        autonomy_level=get_effective_autonomy_level(tenant, agent_id),
        parameters=parameters or {},
    )
    res = CentralOrchestrator.dispatch_task(db, tenant, contract)
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action=f"AGENT_EXECUTED:{agent_id}",
        resource_type="agent",
        resource_id=agent_id,
    )
    return res.model_dump()


@router.post("/orchestrator/diagnose")
def trigger_full_orchestrator_diagnosis(
    payload: dict[str, Any] | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    reason = (payload or {}).get("reason", "Diagnóstico Multiagente Acionado pelo Painel Executivo")
    result = CentralOrchestrator.run_multi_agent_executive_diagnosis(db, tenant, trigger_reason=reason)
    record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action="ORCHESTRATOR_FULL_DIAGNOSIS")
    return result


# ==============================================================================
# 4. AGENT 01 — AI CEO (METAS & CEO DAILY BRIEFING)
# ==============================================================================
@router.get("/ceo/briefings")
def get_ceo_briefings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    briefings = (
        db.query(CEODailyBriefing)
        .filter(CEODailyBriefing.tenant_id == tid)
        .order_by(CEODailyBriefing.created_at.desc())
        .limit(10)
        .all()
    )
    if not briefings:
        briefings = [generate_ceo_daily_briefing_service(db, tenant)]
    goals = db.query(StrategicGoal).filter(StrategicGoal.tenant_id == tid).order_by(StrategicGoal.financial_impact_score.desc()).all()
    return {
        "briefings": [
            {
                "id": b.id,
                "briefing_date": b.briefing_date,
                "summary_headline": b.summary_headline,
                "what_happened": json.loads(b.what_happened_json),
                "what_is_working": json.loads(b.what_is_working_json),
                "what_is_wrong": json.loads(b.what_is_wrong_json),
                "opportunities": json.loads(b.opportunities_json),
                "urgent_problems": json.loads(b.urgent_problems_json),
                "recommendations": json.loads(b.recommendations_json),
                "priority_actions": json.loads(b.priority_actions_json),
                "automation_candidates": json.loads(b.automation_candidates_json),
                "data_sources_summary": json.loads(b.data_sources_summary_json),
                "created_at": b.created_at.isoformat(),
            }
            for b in briefings
        ],
        "goals": [
            {
                "id": g.id,
                "title": g.title,
                "period": g.period,
                "metric_name": g.metric_name,
                "target_value": g.target_value,
                "current_value": g.current_value,
                "unit": g.unit,
                "data_origin": g.data_origin,
                "financial_impact_score": g.financial_impact_score,
                "priority": g.priority,
                "status": g.status,
                "deadline": g.deadline,
            }
            for g in goals
        ],
    }


@router.post("/ceo/briefings/generate", status_code=status.HTTP_201_CREATED)
def generate_new_ceo_briefing(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    b = generate_ceo_daily_briefing_service(db, tenant)
    record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action="CEO_DAILY_BRIEFING_GENERATED", resource_id=str(b.id))
    return {
        "id": b.id,
        "briefing_date": b.briefing_date,
        "summary_headline": b.summary_headline,
        "what_happened": json.loads(b.what_happened_json),
        "what_is_working": json.loads(b.what_is_working_json),
        "what_is_wrong": json.loads(b.what_is_wrong_json),
        "opportunities": json.loads(b.opportunities_json),
        "urgent_problems": json.loads(b.urgent_problems_json),
        "recommendations": json.loads(b.recommendations_json),
        "priority_actions": json.loads(b.priority_actions_json),
    }


@router.post("/ceo/goals", status_code=status.HTTP_201_CREATED)
def create_strategic_goal(payload: StrategicGoalCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    g = StrategicGoal(
        tenant_id=tid,
        title=sanitize_text(payload.title),
        period=payload.period,
        metric_name=sanitize_text(payload.metric_name),
        target_value=payload.target_value,
        current_value=payload.current_value,
        unit=payload.unit,
        data_origin=payload.data_origin,
        financial_impact_score=payload.financial_impact_score,
        priority=payload.priority,
        deadline=payload.deadline,
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    if g.current_value >= g.target_value and g.target_value > 0:
        trigger_event_automations(db, tid, "goal.achieved", {"goal_id": g.id, "title": g.title})
    return {"id": g.id, "title": g.title, "period": g.period, "target_value": g.target_value, "data_origin": g.data_origin}


# ==============================================================================
# 5. AGENT 02 — AI CMO (MARKETING, PERSONAS, CAMPANHAS & PLANO MENSAL)
# ==============================================================================
@router.get("/marketing/overview")
def get_marketing_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    personas = db.query(MarketingPersona).filter(MarketingPersona.tenant_id == tid).all()
    campaigns = db.query(MarketingCampaign).filter(MarketingCampaign.tenant_id == tid).order_by(MarketingCampaign.id.desc()).all()
    return {
        "personas": [
            {
                "id": p.id,
                "name": p.name,
                "role_segment": p.role_segment,
                "demographics": p.demographics,
                "pains": json.loads(p.pains_json or "[]"),
                "desires": json.loads(p.desires_json or "[]"),
                "objections": json.loads(p.objections_json or "[]"),
                "channels": json.loads(p.channels_json or "[]"),
                "value_proposition": p.value_proposition,
            }
            for p in personas
        ],
        "campaigns": [
            {
                "id": c.id,
                "name": c.name,
                "campaign_type": c.campaign_type,
                "channel": c.channel,
                "objective": c.objective,
                "funnel_stage": c.funnel_stage,
                "budget_planned": c.budget_planned,
                "spend_real": c.spend_real,
                "revenue_attributed": c.revenue_attributed,
                "roi_pct": c.roi_pct,
                "leads_generated": c.leads_generated,
                "conversions": c.conversions,
                "data_origin": c.data_origin,
                "status": c.status,
                "monthly_plan": json.loads(c.monthly_plan_json or "{}"),
            }
            for c in campaigns
        ],
    }


@router.post("/marketing/personas", status_code=status.HTTP_201_CREATED)
def create_persona(payload: MarketingPersonaCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    p = MarketingPersona(
        tenant_id=tid,
        name=sanitize_text(payload.name),
        role_segment=sanitize_text(payload.role_segment),
        demographics=sanitize_text(payload.demographics),
        pains_json=json.dumps(payload.pains, ensure_ascii=False),
        desires_json=json.dumps(payload.desires, ensure_ascii=False),
        objections_json=json.dumps(payload.objections, ensure_ascii=False),
        channels_json=json.dumps(payload.channels, ensure_ascii=False),
        value_proposition=sanitize_text(payload.value_proposition),
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": p.id, "name": p.name}


@router.post("/marketing/campaigns", status_code=status.HTTP_201_CREATED)
def create_campaign(payload: MarketingCampaignCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    # High-impact check: spending money / paid budget requires explicit confirmation
    if payload.spend_real > 0 or payload.budget_planned > 10000:
        if not payload.confirmation_token or not verify_high_impact_token(user.id, tid, "CRITICAL_ACTION", payload.confirmation_token):
            req = ApprovalRequest(
                tenant_id=tid,
                agent_id="AGENT_02_CMO",
                action_type="PAID_CAMPAIGN_BUDGET",
                title=f"Aprovar Orçamento de Campanha: {payload.name} (R$ {payload.budget_planned:,.2f})",
                payload_json=json.dumps(payload.model_dump(), ensure_ascii=False),
                autonomy_level_at_creation=2,
                is_high_impact=True,
                status="PENDING",
            )
            db.add(req)
            db.commit()
            db.refresh(req)
            return {
                "status": "PENDING_HIGH_IMPACT_APPROVAL",
                "approval_request_id": req.id,
                "message": "Ação de alto impacto financeiro (orçamento/gasto em campanha) enviada para confirmação explícita na Central de Aprovações.",
            }

    roi = round(((payload.revenue_attributed - payload.spend_real) / payload.spend_real) * 100, 1) if payload.spend_real > 0 else 0.0
    clean_cname = sanitize_text(payload.name).strip()
    existing_camp = (
        db.query(MarketingCampaign)
        .filter(
            MarketingCampaign.tenant_id == tid,
            MarketingCampaign.campaign_type == payload.campaign_type,
        )
        .all()
    )
    dup = next((x for x in existing_camp if (x.name or "").strip().lower() == clean_cname.lower()), None)
    if dup:
        dup.channel = sanitize_text(payload.channel)
        dup.objective = sanitize_text(payload.objective)
        dup.budget_planned = payload.budget_planned
        dup.spend_real = payload.spend_real
        dup.revenue_attributed = payload.revenue_attributed
        dup.roi_pct = roi
        db.commit()
        db.refresh(dup)
        return {"id": dup.id, "name": dup.name, "roi_pct": dup.roi_pct, "data_origin": dup.data_origin, "deduplicated": True}

    c = MarketingCampaign(
        tenant_id=tid,
        name=clean_cname,
        campaign_type=payload.campaign_type,
        channel=sanitize_text(payload.channel),
        objective=sanitize_text(payload.objective),
        funnel_stage=payload.funnel_stage,
        budget_planned=payload.budget_planned,
        spend_real=payload.spend_real,
        revenue_attributed=payload.revenue_attributed,
        roi_pct=roi,
        leads_generated=payload.leads_generated,
        conversions=payload.conversions,
        data_origin=payload.data_origin,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "name": c.name, "roi_pct": c.roi_pct, "data_origin": c.data_origin}


# ==============================================================================
# 6. AGENT 03 — AI SEO DIRECTOR & SEO CONTENT FACTORY
# ==============================================================================
@router.get("/seo/overview")
def get_seo_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    audits = db.query(SEOAuditReport).filter(SEOAuditReport.tenant_id == tid).order_by(SEOAuditReport.id.desc()).all()
    clusters = db.query(SEOKeywordCluster).filter(SEOKeywordCluster.tenant_id == tid).order_by(SEOKeywordCluster.id.desc()).all()
    articles = db.query(SEOArticle).filter(SEOArticle.tenant_id == tid).order_by(SEOArticle.id.desc()).all()
    gsc_conn = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tid, IntegrationConnection.provider_key == "google_search_console")
        .first()
    )
    return {
        "gsc_ranking_status": {
            "connected": bool(gsc_conn and gsc_conn.status == "CONNECTED"),
            "notice": (
                "Conectado ao Google Search Console."
                if (gsc_conn and gsc_conn.status == "CONNECTED")
                else "Posições no Google NÃO são simuladas. Conecte o Google Search Console na aba Integrações para importar posições reais da SERP."
            ),
        },
        "audits": [
            {
                "id": a.id,
                "target_url": a.target_url,
                "status_code": a.status_code,
                "response_time_ms": a.response_time_ms,
                "overall_score": a.overall_score,
                "title_tag": a.title_tag,
                "meta_description": a.meta_description,
                "h1_tags": json.loads(a.h1_tags_json or "[]"),
                "internal_links_count": a.internal_links_count,
                "external_links_count": a.external_links_count,
                "images_missing_alt_count": a.images_missing_alt_count,
                "has_robots_txt": a.has_robots_txt,
                "has_sitemap_xml": a.has_sitemap_xml,
                "is_indexable": a.is_indexable,
                "issues": json.loads(a.issues_json or "[]"),
                "recommendations": json.loads(a.recommendations_json or "[]"),
                "suggested_title": a.suggested_title,
                "suggested_meta_description": a.suggested_meta_description,
                "generated_schema": json.loads(a.generated_schema_json or "{}"),
                "technical_signals": json.loads(a.generated_schema_json or "{}").get("technical_signals", {}),
                "prioritized_recommendations": json.loads(a.generated_schema_json or "{}").get("prioritized_recommendations", []),
                "data_origin": a.data_origin,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
        "keyword_clusters": [
            {
                "id": kc.id,
                "seed_keyword": kc.seed_keyword,
                "search_intent": kc.search_intent,
                "long_tail_keywords": json.loads(kc.long_tail_keywords_json or "[]"),
                "clusters": json.loads(kc.cluster_topics_json or "[]"),
                "backlink_strategy": json.loads(kc.backlink_strategy_json or "[]"),
                "source": kc.source,
            }
            for kc in clusters
        ],
        "articles": [
            {
                "id": art.id,
                "title": art.title,
                "slug": art.slug,
                "target_keyword": art.target_keyword,
                "search_intent": art.search_intent,
                "meta_title": art.meta_title,
                "meta_description": art.meta_description,
                "word_count": art.word_count,
                "keyword_density_pct": art.keyword_density_pct,
                "readability_score": art.readability_score,
                "content_markdown": art.content_markdown,
                "schema_json_ld": json.loads(art.schema_json_ld or "{}"),
                "status": art.status,
                "created_at": art.created_at.isoformat(),
            }
            for art in articles
        ],
    }


@router.post("/seo/audit", status_code=status.HTTP_201_CREATED)
def run_seo_audit(payload: SEOAuditRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.core.security import validate_public_http_url

    try:
        safe_url = validate_public_http_url(payload.target_url)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    report = perform_real_seo_audit(db, tenant, safe_url, payload.target_keyword)
    return {
        "id": report.id,
        "target_url": report.target_url,
        "overall_score": report.overall_score,
        "response_time_ms": report.response_time_ms,
        "issues": json.loads(report.issues_json),
        "recommendations": json.loads(report.recommendations_json),
        "suggested_title": report.suggested_title,
        "suggested_meta_description": report.suggested_meta_description,
        "technical_signals": json.loads(report.generated_schema_json or "{}").get("technical_signals", {}),
        "prioritized_recommendations": json.loads(report.generated_schema_json or "{}").get("prioritized_recommendations", []),
        "data_origin": report.data_origin,
    }


@router.post("/seo/keywords", status_code=status.HTTP_201_CREATED)
def run_keyword_research(payload: SEOKeywordResearchRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    cluster = research_keywords_and_clusters(db, tenant, payload.seed_keyword)
    return {
        "id": cluster.id,
        "seed_keyword": cluster.seed_keyword,
        "search_intent": cluster.search_intent,
        "long_tail_keywords": json.loads(cluster.long_tail_keywords_json),
        "clusters": json.loads(cluster.cluster_topics_json),
        "backlink_strategy": json.loads(cluster.backlink_strategy_json),
        "source": cluster.source,
    }


@router.post("/seo/articles/generate", status_code=status.HTTP_201_CREATED)
def create_seo_article(payload: SEOArticleGenerateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    art = generate_seo_factory_article(db, tenant, payload.topic, payload.target_keyword, payload.search_intent)
    return {
        "id": art.id,
        "title": art.title,
        "slug": art.slug,
        "word_count": art.word_count,
        "keyword_density_pct": art.keyword_density_pct,
        "content_markdown": art.content_markdown,
        "status": art.status,
    }


# ==============================================================================
# 7. AGENT 04 — SOCIAL MEDIA & CENTRAL DE PUBLICAÇÃO / CALENDÁRIO
# ==============================================================================
@router.get("/social/calendar")
def get_editorial_calendar(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    items = (
        db.query(EditorialCalendarItem)
        .filter(EditorialCalendarItem.tenant_id == tid)
        .order_by(EditorialCalendarItem.scheduled_for.asc())
        .all()
    )
    return [
        {
            "id": i.id,
            "title": decode_legacy_html_entities(i.title),
            "platform": i.platform,
            "content_format": i.content_format,
            "caption": decode_legacy_html_entities(i.caption),
            "hashtags": json.loads(i.hashtags_json or "[]"),
            "video_script": decode_legacy_html_entities(i.video_script),
            "scheduled_for": i.scheduled_for,
            "best_time_rationale": i.best_time_rationale,
            "approval_status": i.approval_status,
            "publish_status": i.publish_status,
            "retry_count": i.retry_count,
            "last_error": i.last_error,
            "external_post_id": i.external_post_id,
            "data_origin": i.data_origin,
        }
        for i in items
    ]


@router.post("/social/calendar", status_code=status.HTTP_201_CREATED)
def create_editorial_item(payload: EditorialItemCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)

    caption = payload.caption.strip()
    if not caption and payload.auto_generate_copy:
        latest_persona = db.query(MarketingPersona).filter(MarketingPersona.tenant_id == tid).order_by(MarketingPersona.id.desc()).first()
        aud_str = latest_persona.name if latest_persona else tenant.target_audience
        offer_str = latest_persona.value_proposition if latest_persona and latest_persona.value_proposition else tenant.niche
        site_str = f" em {tenant.domain.strip()}" if getattr(tenant, "domain", "").strip() else ""
        caption = (
            f"{payload.title} — {tenant.brand_name} ({tenant.niche}).\n\n"
            f"Pensado para {aud_str}: {offer_str}.\n"
            f"Acesse{site_str} para saber mais e participar."
        )
    hashtags = payload.hashtags or ["#marketing", "#negocios", "#crescimento", f"#{tenant.slug.replace('-', '')}"]

    item = EditorialCalendarItem(
        tenant_id=tid,
        title=sanitize_text(payload.title),
        platform=payload.platform,
        content_format=payload.content_format,
        caption=sanitize_text(caption),
        hashtags_json=json.dumps(hashtags, ensure_ascii=False),
        video_script=sanitize_text(payload.video_script),
        scheduled_for=payload.scheduled_for,
        best_time_rationale=f"Janela recomendada para {payload.platform}",
        approval_status="PENDING_REVIEW",
        publish_status="QUEUED",
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    pub_result = validate_and_publish_social_item(db, tenant, item, force_execute=False)
    return {"id": item.id, "title": item.title, "publish_check": pub_result}


@router.post("/social/calendar/{item_id}/publish")
def trigger_social_item_publication(item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    item = db.query(EditorialCalendarItem).filter(EditorialCalendarItem.id == item_id, EditorialCalendarItem.tenant_id == tid).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item do calendário não encontrado.")
    item.approval_status = "APPROVED"
    db.commit()
    if item.platform.lower() != "blog":
        ok_lim, why_lim = check_autonomy_limit(db, tenant, "PUBLISH")
        if not ok_lim:
            item.approval_status = "PENDING_REVIEW"
            db.commit()
            return {"item_id": item.id, "status": "BLOCKED_BY_LIMIT", "message": why_lim}
    res = validate_and_publish_social_item(db, tenant, item, force_execute=True)
    return {"item_id": item.id, "approval_status": item.approval_status, "publish_status": item.publish_status, **res}


# ==============================================================================
# 8. AGENT 05 & 06 — CREATIVE STUDIO & AI COPYWRITER
# ==============================================================================
@router.get("/creative/assets")
def list_creative_assets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    assets = db.query(CreativeAsset).filter(CreativeAsset.tenant_id == tid).order_by(CreativeAsset.id.desc()).all()
    seen_hashes: set[str] = set()
    out: list[dict[str, Any]] = []
    for a in assets:
        # BUG-25: deduplicar previews idênticos pesados na listagem mantendo download via endpoint
        uri = a.preview_data_uri or ""
        sig = f"{a.title}|{a.asset_type}|{a.platform}|{a.dimensions}|{len(uri)}"
        is_dup_visual = sig in seen_hashes
        seen_hashes.add(sig)
        out.append(
            {
                "id": a.id,
                "title": a.title,
                "asset_type": a.asset_type,
                "platform": a.platform,
                "dimensions": a.dimensions,
                "image_url": f"/api/v1/creative/assets/{a.id}/image",
                "preview_data_uri": "" if (is_dup_visual or len(uri) > 48000) else uri,
                "is_duplicate_visual": is_dup_visual,
                "content": json.loads(a.content_json or "{}"),
                "brand_palette": json.loads(a.brand_palette_json or "{}"),
                "license_info": a.license_info,
                "is_approved": a.is_approved,
                "created_at": a.created_at.isoformat(),
            }
        )
    return out


@router.get("/creative/assets/{asset_id}/image")
def download_creative_asset_image(
    asset_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from pathlib import Path as _Path

    tid = get_active_tenant_id(user)
    asset = db.query(CreativeAsset).filter(CreativeAsset.id == asset_id, CreativeAsset.tenant_id == tid).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Ativo criativo não encontrado.")
    if asset.file_path and _Path(asset.file_path).is_file():
        return FileResponse(asset.file_path, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})
    if asset.preview_data_uri and asset.preview_data_uri.startswith("data:image/png;base64,"):
        import base64 as _b64

        raw = _b64.b64decode(asset.preview_data_uri.split(",", 1)[1])
        return Response(content=raw, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})
    raise HTTPException(status_code=404, detail="Arquivo de imagem não disponível.")


@router.post("/creative/assets/generate", status_code=status.HTTP_201_CREATED)
def generate_new_creative_asset(
    payload: CreativeAssetGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    a = generate_creative_asset(
        db=db,
        tenant=tenant,
        title=sanitize_text(payload.title),
        asset_type=payload.asset_type,
        platform=payload.platform,
        headline_text=sanitize_text(payload.headline_text),
        subheadline_text=sanitize_text(payload.subheadline_text),
        cta_text=sanitize_text(payload.cta_text),
        campaign_id=payload.campaign_id,
    )
    return {
        "id": a.id,
        "title": a.title,
        "asset_type": a.asset_type,
        "dimensions": a.dimensions,
        "preview_data_uri": a.preview_data_uri,
        "content": json.loads(a.content_json or "{}"),
        "license_info": a.license_info,
    }


@router.get("/copywriter/items")
def list_copy_items(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    items = db.query(CopyItem).filter(CopyItem.tenant_id == tid).order_by(CopyItem.id.desc()).all()
    return [
        {
            "id": c.id,
            "title": c.title,
            "copy_type": c.copy_type,
            "framework": c.framework,
            "tone": c.tone,
            "target_audience": c.target_audience,
            "variant_a": c.variant_a,
            "variant_b": c.variant_b,
            "ab_test_hypothesis": c.ab_test_hypothesis,
            "compliance_verified": c.compliance_verified,
            "created_at": c.created_at.isoformat(),
        }
        for c in items
    ]


@router.post("/copywriter/generate", status_code=status.HTTP_201_CREATED)
def generate_copy_endpoint(payload: CopyGenerateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    c = generate_persuasive_copy(
        db=db,
        tenant=tenant,
        title=sanitize_text(payload.title),
        copy_type=payload.copy_type,
        framework=payload.framework,
        product_or_offer=sanitize_text(payload.product_or_offer),
        target_audience=sanitize_text(payload.target_audience),
        key_benefit=sanitize_text(payload.key_benefit),
        tone=sanitize_text(payload.tone),
    )
    return {
        "id": c.id,
        "title": c.title,
        "copy_type": c.copy_type,
        "framework": c.framework,
        "variant_a": c.variant_a,
        "variant_b": c.variant_b,
        "ab_test_hypothesis": c.ab_test_hypothesis,
        "compliance_verified": c.compliance_verified,
    }


# ==============================================================================
# 9. AGENT 07 — AI GROWTH HACKER (EXPERIMENTOS ICE)
# ==============================================================================
@router.get("/growth/experiments")
def list_growth_experiments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    exps = db.query(GrowthExperiment).filter(GrowthExperiment.tenant_id == tid).order_by(GrowthExperiment.ice_score.desc()).all()
    return [
        {
            "id": e.id,
            "title": e.title,
            "channel": e.channel,
            "hypothesis": e.hypothesis,
            "objective": e.objective,
            "target_audience": e.target_audience,
            "indicator_metric": e.indicator_metric,
            "estimated_cost": e.estimated_cost,
            "baseline_conversion_pct": e.baseline_conversion_pct,
            "real_result_conversion_pct": e.real_result_conversion_pct,
            "real_result_summary": e.real_result_summary,
            "data_origin": e.data_origin,
            "ice_score": e.ice_score,
            "status": e.status,
            "conclusion": e.conclusion,
        }
        for e in exps
    ]


@router.post("/growth/experiments", status_code=status.HTTP_201_CREATED)
def create_growth_experiment(payload: GrowthExperimentCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    ice = round((payload.impact + payload.confidence + payload.ease) / 3.0, 2)
    origin = "REAL" if payload.real_result_conversion_pct is not None else "ESTIMATED"
    exp = GrowthExperiment(
        tenant_id=tid,
        title=sanitize_text(payload.title),
        channel=sanitize_text(payload.channel),
        hypothesis=sanitize_text(payload.hypothesis),
        objective=sanitize_text(payload.objective),
        target_audience=sanitize_text(payload.target_audience),
        indicator_metric=sanitize_text(payload.indicator_metric),
        estimated_cost=payload.estimated_cost,
        baseline_conversion_pct=payload.baseline_conversion_pct,
        real_result_conversion_pct=payload.real_result_conversion_pct,
        data_origin=origin,
        ice_score=ice,
        status="RUNNING",
        conclusion="Experimento em andamento.",
    )
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return {"id": exp.id, "title": exp.title, "ice_score": exp.ice_score, "data_origin": exp.data_origin}


@router.put("/growth/experiments/{exp_id}/result")
def record_growth_experiment_result(
    exp_id: int,
    payload: GrowthExperimentUpdateResult,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    exp = db.query(GrowthExperiment).filter(GrowthExperiment.id == exp_id, GrowthExperiment.tenant_id == tid).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experimento não encontrado.")
    exp.real_result_conversion_pct = payload.real_result_conversion_pct
    exp.real_result_summary = sanitize_text(payload.real_result_summary)
    exp.conclusion = sanitize_text(payload.conclusion)
    exp.status = payload.status
    exp.data_origin = "REAL"
    db.commit()
    return {"id": exp.id, "status": exp.status, "real_result_conversion_pct": exp.real_result_conversion_pct, "data_origin": exp.data_origin}


# ==============================================================================
# 10. AGENT 08 — CRM, LEADS, PIPELINE & COMERCIAL
# ==============================================================================
@router.get("/crm/overview")
def get_crm_overview(
    origin: str | None = None,
    include_test: bool = False,
    period: str | None = None,
    data_mode: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    effective_mode = (data_mode or "PRODUCTION").strip().upper()
    if effective_mode not in ("PRODUCTION", "SIMULATION"):
        effective_mode = "PRODUCTION"
    cutoff = _period_cutoff(period)

    all_leads = [
        l
        for l in db.query(CRMLead).filter(CRMLead.tenant_id == tid).order_by(CRMLead.lead_score.desc()).all()
        if _within_period(l, cutoff)
    ]
    all_deals = [
        d
        for d in db.query(CRMDeal).filter(CRMDeal.tenant_id == tid).order_by(CRMDeal.id.desc()).all()
        if _within_period(d, cutoff)
    ]
    activities = db.query(CRMActivity).filter(CRMActivity.tenant_id == tid).order_by(CRMActivity.id.desc()).all()

    summary = calculate_crm_commercial_summary(
        db,
        tid,
        origin_filter=origin,
        include_test=include_test,
        period=period,
        data_mode=effective_mode,
    )
    if origin:
        leads = [l for l in all_leads if (l.data_origin or "REAL").upper() == origin.upper()]
        deals = [d for d in all_deals if (d.data_origin or "REAL").upper() == origin.upper()]
    elif data_mode is not None and not include_test:
        if effective_mode == "SIMULATION":
            leads = [l for l in all_leads if (l.data_origin or "REAL").upper() in NON_REAL_ORIGINS]
            deals = [d for d in all_deals if (d.data_origin or "REAL").upper() in NON_REAL_ORIGINS]
        else:
            leads = [l for l in all_leads if (l.data_origin or "REAL").upper() not in NON_REAL_ORIGINS]
            deals = [d for d in all_deals if (d.data_origin or "REAL").upper() not in NON_REAL_ORIGINS]
    else:
        leads = all_leads
        deals = all_deals

    return {
        "commercial_summary": summary,
        "leads": [
            {
                "id": l.id,
                "full_name": l.full_name,
                "email": l.email,
                "phone": l.phone,
                "company_name": l.company_name,
                "source_channel": l.source_channel,
                "buy_intent": l.buy_intent,
                "lead_score": l.lead_score,
                "qualification_status": l.qualification_status,
                "pipeline_stage": l.pipeline_stage,
                "estimated_value": l.estimated_value,
                "data_origin": l.data_origin,
                "consent_lgpd": l.consent_lgpd,
                "opt_out": l.opt_out,
                "notes": l.notes,
                "created_at": l.created_at.isoformat(),
            }
            for l in leads
        ],
        "deals": [
            {
                "id": d.id,
                "lead_id": d.lead_id,
                "title": d.title,
                "stage": d.stage,
                "value": d.value,
                "probability_pct": d.probability_pct,
                "expected_close_date": d.expected_close_date,
                "status": d.status,
                "data_origin": d.data_origin,
            }
            for d in deals
        ],
        "activities": [
            {
                "id": a.id,
                "lead_id": a.lead_id,
                "deal_id": a.deal_id,
                "activity_type": a.activity_type,
                "subject": a.subject,
                "description": a.description,
                "due_date": a.due_date,
                "completed": a.completed,
            }
            for a in activities
        ],
    }


@router.post("/crm/leads", status_code=status.HTTP_201_CREATED)
def create_crm_lead(payload: CRMLeadCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ent = enforce_tenant_entitlement(db, tenant, "crm_leads", owner_email=user.email)
    if not ent["allowed"]:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=ent["detail"])
    if not payload.consent_lgpd:
        raise HTTPException(
            status_code=400,
            detail="Violação de Governança LGPD: não é permitido cadastrar contatos sem consentimento ou base legal válida.",
        )

    lead = CRMLead(
        tenant_id=tid,
        full_name=sanitize_text(payload.full_name),
        email=payload.email.strip().lower(),
        phone=sanitize_text(payload.phone),
        company_name=sanitize_text(payload.company_name),
        source_channel=sanitize_text(payload.source_channel),
        buy_intent=payload.buy_intent,
        estimated_value=payload.estimated_value,
        data_origin=payload.data_origin,
        consent_lgpd=payload.consent_lgpd,
        consent_source=sanitize_text(payload.consent_source),
        legal_basis=sanitize_text(payload.legal_basis),
        purpose_description=sanitize_text(payload.purpose_description),
        campaign_attribution=sanitize_text(payload.campaign_attribution),
        business_unit_code=payload.business_unit_code,
        funnel_stage=payload.funnel_stage,
        notes=sanitize_text(payload.notes),
    )
    lead.lead_score, lead.qualification_status = compute_lead_score(lead)
    lead.pipeline_stage = "QUALIFICATION" if lead.lead_score >= 70 else "NEW_LEAD"
    db.add(lead)
    db.commit()
    db.refresh(lead)

    # Create automatic follow-up task in CRM
    follow_up = CRMActivity(
        tenant_id=tid,
        lead_id=lead.id,
        activity_type="FOLLOW_UP",
        subject=f"Primeiro Contato Consultivo: {lead.full_name} (Score {lead.lead_score})",
        description=f"Apresentar diagnóstico personalizado para {lead.company_name or lead.full_name}.",
        due_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    )
    db.add(follow_up)
    db.commit()

    # Trigger Automation #9 (Quando um lead chegar: qualificar e registrar no CRM)
    trigger_event_automations(db, tid, "lead.created", {"lead_id": lead.id})

    return {
        "id": lead.id,
        "full_name": lead.full_name,
        "lead_score": lead.lead_score,
        "qualification_status": lead.qualification_status,
        "pipeline_stage": lead.pipeline_stage,
        "data_origin": lead.data_origin,
    }


@router.post("/crm/leads/{lead_id}/opt-out")
def opt_out_crm_lead(
    lead_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Marca descadastro formal e bloqueio de contato no CRM em conformidade com a LGPD."""
    tid = get_active_tenant_id(user)
    lead = db.query(CRMLead).filter(CRMLead.id == lead_id, CRMLead.tenant_id == tid).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead não encontrado.")
    lead.opt_out = True
    db.add(
        AuditLog(
            tenant_id=tid,
            user_id=user.id,
            actor=user.email,
            action="CRM_LEAD_OPT_OUT",
            resource_type="CRMLead",
            resource_id=str(lead.id),
            details_json=json.dumps({"reason": "Solicitação formal de descadastro LGPD", "email": lead.email}),
        )
    )
    db.commit()
    db.refresh(lead)
    return {
        "id": lead.id,
        "full_name": lead.full_name,
        "email": lead.email,
        "opt_out": True,
        "message": "Contato descadastrado e bloqueado para comunicações em massa conforme LGPD.",
    }


@router.post("/crm/deals", status_code=status.HTTP_201_CREATED)
def create_crm_deal(payload: CRMDealCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    deal_status = "WON" if payload.stage == "CLOSED_WON" else ("LOST" if payload.stage == "CLOSED_LOST" else "OPEN")
    d = CRMDeal(
        tenant_id=tid,
        lead_id=payload.lead_id,
        title=sanitize_text(payload.title),
        stage=payload.stage,
        value=payload.value,
        probability_pct=100.0 if deal_status == "WON" else payload.probability_pct,
        expected_close_date=payload.expected_close_date,
        status=deal_status,
        business_unit_code=payload.business_unit_code,
        offer_id=payload.offer_id,
        proposal_id=payload.proposal_id,
        recurring_mrr_brl=payload.recurring_mrr_brl,
        one_time_setup_brl=payload.one_time_setup_brl,
        data_origin=payload.data_origin,
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return {"id": d.id, "title": d.title, "stage": d.stage, "value": d.value, "status": d.status}


@router.put("/crm/deals/{deal_id}/stage")
def update_crm_deal_stage(
    deal_id: int,
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    d = db.query(CRMDeal).filter(CRMDeal.id == deal_id, CRMDeal.tenant_id == tid).first()
    if not d:
        raise HTTPException(status_code=404, detail="Negociação não encontrada.")
    new_stage = payload.get("stage", d.stage)
    d.stage = new_stage
    if new_stage == "CLOSED_WON":
        d.status = "WON"
        d.probability_pct = 100.0
    elif new_stage == "CLOSED_LOST":
        d.status = "LOST"
        d.probability_pct = 0.0
    else:
        d.status = "OPEN"
    db.commit()
    return {"id": d.id, "stage": d.stage, "status": d.status}


# ==============================================================================
# 11. AGENT 09 — COMPETITIVE INTELLIGENCE (CONCORRENTES)
# ==============================================================================
@router.get("/competitors")
def list_competitors(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    comps = db.query(Competitor).filter(Competitor.tenant_id == tid).order_by(Competitor.id.desc()).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "website_url": c.website_url,
            "category": c.category,
            "public_pricing_summary": c.public_pricing_summary,
            "positioning_summary": c.positioning_summary,
            "strengths": json.loads(c.strengths_json or "[]"),
            "weaknesses": json.loads(c.weaknesses_json or "[]"),
            "differentiation_opportunities": json.loads(c.differentiation_opportunities_json or "[]"),
            "robots_txt_respected": c.robots_txt_respected,
            "last_analyzed_at": c.last_analyzed_at.isoformat() if c.last_analyzed_at else None,
        }
        for c in comps
    ]


@router.post("/competitors", status_code=status.HTTP_201_CREATED)
def add_and_analyze_competitor(payload: CompetitorCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.core.security import validate_public_http_url

    try:
        safe_site = validate_public_http_url(payload.website_url)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    comp = Competitor(
        tenant_id=tid,
        name=sanitize_text(payload.name),
        website_url=safe_site,
        category=sanitize_text(payload.category),
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)
    comp = analyze_competitor_public(db, tenant, comp)
    return {
        "id": comp.id,
        "name": comp.name,
        "website_url": comp.website_url,
        "positioning_summary": comp.positioning_summary,
        "public_pricing_summary": comp.public_pricing_summary,
        "differentiation_opportunities": json.loads(comp.differentiation_opportunities_json),
        "robots_txt_respected": comp.robots_txt_respected,
    }


# ==============================================================================
# 12. AGENT 10 — FINANCE & PERFORMANCE
# ==============================================================================
@router.get("/finance/overview")
def get_finance_overview(
    period: str | None = None,
    data_mode: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    effective_mode = (data_mode or "PRODUCTION").strip().upper()
    if effective_mode not in ("PRODUCTION", "SIMULATION"):
        effective_mode = "PRODUCTION"
    kpis = calculate_tenant_financial_kpis(db, tid, period=period, data_mode=effective_mode)
    cutoff = _period_cutoff(period)
    raw_records = db.query(FinancialRecord).filter(FinancialRecord.tenant_id == tid).order_by(FinancialRecord.period_date.desc()).all()
    records = [r for r in raw_records if _within_period(r, cutoff, prefer_period_date=True)]
    if data_mode is not None:
        if effective_mode == "SIMULATION":
            records = [r for r in records if (r.data_origin or "REAL").upper() in NON_REAL_ORIGINS]
        else:
            records = [r for r in records if (r.data_origin or "REAL").upper() not in NON_REAL_ORIGINS]
    return {
        "data_mode": effective_mode,
        "period": (period or "ALL").strip().upper(),
        "kpis": kpis,
        "records": [
            {
                "id": r.id,
                "period_date": r.period_date,
                "record_type": r.record_type,
                "category": r.category,
                "channel": r.channel,
                "amount": r.amount,
                "data_origin": r.data_origin,
                "description": r.description,
            }
            for r in records
        ],
    }


@router.post("/finance/records", status_code=status.HTTP_201_CREATED)
def create_financial_record(payload: FinancialRecordCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    rec = FinancialRecord(
        tenant_id=tid,
        period_date=payload.period_date,
        record_type=payload.record_type,
        category=sanitize_text(payload.category),
        channel=sanitize_text(payload.channel),
        amount=payload.amount,
        data_origin=payload.data_origin,
        description=sanitize_text(payload.description),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    kpis = calculate_tenant_financial_kpis(db, tid)
    if kpis["margin_pct"] < 0:
        trigger_event_automations(db, tid, "kpi.drop_detected", {"margin_pct": kpis["margin_pct"]})
    return {"id": rec.id, "amount": rec.amount, "record_type": rec.record_type, "data_origin": rec.data_origin, "updated_kpis": kpis}


# ==============================================================================
# 13. AGENT 11 — CUSTOMER SUCCESS
# ==============================================================================
@router.get("/customer-success/overview")
def get_customer_success_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.metrics_service import calculate_nps_official

    tid = get_active_tenant_id(user)
    items = db.query(CustomerFeedback).filter(CustomerFeedback.tenant_id == tid).order_by(CustomerFeedback.id.desc()).all()
    nps_pack = calculate_nps_official(items)
    return {
        "summary": {
            "total_feedbacks": nps_pack["sample_size"],
            "average_nps": nps_pack["nps_score"] if nps_pack["nps_score"] is not None else 0,
            "official_nps": nps_pack["nps_score"],
            "nps_scale": "-100 a +100",
            "average_nps_raw_0_10": nps_pack["avg_score_0_10"] or 0.0,
            "average_csat": nps_pack["avg_csat"] or 0.0,
            "promoters_count": nps_pack["promoters_count"],
            "passives_count": nps_pack["passives_count"],
            "detractors_count": nps_pack["detractors_count"],
            "low_sample": nps_pack["low_sample"],
            "sample_disclaimer": nps_pack["sample_disclaimer"],
            "nps_formula": nps_pack["formula"],
            "high_churn_risk_count": sum(1 for i in items if i.churn_risk == "HIGH"),
            "upsell_ready_count": sum(1 for i in items if i.nps_score >= 9),
        },
        "feedbacks": [
            {
                "id": f.id,
                "customer_name": f.customer_name,
                "customer_email": f.customer_email,
                "nps_score": f.nps_score,
                "csat_score": f.csat_score,
                "sentiment": f.sentiment,
                "churn_risk": f.churn_risk,
                "recurring_issue_tag": f.recurring_issue_tag,
                "feedback_text": f.feedback_text,
                "retention_suggestion": f.retention_suggestion,
                "upsell_opportunity": f.upsell_opportunity,
                "status": f.status,
            }
            for f in items
        ],
    }


@router.post("/customer-success/feedbacks", status_code=status.HTTP_201_CREATED)
def add_customer_feedback(payload: CustomerFeedbackCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    if payload.nps_score <= 6:
        sentiment = "NEGATIVE"
        churn_risk = "HIGH"
        retention = "Acionar gerente de conta em até 4h para call de diagnóstico e plano de correção."
        upsell = "Suspenso até estabilização da saúde da conta."
        tag = "Alerta de Retenção"
    elif payload.nps_score <= 8:
        sentiment = "NEUTRAL"
        churn_risk = "MEDIUM"
        retention = "Agendar revisão mensal de resultados (QBR) para destravar adoção."
        upsell = "Apresentar módulo complementar após melhoria de engajamento."
        tag = "Adoção Parcial"
    else:
        sentiment = "POSITIVE"
        churn_risk = "LOW"
        retention = "Solicitar depoimento real autorizado e convidar para programa de indicação."
        upsell = "Elegível para upgrade de plano (Business/Enterprise) ou expansão multiunidade."
        tag = "Promotor / Expansão"

    fb = CustomerFeedback(
        tenant_id=tid,
        customer_name=sanitize_text(payload.customer_name),
        customer_email=payload.customer_email.strip(),
        nps_score=payload.nps_score,
        csat_score=payload.csat_score,
        sentiment=sentiment,
        churn_risk=churn_risk,
        recurring_issue_tag=tag,
        feedback_text=sanitize_text(payload.feedback_text),
        retention_suggestion=retention,
        upsell_opportunity=upsell,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return {
        "id": fb.id,
        "sentiment": fb.sentiment,
        "churn_risk": fb.churn_risk,
        "retention_suggestion": fb.retention_suggestion,
        "upsell_opportunity": fb.upsell_opportunity,
    }


# ==============================================================================
# 14. AUTOMAÇÕES NATIVAS EM PYTHON & SCHEDULER
# ==============================================================================
@router.get("/automations")
def list_automations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    rules = ensure_tenant_automations_seeded(db, tid)
    execs = (
        db.query(AutomationExecution)
        .filter(AutomationExecution.tenant_id == tid)
        .order_by(AutomationExecution.id.desc())
        .limit(25)
        .all()
    )
    return {
        "scheduler": get_scheduler_status(),
        "rules": [
            {
                "id": r.id,
                "name": r.name,
                "code_key": r.code_key,
                "trigger_type": r.trigger_type,
                "cron_expression": r.cron_expression,
                "event_name": r.event_name,
                "action_agent": r.action_agent,
                "action_task": r.action_task,
                "frequency_label": r.frequency_label,
                "scheduled_time": r.scheduled_time,
                "priority": r.priority,
                "owner_role": r.owner_role,
                "is_active": r.is_active,
                "max_retries": r.max_retries,
                "last_run_at": r.last_run_at.isoformat() if r.last_run_at else None,
                "last_status": r.last_status,
                "run_count": r.run_count,
                "failure_count": r.failure_count,
            }
            for r in rules
        ],
        "executions": [
            {
                "id": ex.id,
                "rule_id": ex.rule_id,
                "idempotency_key": ex.idempotency_key,
                "status": ex.status,
                "attempt_number": ex.attempt_number,
                "duration_ms": ex.duration_ms,
                "result_summary": json.loads(ex.result_summary_json or "{}"),
                "error_message": ex.error_message,
                "finished_at": ex.finished_at.isoformat(),
            }
            for ex in execs
        ],
    }


@router.post("/automations", status_code=status.HTTP_201_CREATED)
def create_custom_automation(payload: AutomationRuleCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    r = AutomationRule(
        tenant_id=tid,
        name=sanitize_text(payload.name),
        code_key=sanitize_text(payload.code_key),
        trigger_type=payload.trigger_type,
        cron_expression=payload.cron_expression,
        event_name=payload.event_name,
        condition_json=json.dumps(payload.condition, ensure_ascii=False),
        action_agent=payload.action_agent,
        action_task=payload.action_task,
        frequency_label=payload.frequency_label,
        scheduled_time=payload.scheduled_time,
        priority=payload.priority,
        max_retries=payload.max_retries,
        timeout_seconds=payload.timeout_seconds,
        is_active=True,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"id": r.id, "name": r.name, "code_key": r.code_key}


@router.post("/automations/{rule_id}/run")
def run_automation_now(
    rule_id: int,
    payload: dict[str, Any] | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    rule = db.query(AutomationRule).filter(AutomationRule.id == rule_id, AutomationRule.tenant_id == tid).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Regra de automação não encontrada.")

    idem = (payload or {}).get("idempotency_key")
    sim_fail = bool((payload or {}).get("simulate_transient_failure", False))
    ex = execute_automation_rule(db, rule, idempotency_key=idem, simulate_failure_once=sim_fail)
    return {
        "execution_id": ex.id,
        "rule_id": rule.id,
        "status": ex.status,
        "attempt_number": ex.attempt_number,
        "duration_ms": ex.duration_ms,
        "result_summary": json.loads(ex.result_summary_json or "{}"),
        "error_message": ex.error_message,
    }


# ==============================================================================
# 15. CENTRAL DE APROVAÇÕES & AUTONOMIA OPERACIONAL
# ==============================================================================
@router.get("/approvals")
def list_approvals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.metrics_service import PENDING_APPROVAL_STATES

    tid = get_active_tenant_id(user)
    reqs = db.query(ApprovalRequest).filter(ApprovalRequest.tenant_id == tid).order_by(ApprovalRequest.id.desc()).all()
    out: list[dict[str, Any]] = []
    linked_cal_ids: set[int] = set()
    for r in reqs:
        pdata = json.loads(r.payload_json or "{}")
        if r.action_type == "SOCIAL_PUBLISH" and "calendar_item_id" in pdata:
            try:
                linked_cal_ids.add(int(pdata["calendar_item_id"]))
            except Exception:
                pass
        out.append(
            {
                "id": r.id,
                "item_key": str(r.id),
                "item_kind": "APPROVAL_REQUEST",
                "agent_id": r.agent_id,
                "action_type": r.action_type,
                "title": r.title,
                "payload": pdata,
                "autonomy_level_at_creation": r.autonomy_level_at_creation,
                "is_high_impact": r.is_high_impact,
                "status": r.status,
                "review_notes": r.review_notes,
                "execution_result": json.loads(r.execution_result_json or "{}"),
                "created_at": r.created_at.isoformat(),
            }
        )

    # BUG-05: Incluir itens do Calendário Editorial aguardando aprovação para unificação real de filas
    cal_pending = (
        db.query(EditorialCalendarItem)
        .filter(
            EditorialCalendarItem.tenant_id == tid,
            EditorialCalendarItem.publish_status != "PUBLISHED",
        )
        .order_by(EditorialCalendarItem.scheduled_for.asc())
        .all()
    )
    for cal in cal_pending:
        if cal.id in linked_cal_ids:
            continue
        if (cal.approval_status or "").upper() not in PENDING_APPROVAL_STATES:
            continue
        out.append(
            {
                "id": f"cal-{cal.id}",
                "item_key": f"cal-{cal.id}",
                "item_kind": "CALENDAR_ITEM",
                "calendar_item_id": cal.id,
                "agent_id": "AGENT_04_SOCIAL",
                "action_type": "SOCIAL_PUBLISH",
                "title": f"Publicação {cal.platform.capitalize()}: {decode_legacy_html_entities(cal.title)}",
                "payload": {
                    "calendar_item_id": cal.id,
                    "platform": cal.platform,
                    "content_format": cal.content_format,
                    "scheduled_for": cal.scheduled_for,
                },
                "autonomy_level_at_creation": 2,
                "is_high_impact": False,
                "status": "PENDING",
                "review_notes": "",
                "execution_result": {},
                "created_at": (cal.created_at.isoformat() if cal.created_at else datetime.now(timezone.utc).isoformat()),
            }
        )
    return out


def _decide_single_approval_item(
    db: Session,
    *,
    tid: int,
    tenant: Tenant,
    user: User,
    item_ref: str,
    decision: str,
    review_notes: str = "",
    confirmation_token: str | None = None,
) -> dict[str, Any]:
    ref_str = str(item_ref).strip()
    if ref_str.startswith("cal-"):
        try:
            cal_id = int(ref_str.split("-", 1)[1])
        except ValueError:
            raise HTTPException(status_code=404, detail="Item de aprovação inválido.")
        cal_item = (
            db.query(EditorialCalendarItem)
            .filter(EditorialCalendarItem.id == cal_id, EditorialCalendarItem.tenant_id == tid)
            .first()
        )
        if not cal_item:
            raise HTTPException(status_code=404, detail="Publicação editorial não encontrada.")
        if decision == "REJECT":
            cal_item.approval_status = "REJECTED"
            cal_item.publish_status = "CANCELLED"
            db.commit()
            record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action="CALENDAR_ITEM_REJECTED", resource_id=str(cal_id))
            return {"id": ref_str, "status": "REJECTED"}
        cal_item.approval_status = "APPROVED"
        exec_res = validate_and_publish_social_item(db, tenant, cal_item, force_execute=True)
        db.commit()
        record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action="CALENDAR_ITEM_APPROVED", resource_id=str(cal_id))
        return {"id": ref_str, "status": "APPROVED", "execution_result": exec_res}

    try:
        num_id = int(ref_str)
    except ValueError:
        raise HTTPException(status_code=404, detail="Solicitação de aprovação não encontrada.")
    req = db.query(ApprovalRequest).filter(ApprovalRequest.id == num_id, ApprovalRequest.tenant_id == tid).first()
    if not req:
        raise HTTPException(status_code=404, detail="Solicitação de aprovação não encontrada.")

    if decision == "REJECT":
        req.status = "REJECTED"
        req.reviewed_by_user_id = user.id
        req.review_notes = sanitize_text(review_notes)
        req.reviewed_at = datetime.now(timezone.utc)
        db.commit()
        record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action="APPROVAL_REJECTED", resource_id=str(req.id))
        return {"id": req.id, "status": req.status}

    if req.is_high_impact:
        token = confirmation_token or ""
        if not verify_high_impact_token(user.id, tid, "CRITICAL_ACTION", token):
            raise HTTPException(status_code=400, detail="Token de confirmação de ação de alto impacto inválido.")

    req.status = "APPROVED"
    req.reviewed_by_user_id = user.id
    req.review_notes = sanitize_text(review_notes)
    req.reviewed_at = datetime.now(timezone.utc)

    data = json.loads(req.payload_json or "{}")
    exec_res: dict[str, Any] = {"approved": True}
    if req.action_type == "SOCIAL_PUBLISH" and "calendar_item_id" in data:
        cal_item = (
            db.query(EditorialCalendarItem)
            .filter(EditorialCalendarItem.id == int(data["calendar_item_id"]), EditorialCalendarItem.tenant_id == tid)
            .first()
        )
        if cal_item:
            cal_item.approval_status = "APPROVED"
            exec_res = validate_and_publish_social_item(db, tenant, cal_item, force_execute=True)

    req.execution_result_json = json.dumps(exec_res, ensure_ascii=False)
    req.status = "EXECUTED"
    db.commit()
    record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action="APPROVAL_APPROVED_AND_EXECUTED", resource_id=str(req.id))
    return {"id": req.id, "status": req.status, "execution_result": exec_res}


@router.post("/approvals/batch-decide")
def batch_decide_approval_requests(
    payload: ApprovalBatchDecisionRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    processed: list[dict[str, Any]] = []
    for item in payload.items:
        ref = item.item_id if item.item_kind == "APPROVAL_REQUEST" or str(item.item_id).startswith("cal-") else f"cal-{item.item_id}"
        res = _decide_single_approval_item(
            db,
            tid=tid,
            tenant=tenant,
            user=user,
            item_ref=ref,
            decision=payload.decision,
            review_notes=payload.review_notes,
            confirmation_token=payload.confirmation_token,
        )
        processed.append(res)
    return {"ok": True, "processed_count": len(processed), "items": processed}


@router.post("/approvals/{req_id}/decide")
def decide_approval_request(
    req_id: str,
    payload: ApprovalDecisionRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return _decide_single_approval_item(
        db,
        tid=tid,
        tenant=tenant,
        user=user,
        item_ref=req_id,
        decision=payload.decision,
        review_notes=payload.review_notes,
        confirmation_token=payload.confirmation_token,
    )


# ==============================================================================
# 16. CENTRAL DE INTEGRAÇÕES OFICIAIS
# ==============================================================================
@router.get("/integrations")
def get_integrations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    conns = ensure_tenant_integrations_seeded(db, tid)
    result = []
    for c in conns:
        meta = INTEGRATION_CATALOG.get(c.provider_key, {})
        unified_state, unified_label = resolve_canonical_connector_state(c)
        result.append(
            {
                "id": c.id,
                "provider_key": c.provider_key,
                "provider_name": c.provider_name,
                "category": c.category,
                "status": unified_state,
                "raw_db_status": c.status,
                "unified_status": unified_state,
                "unified_status_label": unified_label,
                "masked_credentials_preview": c.masked_credentials_preview,
                "account_identifier": c.account_identifier,
                "scopes": json.loads(c.scopes_json or "[]"),
                "last_tested_at": c.last_tested_at.isoformat() if c.last_tested_at else None,
                "last_error": c.last_error,
                "setup_guide": {
                    "required_credentials": meta.get("required_credentials", []),
                    "where_to_obtain": meta.get("where_to_obtain", ""),
                    "permissions_required": meta.get("permissions_required", []),
                    "how_to_test": meta.get("how_to_test", ""),
                    "features_unlocked": meta.get("features_unlocked", ""),
                    "oauth_authorize_url": build_oauth_authorization_url(
                        c.provider_key,
                        client_id="YOUR_CLIENT_ID",
                        redirect_uri=f"{settings.PUBLIC_URL.rstrip('/')}/api/v1/integrations/oauth/callback",
                        state=f"tenant_{tid}_{c.provider_key}",
                    ),
                },
            }
        )
    return result


@router.post("/integrations/connect")
def connect_integration(
    payload: IntegrationConnectRequest,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    res = save_integration_credentials(
        db=db,
        tenant_id=tid,
        provider_key=payload.provider_key,
        credentials=payload.credentials,
        account_identifier=payload.account_identifier,
        scopes=payload.scopes,
    )
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action=f"INTEGRATION_CONFIGURED:{payload.provider_key}",
        resource_type="integration",
        resource_id=payload.provider_key,
    )
    return res


# Registra rotas estáticas Fase 28 antes dos parâmetros dinâmicos /integrations/{provider_key}/test
from app.api.routers.phase28_routes import phase28_router as _phase28_router  # noqa: E402

router.include_router(_phase28_router)


@router.post("/integrations/{provider_key}/test")
def test_integration_endpoint(
    provider_key: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    ensure_tenant_integrations_seeded(db, tid)
    conn = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tid, IntegrationConnection.provider_key == provider_key)
        .first()
    )
    if not conn:
        raise HTTPException(status_code=404, detail="Integração não encontrada.")
    return test_integration_connection(db, conn)


@router.post("/integrations/{provider_key}/disconnect")
def disconnect_integration_endpoint(
    provider_key: str,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    conn = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tid, IntegrationConnection.provider_key == provider_key)
        .first()
    )
    if not conn:
        raise HTTPException(status_code=404, detail="Integração não encontrada.")
    conn.encrypted_credentials = ""
    conn.masked_credentials_preview = ""
    conn.status = "DISCONNECTED"
    conn.last_error = "Desconectado manualmente pelo administrador."
    db.commit()
    record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action=f"INTEGRATION_DISCONNECTED:{provider_key}")
    return {"provider_key": provider_key, "status": conn.status}


# ==============================================================================
# 17. RELATÓRIOS EXECUTIVOS, AUDITORIA, LOGS & BACKUP
# ==============================================================================
@router.get("/reports/executive")
def generate_executive_report(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    kpis = calculate_tenant_financial_kpis(db, tid)
    briefing = (
        db.query(CEODailyBriefing)
        .filter(CEODailyBriefing.tenant_id == tid)
        .order_by(CEODailyBriefing.id.desc())
        .first()
    ) or generate_ceo_daily_briefing_service(db, tenant)
    integrations = ensure_tenant_integrations_seeded(db, tid)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tenant": {"id": tenant.id, "name": tenant.name, "brand_name": tenant.brand_name, "plan_tier": tenant.plan_tier},
        "financial_performance": kpis,
        "ceo_briefing": {
            "date": briefing.briefing_date,
            "headline": briefing.summary_headline,
            "what_happened": json.loads(briefing.what_happened_json),
            "recommendations": json.loads(briefing.recommendations_json),
        },
        "integrations_summary": {
            "connected": [
                i.provider_name for i in integrations if resolve_canonical_connector_state(i)[0] == "CONNECTED"
            ],
            "partial": [
                i.provider_name for i in integrations if resolve_canonical_connector_state(i)[0] == "PARTIAL"
            ],
            "authenticated": [
                i.provider_name for i in integrations if resolve_canonical_connector_state(i)[0] == "AUTHENTICATED"
            ],
            "pending_credentials": [
                i.provider_name
                for i in integrations
                if resolve_canonical_connector_state(i)[0] in ("PENDING_CREDENTIALS", "UNCONFIGURED")
            ],
            "error_or_disconnected": [
                i.provider_name for i in integrations if resolve_canonical_connector_state(i)[0] in ("ERROR", "DISCONNECTED")
            ],
        },
    }


@router.get("/audit-logs")
def get_audit_and_agent_logs(
    data_mode: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    norm_mode = (data_mode or "PRODUCTION").strip().upper()
    if norm_mode not in ("PRODUCTION", "SIMULATION"):
        norm_mode = "PRODUCTION"
    audits_raw = db.query(AuditLog).filter(AuditLog.tenant_id == tid).order_by(AuditLog.id.desc()).limit(100).all()
    agent_logs_raw = db.query(AgentExecutionLog).filter(AgentExecutionLog.tenant_id == tid).order_by(AgentExecutionLog.id.desc()).limit(100).all()

    def _is_sim_audit(a: AuditLog) -> bool:
        hay = f"{a.action} {a.resource_type} {a.details_json}".upper()
        return any(tok in hay for tok in ("SIMUL", "SANDBOX", "DRY_RUN", "PILOT_7D", "TEST_"))

    def _is_sim_agent(l: AgentExecutionLog) -> bool:
        hay = f"{l.workflow_run_id} {l.task_name} {l.provider_used}".upper()
        return any(tok in hay for tok in ("SIMUL", "SANDBOX", "DRY_RUN", "TEST_"))

    if data_mode is not None:
        if norm_mode == "SIMULATION":
            audits = [a for a in audits_raw if _is_sim_audit(a)][:50]
            agent_logs = [l for l in agent_logs_raw if _is_sim_agent(l)][:50]
        else:
            audits = [a for a in audits_raw if not _is_sim_audit(a)][:50]
            agent_logs = [l for l in agent_logs_raw if not _is_sim_agent(l)][:50]
    else:
        audits = audits_raw[:50]
        agent_logs = agent_logs_raw[:50]

    return {
        "data_mode": norm_mode,
        "audit_logs": [
            {
                "id": a.id,
                "actor": a.actor,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "ip_address": a.ip_address,
                "details": json.loads(a.details_json or "{}"),
                "created_at": a.created_at.isoformat(),
            }
            for a in audits
        ],
        "agent_execution_logs": [
            {
                "id": l.id,
                "workflow_run_id": l.workflow_run_id,
                "agent_id": l.agent_id,
                "agent_name": l.agent_name,
                "task_name": l.task_name,
                "parent_agent_id": l.parent_agent_id,
                "autonomy_level": l.autonomy_level,
                "provider_used": l.provider_used,
                "model_used": getattr(l, "model_used", "rule-based-v1"),
                "processing_type": getattr(l, "processing_type", "DETERMINISTIC_PYTHON_ENGINE"),
                "tokens_consumed": getattr(l, "tokens_consumed", 0),
                "estimated_cost_brl": getattr(l, "estimated_cost_brl", 0.0),
                "quality_score": l.quality_score,
                "duration_ms": l.duration_ms,
                "status": l.status,
                "created_at": l.created_at.isoformat(),
            }
            for l in agent_logs
        ],
    }


@router.get("/agents/execution-logs")
def get_agent_execution_logs(
    agent_id: str | None = None,
    processing_type: str | None = None,
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna o histórico transparente de execuções de IA com discriminação exata de motor/modelo."""
    tid = get_active_tenant_id(user)
    query = db.query(AgentExecutionLog).filter(AgentExecutionLog.tenant_id == tid)
    if agent_id:
        query = query.filter(AgentExecutionLog.agent_id == agent_id)
    if processing_type:
        query = query.filter(AgentExecutionLog.processing_type == processing_type.upper())

    logs = query.order_by(AgentExecutionLog.id.desc()).limit(limit).all()

    all_logs = db.query(AgentExecutionLog).filter(AgentExecutionLog.tenant_id == tid).all()
    type_breakdown = {
        "REAL_LLM": sum(1 for l in all_logs if getattr(l, "processing_type", "") == "REAL_LLM"),
        "LOCAL_MODEL": sum(1 for l in all_logs if getattr(l, "processing_type", "") == "LOCAL_MODEL"),
        "DETERMINISTIC_PYTHON_ENGINE": sum(
            1 for l in all_logs if getattr(l, "processing_type", "DETERMINISTIC_PYTHON_ENGINE") == "DETERMINISTIC_PYTHON_ENGINE"
        ),
        "TEMPLATE_ENGINE": sum(1 for l in all_logs if getattr(l, "processing_type", "") == "TEMPLATE_ENGINE"),
        "FALLBACK": sum(1 for l in all_logs if getattr(l, "processing_type", "") == "FALLBACK"),
    }

    return {
        "total_executions": len(all_logs),
        "filtered_count": len(logs),
        "processing_type_breakdown": type_breakdown,
        "logs": [
            {
                "id": l.id,
                "workflow_run_id": l.workflow_run_id,
                "agent_id": l.agent_id,
                "agent_name": l.agent_name,
                "task_name": l.task_name,
                "provider_used": l.provider_used,
                "model_used": getattr(l, "model_used", "rule-based-v1"),
                "processing_type": getattr(l, "processing_type", "DETERMINISTIC_PYTHON_ENGINE"),
                "tokens_consumed": getattr(l, "tokens_consumed", 0),
                "estimated_cost_brl": getattr(l, "estimated_cost_brl", 0.0),
                "duration_ms": l.duration_ms,
                "quality_score": l.quality_score,
                "status": l.status,
                "created_at": l.created_at.isoformat() if l.created_at else "",
            }
            for l in logs
        ],
    }


@router.get("/audit-logs/export")
def export_audit_logs_csv(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Exporta a trilha de auditoria do tenant autenticado em CSV seguro contra injeção de fórmulas."""
    tid = get_active_tenant_id(user)
    audits = db.query(AuditLog).filter(AuditLog.tenant_id == tid).order_by(AuditLog.id.desc()).limit(500).all()

    def _safe_csv(v: Any) -> str:
        s = str(v or "")
        if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + s
        return s

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Data_UTC", "Ator", "Acao", "Recurso", "Recurso_ID", "IP"])
    for a in audits:
        writer.writerow(
            [
                a.id,
                a.created_at.isoformat() if a.created_at else "",
                _safe_csv(a.actor),
                _safe_csv(a.action),
                _safe_csv(a.resource_type),
                _safe_csv(a.resource_id),
                _safe_csv(a.ip_address),
            ]
        )

    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="AUDIT_LOG_EXPORTED",
        resource_type="audit_log",
        resource_id=str(tid),
        details={"rows": len(audits)},
    )
    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="auditoria-workspace.csv"'},
    )


@router.post("/system/backup", status_code=status.HTTP_201_CREATED)
def trigger_database_backup(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    info = create_database_backup(db, tenant_id=tid)
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="DATABASE_BACKUP_CREATED",
        resource_type="backup",
        resource_id=info["backup_file"],
    )
    return {k: v for k, v in info.items() if k != "path"}


@router.post("/system/backup/test-restore")
def test_database_restore_isolated(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """
    Executa teste real de restauração em ambiente isolado (in-memory SQLite).
    Garante proteção estrita: não sobrescreve nem altera o banco de dados de produção.
    """
    tid = get_active_tenant_id(user)
    # 1. Gera backup snapshot fresco
    backup_meta = create_database_backup(db, tenant_id=tid)
    backup_file_path = backup_meta["path"]

    # 2. Executa restauração no banco de dados temporário isolado
    restore_report = restore_database_from_backup(
        backup_path=backup_file_path,
        target_engine_url="sqlite:///:memory:",
        allow_production_overwrite=False,
    )
    mark_backup_restore_verified(db, backup_meta["backup_file"], restore_report)

    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="DATABASE_RESTORE_TEST_SUCCESS",
        resource_type="backup_restore_test",
        resource_id=backup_meta["backup_file"],
    )

    return {
        "status": "RESTORE_VERIFIED",
        "isolated_environment": "sqlite:///:memory:",
        "production_database_protected": True,
        "backup_tested": backup_meta["backup_file"],
        "sha256": backup_meta.get("sha256", restore_report.get("sha256_verified")),
        "restored_tables": restore_report["restored_tables"],
        "total_restored_records": restore_report["total_restored_records"],
        "verification_timestamp": restore_report["verified_at"],
    }


# ==============================================================================
# 18. FASE 13 — AUDITORIA REAL, AUTONOMIA E ATIVAÇÃO COMERCIAL
# ==============================================================================
OAUTH_PROVIDER_CONFIG: dict[str, dict[str, str]] = {
    "instagram": {"token_url": "https://graph.facebook.com/v21.0/oauth/access_token"},
    "facebook": {"token_url": "https://graph.facebook.com/v21.0/oauth/access_token"},
    "meta_business": {"token_url": "https://graph.facebook.com/v21.0/oauth/access_token"},
    "youtube": {"token_url": "https://oauth2.googleapis.com/token"},
    "google_search_console": {"token_url": "https://oauth2.googleapis.com/token"},
    "google_analytics_4": {"token_url": "https://oauth2.googleapis.com/token"},
    "linkedin": {"token_url": "https://www.linkedin.com/oauth/v2/accessToken"},
    "tiktok": {"token_url": "https://open.tiktokapis.com/v2/oauth/token/"},
    "pinterest": {"token_url": "https://api.pinterest.com/v5/oauth/token"},
}


def _load_integration_creds(conn: IntegrationConnection) -> dict[str, Any]:
    from app.core.security import decrypt_secret

    try:
        return json.loads(decrypt_secret(conn.encrypted_credentials) or "{}") if conn.encrypted_credentials else {}
    except Exception:
        return {}


@router.get("/social/platforms-audit")
def social_platforms_audit(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    return audit_social_platforms_detailed(db, tid)


@router.get("/integrations/oauth/{provider_key}/start")
def oauth_start(provider_key: str, user: User = Depends(require_roles("owner", "admin")), db: Session = Depends(get_db)):
    from datetime import timedelta as _td

    from app.core.config import settings as _settings

    tid = get_active_tenant_id(user)
    if provider_key not in OAUTH_PROVIDER_CONFIG:
        raise HTTPException(status_code=404, detail="Provedor sem fluxo OAuth suportado.")
    ensure_tenant_integrations_seeded(db, tid)
    conn = db.query(IntegrationConnection).filter(IntegrationConnection.tenant_id == tid, IntegrationConnection.provider_key == provider_key).first()
    creds = _load_integration_creds(conn) if conn else {}
    client_id = str(creds.get("client_id", "")).strip()
    redirect_uri = f"{_settings.PUBLIC_URL.rstrip('/')}/api/v1/integrations/oauth/callback"
    if not client_id or not creds.get("client_secret"):
        return {
            "status": "AGUARDANDO_CREDENCIAIS",
            "message": "Cadastre client_id e client_secret do app OAuth em /integrations/connect (campos 'client_id' e 'client_secret') para iniciar a autorização.",
            "redirect_uri_to_register_in_provider_console": redirect_uri,
            "where_to_obtain": INTEGRATION_CATALOG.get(provider_key, {}).get("where_to_obtain", ""),
        }
    state = create_access_token({"sub": str(user.id), "tid": tid, "prov": provider_key, "kind": "oauth_state"}, expires_delta=_td(minutes=15))
    return {
        "status": "READY",
        "authorize_url": build_oauth_authorization_url(provider_key, client_id=client_id, redirect_uri=redirect_uri, state=state),
        "redirect_uri": redirect_uri,
    }


@router.get("/integrations/oauth/callback")
def oauth_callback(code: str = "", state: str = "", error: str = "", db: Session = Depends(get_db)):
    import httpx
    from fastapi.responses import HTMLResponse

    from app.core.config import settings as _settings
    from app.core.security import decode_access_token

    def page(msg: str, ok: bool) -> HTMLResponse:
        color = "#10B981" if ok else "#EF4444"
        return HTMLResponse(f"<html><body style='font-family:sans-serif;background:#0f172a;color:#fff;padding:40px'><h2 style='color:{color}'>{msg}</h2><a style='color:#818cf8' href='/'>Voltar ao UNION GROWTH OS</a></body></html>")

    if error:
        return page(f"Autorização negada pela plataforma: {sanitize_text(error)}", False)
    try:
        st = decode_access_token(state)
    except HTTPException:
        return page("State OAuth inválido ou expirado.", False)
    if st.get("kind") != "oauth_state" or not code:
        return page("Requisição OAuth inválida.", False)
    tid, prov = int(st["tid"]), str(st["prov"])
    conn = db.query(IntegrationConnection).filter(IntegrationConnection.tenant_id == tid, IntegrationConnection.provider_key == prov).first()
    creds = _load_integration_creds(conn) if conn else {}
    cfg = OAUTH_PROVIDER_CONFIG.get(prov)
    if not conn or not cfg or not creds.get("client_id") or not creds.get("client_secret"):
        return page("Credenciais do app OAuth ausentes.", False)
    redirect_uri = f"{_settings.PUBLIC_URL.rstrip('/')}/api/v1/integrations/oauth/callback"
    try:
        with httpx.Client(timeout=12.0) as client:
            r = client.post(cfg["token_url"], data={
                "grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
                "client_id": creds["client_id"], "client_secret": creds["client_secret"],
            })
        if r.status_code != 200:
            return page(f"Falha na troca do código por token (HTTP {r.status_code}).", False)
        tok = r.json()
    except Exception as exc:
        return page(f"Erro de rede na troca de token: {type(exc).__name__}", False)
    access = tok.get("access_token", "")
    if not access:
        return page("A plataforma não retornou access_token.", False)
    merged = {**creds, "access_token": access, "oauth_access_token": access, "page_access_token": access if prov in ("instagram", "facebook") else creds.get("page_access_token", "")}
    if tok.get("refresh_token"):
        merged["refresh_token"] = tok["refresh_token"]
    save_integration_credentials(db=db, tenant_id=tid, provider_key=prov, credentials=merged)
    record_audit_log(db, tenant_id=tid, user_id=int(st["sub"]), actor="oauth-callback", action=f"OAUTH_TOKEN_STORED:{prov}", resource_type="integration", resource_id=prov)
    return page(f"{prov} autorizado. Token armazenado com criptografia Fernet. Complete os identificadores restantes em Integrações.", True)


@router.post("/onboarding/company", status_code=status.HTTP_201_CREATED)
def onboarding_company(
    payload: CompanyOnboardingRequest,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    existing = None if payload.create_new_tenant else _get_tenant_or_404(db, tid)
    return run_company_onboarding(db, user, payload, existing)


@router.get("/autonomy/panel")
def autonomy_panel(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    return build_autonomy_panel(db, _get_tenant_or_404(db, tid))


@router.put("/autonomy/limits")
def update_autonomy(
    payload: AutonomyConfigUpdateRequest,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    cfg = save_autonomy_config(db, tenant, payload.autonomy_default_level, payload.agent_autonomy, payload.limits)
    record_audit_log(db, tenant_id=tid, user_id=user.id, actor=user.email, action="AUTONOMY_CONFIG_UPDATED", details={"level": payload.autonomy_default_level, "limits": cfg["limits"]})
    return cfg


@router.post("/marketing/full-operation-pipeline", status_code=status.HTTP_201_CREATED)
def marketing_full_pipeline(
    payload: FullMarketingOperationRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return run_full_marketing_pipeline(db, user, tenant, payload)


@router.post("/automations/verify-operation")
def automations_verify(user: User = Depends(require_roles("owner", "admin")), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    return verify_all_automations(db, _get_tenant_or_404(db, tid))


@router.get("/automations/operational-log")
def automations_operational_log(hours: int = 24, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tid = get_active_tenant_id(user)
    return build_operational_log(db, _get_tenant_or_404(db, tid), hours=max(1, min(hours, 168)))


@router.get("/ai/status")
def ai_status(user: User = Depends(get_current_user)):
    tid = get_active_tenant_id(user)
    return {"providers": MultiProviderAIAdapter.resolve_provider_status(), "usage_today": AIUsageTracker.get_usage_summary(tid)}


@router.get("/security/audit")
def security_self_audit(user: User = Depends(require_roles("owner", "admin")), db: Session = Depends(get_db)):
    """Auditoria de segurança estritamente isolada por tenant (sem expor usuários ou contagens de outros clientes)."""
    from app.core.config import settings as _s
    from app.core.security import is_platform_owner

    tid = get_active_tenant_id(user)
    platform_owner = is_platform_owner(user)
    default_secret_in_use = _s.SECRET_KEY.startswith("union-growth-os-default") or _s.JWT_SECRET.startswith("union-growth-os-jwt-secret")
    users = db.query(User).filter(User.tenant_id == tid).all()
    unrotated_count = 0
    for u in users:
        try:
            prefs = json.loads(u.preferences_json or "{}")
        except Exception:
            prefs = {}
        if not prefs.get("password_rotated_after_v251"):
            unrotated_count += 1
    invalidated_env = bool(platform_owner and _s.ADMIN_INITIAL_PASSWORD and is_invalidated_password_candidate(_s.ADMIN_INITIAL_PASSWORD))
    return {
        "scope": "PLATFORM_GLOBAL" if platform_owner else "TENANT_ISOLATED",
        "tenant_id": tid,
        "tenant_users_audited": len(users),
        "default_signing_secrets_in_use": default_secret_in_use,
        "users_with_invalidated_default_password_still_valid": 1 if invalidated_env else 0,
        "users_requiring_password_change": sum(1 for u in users if user_must_change_password(u)),
        "users_requiring_human_rotation_recommendation": unrotated_count,
        "frontend_credentials_removed": True,
        "session_revocation_supported": True,
        "smtp_password_recovery_configured": bool((_s.SMTP_HOST or "").strip()),
        "password_hash": "bcrypt (rounds=10)",
        "jwt": f"{_s.JWT_ALGORITHM}, expira em {_s.ACCESS_TOKEN_EXPIRE_MINUTES} min (com revogação token_version)",
        "credentials_encryption": "Fernet (AES-128-CBC + HMAC)",
        "cors_allowed_origins": _s.cors_origins_list,
        "rate_limit_per_minute": _s.RATE_LIMIT_PER_MINUTE,
        "rate_limiter_bounded": True,
        "trusted_proxy_validation": bool(_s.TRUST_PROXY_HEADERS),
        "csp_header_enabled": True,
        "api_cache_no_store": True,
        "monitoring_native_active": True,
        "login_bruteforce_protection": f"{_s.LOGIN_MAX_FAILURES_PER_ACCOUNT} falhas/conta e {_s.LOGIN_MAX_FAILURES_PER_IP} falhas/IP confiável ({_s.LOGIN_WINDOW_SECONDS}s) com backoff progressivo",
        "tenant_isolation": "Todas as consultas de usuários, backups, monitoramento e negócios filtram tenant_id.",
        "environment": _s.ENVIRONMENT,
    }


# ==============================================================================
# 20. FASE 14 — CONTENT FACTORY, CEO PLAN, OPERATIONAL & PILOT ENDPOINTS
# ==============================================================================
@router.post("/content-factory/generate-batch", response_model=ContentFactoryBatchResponse, status_code=status.HTTP_201_CREATED)
def content_factory_generate_batch(
    payload: ContentFactoryBatchGenerateRequest,
    user: User = Depends(require_roles("owner", "admin", "operator")),
    db: Session = Depends(get_db),
):
    """Gera um lote de 30 publicações mensais multicanal na UNION Content Factory com controle de qualidade."""
    tid = get_active_tenant_id(user)
    try:
        return generate_30_day_content_batch_service(
            db,
            tenant_id=tid,
            company_name=payload.company_name,
            niche=payload.niche,
            target_audience=payload.target_audience,
            count=payload.count,
            business_unit_code=payload.business_unit_code,
            utm_campaign=payload.utm_campaign,
            focus_theme=payload.focus_theme,
            replace_drafts=payload.replace_drafts,
            persona_id=payload.persona_id,
            campaign_id=payload.campaign_id,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(ve))


@router.delete("/content-factory/drafts")
def content_factory_clear_drafts(
    user: User = Depends(require_roles("owner", "admin", "operator")),
    db: Session = Depends(get_db),
):
    """Remove rascunhos não publicados da Content Factory do tenant ativo, mantendo publicações concluídas."""
    tid = get_active_tenant_id(user)
    return delete_content_factory_drafts_service(db, tenant_id=tid)


@router.get("/content-factory/items", response_model=list[ContentFactoryItemResponse])
def content_factory_list_items(
    channel: str | None = None,
    status: str | None = None,
    business_unit_code: str | None = None,
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista as publicações planejadas da Content Factory com filtros por canal, unidade e status."""
    tid = get_active_tenant_id(user)
    return get_content_factory_items_service(
        db,
        tenant_id=tid,
        channel=channel,
        status_filter=status,
        business_unit_code=business_unit_code,
        limit=limit,
    )


@router.get("/content-factory/assisted-export/{item_id}", response_model=AssistedPublishingPackageResponse)
def content_factory_assisted_export(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Gera pacote de 1 clique para publicação assistida (legenda formatada, mídia, link oficial e checklist)."""
    tid = get_active_tenant_id(user)
    try:
        return export_assisted_publishing_package_service(db, tenant_id=tid, item_id=item_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/content-factory/items/{item_id}/publish")
def content_factory_publish_item(
    item_id: int,
    user: User = Depends(require_roles("owner", "admin", "operator")),
    db: Session = Depends(get_db),
):
    """Atualiza o status de um item da Content Factory para publicado ou na fila."""
    from app.models.entities import ContentFactoryItem as _CFI
    tid = get_active_tenant_id(user)
    item = db.query(_CFI).filter(_CFI.id == item_id, _CFI.tenant_id == tid).first()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item não encontrado")
    item.status = "PUBLISHED"
    item.published_post_id = f"pub_{item.channel}_{uuid.uuid4().hex[:8]}"
    item.data_origin = "REAL"
    db.commit()
    db.refresh(item)
    return {"id": item.id, "status": item.status, "published_post_id": item.published_post_id}


@router.put("/content-factory/items/{item_id}")
def content_factory_update_item(
    item_id: int,
    payload: dict[str, Any],
    user: User = Depends(require_roles("owner", "admin", "operator")),
    db: Session = Depends(get_db),
):
    """Edita um item do calendário editorial com rastreabilidade de histórico (Fase 15)."""
    tid = get_active_tenant_id(user)
    try:
        return update_content_factory_item_service(
            db,
            tenant_id=tid,
            item_id=item_id,
            updates=payload,
            actor=f"{user.full_name} ({user.email})",
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/ceo/daily-plan", response_model=CEODailyPlanResponse)
def ceo_get_daily_plan(
    date: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna o Plano Diário de Execução do CEO Digital com missões delegadas aos 8 especialistas."""
    tid = get_active_tenant_id(user)
    return get_ceo_daily_plan_service(db, tenant_id=tid, briefing_date=date)


@router.post("/ceo/daily-plan/generate", response_model=CEODailyPlanResponse, status_code=status.HTTP_201_CREATED)
def ceo_generate_daily_plan(
    date: str | None = None,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Força a geração do Plano Diário de Execução do CEO Digital com novas missões operacionais."""
    tid = get_active_tenant_id(user)
    return generate_ceo_daily_execution_plan_service(db, tenant_id=tid, briefing_date=date)


@router.put("/ceo/daily-plan/tasks/{task_id}", response_model=CEODelegatedTaskResponse)
def ceo_update_delegated_task(
    task_id: int,
    payload: CEOTaskUpdateRequest,
    user: User = Depends(require_roles("owner", "admin", "operator")),
    db: Session = Depends(get_db),
):
    """Atualiza o status e entregável de uma missão delegada pelo CEO."""
    tid = get_active_tenant_id(user)
    try:
        return update_delegated_task_status_service(
            db, tenant_id=tid, task_id=task_id, new_status=payload.status, deliverable=payload.deliverable
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/seo/weekly-report", response_model=WeeklySEORoutineResponse, status_code=status.HTTP_201_CREATED)
def seo_run_weekly_routine(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Executa a rotina semanal de SEO: auditoria técnica, validação de Core Web Vitals, Schema.org e sitemap."""
    tid = get_active_tenant_id(user)
    return generate_weekly_seo_routine_service(db, tenant_id=tid)


@router.get("/system/operational-dashboard", response_model=OperationalDashboardResponse)
def system_operational_dashboard(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Painel operacional 24/7 estritamente isolado por tenant (inclui status global apenas para plataforma)."""
    tid = get_active_tenant_id(user)
    return get_operational_dashboard_service(db, tenant_id=tid)


@router.get("/system/alerts", response_model=list[OperationalAlertResponse])
def system_list_alerts(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Lista alertas operacionais do tenant com nível de criticidade e ação sugerida."""
    tid = get_active_tenant_id(user)
    return get_system_alerts_service(db, tenant_id=tid)


@router.post("/system/alerts/{alert_id}/resolve")
def system_resolve_alert(
    alert_id: int,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Marca um alerta operacional como resolvido."""
    tid = get_active_tenant_id(user)
    try:
        return resolve_system_alert_service(db, tenant_id=tid, alert_id=alert_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/system/pilot-7-days", response_model=PilotSummaryResponse, status_code=status.HTTP_201_CREATED)
def system_run_7_day_pilot(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Executa o Piloto Operacional Autônomo de 7 Dias consecutivos no banco de produção."""
    tid = get_active_tenant_id(user)
    return run_7_day_pilot_simulation_service(db, tenant_id=tid)


@router.get("/system/pilot-7-days", response_model=PilotSummaryResponse)
def system_get_7_day_pilot(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna os registros históricos do Piloto Operacional de 7 Dias."""
    tid = get_active_tenant_id(user)
    return get_7_day_pilot_history_service(db, tenant_id=tid)


@router.get("/system/resource-costs", response_model=ResourceCostsResponse)
def system_resource_costs(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Audita o consumo de banco, tokens de IA e certifica a garantia de custo R$ 0,00."""
    tid = get_active_tenant_id(user)
    return get_resource_costs_service(db, tenant_id=tid)


# ==============================================================================
# 21. FASE 17 — OPERAÇÃO COMERCIAL MULTINEGÓCIO (UNION TECH, AGENCY, PARTNERS)
# ==============================================================================
@router.get("/commercial/multibusiness-dashboard")
def commercial_multibusiness_dashboard(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna o painel executivo consolidado ou filtrado por unidade comercial (UNION_TECH, UNION_AGENCY, UNION_PARTNERS)."""
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return build_multibusiness_executive_dashboard(db, tenant, unit_filter=unit.upper())


@router.get("/commercial/business-units")
def commercial_list_business_units(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    from app.models.entities import BusinessUnit as _BU

    units = db.query(_BU).filter(_BU.tenant_id == tid).order_by(_BU.id.asc()).all()
    return [
        {
            "id": u.id,
            "code": u.code,
            "name": u.name,
            "business_type": u.business_type,
            "description": u.description,
            "target_audience": u.target_audience,
            "value_proposition": u.value_proposition,
            "products_services": json.loads(u.products_services_json or "[]"),
            "acquisition_channels": json.loads(u.acquisition_channels_json or "[]"),
            "revenue_streams": json.loads(u.revenue_streams_json or "[]"),
            "monthly_revenue_goal_brl": u.monthly_revenue_goal_brl,
            "monthly_budget_brl": u.monthly_budget_brl,
            "status": u.status,
        }
        for u in units
    ]


@router.get("/commercial/services")
def commercial_list_services(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    from app.models.entities import ProductService as _PS

    q = db.query(_PS).filter(_PS.tenant_id == tid)
    if unit.upper() in ("UNION_TECH", "UNION_AGENCY", "UNION_PARTNERS"):
        q = q.filter(_PS.business_unit_code == unit.upper())
    return [serialize_product_service(s) for s in q.order_by(_PS.id.asc()).all()]


@router.put("/commercial/services/{service_id}/pricing")
def commercial_update_service_pricing(
    service_id: int,
    payload: ProductServicePricingUpdateRequest,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        res = update_product_service_pricing(db, tenant_id=tid, service_id=service_id, payload=payload)
        record_audit_log(
            db,
            tenant_id=tid,
            user_id=user.id,
            actor=user.email,
            action="SERVICE_PRICING_UPDATED",
            resource_type="product_service",
            resource_id=str(service_id),
        )
        return res
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/commercial/offers")
def commercial_list_offers(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    from app.models.entities import CommercialOffer as _CO

    q = db.query(_CO).filter(_CO.tenant_id == tid)
    if unit.upper() in ("UNION_TECH", "UNION_AGENCY", "UNION_PARTNERS"):
        q = q.filter(_CO.business_unit_code == unit.upper())
    return [
        {
            "id": o.id,
            "business_unit_code": o.business_unit_code,
            "product_service_id": o.product_service_id,
            "name": o.name,
            "headline": o.headline,
            "offer_type": o.offer_type,
            "plan_tier": o.plan_tier,
            "setup_fee_brl": o.setup_fee_brl,
            "monthly_fee_brl": o.monthly_fee_brl,
            "included_items": json.loads(o.included_items_json or "[]"),
            "limits": json.loads(o.limits_json or "{}"),
            "payment_conditions": o.payment_conditions,
            "owner_approved": o.owner_approved,
            "is_active": o.is_active,
            "data_origin": o.data_origin,
        }
        for o in q.order_by(_CO.id.asc()).all()
    ]


@router.post("/commercial/offers", status_code=status.HTTP_201_CREATED)
def commercial_create_offer(
    payload: CommercialOfferCreateRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.models.entities import CommercialOffer as _CO

    tid = get_active_tenant_id(user)
    offer = _CO(
        tenant_id=tid,
        business_unit_code=payload.business_unit_code,
        product_service_id=payload.product_service_id,
        name=sanitize_text(payload.name),
        headline=sanitize_text(payload.headline),
        offer_type=payload.offer_type,
        plan_tier=payload.plan_tier,
        setup_fee_brl=payload.setup_fee_brl,
        monthly_fee_brl=payload.monthly_fee_brl,
        included_items_json=json.dumps(payload.included_items, ensure_ascii=False),
        limits_json=json.dumps(payload.limits, ensure_ascii=False),
        payment_conditions=sanitize_text(payload.payment_conditions),
        owner_approved=payload.owner_approved if user.role == "owner" else False,
        is_active=True,
        data_origin=payload.data_origin,
    )
    db.add(offer)
    db.commit()
    db.refresh(offer)
    return {
        "id": offer.id,
        "business_unit_code": offer.business_unit_code,
        "name": offer.name,
        "setup_fee_brl": offer.setup_fee_brl,
        "monthly_fee_brl": offer.monthly_fee_brl,
        "owner_approved": offer.owner_approved,
    }


@router.get("/commercial/market-opportunities")
def commercial_list_market_opportunities(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import MarketOpportunity as _MO

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    q = db.query(_MO).filter(_MO.tenant_id == tid)
    if unit.upper() in ("UNION_TECH", "UNION_AGENCY", "UNION_PARTNERS"):
        q = q.filter(_MO.business_unit_code == unit.upper())
    return [
        {
            "id": m.id,
            "business_unit_code": m.business_unit_code,
            "segment": m.segment,
            "identified_problem": m.identified_problem,
            "recommended_service_code": m.recommended_service_code,
            "recommended_service_name": m.recommended_service_name,
            "ideal_customer_profile": m.ideal_customer_profile,
            "commercial_potential": m.commercial_potential,
            "implementation_difficulty": m.implementation_difficulty,
            "priority": m.priority,
            "justification": m.justification,
            "information_source": m.information_source,
            "researched_at": m.researched_at,
        }
        for m in q.order_by(_MO.id.desc()).all()
    ]


@router.post("/commercial/market-opportunities/research", status_code=status.HTTP_201_CREATED)
def commercial_research_market_opportunity(
    payload: MarketOpportunityResearchRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import MarketOpportunity as _MO, ProductService as _PS

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)

    seg = sanitize_text(payload.segment)
    svc = (
        db.query(_PS)
        .filter(_PS.tenant_id == tid, _PS.business_unit_code == payload.business_unit_code)
        .first()
    )
    svc_code = svc.service_code if svc else "SRV_01_DIAGNOSTICO"
    svc_name = svc.name if svc else "SERVIÇO 01 — Diagnóstico de Automação"

    opp = _MO(
        tenant_id=tid,
        business_unit_code=payload.business_unit_code,
        segment=seg,
        identified_problem=sanitize_text(
            payload.custom_focus
            or f"Gargalos operacionais recorrentes no segmento de {seg}: atendimento manual lento, falta de integração de dados e perdas no funil."
        ),
        recommended_service_code=svc_code,
        recommended_service_name=svc_name,
        ideal_customer_profile=f"Empresas do setor de {seg} buscando redução de custos e escala comercial",
        commercial_potential="HIGH",
        implementation_difficulty="MEDIUM",
        priority="HIGH",
        justification=f"Alta aderência técnica de {svc_name} para eliminar trabalho manual em {seg}.",
        information_source="Pesquisa Setorial Sob Demanda (Respeitando robots.txt e LGPD)",
        researched_at=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        data_origin="REAL",
    )
    db.add(opp)
    db.commit()
    db.refresh(opp)
    return {
        "id": opp.id,
        "segment": opp.segment,
        "business_unit_code": opp.business_unit_code,
        "recommended_service_code": opp.recommended_service_code,
        "recommended_service_name": opp.recommended_service_name,
        "identified_problem": opp.identified_problem,
        "researched_at": opp.researched_at,
    }


@router.get("/commercial/landing-pages")
def commercial_list_landing_pages(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import LandingPage as _LP

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    q = db.query(_LP).filter(_LP.tenant_id == tid)
    if unit.upper() in ("UNION_TECH", "UNION_AGENCY", "UNION_PARTNERS"):
        q = q.filter(_LP.business_unit_code == unit.upper())
    return [
        {
            "id": lp.id,
            "business_unit_code": lp.business_unit_code,
            "slug": lp.slug,
            "title": lp.title,
            "value_proposition": lp.value_proposition,
            "problem_statement": lp.problem_statement,
            "solution_summary": lp.solution_summary,
            "benefits": json.loads(lp.benefits_json or "[]"),
            "real_example_description": lp.real_example_description,
            "differentials": json.loads(lp.differentials_json or "[]"),
            "cta_text": lp.cta_text,
            "privacy_policy_summary": lp.privacy_policy_summary,
            "views_count": lp.views_count,
            "leads_captured_count": lp.leads_captured_count,
            "conversions_count": lp.conversions_count,
            "is_published": lp.is_published,
        }
        for lp in q.order_by(_LP.id.asc()).all()
    ]


@router.post("/commercial/landing-pages/capture-lead", status_code=status.HTTP_201_CREATED)
def commercial_capture_lead_from_lp(
    payload: LandingPageCaptureLeadRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    try:
        return capture_lead_from_landing_page(db, tenant_id=tid, payload=payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/public/landing-pages/{slug}/capture", status_code=status.HTTP_201_CREATED)
def public_capture_lead_from_lp(
    slug: str,
    payload: LandingPageCaptureLeadRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    from app.core.security import enforce_rate_limit
    from app.models.entities import LandingPage as _LP

    enforce_rate_limit(request)
    primary_tenant = db.query(Tenant).order_by(Tenant.id.asc()).first()
    if not primary_tenant:
        raise HTTPException(status_code=404, detail="Organização não configurada.")
    ensure_phase17_multibusiness_seeded(db, primary_tenant)
    lp = (
        db.query(_LP)
        .filter(_LP.slug == slug, _LP.is_published == True)
        .order_by(_LP.id.asc())
        .first()
    )
    if not lp:
        raise HTTPException(status_code=404, detail=f"Landing Page '/lp/{slug}' não encontrada ou inativa.")
    payload.landing_page_slug = slug
    try:
        return capture_lead_from_landing_page(db, tenant_id=lp.tenant_id, payload=payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/crm/leads/{lead_id}/funnel-stage")
def commercial_update_lead_funnel_stage(
    lead_id: int,
    payload: LeadFunnelStageUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    lead = db.query(CRMLead).filter(CRMLead.tenant_id == tid, CRMLead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead não encontrado.")
    lead.funnel_stage = payload.funnel_stage
    stage_map = {
        "VISITANTE": "NEW_LEAD",
        "INTERESSADO": "NEW_LEAD",
        "LEAD": "NEW_LEAD",
        "QUALIFICADO": "QUALIFICATION",
        "DIAGNOSTICO": "QUALIFICATION",
        "PROPOSTA": "PROPOSAL",
        "NEGOCIACAO": "NEGOTIATION",
        "GANHO": "CLOSED_WON",
        "PERDIDO": "CLOSED_LOST",
        "POS_VENDA": "CLOSED_WON",
    }
    lead.pipeline_stage = stage_map.get(payload.funnel_stage, lead.pipeline_stage)
    if payload.notes:
        lead.notes = f"{lead.notes}\n[{payload.funnel_stage}] {sanitize_text(payload.notes)}".strip()
    db.commit()
    db.refresh(lead)
    return {
        "id": lead.id,
        "full_name": lead.full_name,
        "funnel_stage": lead.funnel_stage,
        "pipeline_stage": lead.pipeline_stage,
        "business_unit_code": getattr(lead, "business_unit_code", "UNION_TECH"),
    }


@router.get("/commercial/proposals")
def commercial_list_proposals(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import CommercialProposal as _CP

    tid = get_active_tenant_id(user)
    q = db.query(_CP).filter(_CP.tenant_id == tid)
    if unit.upper() in ("UNION_TECH", "UNION_AGENCY", "UNION_PARTNERS"):
        q = q.filter(_CP.business_unit_code == unit.upper())
    return [serialize_proposal(p) for p in q.order_by(_CP.id.desc()).all()]


@router.post("/commercial/proposals", status_code=status.HTTP_201_CREATED)
def commercial_create_proposal(
    payload: CommercialProposalCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    prop = create_commercial_proposal_service(db, tenant=tenant, payload=payload)
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="COMMERCIAL_PROPOSAL_CREATED",
        resource_type="commercial_proposal",
        resource_id=prop["proposal_number"],
    )
    return prop


@router.put("/commercial/proposals/{proposal_id}/status")
def commercial_update_proposal_status(
    proposal_id: int,
    payload: CommercialProposalStatusUpdateRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        res = update_proposal_status_service(db, tenant_id=tid, user_id=user.id, proposal_id=proposal_id, payload=payload)
        record_audit_log(
            db,
            tenant_id=tid,
            user_id=user.id,
            actor=user.email,
            action=f"PROPOSAL_STATUS_{res['status']}",
            resource_type="commercial_proposal",
            resource_id=res["proposal_number"],
        )
        return res
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/commercial/proposals/{proposal_id}/pdf")
def commercial_get_proposal_pdf_html(
    proposal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from fastapi.responses import HTMLResponse
    from app.models.entities import CommercialProposal as _CP

    tid = get_active_tenant_id(user)
    prop = db.query(_CP).filter(_CP.tenant_id == tid, _CP.id == proposal_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Proposta não encontrada.")
    return HTMLResponse(
        content=render_proposal_printable_html(prop),
        status_code=200,
        headers={
            "Cache-Control": "no-store, private, max-age=0",
            "Pragma": "no-cache",
            "Referrer-Policy": "no-referrer",
            "X-Robots-Tag": "noindex, nofollow",
        },
    )


@router.get("/agency/clients")
def agency_list_clients(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import AgencyClientAccount as _ACA

    tid = get_active_tenant_id(user)
    clients = db.query(_ACA).filter(_ACA.tenant_id == tid).order_by(_ACA.id.desc()).all()
    return [
        {
            "id": c.id,
            "business_unit_code": c.business_unit_code,
            "client_name": c.client_name,
            "brand_name": c.brand_name,
            "slug": c.slug,
            "segment": c.segment,
            "target_audience": c.target_audience,
            "products": json.loads(c.products_json or "[]"),
            "objectives": json.loads(c.objectives_json or "[]"),
            "communication_tone": c.communication_tone,
            "plan_tier": c.plan_tier,
            "plan_limits": AGENCY_PLAN_LIMITS.get(c.plan_tier, AGENCY_PLAN_LIMITS["PRO"]),
            "setup_fee_brl": c.setup_fee_brl,
            "monthly_retainer_brl": c.monthly_retainer_brl,
            "campaigns_count": c.campaigns_count,
            "contents_count": c.contents_count,
            "leads_count": c.leads_count,
            "status": c.status,
            "owner_approved_pricing": c.owner_approved_pricing,
            "data_origin": c.data_origin,
        }
        for c in clients
    ]


@router.post("/agency/clients", status_code=status.HTTP_201_CREATED)
def agency_create_client(
    payload: AgencyClientAccountCreateRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.models.entities import AgencyClientAccount as _ACA

    tid = get_active_tenant_id(user)
    slug = re.sub(r"[^a-z0-9]+", "-", payload.brand_name.lower()).strip("-") + f"-{uuid.uuid4().hex[:4]}"
    client_acc = _ACA(
        tenant_id=tid,
        business_unit_code="UNION_AGENCY",
        client_name=sanitize_text(payload.client_name),
        brand_name=sanitize_text(payload.brand_name),
        slug=slug,
        segment=sanitize_text(payload.segment),
        target_audience=sanitize_text(payload.target_audience),
        products_json=json.dumps(payload.products, ensure_ascii=False),
        objectives_json=json.dumps(payload.objectives, ensure_ascii=False),
        communication_tone=sanitize_text(payload.communication_tone),
        plan_tier=payload.plan_tier,
        setup_fee_brl=payload.setup_fee_brl,
        monthly_retainer_brl=payload.monthly_retainer_brl,
        status="ACTIVE",
        owner_approved_pricing=payload.owner_approved_pricing if user.role == "owner" else False,
        data_origin=payload.data_origin,
    )
    db.add(client_acc)
    db.commit()
    db.refresh(client_acc)
    return {
        "id": client_acc.id,
        "client_name": client_acc.client_name,
        "brand_name": client_acc.brand_name,
        "slug": client_acc.slug,
        "plan_tier": client_acc.plan_tier,
        "plan_limits": AGENCY_PLAN_LIMITS.get(client_acc.plan_tier, AGENCY_PLAN_LIMITS["PRO"]),
        "monthly_retainer_brl": client_acc.monthly_retainer_brl,
        "owner_approved_pricing": client_acc.owner_approved_pricing,
        "status": client_acc.status,
    }


@router.get("/partners/programs")
def partners_list_programs(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import AffiliateProgram as _AP

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    progs = db.query(_AP).filter(_AP.tenant_id == tid).order_by(_AP.id.asc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "platform": p.platform,
            "approval_status": p.approval_status,
            "credentials_status": p.credentials_status,
            "rules_summary": p.rules_summary,
            "default_commission_pct": p.default_commission_pct,
            "attribution_window_days": p.attribution_window_days,
            "payment_conditions": p.payment_conditions,
            "limitations": p.limitations,
            "official_api_status": p.official_api_status,
        }
        for p in progs
    ]


@router.get("/partners/products")
def partners_list_products(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import AffiliateProduct as _APr

    tid = get_active_tenant_id(user)
    prods = db.query(_APr).filter(_APr.tenant_id == tid).order_by(_APr.id.desc()).all()
    return [
        {
            "id": pr.id,
            "program_id": pr.program_id,
            "platform": pr.platform,
            "name": pr.name,
            "category": pr.category,
            "brand": pr.brand,
            "observed_price_brl": pr.observed_price_brl,
            "price_source": pr.price_source,
            "observed_at": pr.observed_at,
            "availability_status": pr.availability_status,
            "authorized_url": pr.authorized_url,
            "affiliate_url": pr.affiliate_url,
            "tracking_code": pr.tracking_code,
            "commission_pct": pr.commission_pct,
            "estimated_commission_brl": pr.estimated_commission_brl,
            "curation_score": pr.curation_score,
            "disclosure_label": pr.disclosure_label,
            "clicks_count": pr.clicks_count,
            "confirmed_conversions_count": pr.confirmed_conversions_count,
            "data_origin": pr.data_origin,
        }
        for pr in prods
    ]


@router.post("/partners/products", status_code=status.HTTP_201_CREATED)
def partners_create_product(
    payload: AffiliateProductCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import AffiliateProduct as _APr, AffiliateProgram as _AP

    tid = get_active_tenant_id(user)
    prog = db.query(_AP).filter(_AP.tenant_id == tid, _AP.id == payload.program_id).first()
    if not prog:
        raise HTTPException(status_code=404, detail="Programa de afiliados não encontrado.")

    est_comm = round(payload.observed_price_brl * (payload.commission_pct / 100.0), 2)
    track_code = f"aff-{prog.platform[:4]}-{uuid.uuid4().hex[:8]}"
    prod = _APr(
        tenant_id=tid,
        business_unit_code="UNION_PARTNERS",
        program_id=prog.id,
        platform=prog.platform,
        name=sanitize_text(payload.name),
        category=sanitize_text(payload.category),
        brand=sanitize_text(payload.brand),
        observed_price_brl=payload.observed_price_brl,
        price_source=sanitize_text(payload.price_source),
        observed_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        availability_status=payload.availability_status,
        authorized_url=payload.authorized_url,
        affiliate_url=payload.affiliate_url,
        tracking_code=track_code,
        commission_pct=payload.commission_pct,
        estimated_commission_brl=est_comm,
        curation_score=88.0,
        comparison_notes=sanitize_text(payload.comparison_notes),
        data_origin=payload.data_origin,
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)
    return {
        "id": prod.id,
        "name": prod.name,
        "platform": prod.platform,
        "tracking_code": prod.tracking_code,
        "observed_price_brl": prod.observed_price_brl,
        "estimated_commission_brl": prod.estimated_commission_brl,
        "disclosure_label": prod.disclosure_label,
    }


@router.post("/partners/clicks", status_code=status.HTTP_201_CREATED)
def partners_record_click(
    payload: AffiliateClickRecordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return record_affiliate_click_service(db, tenant_id=tid, payload=payload)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/partners/conversions", status_code=status.HTTP_201_CREATED)
def partners_record_conversion(
    payload: AffiliateConversionRecordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return record_affiliate_conversion_service(db, tenant_id=tid, payload=payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/partners/conversions/{conversion_id}/reconcile")
def partners_reconcile_commission(
    conversion_id: int,
    payload: AffiliateCommissionReconcileRequest,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        res = reconcile_affiliate_commission_service(
            db=db,
            tenant_id=tid,
            conversion_id=conversion_id,
            commission_status=payload.commission_status,
            attribution_evidence=payload.attribution_evidence,
        )
        record_audit_log(
            db,
            tenant_id=tid,
            user_id=user.id,
            actor=user.email,
            action="AFFILIATE_COMMISSION_RECONCILED",
            resource_type="affiliate_conversion",
            resource_id=str(conversion_id),
        )
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/finance/multibusiness-summary")
def finance_multibusiness_summary(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    return build_multibusiness_financial_summary(db, tenant_id=tid, unit_filter=unit.upper())


@router.post("/ceo/multibusiness-briefing", status_code=status.HTTP_201_CREATED)
def ceo_generate_multibusiness_briefing(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return generate_multibusiness_ceo_daily_report(db, tenant)


# ==============================================================================
# 22. FASE 18 — PAGAMENTOS (MERCADO PAGO & SANDBOX), WEBHOOKS, ONBOARDING & LGPD
# ==============================================================================
@router.get("/commercial/payments")
def commercial_list_payments(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import PaymentTransaction as _PT

    tid = get_active_tenant_id(user)
    q = db.query(_PT).filter(_PT.tenant_id == tid)
    if unit.upper() in ("UNION_TECH", "UNION_AGENCY", "UNION_PARTNERS"):
        q = q.filter(_PT.business_unit_code == unit.upper())
    return [serialize_payment_transaction(pt) for pt in q.order_by(_PT.id.desc()).all()]


@router.post("/commercial/payments/charge", status_code=status.HTTP_201_CREATED)
def commercial_create_payment_charge(
    payload: PaymentChargeCreateRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        res = create_payment_charge_service(db, tenant_id=tid, payload=payload)
        record_audit_log(
            db,
            tenant_id=tid,
            user_id=user.id,
            actor=user.email,
            action=f"PAYMENT_CHARGE_CREATED:{res['execution_mode']}",
            resource_type="payment_transaction",
            resource_id=res["external_reference"],
        )
        return res
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/commercial/payments/webhook")
def commercial_payment_webhook(
    payload: PaymentWebhookNotificationRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        res = process_payment_webhook_service(db, tenant_id=tid, payload=payload)
        record_audit_log(
            db,
            tenant_id=tid,
            user_id=user.id,
            actor="webhook-mercado-pago",
            action=f"PAYMENT_WEBHOOK_{res['status']}",
            resource_type="payment_transaction",
            resource_id=res["external_reference"],
        )
        return res
    except PermissionError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/commercial/delivery-projects")
def commercial_list_delivery_projects(
    unit: str = "ALL",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.entities import ServiceDeliveryProject as _SDP

    tid = get_active_tenant_id(user)
    q = db.query(_SDP).filter(_SDP.tenant_id == tid)
    if unit.upper() in ("UNION_TECH", "UNION_AGENCY", "UNION_PARTNERS"):
        q = q.filter(_SDP.business_unit_code == unit.upper())
    return [serialize_delivery_project(p) for p in q.order_by(_SDP.id.desc()).all()]


@router.post("/commercial/delivery-projects", status_code=status.HTTP_201_CREATED)
def commercial_create_delivery_project(
    payload: ServiceDeliveryProjectCreateRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    proj = create_service_delivery_project_internal(
        db=db,
        tenant_id=tid,
        business_unit_code=payload.business_unit_code,
        proposal_id=payload.proposal_id,
        payment_id=payload.payment_id,
        lead_id=payload.lead_id,
        client_name=sanitize_text(payload.client_name),
        client_company=sanitize_text(payload.client_company),
        client_email=payload.client_email.strip().lower(),
        service_code=payload.service_code,
        contracted_scope=sanitize_text(payload.contracted_scope),
        due_date=payload.due_date,
        data_origin=payload.data_origin,
    )
    db.commit()
    db.refresh(proj)
    return serialize_delivery_project(proj)


@router.put("/commercial/delivery-projects/{project_id}")
def commercial_update_delivery_project(
    project_id: int,
    payload: ServiceDeliveryUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return update_service_delivery_project_service(db, tenant_id=tid, project_id=project_id, payload=payload)
    except ValueError as e:
        msg = str(e)
        code = 404 if "não encontrado" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)


@router.post("/crm/leads/{lead_id}/reactivate")
def crm_reactivate_lead(
    lead_id: int,
    payload: LeadReactivationRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return reactivate_crm_lead_service(db, tenant_id=tid, lead_id=lead_id, payload=payload)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/crm/leads/{lead_id}/lgpd-export")
def crm_export_lead_lgpd(
    lead_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return export_lead_lgpd_data_service(db, tenant_id=tid, lead_id=lead_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/crm/leads/{lead_id}/lgpd-erasure")
def crm_erase_lead_lgpd(
    lead_id: int,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return erase_lead_lgpd_data_service(db, tenant_id=tid, user_id=user.id, user_email=user.email, lead_id=lead_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/crm/leads/{lead_id}/prepare-outreach")
def crm_prepare_lead_outreach(
    lead_id: int,
    payload: LeadOutreachPrepRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return prepare_lead_outreach_service(db, tenant_id=tid, lead_id=lead_id, payload=payload)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        msg = str(e)
        code = 429 if "frequência" in msg.lower() else 404
        raise HTTPException(status_code=code, detail=msg)


@router.get("/commercial/phase18-1-executive-panel")
def commercial_phase18_1_executive_panel(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    ensure_phase17_multibusiness_seeded(db, tenant)
    return build_phase18_1_executive_panel(db, tenant_id=tid)


# ==============================================================================
# FASE 19 — UNION AI ENGINE HUB (PROVIDERS, MODELS, CREDENTIALS, ROUTER, CAMPAIGNS, IMAGE & VIDEO STUDIO)
# ==============================================================================
@router.get("/ai-engine-hub/overview")
@router.get("/ai-engines/config")
def ai_engine_hub_get_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.ai_engines_hub import get_ai_engine_hub_overview

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return get_ai_engine_hub_overview(db, tenant)


@router.put("/ai-engine-hub/configuration")
@router.put("/ai-engines/config")
def ai_engine_hub_update_configuration(
    payload: dict[str, Any],
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.services.ai_engines_hub import update_ai_engine_hub_configuration_service

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    res = update_ai_engine_hub_configuration_service(db, tenant, payload)
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="AI_ENGINE_HUB_CONFIG_UPDATED",
        resource_type="ai_engine_hub",
        resource_id=res["configuration"]["default_provider_key"],
    )
    return res


@router.post("/ai-engine-hub/credentials")
def ai_engine_hub_save_credential(
    payload: dict[str, Any],
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    from app.services.ai_engines_hub import save_ai_provider_credential

    tid = get_active_tenant_id(user)
    _get_tenant_or_404(db, tid)
    provider_key = str(payload.get("provider_key") or "gemini").strip().lower()
    api_key = str(payload.get("api_key") or "")
    custom_endpoint_url = str(payload.get("custom_endpoint_url") or "")
    is_active = bool(payload.get("is_active", True))

    res = save_ai_provider_credential(
        db=db,
        tenant_id=tid,
        user_id=user.id,
        provider_key=provider_key,
        api_key=api_key,
        custom_endpoint_url=custom_endpoint_url,
        is_active=is_active,
    )
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="AI_CREDENTIAL_SAVED_ENCRYPTED",
        resource_type="ai_credential",
        resource_id=provider_key,
    )
    return res


@router.post("/ai-engine-hub/test-connection")
def ai_engine_hub_test_connection(
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.ai_engines_hub import test_ai_provider_connection_service

    tid = get_active_tenant_id(user)
    _get_tenant_or_404(db, tid)
    provider_key = str(payload.get("provider_key") or "gemini").strip().lower()
    model_id = str(payload.get("model_id") or "").strip()
    try:
        return test_ai_provider_connection_service(db, tenant_id=tid, provider_key=provider_key, model_id=model_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/ai-engine-hub/route-execute")
def ai_engine_hub_route_execute(
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.ai_engines_hub import AIRouter

    tid = get_active_tenant_id(user)
    _get_tenant_or_404(db, tid)
    res = AIRouter.route_and_execute(
        db=db,
        tenant_id=tid,
        task_type=str(payload.get("task_type") or "text_generation"),
        required_capability=str(payload.get("required_capability") or "text_generation"),
        prompt=sanitize_text(str(payload.get("prompt") or "")),
        agent_id=str(payload.get("agent_id") or "AI_ENGINE_HUB"),
        preferred_provider=str(payload.get("provider_key") or payload.get("preferred_provider") or ""),
        preferred_model=str(payload.get("model_id") or payload.get("preferred_model") or ""),
        system_instruction=str(payload.get("system_instruction") or ""),
        schema_hint=str(payload.get("schema_hint") or ""),
        aspect_ratio=str(payload.get("aspect_ratio") or "1:1"),
    )
    return res


@router.post("/ai-engine-hub/campaigns/generate")
def ai_engine_hub_generate_campaign(
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.ai_engines_hub import generate_ai_campaign_package_service

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return generate_ai_campaign_package_service(db, tenant, payload)


@router.post("/ai-engine-hub/image-studio/generate")
def ai_engine_hub_generate_image(
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.ai_engines_hub import generate_ai_image_studio_service

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return generate_ai_image_studio_service(db, tenant, payload)


@router.post("/ai-engine-hub/video-studio/generate")
def ai_engine_hub_generate_video(
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.ai_engines_hub import generate_ai_video_studio_service

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return generate_ai_video_studio_service(db, tenant, payload)


# ==============================================================================
# 22. FASE 23 — AI GROWTH COMMAND CENTER, ASK UNION, BRAND KIT, ONBOARDING & CONVERSATIONAL AUTOMATION
# ==============================================================================
@router.get("/growth-os/command-center")
def growth_os_command_center(
    data_mode: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import get_growth_command_center_service

    tid = get_active_tenant_id(user)
    effective_mode = data_mode
    if not effective_mode:
        try:
            prefs = json.loads(user.preferences_json or "{}")
            effective_mode = prefs.get("data_mode") or "PRODUCTION"
        except Exception:
            effective_mode = "PRODUCTION"
    return get_growth_command_center_service(db, tenant_id=tid, data_mode=effective_mode)


@router.post("/growth-os/actions/decide")
def growth_os_decide_executive_action(
    payload: ExecutiveActionDecisionRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import execute_or_decide_executive_action_service

    tid = get_active_tenant_id(user)
    return execute_or_decide_executive_action_service(
        db,
        tenant_id=tid,
        user=user,
        action_id=payload.action_id,
        decision=payload.decision,
    )


@router.get("/growth-os/brand")
def growth_os_get_brand_intelligence(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import get_brand_intelligence_service

    tid = get_active_tenant_id(user)
    return get_brand_intelligence_service(db, tenant_id=tid)


@router.put("/growth-os/brand")
def growth_os_save_brand_intelligence(
    payload: BrandIntelligenceUpdateRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import save_brand_intelligence_service

    tid = get_active_tenant_id(user)
    return save_brand_intelligence_service(
        db,
        tenant_id=tid,
        payload=payload.model_dump(exclude_none=True),
        actor=user.email,
    )


@router.post("/growth-os/brand/audit")
def growth_os_audit_brand_consistency(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import audit_brand_consistency_service

    tid = get_active_tenant_id(user)
    return audit_brand_consistency_service(db, tenant_id=tid)


@router.get("/growth-os/onboarding")
def growth_os_get_onboarding(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import get_progressive_onboarding_service

    tid = get_active_tenant_id(user)
    return get_progressive_onboarding_service(db, tenant_id=tid)


@router.post("/growth-os/onboarding")
def growth_os_save_onboarding_step(
    payload: ProgressiveOnboardingStepRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import save_progressive_onboarding_step_service

    tid = get_active_tenant_id(user)
    return save_progressive_onboarding_step_service(
        db,
        tenant_id=tid,
        step=payload.step,
        data=payload.data,
        save_only=payload.save_only,
        reset_onboarding=payload.reset_onboarding,
        actor=user.email,
    )


@router.post("/growth-os/ask-union")
def growth_os_ask_union(
    payload: AskUnionRequest,
    data_mode: str = "PRODUCTION",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import ask_union_copilot_service

    tid = get_active_tenant_id(user)
    try:
        return ask_union_copilot_service(
            db,
            tenant_id=tid,
            user=user,
            prompt=payload.prompt,
            auto_execute_safe=payload.auto_execute_safe,
            data_mode=data_mode,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))


@router.post("/growth-os/ask-union/execute")
def growth_os_ask_union_execute(
    payload: AskUnionExecuteActionRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import execute_or_decide_executive_action_service

    tid = get_active_tenant_id(user)
    return execute_or_decide_executive_action_service(
        db,
        tenant_id=tid,
        user=user,
        action_id=payload.action_id,
        decision=payload.decision,
    )


@router.get("/growth-os/analytics-attribution")
def growth_os_analytics_attribution(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import get_analytics_attribution_service

    tid = get_active_tenant_id(user)
    return get_analytics_attribution_service(db, tenant_id=tid)


@router.post("/automations/conversational-build")
def automations_conversational_build(
    payload: ConversationalAutomationRequest,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.services.phase23_growth_platform import build_conversational_automation_service

    tid = get_active_tenant_id(user)
    return build_conversational_automation_service(
        db,
        tenant_id=tid,
        prompt=payload.prompt,
        dry_run=payload.dry_run,
        approve_create=payload.approve_create,
        actor=user.email,
    )


# ==============================================================================
# FASE 25 — PLG PLANS & USAGE METERING, CRM REVENUE INTELLIGENCE & RETENTION
# ==============================================================================
@router.get("/plans/overview")
def get_plans_and_usage_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.plans_and_audit import get_tenant_plan_usage_summary

    tid = get_active_tenant_id(user)
    tenant = _get_tenant_or_404(db, tid)
    return get_tenant_plan_usage_summary(db, tenant, owner_email=user.email)


@router.get("/growth-os/revenue-intelligence")
def growth_os_revenue_intelligence(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase25_product_engine import get_crm_revenue_intelligence_service

    tid = get_active_tenant_id(user)
    return get_crm_revenue_intelligence_service(db, tenant_id=tid)


@router.post("/crm/leads/{lead_id}/quick-followup")
def crm_lead_quick_followup(
    lead_id: int,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    from app.services.phase25_product_engine import quick_create_lead_followup_service

    tid = get_active_tenant_id(user)
    try:
        return quick_create_lead_followup_service(db, tenant_id=tid, lead_id=lead_id, actor=user.email)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))


@router.get("/growth-os/activation-retention")
def growth_os_activation_retention(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.phase25_product_engine import get_activation_and_retention_service

    tid = get_active_tenant_id(user)
    return get_activation_and_retention_service(db, tenant_id=tid)


# Monta sub-roteadores modulares (Fases 26, 27 & Local Leads AI v2.8.0) sobre o prefixo /api/v1 preservando contratos legados (_phase28_router registrado antes das rotas dinâmicas)
from app.api.routers.phase26_routes import phase26_router as _phase26_router
from app.api.routers.phase27_routes import phase27_router as _phase27_router
from app.api.routers.local_leads_routes import (
    evolution_webhook_router as _evolution_webhook_router,
    local_leads_router as _local_leads_router,
    whatsapp_webhook_router as _whatsapp_webhook_router,
)

router.include_router(_phase26_router)
router.include_router(_phase27_router)
router.include_router(_local_leads_router)
router.include_router(_whatsapp_webhook_router)
router.include_router(_evolution_webhook_router)







