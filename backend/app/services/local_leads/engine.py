from __future__ import annotations

import csv
import io
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.security import sanitize_text
from app.models.entities import (
    CRMLead,
    LocalCommunicationQueue,
    LocalLead,
    LocalLeadConsent,
    LocalLeadInteraction,
    LocalLeadSuppression,
    LocalMessageTemplate,
    LocalProspectingConfig,
    LocalProspectingSearch,
    LocalSchedulerRun,
)
from app.services.local_leads.connectors import (
    DirectoryConnector,
    DiscoveredBusiness,
    OpenStreetMapConnector,
    WebsiteConnector,
)
from app.services.local_leads.phone_and_scoring import (
    build_dedupe_fingerprint,
    calculate_local_lead_quality_score,
    normalize_br_phone,
)
from app.services.local_leads.whatsapp_provider import OfficialMetaWhatsAppProvider, WhatsAppProvider
from app.services.plans_and_audit import record_audit_log

ALLOWED_TEMPLATE_VARIABLES = ("nome_empresa", "categoria", "cidade", "nome_operador")

VALID_PIPELINE_STATUSES = (
    "NEW",
    "INCOMPLETE",
    "QUALIFIED",
    "AWAITING_CONSENT",
    "AUTHORIZED",
    "CONTACTED",
    "NEGOTIATING",
    "CONVERTED",
    "NOT_INTERESTED",
    "OPT_OUT",
)

VALID_WHATSAPP_STATES = (
    "UNVERIFIED",
    "SELF_REPORTED",
    "CONSENT_RECORDED",
    "OPT_OUT",
    "BLOCKED",
)

DEFAULT_5_TEMPLATES: list[dict[str, str]] = [
    {
        "category_key": "PRESENTATION",
        "name": "Apresentação Comercial Local",
        "objective": "Apresentação institucional transparente após autorização de contato",
        "body_text": (
            "Olá, equipe da {{nome_empresa}}! Aqui é {{nome_operador}}, da equipe comercial atendendo {{cidade}}. "
            "Atuamos com soluções de gestão e captação para profissionais de {{categoria}}. "
            "Caso não deseje receber novas mensagens, responda SAIR a qualquer momento."
        ),
    },
    {
        "category_key": "OFFER",
        "name": "Oferta de Serviço Especializado",
        "objective": "Apresentar proposta ou condição comercial mediante interesse prévio",
        "body_text": (
            "Olá {{nome_empresa}}, tudo bem? Sou {{nome_operador}} ({{cidade}}). "
            "Conforme sua solicitação sobre serviços voltados para {{categoria}}, posso enviar os detalhes da condição atual. "
            "Para encerrar este atendimento quando desejar, basta responder SAIR."
        ),
    },
    {
        "category_key": "FIRST_CONTACT",
        "name": "Primeiro Contato Solicitado",
        "objective": "Iniciar conversa individual quando o titular solicitou atendimento",
        "body_text": (
            "Olá {{nome_empresa}}! Sou {{nome_operador}} e estou entrando em contato sobre seu atendimento de {{categoria}} em {{cidade}}, conforme autorizado. "
            "Qual o melhor horário para conversarmos rapidamente? Se preferir não prosseguir, responda SAIR."
        ),
    },
    {
        "category_key": "AUTHORIZED_RETURN",
        "name": "Retorno Autorizado",
        "objective": "Dar continuidade a conversa já autorizada pelo responsável",
        "body_text": (
            "Olá {{nome_empresa}}, aqui é {{nome_operador}} dando retorno ao nosso contato em {{cidade}} para {{categoria}}. "
            "Fico à disposição caso queira avançar. Caso deseje interromper comunicações, responda SAIR."
        ),
    },
    {
        "category_key": "CONFIRMATION",
        "name": "Confirmação de Atendimento",
        "objective": "Confirmar agenda, orçamento ou envio solicitado pelo titular",
        "body_text": (
            "Olá {{nome_empresa}}! {{nome_operador}} por aqui para confirmar o atendimento referente a {{categoria}} em {{cidade}}. "
            "Caso precise cancelar comunicações futuras, responda SAIR."
        ),
    },
]


def _utc_naive_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_or_create_local_config(db: Session, tenant_id: int) -> LocalProspectingConfig:
    cfg = db.query(LocalProspectingConfig).filter(LocalProspectingConfig.tenant_id == tenant_id).first()
    if cfg:
        return cfg
    cfg = LocalProspectingConfig(tenant_id=tenant_id)
    db.add(cfg)
    db.commit()
    db.refresh(cfg)
    return cfg


def ensure_default_message_templates(db: Session, tenant_id: int) -> list[LocalMessageTemplate]:
    existing = db.query(LocalMessageTemplate).filter(LocalMessageTemplate.tenant_id == tenant_id).all()
    if existing:
        return existing
    created: list[LocalMessageTemplate] = []
    for item in DEFAULT_5_TEMPLATES:
        tpl = LocalMessageTemplate(
            tenant_id=tenant_id,
            name=item["name"],
            objective=item["objective"],
            category_key=item["category_key"],
            body_text=item["body_text"],
            allowed_variables_json=json.dumps(list(ALLOWED_TEMPLATE_VARIABLES)),
            approved_by_operator=False,
            version=1,
            change_history_json=json.dumps([{"version": 1, "action": "SEEDED", "at": _utc_naive_now().isoformat()}]),
        )
        db.add(tpl)
        created.append(tpl)
    db.commit()
    return db.query(LocalMessageTemplate).filter(LocalMessageTemplate.tenant_id == tenant_id).all()


def validate_and_render_template(body_text: str, context: dict[str, str]) -> tuple[str, list[str]]:
    found_vars = re.findall(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", body_text or "")
    disallowed = sorted({v for v in found_vars if v not in ALLOWED_TEMPLATE_VARIABLES})
    if disallowed:
        raise ValueError(
            f"Variáveis não autorizadas no modelo: {', '.join(disallowed)}. "
            f"Permitidas: {', '.join(ALLOWED_TEMPLATE_VARIABLES)}."
        )
    rendered = body_text or ""
    for var in ALLOWED_TEMPLATE_VARIABLES:
        val = sanitize_text(str(context.get(var, "") or ""))
        rendered = re.sub(r"\{\{\s*" + var + r"\s*\}\}", val, rendered)
    return rendered.strip(), found_vars


def _serialize_lead(lead: LocalLead, consents: list[LocalLeadConsent] | None = None, interactions: list[LocalLeadInteraction] | None = None) -> dict[str, Any]:
    out = {
        "id": lead.id,
        "tenant_id": lead.tenant_id,
        "business_name": lead.business_name,
        "category": lead.category,
        "subcategory": lead.subcategory,
        "phone_original": lead.phone_original,
        "phone_e164": lead.phone_e164,
        "phone_country": lead.phone_country,
        "phone_type": lead.phone_type,
        "phone_valid": lead.phone_valid,
        "whatsapp_status": lead.whatsapp_status,
        "address": lead.address,
        "city": lead.city,
        "state": lead.state,
        "postal_code": lead.postal_code,
        "website": lead.website,
        "latitude": lead.latitude,
        "longitude": lead.longitude,
        "source_url": lead.source_url,
        "source_name": lead.source_name,
        "discovered_at": lead.discovered_at.isoformat() if lead.discovered_at else None,
        "qualification_score": lead.qualification_score,
        "score_breakdown": json.loads(lead.score_breakdown_json or "{}"),
        "status": lead.status,
        "legal_basis": lead.legal_basis,
        "purpose": lead.purpose,
        "retention_until": lead.retention_until.isoformat() if lead.retention_until else None,
        "data_origin": lead.data_origin,
        "crm_lead_id": lead.crm_lead_id,
        "notes": lead.notes,
        "manual_whatsapp_link": (
            WhatsAppProvider.build_individual_chat_link(lead.phone_e164)
            if lead.phone_e164 and lead.whatsapp_status == "CONSENT_RECORDED"
            else ""
        ),
        "created_at": lead.created_at.isoformat() if lead.created_at else None,
        "updated_at": lead.updated_at.isoformat() if lead.updated_at else None,
    }
    if consents is not None:
        out["consents"] = [
            {
                "id": c.id,
                "consent_status": c.consent_status,
                "consent_source": c.consent_source,
                "consent_timestamp": c.consent_timestamp.isoformat() if c.consent_timestamp else None,
                "consent_evidence": c.consent_evidence,
                "purpose": c.purpose,
                "legal_basis": c.legal_basis,
                "recorded_by": c.recorded_by,
                "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
            }
            for c in consents
        ]
    if interactions is not None:
        out["interactions"] = [
            {
                "id": ix.id,
                "channel": ix.channel,
                "interaction_type": ix.interaction_type,
                "template_id": ix.template_id,
                "message_reference": ix.message_reference,
                "message_preview": ix.message_preview,
                "status": ix.status,
                "error_detail": ix.error_detail,
                "created_by": ix.created_by,
                "created_at": ix.created_at.isoformat() if ix.created_at else None,
            }
            for ix in interactions
        ]
    return out


serialize_lead = _serialize_lead


def _ingest_discovered_business(
    db: Session,
    *,
    tenant_id: int,
    cfg: LocalProspectingConfig,
    biz: DiscoveredBusiness,
    search_job_id: int | None = None,
) -> tuple[LocalLead, bool]:
    """Insere ou deduplica empresa descoberta por (tenant_id, phone_e164) ou fingerprint."""
    phone_info = normalize_br_phone(biz.phone_original, "BR")
    e164 = phone_info["phone_e164"]
    fp = build_dedupe_fingerprint(biz.business_name, biz.city, biz.state)

    existing: LocalLead | None = None
    if e164:
        existing = (
            db.query(LocalLead)
            .filter(LocalLead.tenant_id == tenant_id, LocalLead.phone_e164 == e164)
            .first()
        )
    if not existing and fp:
        existing = (
            db.query(LocalLead)
            .filter(LocalLead.tenant_id == tenant_id, LocalLead.dedupe_fingerprint == fp)
            .first()
        )

    score, breakdown = calculate_local_lead_quality_score(
        business_name=biz.business_name,
        category=biz.category,
        phone_valid=phone_info["phone_valid"],
        address=biz.address,
        city=biz.city,
        website=biz.website,
        source_name=biz.source_name,
        source_url=biz.source_url,
        discovered_at=biz.discovered_at,
    )

    suppressed = (
        db.query(LocalLeadSuppression)
        .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == e164)
        .first()
        if e164
        else None
    )

    if existing:
        # Enriquecer lacunas sem sobrescrever status operacional, consentimento nem histórico
        if not existing.address and biz.address:
            existing.address = sanitize_text(biz.address)[:350]
        if not existing.website and biz.website:
            existing.website = sanitize_text(biz.website)[:500]
        if not existing.postal_code and biz.postal_code:
            existing.postal_code = sanitize_text(biz.postal_code)[:24]
        if not existing.phone_e164 and e164:
            existing.phone_original = phone_info["phone_original"]
            existing.phone_e164 = e164
            existing.phone_country = phone_info["phone_country"]
            existing.phone_type = phone_info["phone_type"]
            existing.phone_valid = phone_info["phone_valid"]
        new_score, new_bd = calculate_local_lead_quality_score(
            business_name=existing.business_name,
            category=existing.category,
            phone_valid=existing.phone_valid,
            address=existing.address,
            city=existing.city,
            website=existing.website,
            source_name=existing.source_name,
            source_url=existing.source_url,
            discovered_at=existing.discovered_at,
        )
        existing.qualification_score = new_score
        existing.score_breakdown_json = json.dumps(new_bd)
        if suppressed:
            existing.whatsapp_status = "OPT_OUT"
            existing.status = "OPT_OUT"
        existing.updated_at = _utc_naive_now()
        return existing, True

    initial_status = "OPT_OUT" if suppressed else ("QUALIFIED" if phone_info["phone_valid"] and score >= 60 else ("INCOMPLETE" if not phone_info["phone_valid"] else "NEW"))
    wa_status = "OPT_OUT" if suppressed else "UNVERIFIED"
    retention_dt = _utc_naive_now() + timedelta(days=max(30, int(cfg.retention_days or 180)))

    lead = LocalLead(
        tenant_id=tenant_id,
        business_name=sanitize_text(biz.business_name)[:220],
        category=sanitize_text(biz.category)[:120],
        subcategory=sanitize_text(biz.subcategory)[:120],
        phone_original=phone_info["phone_original"],
        phone_e164=e164,
        phone_country=phone_info["phone_country"],
        phone_type=phone_info["phone_type"],
        phone_valid=phone_info["phone_valid"],
        whatsapp_status=wa_status,
        address=sanitize_text(biz.address)[:350],
        city=sanitize_text(biz.city)[:120],
        state=sanitize_text(biz.state)[:40],
        postal_code=sanitize_text(biz.postal_code)[:24],
        website=sanitize_text(biz.website)[:500],
        latitude=biz.latitude,
        longitude=biz.longitude,
        source_url=sanitize_text(biz.source_url)[:600],
        source_name=sanitize_text(biz.source_name)[:100],
        discovered_at=(biz.discovered_at.replace(tzinfo=None) if biz.discovered_at and biz.discovered_at.tzinfo else _utc_naive_now()),
        qualification_score=score,
        score_breakdown_json=json.dumps(breakdown),
        status=initial_status,
        legal_basis=cfg.legal_basis_default,
        purpose=cfg.purpose_default,
        retention_until=retention_dt,
        data_origin="REAL_PUBLIC_DISCOVERY",
        dedupe_fingerprint=fp,
        search_job_id=search_job_id,
    )
    db.add(lead)
    db.flush()
    return lead, False


def run_local_discovery_search(
    db: Session,
    *,
    tenant_id: int,
    actor: str,
    city: str,
    state: str = "",
    category: str,
    subcategory: str = "",
    radius_km: float | None = None,
    max_results: int = 20,
    sources: list[str] | None = None,
    seed_urls: list[str] | None = None,
    directory_url: str | None = None,
    schedule_cron: str = "",
    connectors_override: dict[str, Any] | None = None,
    search_id: int | None = None,
) -> dict[str, Any]:
    cfg = get_or_create_local_config(db, tenant_id)
    ensure_default_message_templates(db, tenant_id)

    selected_sources = [s.lower() for s in (sources or ["openstreetmap", "website", "directory"])]
    limit = max(1, min(100, int(max_results or 20)))

    search_job: LocalProspectingSearch | None = None
    if search_id:
        search_job = (
            db.query(LocalProspectingSearch)
            .filter(LocalProspectingSearch.id == search_id, LocalProspectingSearch.tenant_id == tenant_id)
            .first()
        )
    if not search_job:
        search_job = LocalProspectingSearch(
            tenant_id=tenant_id,
            city=sanitize_text(city)[:120],
            state=sanitize_text(state)[:40],
            category=sanitize_text(category)[:120],
            subcategory=sanitize_text(subcategory)[:120],
            radius_km=radius_km,
            max_results=limit,
            sources_json=json.dumps(selected_sources),
            status="ACTIVE",
            schedule_cron=schedule_cron.strip(),
            created_by=actor,
        )
        db.add(search_job)
        db.flush()

    if search_job.status == "PAUSED":
        return {
            "search_id": search_job.id,
            "status": "PAUSED",
            "found_count": 0,
            "new_count": 0,
            "duplicate_count": 0,
            "valid_phone_count": 0,
            "leads": [],
            "connectors": {},
            "message": "Pesquisa está pausada; retome para executar coleta.",
        }

    osm_conn = (connectors_override or {}).get("openstreetmap") or OpenStreetMapConnector(db)
    web_conn = (connectors_override or {}).get("website") or WebsiteConnector(db)
    dir_conn = (connectors_override or {}).get("directory") or DirectoryConnector(db, directory_url=directory_url)

    discovered: list[DiscoveredBusiness] = []
    connector_report: dict[str, Any] = {}
    errors: list[str] = []

    if "openstreetmap" in selected_sources:
        osm_items = osm_conn.discover(
            city=city,
            state=state,
            category=category,
            subcategory=subcategory,
            radius_km=radius_km,
            max_results=limit,
        )
        discovered.extend(osm_items)
        connector_report["openstreetmap"] = {**osm_conn.descriptor(), "items": len(osm_items)}
        if osm_conn.last_error:
            errors.append(f"openstreetmap: {osm_conn.last_error}")

    if "directory" in selected_sources:
        dir_items = dir_conn.discover(
            city=city,
            state=state,
            category=category,
            subcategory=subcategory,
            radius_km=radius_km,
            max_results=max(1, limit - len(discovered)) if discovered else limit,
        )
        discovered.extend(dir_items)
        connector_report["directory"] = {**dir_conn.descriptor(), "items": len(dir_items)}
        if dir_conn.last_error and dir_conn.last_status != "UNCONFIGURED":
            errors.append(f"directory: {dir_conn.last_error}")

    if "website" in selected_sources:
        web_items = web_conn.discover(
            city=city,
            state=state,
            category=category,
            subcategory=subcategory,
            max_results=limit,
            seed_urls=seed_urls,
        )
        discovered.extend(web_items)
        # Enriquecimento ético para empresas encontradas com site mas sem telefone
        enriched = 0
        for item in discovered:
            if not item.phone_original and item.website and enriched < 5:
                try:
                    ext = web_conn.extract_from_url(
                        item.website,
                        default_category=item.category,
                        default_city=item.city,
                        default_state=item.state,
                    )
                    if ext and ext.phone_original:
                        item.phone_original = ext.phone_original
                    if ext and ext.address and not item.address:
                        item.address = ext.address
                    if ext and ext.postal_code and not item.postal_code:
                        item.postal_code = ext.postal_code
                    enriched += 1
                except Exception:
                    pass
        connector_report["website"] = {**web_conn.descriptor(), "items": len(web_items), "enriched": enriched}

    ingested: list[LocalLead] = []
    new_cnt = 0
    dup_cnt = 0
    valid_phone_cnt = 0

    for biz in discovered[:limit]:
        lead, is_dup = _ingest_discovered_business(
            db,
            tenant_id=tenant_id,
            cfg=cfg,
            biz=biz,
            search_job_id=search_job.id,
        )
        if is_dup:
            dup_cnt += 1
        else:
            new_cnt += 1
        if lead.phone_valid:
            valid_phone_cnt += 1
        ingested.append(lead)

    search_job.found_count = len(discovered[:limit])
    search_job.new_count = new_cnt
    search_job.duplicate_count = dup_cnt
    search_job.valid_phone_count = valid_phone_cnt
    search_job.error_message = "; ".join(errors)[:500]
    search_job.last_run_at = _utc_naive_now()
    search_job.status = "ACTIVE" if schedule_cron.strip() else "COMPLETED"
    db.commit()

    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="LOCAL_LEADS_DISCOVERY_RUN",
        resource_type="local_prospecting_search",
        resource_id=str(search_job.id),
        details={"city": city, "category": category, "found": len(ingested), "new": new_cnt, "duplicates": dup_cnt},
    )

    return {
        "search_id": search_job.id,
        "status": search_job.status,
        "found_count": len(ingested),
        "new_count": new_cnt,
        "duplicate_count": dup_cnt,
        "valid_phone_count": valid_phone_cnt,
        "leads": [_serialize_lead(l) for l in ingested],
        "connectors": connector_report,
        "errors": errors,
    }


def record_lead_consent(
    db: Session,
    *,
    tenant_id: int,
    lead_id: int,
    consent_status: str,
    consent_source: str,
    consent_evidence: str,
    purpose: str,
    legal_basis: str = "CONSENTIMENTO_TITULAR",
    actor: str,
    clear_opt_out_by_titular: bool = False,
) -> LocalLeadConsent:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")

    norm_status = consent_status.upper().strip()
    if norm_status not in ("GRANTED", "REVOKED", "PENDING"):
        raise ValueError("Status de consentimento inválido.")

    if lead.phone_e164:
        sup = (
            db.query(LocalLeadSuppression)
            .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == lead.phone_e164)
            .first()
        )
        if sup:
            if norm_status == "GRANTED" and not clear_opt_out_by_titular:
                raise PermissionError("Contato possui opt-out ativo; reativação exige confirmação expressa de novo consentimento pelo titular.")
            if clear_opt_out_by_titular:
                db.delete(sup)

    consent = LocalLeadConsent(
        tenant_id=tenant_id,
        lead_id=lead.id,
        consent_status=norm_status,
        consent_source=sanitize_text(consent_source)[:160],
        consent_timestamp=_utc_naive_now(),
        consent_evidence=sanitize_text(consent_evidence)[:1000],
        purpose=sanitize_text(purpose)[:255],
        legal_basis=sanitize_text(legal_basis)[:80],
        recorded_by=actor,
        revoked_at=_utc_naive_now() if norm_status == "REVOKED" else None,
    )
    db.add(consent)

    if norm_status == "GRANTED":
        lead.whatsapp_status = "CONSENT_RECORDED"
        if lead.status in ("NEW", "INCOMPLETE", "QUALIFIED", "AWAITING_CONSENT", "OPT_OUT"):
            lead.status = "AUTHORIZED"
    elif norm_status == "PENDING":
        lead.whatsapp_status = "SELF_REPORTED" if "titular" in consent_source.lower() else lead.whatsapp_status
        lead.status = "AWAITING_CONSENT"
    else:
        lead.whatsapp_status = "BLOCKED"
        lead.status = "AWAITING_CONSENT"
        db.query(LocalCommunicationQueue).filter(
            LocalCommunicationQueue.tenant_id == tenant_id,
            LocalCommunicationQueue.lead_id == lead.id,
            LocalCommunicationQueue.status == "QUEUED",
        ).update({"status": "CANCELLED", "last_error": "Consentimento revogado"})

    lead.updated_at = _utc_naive_now()
    db.commit()
    db.refresh(consent)
    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action=f"LOCAL_LEAD_CONSENT_{norm_status}",
        resource_type="local_lead",
        resource_id=str(lead.id),
    )
    return consent


def record_lead_opt_out(
    db: Session,
    *,
    tenant_id: int,
    lead_id: int,
    reason: str,
    source: str = "OPERATOR_OPT_OUT",
    actor: str,
) -> LocalLead:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")

    now = _utc_naive_now()
    if lead.phone_e164:
        existing_sup = (
            db.query(LocalLeadSuppression)
            .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == lead.phone_e164)
            .first()
        )
        if not existing_sup:
            db.add(
                LocalLeadSuppression(
                    tenant_id=tenant_id,
                    phone_e164=lead.phone_e164,
                    reason=sanitize_text(reason or "Solicitação de opt-out LGPD")[:255],
                    source=sanitize_text(source)[:120],
                    created_by=actor,
                )
            )

    # Revogar quaisquer consentimentos ativos sem apagar trilha histórica
    active_consents = (
        db.query(LocalLeadConsent)
        .filter(
            LocalLeadConsent.tenant_id == tenant_id,
            LocalLeadConsent.lead_id == lead.id,
            LocalLeadConsent.consent_status == "GRANTED",
            LocalLeadConsent.revoked_at.is_(None),
        )
        .all()
    )
    for c in active_consents:
        c.consent_status = "REVOKED"
        c.revoked_at = now

    db.query(LocalCommunicationQueue).filter(
        LocalCommunicationQueue.tenant_id == tenant_id,
        LocalCommunicationQueue.lead_id == lead.id,
        LocalCommunicationQueue.status.in_(["QUEUED", "PENDING_CONFIGURATION"]),
    ).update({"status": "CANCELLED", "last_error": "Bloqueado por opt-out do destinatário"}, synchronize_session=False)

    lead.whatsapp_status = "OPT_OUT"
    lead.status = "OPT_OUT"
    lead.updated_at = now
    db.commit()
    db.refresh(lead)
    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="LOCAL_LEAD_OPT_OUT",
        resource_type="local_lead",
        resource_id=str(lead.id),
        details={"reason": reason},
    )
    return lead


def is_within_business_hours(cfg: LocalProspectingConfig, ref_utc: datetime | None = None) -> tuple[bool, datetime]:
    now_utc = ref_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    try:
        tz = ZoneInfo(cfg.timezone_name or "America/Sao_Paulo")
    except Exception:
        tz = ZoneInfo("America/Sao_Paulo")
    local_dt = now_utc.astimezone(tz)
    try:
        allowed_days = set(int(d) for d in json.loads(cfg.business_days_json or "[0,1,2,3,4]"))
    except Exception:
        allowed_days = {0, 1, 2, 3, 4}

    sh, sm = [int(x) for x in (cfg.business_hours_start or "08:00").split(":")]
    eh, em = [int(x) for x in (cfg.business_hours_end or "18:00").split(":")]
    start_m = sh * 60 + sm
    end_m = eh * 60 + em
    cur_m = local_dt.hour * 60 + local_dt.minute
    inside = (local_dt.weekday() in allowed_days) and (start_m <= cur_m < end_m)
    if inside:
        return True, now_utc.replace(tzinfo=None)

    # Calcular próximo horário comercial válido
    candidate = local_dt.replace(hour=sh, minute=sm, second=0, microsecond=0)
    if cur_m >= end_m or local_dt.weekday() not in allowed_days:
        candidate = candidate + timedelta(days=1)
    for _ in range(8):
        if candidate.weekday() in allowed_days:
            break
        candidate = candidate + timedelta(days=1)
    return False, candidate.astimezone(timezone.utc).replace(tzinfo=None)


def prepare_or_enqueue_interaction(
    db: Session,
    *,
    tenant_id: int,
    lead_id: int,
    channel: str,
    interaction_type: str,
    actor: str,
    template_id: int | None = None,
    custom_message: str = "",
    operator_name: str = "",
    idempotency_key: str = "",
    provider: WhatsAppProvider | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")

    cfg = get_or_create_local_config(db, tenant_id)
    idem = (idempotency_key or f"{tenant_id}:{lead.id}:{channel}:{uuid.uuid4().hex[:12]}").strip()[:120]

    # Idempotência para evitar reenvio acidental
    existing_q = (
        db.query(LocalCommunicationQueue)
        .filter(LocalCommunicationQueue.tenant_id == tenant_id, LocalCommunicationQueue.idempotency_key == idem)
        .first()
    )
    if existing_q:
        return {
            "idempotent_replay": True,
            "queue_id": existing_q.id,
            "status": existing_q.status,
            "rendered_message": existing_q.rendered_message,
            "manual_whatsapp_link": WhatsAppProvider.build_individual_chat_link(lead.phone_e164, existing_q.rendered_message),
        }

    # Registro manual puro (nota interna / chamada) não dispara mensageria automatizada
    is_messaging = channel in ("WHATSAPP_OFFICIAL", "WHATSAPP_MANUAL_LINK", "EMAIL")
    suppressed = (
        db.query(LocalLeadSuppression)
        .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == lead.phone_e164)
        .first()
        if lead.phone_e164
        else None
    )

    if suppressed or lead.whatsapp_status in ("OPT_OUT", "BLOCKED") or lead.status == "OPT_OUT":
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            status="BLOCKED",
            idempotency_key=idem,
            error_detail="Bloqueado: contato possui opt-out ou supressão ativa.",
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        raise PermissionError("Envio bloqueado: contato em opt-out ou bloqueado para comunicação.")

    active_consent = (
        db.query(LocalLeadConsent)
        .filter(
            LocalLeadConsent.tenant_id == tenant_id,
            LocalLeadConsent.lead_id == lead.id,
            LocalLeadConsent.consent_status == "GRANTED",
            LocalLeadConsent.revoked_at.is_(None),
        )
        .first()
    )

    if is_messaging and (not active_consent or lead.whatsapp_status != "CONSENT_RECORDED"):
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            status="BLOCKED",
            idempotency_key=idem,
            error_detail="Bloqueado: consentimento verificável ausente.",
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        raise PermissionError("Comunicação bloqueada: registre o consentimento verificável do destinatário antes do contato.")

    if is_messaging and not lead.phone_e164:
        raise ValueError("Lead sem telefone normalizado em E.164 válido.")

    rendered_msg = sanitize_text(custom_message or "").strip()
    if template_id is not None:
        tpl = (
            db.query(LocalMessageTemplate)
            .filter(LocalMessageTemplate.id == template_id, LocalMessageTemplate.tenant_id == tenant_id)
            .first()
        )
        if not tpl:
            raise LookupError("Modelo de mensagem não encontrado.")
        if not tpl.approved_by_operator:
            raise PermissionError("Modelo de mensagem exige aprovação prévia do operador antes do uso.")
        rendered_msg, _ = validate_and_render_template(
            tpl.body_text,
            {
                "nome_empresa": lead.business_name,
                "categoria": lead.category,
                "cidade": lead.city,
                "nome_operador": operator_name or actor.split("@")[0],
            },
        )

    if not rendered_msg:
        rendered_msg = f"Olá {lead.business_name}, contato autorizado de {operator_name or actor.split('@')[0]} ({lead.city}). Caso não deseje receber mensagens, responda SAIR."

    if channel in ("INTERNAL_NOTE", "PHONE_CALL"):
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg[:500],
            status="SENT",
            idempotency_key=idem,
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        return {"status": "SENT", "interaction_id": ix.id, "rendered_message": rendered_msg}

    if channel == "WHATSAPP_MANUAL_LINK":
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel="WHATSAPP_MANUAL_LINK",
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg[:500],
            status="PREPARED_MANUAL",
            idempotency_key=idem,
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        return {
            "status": "PREPARED_MANUAL",
            "interaction_id": ix.id,
            "rendered_message": rendered_msg,
            "manual_whatsapp_link": WhatsAppProvider.build_individual_chat_link(lead.phone_e164, rendered_msg),
        }

    # Fluxo WHATSAPP_OFFICIAL
    if cfg.global_messaging_paused:
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg[:500],
            status="BLOCKED",
            idempotency_key=idem,
            error_detail="Mensageria global pausada pelo operador.",
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        raise PermissionError("Fila global de comunicação está pausada nas configurações.")

    wa_provider = provider or OfficialMetaWhatsAppProvider(db, tenant_id)
    if not wa_provider.is_configured():
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg[:500],
            status="PENDING_CONFIGURATION",
            idempotency_key=idem,
            error_detail="Credenciais oficiais WhatsApp Cloud API não configuradas. Use link individual manual.",
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        return {
            "status": "PENDING_CONFIGURATION",
            "auto_send_enabled": False,
            "interaction_id": ix.id,
            "rendered_message": rendered_msg,
            "manual_whatsapp_link": WhatsAppProvider.build_individual_chat_link(lead.phone_e164, rendered_msg),
            "message": "WhatsApp oficial PENDING_CONFIGURATION: envio automático desativado; utilize o link manual ou copie a mensagem.",
        }

    # Checar limites operacionais diários/horários
    now_naive = (now_utc.astimezone(timezone.utc).replace(tzinfo=None) if now_utc else _utc_naive_now())
    day_count = (
        db.query(LocalCommunicationQueue)
        .filter(
            LocalCommunicationQueue.tenant_id == tenant_id,
            LocalCommunicationQueue.status == "SENT",
            LocalCommunicationQueue.updated_at >= now_naive - timedelta(days=1),
        )
        .count()
    )
    if day_count >= max(1, int(cfg.daily_message_limit or 30)):
        raise PermissionError("Limite diário operacional de mensagens atingido.")

    in_hours, sched_time = is_within_business_hours(cfg, now_utc)
    q_item = LocalCommunicationQueue(
        tenant_id=tenant_id,
        lead_id=lead.id,
        template_id=template_id,
        channel=channel,
        rendered_message=rendered_msg,
        status="QUEUED",
        idempotency_key=idem,
        scheduled_for=sched_time,
        next_attempt_at=sched_time,
        created_by=actor,
    )
    db.add(q_item)
    db.add(
        LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg[:500],
            status="QUEUED",
            idempotency_key=idem,
            created_by=actor,
        )
    )
    db.commit()
    db.refresh(q_item)
    return {
        "queue_id": q_item.id,
        "status": "QUEUED",
        "within_business_hours": in_hours,
        "scheduled_for": sched_time.isoformat(),
        "rendered_message": rendered_msg,
        "manual_whatsapp_link": WhatsAppProvider.build_individual_chat_link(lead.phone_e164, rendered_msg),
    }


def process_communication_queue(
    db: Session,
    *,
    tenant_id: int,
    actor: str = "system_queue",
    provider: WhatsAppProvider | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    cfg = get_or_create_local_config(db, tenant_id)
    if cfg.global_messaging_paused:
        return {"processed": 0, "sent": 0, "blocked": 0, "skipped_reason": "GLOBAL_PAUSED"}

    ref_utc = now_utc or datetime.now(timezone.utc)
    in_hours, _ = is_within_business_hours(cfg, ref_utc)
    if not in_hours:
        return {"processed": 0, "sent": 0, "blocked": 0, "skipped_reason": "OUTSIDE_BUSINESS_HOURS"}

    wa_provider = provider or OfficialMetaWhatsAppProvider(db, tenant_id)
    now_naive = ref_utc.astimezone(timezone.utc).replace(tzinfo=None)
    due = (
        db.query(LocalCommunicationQueue)
        .filter(
            LocalCommunicationQueue.tenant_id == tenant_id,
            LocalCommunicationQueue.status == "QUEUED",
        )
        .order_by(LocalCommunicationQueue.id.asc())
        .limit(20)
        .all()
    )

    sent = 0
    blocked = 0
    deferred = 0
    failed = 0

    for item in due:
        if item.next_attempt_at and item.next_attempt_at > now_naive:
            deferred += 1
            continue

        lead = db.query(LocalLead).filter(LocalLead.id == item.lead_id, LocalLead.tenant_id == tenant_id).first()
        sup = (
            db.query(LocalLeadSuppression)
            .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == lead.phone_e164)
            .first()
            if lead and lead.phone_e164
            else None
        )
        consent = (
            db.query(LocalLeadConsent)
            .filter(
                LocalLeadConsent.tenant_id == tenant_id,
                LocalLeadConsent.lead_id == item.lead_id,
                LocalLeadConsent.consent_status == "GRANTED",
                LocalLeadConsent.revoked_at.is_(None),
            )
            .first()
            if lead
            else None
        )

        if not lead or sup or lead.whatsapp_status != "CONSENT_RECORDED" or not consent:
            item.status = "BLOCKED"
            item.last_error = "Opt-out ou revogação detectada antes do envio."
            db.add(
                LocalLeadInteraction(
                    tenant_id=tenant_id,
                    lead_id=item.lead_id,
                    channel=item.channel,
                    interaction_type="QUEUE_SEND_ATTEMPT",
                    template_id=item.template_id,
                    status="BLOCKED",
                    idempotency_key=f"{item.idempotency_key}:blocked",
                    error_detail=item.last_error,
                    created_by=actor,
                )
            )
            blocked += 1
            continue

        if not wa_provider.is_configured():
            item.status = "PENDING_CONFIGURATION"
            item.last_error = "WhatsApp Cloud API não configurado."
            deferred += 1
            continue

        item.attempts += 1
        res = wa_provider.send_message(to_e164=lead.phone_e164 or "", text=item.rendered_message, idempotency_key=item.idempotency_key)
        if res.get("ok"):
            item.status = "SENT"
            item.last_error = ""
            if lead.status in ("NEW", "QUALIFIED", "AUTHORIZED"):
                lead.status = "CONTACTED"
            db.add(
                LocalLeadInteraction(
                    tenant_id=tenant_id,
                    lead_id=lead.id,
                    channel=item.channel,
                    interaction_type="TEMPLATE_SEND",
                    template_id=item.template_id,
                    message_reference=str(res.get("message_reference") or ""),
                    message_preview=item.rendered_message[:500],
                    status="SENT",
                    idempotency_key=f"{item.idempotency_key}:sent",
                    created_by=actor,
                )
            )
            sent += 1
        elif res.get("transient") and item.attempts < item.max_attempts:
            item.status = "QUEUED"
            item.last_error = str(res.get("error") or "")
            item.next_attempt_at = now_naive + timedelta(minutes=5 * item.attempts)
            deferred += 1
        else:
            item.status = "FAILED"
            item.last_error = str(res.get("error") or "")
            db.add(
                LocalLeadInteraction(
                    tenant_id=tenant_id,
                    lead_id=lead.id,
                    channel=item.channel,
                    interaction_type="QUEUE_SEND_ATTEMPT",
                    template_id=item.template_id,
                    status="FAILED",
                    idempotency_key=f"{item.idempotency_key}:fail:{item.attempts}",
                    error_detail=item.last_error,
                    created_by=actor,
                )
            )
            failed += 1

    db.commit()
    return {"processed": len(due), "sent": sent, "blocked": blocked, "deferred": deferred, "failed": failed}


def _csv_safe(val: Any) -> str:
    s = str(val or "")
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


def export_local_leads_csv(
    db: Session,
    *,
    tenant_id: int,
    actor: str,
    city: str = "",
    category: str = "",
    status: str = "",
    include_opt_out: bool = False,
) -> tuple[str, int]:
    q = db.query(LocalLead).filter(LocalLead.tenant_id == tenant_id)
    if city.strip():
        q = q.filter(LocalLead.city.ilike(f"%{city.strip()}%"))
    if category.strip():
        q = q.filter(LocalLead.category.ilike(f"%{category.strip()}%"))
    if status.strip():
        q = q.filter(LocalLead.status == status.strip().upper())
    if not include_opt_out:
        q = q.filter(LocalLead.status != "OPT_OUT")

    rows = q.order_by(LocalLead.qualification_score.desc(), LocalLead.id.desc()).limit(500).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id",
        "business_name",
        "category",
        "phone_e164",
        "whatsapp_status",
        "city",
        "state",
        "address",
        "website",
        "source_name",
        "source_url",
        "qualification_score",
        "status",
        "legal_basis",
        "discovered_at",
    ])
    for r in rows:
        writer.writerow([
            r.id,
            _csv_safe(r.business_name),
            _csv_safe(r.category),
            _csv_safe(r.phone_e164 or ""),
            _csv_safe(r.whatsapp_status),
            _csv_safe(r.city),
            _csv_safe(r.state),
            _csv_safe(r.address),
            _csv_safe(r.website),
            _csv_safe(r.source_name),
            _csv_safe(r.source_url),
            r.qualification_score,
            _csv_safe(r.status),
            _csv_safe(r.legal_basis),
            r.discovered_at.isoformat() if r.discovered_at else "",
        ])

    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="LOCAL_LEADS_CSV_EXPORTED",
        resource_type="local_leads",
        details={"exported_count": len(rows), "city": city, "category": category},
    )
    return buf.getvalue(), len(rows)


def promote_local_lead_to_crm(db: Session, *, tenant_id: int, lead_id: int, actor: str) -> dict[str, Any]:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")
    if lead.crm_lead_id:
        existing_crm = db.query(CRMLead).filter(CRMLead.id == lead.crm_lead_id, CRMLead.tenant_id == tenant_id).first()
        if existing_crm:
            return {"crm_lead_id": existing_crm.id, "already_promoted": True}

    slug_base = re.sub(r"[^a-z0-9]+", ".", (lead.business_name or "empresa").lower()).strip(".")[:40] or "contato"
    synthetic_placeholder_email = f"contato+{lead.id}.{slug_base}@sem-email-informado.local"
    crm_lead = CRMLead(
        tenant_id=tenant_id,
        full_name=lead.business_name,
        email=synthetic_placeholder_email,
        phone=lead.phone_e164 or lead.phone_original,
        company_name=lead.business_name,
        source_channel=f"Local Leads AI ({lead.source_name})",
        lead_score=lead.qualification_score,
        qualification_status="QUALIFIED" if lead.qualification_score >= 60 else "NEW",
        pipeline_stage="NEW_LEAD",
        data_origin="REAL",
        consent_lgpd=(lead.whatsapp_status == "CONSENT_RECORDED"),
        consent_source=f"Local Leads ({lead.whatsapp_status})",
        opt_out=(lead.status == "OPT_OUT"),
        legal_basis=lead.legal_basis,
        purpose_description=lead.purpose,
        notes=f"Origem: {lead.source_url} | Endereço: {lead.address}, {lead.city}-{lead.state}",
    )
    db.add(crm_lead)
    db.flush()
    lead.crm_lead_id = crm_lead.id
    db.commit()
    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="LOCAL_LEAD_PROMOTED_TO_CRM",
        resource_type="local_lead",
        resource_id=str(lead.id),
        details={"crm_lead_id": crm_lead.id},
    )
    return {"crm_lead_id": crm_lead.id, "already_promoted": False}


def get_local_leads_metrics(db: Session, tenant_id: int) -> dict[str, Any]:
    leads = db.query(LocalLead).filter(LocalLead.tenant_id == tenant_id).all()
    searches = (
        db.query(LocalProspectingSearch)
        .filter(LocalProspectingSearch.tenant_id == tenant_id)
        .order_by(LocalProspectingSearch.id.desc())
        .all()
    )
    consents_active = (
        db.query(LocalLeadConsent)
        .filter(
            LocalLeadConsent.tenant_id == tenant_id,
            LocalLeadConsent.consent_status == "GRANTED",
            LocalLeadConsent.revoked_at.is_(None),
        )
        .count()
    )
    suppressed_count = db.query(LocalLeadSuppression).filter(LocalLeadSuppression.tenant_id == tenant_id).count()
    total_found_runs = sum(int(s.found_count or 0) for s in searches)
    total_dup_runs = sum(int(s.duplicate_count or 0) for s in searches)
    dup_rate_pct = round((total_dup_runs / total_found_runs) * 100, 1) if total_found_runs > 0 else 0.0
    last_run = searches[0].last_run_at.isoformat() if searches and searches[0].last_run_at else None

    wa_status = OfficialMetaWhatsAppProvider(db, tenant_id).get_status()
    osm_desc = OpenStreetMapConnector(db).descriptor()
    web_desc = WebsiteConnector(db).descriptor()
    dir_desc = DirectoryConnector(db).descriptor()

    runs = (
        db.query(LocalSchedulerRun)
        .filter(LocalSchedulerRun.tenant_id == tenant_id)
        .order_by(LocalSchedulerRun.id.desc())
        .limit(20)
        .all()
    )

    return {
        "kpis": {
            "total_businesses": len(leads),
            "new_leads": sum(1 for l in leads if l.status == "NEW"),
            "qualified_leads": sum(1 for l in leads if l.status == "QUALIFIED"),
            "valid_phones": sum(1 for l in leads if l.phone_valid),
            "consents_registered": consents_active,
            "authorized_contacts": sum(1 for l in leads if l.whatsapp_status == "CONSENT_RECORDED" and l.status != "OPT_OUT"),
            "conversions": sum(1 for l in leads if l.status == "CONVERTED"),
            "opt_outs_suppressed": suppressed_count,
            "duplication_rate_pct": dup_rate_pct,
            "last_execution_at": last_run,
        },
        "whatsapp_status": wa_status,
        "connectors": [osm_desc, web_desc, dir_desc],
        "recent_scheduler_runs": [
            {
                "id": r.id,
                "routine_key": r.routine_key,
                "status": r.status,
                "duration_ms": r.duration_ms,
                "records_processed": r.records_processed,
                "error_count": r.error_count,
                "retries_used": r.retries_used,
                "summary": r.summary,
                "started_at": r.started_at.isoformat() if r.started_at else None,
            }
            for r in runs[:10]
        ],
    }


def delete_local_lead_lgpd(db: Session, *, tenant_id: int, lead_id: int, actor: str, reason: str = "LGPD_ERASURE") -> dict[str, Any]:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")
    name_ref = lead.business_name
    # Se havia opt-out, manter supressão de telefone E.164 para evitar reabordagem futura acidental
    if lead.status == "OPT_OUT" and lead.phone_e164:
        sup = (
            db.query(LocalLeadSuppression)
            .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == lead.phone_e164)
            .first()
        )
        if not sup:
            db.add(
                LocalLeadSuppression(
                    tenant_id=tenant_id,
                    phone_e164=lead.phone_e164,
                    reason="Retenção mínima de bloqueio opt-out pós-exclusão LGPD",
                    created_by=actor,
                )
            )
    # Limpeza explícita de registros filhos garante compatibilidade tanto em PostgreSQL quanto em SQLite
    db.query(LocalCommunicationQueue).filter(
        LocalCommunicationQueue.tenant_id == tenant_id,
        LocalCommunicationQueue.lead_id == lead.id,
    ).delete(synchronize_session=False)
    db.query(LocalLeadInteraction).filter(
        LocalLeadInteraction.tenant_id == tenant_id,
        LocalLeadInteraction.lead_id == lead.id,
    ).delete(synchronize_session=False)
    db.query(LocalLeadConsent).filter(
        LocalLeadConsent.tenant_id == tenant_id,
        LocalLeadConsent.lead_id == lead.id,
    ).delete(synchronize_session=False)
    db.delete(lead)
    db.commit()
    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="LOCAL_LEAD_LGPD_DELETED",
        resource_type="local_lead",
        resource_id=str(lead_id),
        details={"business_name": name_ref, "reason": reason},
    )
    return {"deleted": True, "lead_id": lead_id}
