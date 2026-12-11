"""Modular FastAPI sub-router for Prospecção Inteligente + WhatsApp Experience 2.0 (v2.9.0)."""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    enforce_rate_limit,
    get_active_tenant_id,
    get_current_user,
    require_roles,
    sanitize_text,
)
from app.models.entities import (
    LocalCommunicationQueue,
    LocalLead,
    LocalLeadConsent,
    LocalLeadInteraction,
    LocalLeadSuppression,
    LocalMessageTemplate,
    LocalProspectingSearch,
    User,
)
from app.services.local_leads.connectors import CATEGORY_TO_OSM_SPEC
from app.services.local_leads.engine import (
    ALLOWED_TEMPLATE_VARIABLES,
    VALID_PIPELINE_STATUSES,
    confirm_manual_whatsapp_sent,
    create_or_update_manual_whatsapp_contact,
    delete_local_lead_lgpd,
    enrich_local_lead_from_website,
    ensure_default_message_templates,
    export_local_leads_csv,
    get_local_leads_metrics,
    get_or_create_local_config,
    get_whatsapp_hub_overview,
    list_whatsapp_contacts,
    mark_manual_whatsapp_opened,
    prepare_or_enqueue_interaction,
    prepare_whatsapp_contact_from_crm,
    process_communication_queue,
    promote_local_lead_to_crm,
    promote_local_leads_batch_to_crm,
    record_lead_consent,
    record_lead_opt_out,
    resolve_possible_duplicate,
    run_local_discovery_search,
    serialize_lead,
    validate_and_render_template,
)
from app.services.local_leads.google_places import (
    configure_google_places,
    disconnect_google_places,
    get_google_places_governance_status,
    test_google_places_connection,
)
from app.services.local_leads.phone_and_scoring import normalize_phone
from app.services.local_leads.scheduler_jobs import (
    get_local_leads_routines_status,
    run_local_leads_routine,
)
from app.services.local_leads.whatsapp_provider import (
    EvolutionWhatsAppProvider,
    OfficialMetaWhatsAppProvider,
    process_evolution_webhook_payload,
    process_whatsapp_webhook_payload,
    verify_whatsapp_webhook_challenge,
)
from app.services.plans_and_audit import record_audit_log

local_leads_router = APIRouter(prefix="/local-leads", tags=["UNION Local Leads AI"])
whatsapp_webhook_router = APIRouter(prefix="/webhooks/whatsapp", tags=["WhatsApp Cloud Webhook"])
evolution_webhook_router = APIRouter(prefix="/webhooks/evolution", tags=["Evolution API v2 Webhook"])


class LocalSearchInput(BaseModel):
    query_text: str = Field(default="", max_length=255)
    city: str = Field(default="", max_length=120)
    state: str = Field(default="", max_length=40)
    country: str = Field(default="Brasil", max_length=80)
    category: str = Field(default="", max_length=120)
    subcategory: str = Field(default="", max_length=120)
    radius_km: float | None = Field(default=None, ge=1.0, le=100.0)
    max_results: int = Field(default=20, ge=1, le=100)
    sources: list[str] = Field(default_factory=lambda: ["openstreetmap", "website", "directory"])
    seed_urls: list[str] = Field(default_factory=list)
    directory_url: str | None = Field(default=None, max_length=500)
    schedule_cron: str = Field(default="", max_length=60)


class LocalConfigInput(BaseModel):
    default_city: str = Field(default="São Paulo", min_length=2, max_length=120)
    default_state: str = Field(default="SP", max_length=40)
    default_country: str = Field(default="Brasil", max_length=80)
    default_radius_km: float = Field(default=15.0, ge=1.0, le=100.0)
    operator_phone: str = Field(default="", max_length=40)
    business_hours_start: str = Field(default="08:00", pattern=r"^\d{2}:\d{2}$")
    business_hours_end: str = Field(default="18:00", pattern=r"^\d{2}:\d{2}$")
    business_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])
    timezone_name: str = Field(default="America/Sao_Paulo", max_length=60)
    daily_message_limit: int = Field(default=30, ge=1, le=500)
    hourly_message_limit: int = Field(default=10, ge=1, le=100)
    global_messaging_paused: bool = Field(default=False)
    auto_send_enabled: bool = Field(default=False)
    auto_followup_enabled: bool = Field(default=False)
    auto_followup_daily_limit: int = Field(default=10, ge=1, le=100)
    auto_followup_delay_hours: int = Field(default=24, ge=1, le=168)
    retention_days: int = Field(default=180, ge=30, le=1825)


class GooglePlacesConfigureInput(BaseModel):
    api_key: str = Field(default="", max_length=255)
    billing_authorized: bool = Field(default=False)
    enabled: bool = Field(default=True)
    include_contact_fields: bool = Field(default=True)
    max_calls_per_day: int = Field(default=25, ge=1, le=500)


class WhatsAppConfigureInput(BaseModel):
    phone_number_id: str = Field(default="", max_length=120)
    waba_id: str = Field(default="", max_length=120)
    access_token: str = Field(default="", max_length=600)
    app_secret: str = Field(default="", max_length=300)
    verify_token: str = Field(default="", max_length=200)


class ManualWhatsAppContactInput(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=220)
    phone: str = Field(..., min_length=6, max_length=80)
    country: str = Field(default="Brasil", max_length=80)
    city: str = Field(default="", max_length=120)
    state: str = Field(default="", max_length=40)
    grant_consent: bool = Field(default=False)
    consent_source: str = Field(default="", max_length=160)
    consent_evidence: str = Field(default="", max_length=1000)
    consent_purpose: str = Field(default="Atendimento comercial autorizado via WhatsApp", max_length=255)


class WhatsAppValidateLinkInput(BaseModel):
    phone: str = Field(default="", max_length=80)
    country: str = Field(default="Brasil", max_length=80)
    text: str = Field(default="", max_length=4096)


class WhatsAppTestSendInput(BaseModel):
    to_phone: str = Field(..., min_length=6, max_length=80)
    country: str = Field(default="Brasil", max_length=80)
    message: str = Field(default="Teste oficial de integração UNION GROWTH OS.", min_length=2, max_length=1000)
    authorized_test_recipient: bool = Field(default=False)


class EvolutionConnectInput(BaseModel):
    instance_name: str = Field(default="", max_length=64)
    api_url: str = Field(default="", max_length=300)
    api_key: str = Field(default="", max_length=300)
    risk_acknowledged: bool = Field(default=False)


class LocalLeadPatchInput(BaseModel):
    status: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=2000)
    assigned_to_email: str | None = Field(default=None, max_length=255)


class PromoteLeadInput(BaseModel):
    assigned_to_email: str = Field(default="", max_length=255)
    pipeline_stage: str = Field(default="NEW_LEAD", max_length=50)
    classification: str = Field(default="", max_length=50)


class PromoteBatchInput(BaseModel):
    lead_ids: list[int] = Field(..., min_length=1, max_length=100)
    assigned_to_email: str = Field(default="", max_length=255)
    pipeline_stage: str = Field(default="NEW_LEAD", max_length=50)
    classification: str = Field(default="", max_length=50)


class ResolveDuplicateInput(BaseModel):
    action: str = Field(..., pattern=r"^(CONFIRM_UNIQUE|MERGE_INTO_EXISTING)$")


class ConsentRecordInput(BaseModel):
    consent_status: str = Field(..., pattern=r"^(GRANTED|REVOKED|PENDING)$")
    consent_source: str = Field(..., min_length=2, max_length=160)
    consent_evidence: str = Field(..., min_length=2, max_length=1000)
    purpose: str = Field(
        default="Comunicação comercial B2B autorizada sobre serviços compatíveis",
        min_length=4,
        max_length=255,
    )
    legal_basis: str = Field(default="CONSENTIMENTO_TITULAR", max_length=80)
    clear_opt_out_by_titular: bool = Field(default=False)


class OptOutInput(BaseModel):
    reason: str = Field(default="Solicitação expressa do titular", min_length=2, max_length=255)
    source: str = Field(default="OPERATOR_OPT_OUT", max_length=120)


class TemplateCreateInput(BaseModel):
    name: str = Field(..., min_length=3, max_length=160)
    objective: str = Field(..., min_length=4, max_length=255)
    category_key: str = Field(default="PRESENTATION", max_length=60)
    body_text: str = Field(..., min_length=10, max_length=2000)


class TemplateUpdateInput(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=160)
    objective: str | None = Field(default=None, min_length=4, max_length=255)
    body_text: str | None = Field(default=None, min_length=10, max_length=2000)
    is_active: bool | None = Field(default=None)


class TemplatePreviewInput(BaseModel):
    lead_id: int | None = Field(default=None)
    nome_empresa: str = Field(default="Empresa Exemplo Ltda", max_length=120)
    categoria: str = Field(default="Oficinas mecânicas", max_length=120)
    cidade: str = Field(default="Bauru", max_length=120)
    nome_operador: str = Field(default="Consultor Union", max_length=120)


class InteractionInput(BaseModel):
    channel: str = Field(default="WHATSAPP_MANUAL_LINK", pattern=r"^(WHATSAPP_OFFICIAL|WHATSAPP_EVOLUTION|WHATSAPP_MANUAL_LINK|PHONE_CALL|EMAIL|INTERNAL_NOTE)$")
    interaction_type: str = Field(default="OUTBOUND_CONTACT", min_length=2, max_length=60)
    template_id: int | None = Field(default=None)
    custom_message: str = Field(default="", max_length=4096)
    operator_name: str = Field(default="", max_length=120)
    idempotency_key: str = Field(default="", max_length=120)
    confirm_send: bool = Field(default=True)
    send_now: bool = Field(default=False)


class ManualConfirmInput(BaseModel):
    note: str = Field(default="", max_length=300)


def _serialize_config(cfg) -> dict[str, Any]:
    try:
        days = json.loads(cfg.business_days_json or "[0,1,2,3,4]")
    except Exception:
        days = [0, 1, 2, 3, 4]
    return {
        "tenant_id": cfg.tenant_id,
        "default_city": cfg.default_city,
        "default_state": cfg.default_state,
        "default_country": getattr(cfg, "default_country", "Brasil") or "Brasil",
        "default_radius_km": cfg.default_radius_km,
        "operator_phone_e164": cfg.operator_phone_e164,
        "business_hours_start": cfg.business_hours_start,
        "business_hours_end": cfg.business_hours_end,
        "business_days": days,
        "timezone_name": cfg.timezone_name,
        "daily_message_limit": cfg.daily_message_limit,
        "hourly_message_limit": cfg.hourly_message_limit,
        "global_messaging_paused": bool(cfg.global_messaging_paused),
        "auto_send_enabled": bool(getattr(cfg, "auto_send_enabled", False)),
        "auto_followup_enabled": bool(getattr(cfg, "auto_followup_enabled", False)),
        "auto_followup_daily_limit": int(getattr(cfg, "auto_followup_daily_limit", 10) or 10),
        "auto_followup_delay_hours": int(getattr(cfg, "auto_followup_delay_hours", 24) or 24),
        "retention_days": cfg.retention_days,
        "legal_basis_default": cfg.legal_basis_default,
        "purpose_default": cfg.purpose_default,
        "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
    }


def _serialize_template(tpl: LocalMessageTemplate) -> dict[str, Any]:
    try:
        history = json.loads(tpl.change_history_json or "[]")
    except Exception:
        history = []
    return {
        "id": tpl.id,
        "tenant_id": tpl.tenant_id,
        "name": tpl.name,
        "objective": tpl.objective,
        "category_key": tpl.category_key,
        "body_text": tpl.body_text,
        "allowed_variables": list(ALLOWED_TEMPLATE_VARIABLES),
        "approved_by_operator": bool(tpl.approved_by_operator),
        "approved_by_email": tpl.approved_by_email,
        "approved_at": tpl.approved_at.isoformat() if tpl.approved_at else None,
        "version": tpl.version,
        "change_history": history,
        "is_active": bool(tpl.is_active),
        "updated_at": tpl.updated_at.isoformat() if tpl.updated_at else None,
    }


# ------------------------------------------------------------------------------
# Public Meta WhatsApp Webhook Endpoints (Signature-Protected)
# ------------------------------------------------------------------------------

@whatsapp_webhook_router.get("")
def whatsapp_webhook_verify(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
    db: Session = Depends(get_db),
):
    challenge = verify_whatsapp_webhook_challenge(
        db,
        mode=hub_mode,
        verify_token=hub_verify_token,
        challenge=hub_challenge,
    )
    if challenge is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token de verificação WhatsApp inválido.")
    return PlainTextResponse(content=challenge, status_code=200)


@whatsapp_webhook_router.post("")
async def whatsapp_webhook_receive(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    sig = request.headers.get("x-hub-signature-256", "")
    try:
        return process_whatsapp_webhook_payload(db, raw_body=raw_body, signature_header=sig)
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))


@evolution_webhook_router.post("/{tenant_id}")
async def evolution_webhook_receive(
    tenant_id: int,
    request: Request,
    token: str = Query(default=""),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except Exception:
        raise HTTPException(status_code=400, detail="Payload JSON inválido no webhook Evolution.")
    tok = token or request.headers.get("x-ugos-evo-token", "")
    try:
        return process_evolution_webhook_payload(db, tenant_id=tenant_id, token_provided=tok, payload=payload)
    except PermissionError as pe:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(pe))


# ------------------------------------------------------------------------------
# Static & Operational Collection Endpoints (declared BEFORE /{lead_id})
# ------------------------------------------------------------------------------

@local_leads_router.get("")
def list_local_leads(
    city: str = Query(default=""),
    state: str = Query(default=""),
    category: str = Query(default=""),
    source_name: str = Query(default=""),
    status_filter: str = Query(default="", alias="status"),
    whatsapp_status: str = Query(default=""),
    phone_valid: bool | None = Query(default=None),
    has_phone: bool | None = Query(default=None),
    has_website: bool | None = Query(default=None),
    has_email: bool | None = Query(default=None),
    duplicate_status: str = Query(default=""),
    min_score: int = Query(default=0, ge=0, le=100),
    search: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    q = db.query(LocalLead).filter(LocalLead.tenant_id == tid)
    if city.strip():
        q = q.filter(LocalLead.city.ilike(f"%{city.strip()}%"))
    if state.strip():
        q = q.filter(LocalLead.state.ilike(f"%{state.strip()}%"))
    if category.strip():
        q = q.filter(LocalLead.category.ilike(f"%{category.strip()}%"))
    if source_name.strip():
        q = q.filter(LocalLead.source_name.ilike(f"%{source_name.strip()}%"))
    if status_filter.strip():
        q = q.filter(LocalLead.status == status_filter.strip().upper())
    if whatsapp_status.strip():
        q = q.filter(LocalLead.whatsapp_status == whatsapp_status.strip().upper())
    if phone_valid is not None:
        q = q.filter(LocalLead.phone_valid == phone_valid)
    if has_phone is True:
        q = q.filter((LocalLead.phone_original != "") | (LocalLead.phone_valid == True))
    elif has_phone is False:
        q = q.filter((LocalLead.phone_original == "") & (LocalLead.phone_valid == False))
    if has_website is True:
        q = q.filter(LocalLead.website != "")
    elif has_website is False:
        q = q.filter((LocalLead.website == "") | (LocalLead.website.is_(None)))
    if has_email is True:
        q = q.filter(LocalLead.email != "")
    if duplicate_status.strip():
        q = q.filter(LocalLead.duplicate_status == duplicate_status.strip().upper())
    if min_score > 0:
        q = q.filter(LocalLead.qualification_score >= min_score)
    if search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            (LocalLead.business_name.ilike(term))
            | (LocalLead.phone_original.ilike(term))
            | (LocalLead.phone_e164.ilike(term))
            | (LocalLead.email.ilike(term))
            | (LocalLead.address.ilike(term))
        )
    total = q.count()
    items = (
        q.order_by(LocalLead.qualification_score.desc(), LocalLead.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [serialize_lead(item) for item in items],
    }


@local_leads_router.post("/search", dependencies=[Depends(enforce_rate_limit)])
def search_local_leads(
    payload: LocalSearchInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return run_local_discovery_search(
            db,
            tenant_id=tid,
            actor=user.email,
            query_text=payload.query_text,
            city=payload.city,
            state=payload.state,
            country=payload.country,
            category=payload.category,
            subcategory=payload.subcategory,
            radius_km=payload.radius_km,
            max_results=payload.max_results,
            sources=payload.sources,
            seed_urls=payload.seed_urls,
            directory_url=payload.directory_url,
            schedule_cron=payload.schedule_cron,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))


@local_leads_router.get("/searches")
def list_local_searches(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    rows = (
        db.query(LocalProspectingSearch)
        .filter(LocalProspectingSearch.tenant_id == tid)
        .order_by(LocalProspectingSearch.id.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "query_text": getattr(r, "query_text", "") or "",
                "city": r.city,
                "state": r.state,
                "country": getattr(r, "country", "Brasil") or "Brasil",
                "category": r.category,
                "subcategory": r.subcategory,
                "radius_km": r.radius_km,
                "max_results": r.max_results,
                "sources": json.loads(r.sources_json or '["openstreetmap"]'),
                "status": r.status,
                "schedule_cron": r.schedule_cron,
                "found_count": r.found_count,
                "new_count": r.new_count,
                "duplicate_count": r.duplicate_count,
                "possible_duplicate_count": getattr(r, "possible_duplicate_count", 0) or 0,
                "incomplete_count": getattr(r, "incomplete_count", 0) or 0,
                "valid_phone_count": r.valid_phone_count,
                "email_found_count": getattr(r, "email_found_count", 0) or 0,
                "execution_time_ms": getattr(r, "execution_time_ms", 0.0) or 0.0,
                "source_summary": json.loads(getattr(r, "source_summary_json", "{}") or "{}"),
                "error_message": r.error_message,
                "last_run_at": r.last_run_at.isoformat() if r.last_run_at else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@local_leads_router.post("/searches/{search_id}/pause")
def pause_local_search(
    search_id: int,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    row = (
        db.query(LocalProspectingSearch)
        .filter(LocalProspectingSearch.id == search_id, LocalProspectingSearch.tenant_id == tid)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Pesquisa não encontrada.")
    row.status = "PAUSED"
    db.commit()
    return {"id": row.id, "status": row.status}


@local_leads_router.post("/searches/{search_id}/resume")
def resume_local_search(
    search_id: int,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    row = (
        db.query(LocalProspectingSearch)
        .filter(LocalProspectingSearch.id == search_id, LocalProspectingSearch.tenant_id == tid)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Pesquisa não encontrada.")
    row.status = "ACTIVE"
    db.commit()
    return {"id": row.id, "status": row.status}


@local_leads_router.get("/metrics")
def local_leads_metrics(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    get_or_create_local_config(db, tid)
    ensure_default_message_templates(db, tid)
    return get_local_leads_metrics(db, tid)


@local_leads_router.get("/connectors")
def local_leads_connectors(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    metrics = get_local_leads_metrics(db, tid)
    return {
        "connectors": metrics["connectors"],
        "whatsapp_status": metrics["whatsapp_status"],
        "google_places": get_google_places_governance_status(db, tid),
        "supported_categories": sorted(CATEGORY_TO_OSM_SPEC.keys()),
        "compliance_policy": {
            "blocks_google_maps_scraping": True,
            "blocks_unofficial_whatsapp_api": False,
            "evolution_api_qr_mode": True,
            "requires_explicit_risk_acknowledgement_for_evolution": True,
            "respects_robots_txt": True,
            "blocks_captcha_or_antispam_evasion": True,
            "requires_explicit_billing_auth_for_google_places": True,
        },
    }


@local_leads_router.get("/google-places/status")
def google_places_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    return get_google_places_governance_status(db, tid)


@local_leads_router.post("/google-places/configure")
def google_places_configure(
    payload: GooglePlacesConfigureInput,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    res = configure_google_places(
        db,
        tenant_id=tid,
        api_key=payload.api_key,
        billing_authorized=payload.billing_authorized,
        enabled=payload.enabled,
        include_contact_fields=payload.include_contact_fields,
        max_calls_per_day=payload.max_calls_per_day,
        actor=user.email,
    )
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="GOOGLE_PLACES_CONFIGURED",
        resource_type="integration",
        resource_id="google_places",
        details={"state": res.get("state_code"), "billing_authorized": res.get("billing_authorized")},
    )
    return res


@local_leads_router.post("/google-places/test")
def google_places_test(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    return test_google_places_connection(db, tenant_id=tid)


@local_leads_router.post("/google-places/disconnect")
def google_places_disconnect(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    return disconnect_google_places(db, tenant_id=tid)


@local_leads_router.get("/whatsapp/status")
def whatsapp_hub_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    ensure_default_message_templates(db, tid)
    get_or_create_local_config(db, tid)
    return get_whatsapp_hub_overview(db, tid)


@local_leads_router.post("/whatsapp/configure")
def whatsapp_hub_configure(
    payload: WhatsAppConfigureInput,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    provider = OfficialMetaWhatsAppProvider(db, tid)
    res = provider.configure(
        phone_number_id=payload.phone_number_id,
        waba_id=payload.waba_id,
        access_token=payload.access_token,
        app_secret=payload.app_secret,
        verify_token=payload.verify_token,
        actor=user.email,
    )
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="WHATSAPP_CLOUD_CONFIGURED",
        resource_type="integration",
        resource_id="whatsapp_business",
        details={"ok": res.get("ok"), "state": (res.get("status") or {}).get("connection_state")},
    )
    return res


@local_leads_router.post("/whatsapp/test")
def whatsapp_hub_test(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    provider = OfficialMetaWhatsAppProvider(db, tid)
    return provider.validate_connection()


@local_leads_router.post("/whatsapp/disconnect")
def whatsapp_hub_disconnect(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    provider = OfficialMetaWhatsAppProvider(db, tid)
    return provider.disconnect()


@local_leads_router.get("/whatsapp/evolution/status")
def whatsapp_evolution_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    evo = EvolutionWhatsAppProvider(db, tid)
    return evo.refresh_connection_state()


@local_leads_router.post("/whatsapp/evolution/connect", dependencies=[Depends(enforce_rate_limit)])
def whatsapp_evolution_connect(
    payload: EvolutionConnectInput,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    evo = EvolutionWhatsAppProvider(db, tid)
    try:
        res = evo.connect_or_generate_qr(
            instance_name=payload.instance_name,
            api_url=payload.api_url,
            api_key=payload.api_key,
            risk_acknowledged=payload.risk_acknowledged,
            actor=user.email,
        )
        record_audit_log(
            db,
            tenant_id=tid,
            user_id=user.id,
            actor=user.email,
            action="WHATSAPP_EVOLUTION_CONNECT_REQUESTED",
            resource_type="integration",
            resource_id="whatsapp_evolution",
            details={"ok": res.get("ok"), "state": res.get("state"), "instance": res.get("instance_name")},
        )
        return res
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.post("/whatsapp/evolution/disconnect")
def whatsapp_evolution_disconnect(
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    evo = EvolutionWhatsAppProvider(db, tid)
    return evo.disconnect_and_logout(actor=user.email)


@local_leads_router.post("/whatsapp/evolution/test-send", dependencies=[Depends(enforce_rate_limit)])
def whatsapp_evolution_test_send(
    payload: WhatsAppTestSendInput,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    if not payload.authorized_test_recipient:
        raise HTTPException(status_code=400, detail="Confirme que o destinatário de teste está autorizado.")
    evo = EvolutionWhatsAppProvider(db, tid)
    if not evo.is_connected_and_operational():
        raise HTTPException(
            status_code=400,
            detail="WhatsApp Evolution não está conectado via QR Code. Escaneie o QR Code primeiro.",
        )
    norm = normalize_phone(payload.to_phone, payload.country or "Brasil")
    if not norm.get("phone_valid") or not norm.get("phone_e164"):
        raise HTTPException(status_code=400, detail=norm.get("validation_reason") or "Telefone de teste inválido.")
    e164 = str(norm["phone_e164"])
    sup = (
        db.query(LocalLeadSuppression)
        .filter(LocalLeadSuppression.tenant_id == tid, LocalLeadSuppression.phone_e164 == e164)
        .first()
    )
    if sup:
        raise HTTPException(status_code=403, detail="Número bloqueado em lista de supressão / opt-out.")
    send_res = evo.send_message(to_e164=e164, text=payload.message)
    if not send_res.get("ok"):
        raise HTTPException(status_code=502, detail=send_res.get("error") or "Evolution API recusou o envio de teste.")
    return {
        "ok": True,
        "status": "SENT",
        "delivery_status": "ACCEPTED_BY_PROVIDER",
        "to_e164": e164,
        "external_message_id": send_res.get("message_reference"),
        "message": f"Mensagem de teste enviada via Evolution API (ID: {send_res.get('message_reference')}).",
    }


@local_leads_router.get("/whatsapp/contacts")
def whatsapp_unified_contacts(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    return {"items": list_whatsapp_contacts(db, tid)}


@local_leads_router.post("/whatsapp/contacts/manual")
def whatsapp_add_manual_contact(
    payload: ManualWhatsAppContactInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        lead = create_or_update_manual_whatsapp_contact(
            db,
            tenant_id=tid,
            business_name=payload.business_name,
            phone=payload.phone,
            country=payload.country,
            city=payload.city,
            state=payload.state,
            grant_consent=payload.grant_consent,
            consent_source=payload.consent_source,
            consent_evidence=payload.consent_evidence,
            consent_purpose=payload.consent_purpose,
            actor=user.email,
        )
        return {"ok": True, "lead": lead}
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.post("/whatsapp/crm/{crm_lead_id}/prepare")
def whatsapp_prepare_from_crm_lead(
    crm_lead_id: int,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        lead = prepare_whatsapp_contact_from_crm(db, tenant_id=tid, crm_lead_id=crm_lead_id, actor=user.email)
        return {"ok": True, "lead": lead}
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@local_leads_router.post("/whatsapp/validate-link")
def whatsapp_validate_manual_link(
    payload: WhatsAppValidateLinkInput,
    user: User = Depends(get_current_user),
):
    return OfficialMetaWhatsAppProvider.build_validated_link_payload(
        payload.phone,
        payload.text,
        default_region=payload.country or "BR",
        require_message=True,
    )


@local_leads_router.post("/whatsapp/test-send", dependencies=[Depends(enforce_rate_limit)])
def whatsapp_authorized_test_send(
    payload: WhatsAppTestSendInput,
    user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    if not payload.authorized_test_recipient:
        raise HTTPException(
            status_code=400,
            detail="Confirme expressamente que o destinatário de teste está autorizado para receber a mensagem.",
        )
    provider = OfficialMetaWhatsAppProvider(db, tid)
    if not provider.is_connected_and_operational():
        raise HTTPException(
            status_code=400,
            detail="API oficial da Meta não conectada/validada neste workspace. Use o Modo Assistido ou valide suas credenciais primeiro.",
        )
    norm = normalize_phone(payload.to_phone, payload.country or "Brasil")
    if not norm.get("phone_valid") or not norm.get("phone_e164"):
        raise HTTPException(status_code=400, detail=norm.get("validation_reason") or "Telefone de teste inválido.")
    e164 = str(norm["phone_e164"])
    sup = (
        db.query(LocalLeadSuppression)
        .filter(LocalLeadSuppression.tenant_id == tid, LocalLeadSuppression.phone_e164 == e164)
        .first()
    )
    if sup:
        raise HTTPException(status_code=403, detail="Número bloqueado em lista de supressão / opt-out.")
    send_res = provider.send_message(to_e164=e164, text=payload.message)
    if not send_res.get("ok"):
        raise HTTPException(status_code=502, detail=send_res.get("error") or "Meta API recusou o envio de teste.")
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="WHATSAPP_OFFICIAL_TEST_SENT",
        resource_type="integration",
        resource_id="whatsapp_business",
        details={"to_e164": e164, "message_reference": send_res.get("message_reference")},
    )
    return {
        "ok": True,
        "status": "SENT",
        "delivery_status": "ACCEPTED_BY_PROVIDER",
        "to_e164": e164,
        "external_message_id": send_res.get("message_reference"),
        "message": f"Teste oficial aceito pela Meta (ID: {send_res.get('message_reference')}).",
    }


@local_leads_router.post("/interactions/{interaction_id}/mark-opened")
def whatsapp_mark_manual_opened(
    interaction_id: int,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return mark_manual_whatsapp_opened(
            db,
            tenant_id=tid,
            interaction_id=interaction_id,
            actor=user.email,
        )
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.post("/interactions/{interaction_id}/confirm-manual-sent")
def whatsapp_confirm_manual_sent(
    interaction_id: int,
    payload: ManualConfirmInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return confirm_manual_whatsapp_sent(
            db,
            tenant_id=tid,
            interaction_id=interaction_id,
            actor=user.email,
            note=payload.note,
        )
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.post("/promote-batch")
def promote_leads_batch(
    payload: PromoteBatchInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    return promote_local_leads_batch_to_crm(
        db,
        tenant_id=tid,
        lead_ids=payload.lead_ids,
        actor=user.email,
        assigned_to_email=payload.assigned_to_email,
        pipeline_stage=payload.pipeline_stage,
        classification=payload.classification,
    )


@local_leads_router.get("/config")
def get_local_config(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    cfg = get_or_create_local_config(db, tid)
    return _serialize_config(cfg)


@local_leads_router.put("/config")
def update_local_config(
    payload: LocalConfigInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    cfg = get_or_create_local_config(db, tid)
    op_e164 = ""
    if payload.operator_phone.strip():
        p = normalize_phone(payload.operator_phone.strip(), payload.default_country or "BR")
        if not p["phone_valid"] or not p["phone_e164"]:
            raise HTTPException(status_code=400, detail="Telefone do operador inválido.")
        op_e164 = p["phone_e164"]

    valid_days = sorted({d for d in payload.business_days if 0 <= d <= 6}) or [0, 1, 2, 3, 4]
    cfg.default_city = sanitize_text(payload.default_city)[:120]
    cfg.default_state = sanitize_text(payload.default_state)[:40]
    cfg.default_country = sanitize_text(payload.default_country)[:80] or "Brasil"
    cfg.default_radius_km = payload.default_radius_km
    cfg.operator_phone_e164 = op_e164
    cfg.business_hours_start = payload.business_hours_start
    cfg.business_hours_end = payload.business_hours_end
    cfg.business_days_json = json.dumps(valid_days)
    cfg.timezone_name = sanitize_text(payload.timezone_name)[:60] or "America/Sao_Paulo"
    cfg.daily_message_limit = payload.daily_message_limit
    cfg.hourly_message_limit = payload.hourly_message_limit
    cfg.global_messaging_paused = payload.global_messaging_paused
    cfg.auto_send_enabled = bool(payload.auto_send_enabled)
    cfg.auto_followup_enabled = bool(payload.auto_followup_enabled)
    cfg.auto_followup_daily_limit = payload.auto_followup_daily_limit
    cfg.auto_followup_delay_hours = payload.auto_followup_delay_hours
    cfg.retention_days = payload.retention_days
    db.commit()
    db.refresh(cfg)

    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="LOCAL_LEADS_CONFIG_UPDATED",
        resource_type="local_prospecting_config",
        resource_id=str(cfg.id),
    )
    return _serialize_config(cfg)


@local_leads_router.get("/templates")
def list_local_templates(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    templates = ensure_default_message_templates(db, tid)
    return {
        "allowed_variables": list(ALLOWED_TEMPLATE_VARIABLES),
        "items": [_serialize_template(t) for t in sorted(templates, key=lambda x: x.id)],
    }


@local_leads_router.post("/templates")
def create_local_template(
    payload: TemplateCreateInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        validate_and_render_template(payload.body_text, {})
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    from datetime import datetime, timezone

    now_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    tpl = LocalMessageTemplate(
        tenant_id=tid,
        name=sanitize_text(payload.name)[:160],
        objective=sanitize_text(payload.objective)[:255],
        category_key=re.sub(r"[^A-Z0-9_]", "_", payload.category_key.upper())[:60] or "CUSTOM",
        body_text=sanitize_text(payload.body_text)[:2000],
        allowed_variables_json=json.dumps(list(ALLOWED_TEMPLATE_VARIABLES)),
        approved_by_operator=False,
        version=1,
        change_history_json=json.dumps([{"version": 1, "action": "CREATED", "actor": user.email, "at": now_iso}]),
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return _serialize_template(tpl)


@local_leads_router.put("/templates/{template_id}")
def update_local_template(
    template_id: int,
    payload: TemplateUpdateInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tpl = (
        db.query(LocalMessageTemplate)
        .filter(LocalMessageTemplate.id == template_id, LocalMessageTemplate.tenant_id == tid)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="Modelo de mensagem não encontrado.")

    changed = False
    if payload.body_text is not None and payload.body_text != tpl.body_text:
        try:
            validate_and_render_template(payload.body_text, {})
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
        tpl.body_text = sanitize_text(payload.body_text)[:2000]
        tpl.approved_by_operator = False
        tpl.approved_by_email = ""
        tpl.approved_at = None
        changed = True
    if payload.name is not None:
        tpl.name = sanitize_text(payload.name)[:160]
        changed = True
    if payload.objective is not None:
        tpl.objective = sanitize_text(payload.objective)[:255]
        changed = True
    if payload.is_active is not None:
        tpl.is_active = payload.is_active

    if changed:
        from datetime import datetime, timezone

        tpl.version = int(tpl.version or 1) + 1
        try:
            hist = json.loads(tpl.change_history_json or "[]")
        except Exception:
            hist = []
        hist.append(
            {
                "version": tpl.version,
                "action": "EDITED",
                "actor": user.email,
                "at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
            }
        )
        tpl.change_history_json = json.dumps(hist[-25:])

    db.commit()
    db.refresh(tpl)
    return _serialize_template(tpl)


@local_leads_router.post("/templates/{template_id}/approve")
def approve_local_template(
    template_id: int,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tpl = (
        db.query(LocalMessageTemplate)
        .filter(LocalMessageTemplate.id == template_id, LocalMessageTemplate.tenant_id == tid)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="Modelo de mensagem não encontrado.")
    try:
        validate_and_render_template(tpl.body_text, {})
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    tpl.approved_by_operator = True
    tpl.approved_by_email = user.email
    tpl.approved_at = now
    try:
        hist = json.loads(tpl.change_history_json or "[]")
    except Exception:
        hist = []
    hist.append({"version": tpl.version, "action": "APPROVED", "actor": user.email, "at": now.isoformat()})
    tpl.change_history_json = json.dumps(hist[-25:])
    db.commit()
    db.refresh(tpl)
    record_audit_log(
        db,
        tenant_id=tid,
        user_id=user.id,
        actor=user.email,
        action="LOCAL_TEMPLATE_APPROVED",
        resource_type="local_message_template",
        resource_id=str(tpl.id),
        details={"version": tpl.version},
    )
    return _serialize_template(tpl)


@local_leads_router.post("/templates/{template_id}/preview")
def preview_local_template(
    template_id: int,
    payload: TemplatePreviewInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    tpl = (
        db.query(LocalMessageTemplate)
        .filter(LocalMessageTemplate.id == template_id, LocalMessageTemplate.tenant_id == tid)
        .first()
    )
    if not tpl:
        raise HTTPException(status_code=404, detail="Modelo não encontrado.")

    ctx = {
        "nome_empresa": payload.nome_empresa,
        "categoria": payload.categoria,
        "cidade": payload.cidade,
        "nome_operador": payload.nome_operador or user.full_name or user.email.split("@")[0],
    }
    if payload.lead_id:
        lead = db.query(LocalLead).filter(LocalLead.id == payload.lead_id, LocalLead.tenant_id == tid).first()
        if lead:
            ctx["nome_empresa"] = lead.business_name
            ctx["categoria"] = lead.category
            ctx["cidade"] = lead.city

    rendered, used_vars = validate_and_render_template(tpl.body_text, ctx)
    return {"rendered_text": rendered, "used_variables": used_vars}


@local_leads_router.get("/queue")
def list_communication_queue(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    rows = (
        db.query(LocalCommunicationQueue)
        .filter(LocalCommunicationQueue.tenant_id == tid)
        .order_by(LocalCommunicationQueue.id.desc())
        .limit(100)
        .all()
    )
    lead_ids = [r.lead_id for r in rows]
    leads_map = {}
    if lead_ids:
        for ld in db.query(LocalLead).filter(LocalLead.tenant_id == tid, LocalLead.id.in_(lead_ids)).all():
            leads_map[ld.id] = ld.business_name
    return {
        "items": [
            {
                "id": q.id,
                "lead_id": q.lead_id,
                "business_name": leads_map.get(q.lead_id, f"Lead #{q.lead_id}"),
                "template_id": q.template_id,
                "channel": q.channel,
                "rendered_message": q.rendered_message,
                "status": q.status,
                "attempts": q.attempts,
                "scheduled_for": q.scheduled_for.isoformat() if q.scheduled_for else None,
                "last_error": q.last_error,
                "created_at": q.created_at.isoformat() if q.created_at else None,
            }
            for q in rows
        ]
    }


@local_leads_router.post("/queue/process")
def trigger_queue_process(
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    return process_communication_queue(db, tenant_id=tid, actor=user.email)


@local_leads_router.post("/queue/{queue_id}/cancel")
def cancel_queue_item(
    queue_id: int,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    item = (
        db.query(LocalCommunicationQueue)
        .filter(LocalCommunicationQueue.id == queue_id, LocalCommunicationQueue.tenant_id == tid)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Item da fila não encontrado.")
    item.status = "CANCELLED"
    item.last_error = f"Cancelado manualmente por {user.email}"
    db.commit()
    return {"id": item.id, "status": item.status}


@local_leads_router.get("/suppression")
def list_suppression_entries(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    rows = (
        db.query(LocalLeadSuppression)
        .filter(LocalLeadSuppression.tenant_id == tid)
        .order_by(LocalLeadSuppression.id.desc())
        .limit(100)
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "phone_e164": r.phone_e164,
                "reason": r.reason,
                "source": r.source,
                "created_by": r.created_by,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@local_leads_router.get("/routines")
def get_local_routines(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    return {"items": get_local_leads_routines_status(db, tenant_id=tid)}


@local_leads_router.post("/routines/{routine_key}/run")
def run_local_routine_now(
    routine_key: str,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        res = run_local_leads_routine(db, routine_key, tenant_id=tid)
        record_audit_log(
            db,
            tenant_id=tid,
            user_id=user.id,
            actor=user.email,
            action="LOCAL_LEADS_ROUTINE_TRIGGERED",
            resource_type="local_scheduler_run",
            resource_id=str(res.get("id") or ""),
            details={"routine_key": routine_key, "status": res.get("status")},
        )
        return res
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.get("/export", dependencies=[Depends(enforce_rate_limit)])
def export_local_leads(
    city: str = Query(default=""),
    category: str = Query(default=""),
    status_filter: str = Query(default="", alias="status"),
    include_opt_out: bool = Query(default=False),
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    csv_body, _count = export_local_leads_csv(
        db,
        tenant_id=tid,
        actor=user.email,
        city=city,
        category=category,
        status=status_filter,
        include_opt_out=include_opt_out,
    )
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="union_local_leads.csv"'},
    )


# ------------------------------------------------------------------------------
# Lead-Scoped Endpoints (declared AFTER all static subpaths)
# ------------------------------------------------------------------------------

@local_leads_router.get("/{lead_id}")
def get_local_lead_detail(
    lead_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tid).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead local não encontrado.")
    consents = (
        db.query(LocalLeadConsent)
        .filter(LocalLeadConsent.tenant_id == tid, LocalLeadConsent.lead_id == lead.id)
        .order_by(LocalLeadConsent.id.desc())
        .all()
    )
    interactions = (
        db.query(LocalLeadInteraction)
        .filter(LocalLeadInteraction.tenant_id == tid, LocalLeadInteraction.lead_id == lead.id)
        .order_by(LocalLeadInteraction.id.desc())
        .all()
    )
    return serialize_lead(lead, consents=consents, interactions=interactions)


@local_leads_router.patch("/{lead_id}")
def patch_local_lead(
    lead_id: int,
    payload: LocalLeadPatchInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tid).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead local não encontrado.")

    if payload.status is not None:
        st = payload.status.strip().upper()
        if st not in VALID_PIPELINE_STATUSES:
            raise HTTPException(status_code=400, detail=f"Status inválido: {st}")
        if st == "OPT_OUT":
            return serialize_lead(
                record_lead_opt_out(db, tenant_id=tid, lead_id=lead.id, reason="Alteração de pipeline para OPT_OUT", actor=user.email)
            )
        if st in ("AUTHORIZED", "CONTACTED") and lead.whatsapp_status != "CONSENT_RECORDED":
            raise HTTPException(
                status_code=400,
                detail="Registre consentimento verificável antes de avançar o lead para AUTHORIZED/CONTACTED.",
            )
        lead.status = st

    if payload.notes is not None:
        lead.notes = sanitize_text(payload.notes)[:2000]
    if payload.assigned_to_email is not None:
        lead.assigned_to_email = sanitize_text(payload.assigned_to_email)[:255]

    db.commit()
    db.refresh(lead)
    return serialize_lead(lead)


@local_leads_router.post("/{lead_id}/enrich")
def enrich_local_lead(
    lead_id: int,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return enrich_local_lead_from_website(db, tenant_id=tid, lead_id=lead_id, actor=user.email)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.post("/{lead_id}/resolve-duplicate")
def resolve_local_lead_duplicate(
    lead_id: int,
    payload: ResolveDuplicateInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return resolve_possible_duplicate(db, tenant_id=tid, lead_id=lead_id, action=payload.action, actor=user.email)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.post("/{lead_id}/consent")
def record_local_lead_consent(
    lead_id: int,
    payload: ConsentRecordInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        c = record_lead_consent(
            db,
            tenant_id=tid,
            lead_id=lead_id,
            consent_status=payload.consent_status,
            consent_source=payload.consent_source,
            consent_evidence=payload.consent_evidence,
            purpose=payload.purpose,
            legal_basis=payload.legal_basis,
            actor=user.email,
            clear_opt_out_by_titular=payload.clear_opt_out_by_titular,
        )
        lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tid).first()
        return {
            "consent_id": c.id,
            "consent_status": c.consent_status,
            "lead": serialize_lead(lead) if lead else None,
        }
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.post("/{lead_id}/opt-out")
def record_local_lead_opt_out(
    lead_id: int,
    payload: OptOutInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        lead = record_lead_opt_out(
            db,
            tenant_id=tid,
            lead_id=lead_id,
            reason=payload.reason,
            source=payload.source,
            actor=user.email,
        )
        return serialize_lead(lead)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@local_leads_router.post("/{lead_id}/interact", dependencies=[Depends(enforce_rate_limit)])
def interact_with_local_lead(
    lead_id: int,
    payload: InteractionInput,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        res = prepare_or_enqueue_interaction(
            db,
            tenant_id=tid,
            lead_id=lead_id,
            channel=payload.channel,
            interaction_type=payload.interaction_type,
            actor=user.email,
            template_id=payload.template_id,
            custom_message=payload.custom_message,
            operator_name=payload.operator_name or user.full_name or user.email.split("@")[0],
            idempotency_key=payload.idempotency_key,
            confirm_send=payload.confirm_send,
            send_now=payload.send_now,
        )
        if res.get("ok") is False and res.get("status") == "FAILED":
            return JSONResponse(status_code=502, content={"detail": res.get("error") or res.get("message"), **res})
        return res
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@local_leads_router.post("/{lead_id}/promote")
def promote_local_lead(
    lead_id: int,
    payload: PromoteLeadInput | None = None,
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    p = payload or PromoteLeadInput()
    try:
        return promote_local_lead_to_crm(
            db,
            tenant_id=tid,
            lead_id=lead_id,
            actor=user.email,
            assigned_to_email=p.assigned_to_email,
            pipeline_stage=p.pipeline_stage,
            classification=p.classification,
        )
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@local_leads_router.delete("/{lead_id}")
def delete_local_lead(
    lead_id: int,
    reason: str = Query(default="LGPD_ERASURE"),
    user: User = Depends(require_roles("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    tid = get_active_tenant_id(user)
    try:
        return delete_local_lead_lgpd(db, tenant_id=tid, lead_id=lead_id, actor=user.email, reason=reason)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
