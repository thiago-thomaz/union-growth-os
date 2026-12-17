from __future__ import annotations

import csv
import io
import json
import re
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import or_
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
    parse_natural_prospecting_query,
)
from app.services.local_leads.google_places import GooglePlacesConnector
from app.services.local_leads.phone_and_scoring import (
    build_dedupe_fingerprint,
    calculate_local_lead_quality_score,
    evaluate_duplicate_match,
    normalize_domain,
    normalize_phone,
)
from app.services.local_leads.whatsapp_provider import (
    EvolutionWhatsAppProvider,
    OfficialMetaWhatsAppProvider,
    WhatsAppProvider,
)
from app.services.plans_and_audit import record_audit_log

ALLOWED_TEMPLATE_VARIABLES = ("nome_empresa", "categoria", "cidade", "nome_operador")


def _clean_whatsapp_message(value: str | None) -> str:
    """Limpa scripts/caracteres de controle sem truncar nem corromper acentos/emojis/pontuação."""
    if not value:
        return ""
    raw = str(value)
    cleaned = re.sub(r"<script.*?>.*?</script>", "", raw, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"javascript:", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"on\w+\s*=", "", cleaned, flags=re.IGNORECASE)
    cleaned = "".join(ch for ch in cleaned if ch in ("\n", "\r", "\t") or ord(ch) >= 32)
    return cleaned.strip()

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


_local_seed_lock = threading.Lock()


def _utc_naive_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_or_create_local_config(db: Session, tenant_id: int) -> LocalProspectingConfig:
    cfg = db.query(LocalProspectingConfig).filter(LocalProspectingConfig.tenant_id == tenant_id).first()
    if cfg:
        return cfg
    with _local_seed_lock:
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
    with _local_seed_lock:
        existing = db.query(LocalMessageTemplate).filter(LocalMessageTemplate.tenant_id == tenant_id).all()
        if existing:
            return existing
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


def _serialize_lead(
    lead: LocalLead,
    consents: list[LocalLeadConsent] | None = None,
    interactions: list[LocalLeadInteraction] | None = None,
) -> dict[str, Any]:
    pver = getattr(lead, "phone_verification_status", "") or (
        "WHATSAPP_UNVERIFIED" if lead.phone_valid else ("PHONE_FOUND" if lead.phone_original else "PHONE_MISSING")
    )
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
        "phone_valid": bool(lead.phone_valid),
        "phone_verification_status": pver,
        "whatsapp_confirmed": pver == "WHATSAPP_CONFIRMED",
        "whatsapp_status": lead.whatsapp_status,
        "address": lead.address,
        "city": lead.city,
        "state": lead.state,
        "country": getattr(lead, "country", "Brasil") or "Brasil",
        "postal_code": lead.postal_code,
        "website": lead.website,
        "email": getattr(lead, "email", "") or "",
        "domain_normalized": getattr(lead, "domain_normalized", "") or "",
        "google_place_id": getattr(lead, "google_place_id", None),
        "external_source_id": getattr(lead, "external_source_id", "") or "",
        "google_maps_url": getattr(lead, "google_maps_url", "") or "",
        "duplicate_status": getattr(lead, "duplicate_status", "UNIQUE") or "UNIQUE",
        "duplicate_of_lead_id": getattr(lead, "duplicate_of_lead_id", None),
        "duplicate_similarity_score": getattr(lead, "duplicate_similarity_score", 0.0) or 0.0,
        "duplicate_reason": getattr(lead, "duplicate_reason", "") or "",
        "retention_policy_type": getattr(lead, "retention_policy_type", "OPEN_SOURCE_STANDARD") or "OPEN_SOURCE_STANDARD",
        "assigned_to_email": getattr(lead, "assigned_to_email", "") or "",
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
            WhatsAppProvider.build_individual_chat_link(
                lead.phone_e164,
                default_region=getattr(lead, "country", "BR") or "BR",
            )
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
                "direction": getattr(ix, "direction", "OUTBOUND") or "OUTBOUND",
                "template_id": ix.template_id,
                "message_reference": ix.message_reference,
                "external_message_id": getattr(ix, "external_message_id", "") or "",
                "message_preview": ix.message_preview,
                "status": ix.status,
                "delivery_status": getattr(ix, "delivery_status", "PREPARED") or ix.status,
                "provider_accepted_at": ix.provider_accepted_at.isoformat() if getattr(ix, "provider_accepted_at", None) else None,
                "delivered_at": ix.delivered_at.isoformat() if getattr(ix, "delivered_at", None) else None,
                "read_at": ix.read_at.isoformat() if getattr(ix, "read_at", None) else None,
                "failed_at": ix.failed_at.isoformat() if getattr(ix, "failed_at", None) else None,
                "confirmed_by_operator": bool(getattr(ix, "confirmed_by_operator", False)),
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
) -> tuple[LocalLead, bool, bool]:
    """
    Insere ou deduplica empresa descoberta usando Place ID, ID da fonte, domínio empresarial,
    telefone E.164, endereço e similaridade de nome.
    Quando há dúvida semântica/homonímia, NÃO funde cegamente: grava marcado como POSSIBLE_DUPLICATE.
    Retorna: (lead, is_exact_duplicate, is_possible_duplicate)
    """
    country_val = getattr(biz, "country", "Brasil") or "Brasil"
    phone_info = normalize_phone(biz.phone_original, country_val)
    e164 = phone_info["phone_e164"]
    fp = build_dedupe_fingerprint(biz.business_name, biz.city, biz.state)
    domain_norm = normalize_domain(biz.website)
    gp_id = (getattr(biz, "google_place_id", "") or "").strip() or None
    ext_id = (getattr(biz, "external_source_id", "") or "").strip()
    email_clean = sanitize_text(getattr(biz, "email", "") or "")[:255].lower()
    ret_policy = getattr(biz, "retention_policy_type", "OPEN_SOURCE_STANDARD") or "OPEN_SOURCE_STANDARD"

    # Carregar candidatos do mesmo tenant com or_() seguro para SQLAlchemy 2.0
    cand_filters = []
    if e164:
        cand_filters.append(LocalLead.phone_e164 == e164)
    if gp_id:
        cand_filters.append(LocalLead.google_place_id == gp_id)
    if domain_norm:
        cand_filters.append(LocalLead.domain_normalized == domain_norm)
    if fp:
        cand_filters.append(LocalLead.dedupe_fingerprint == fp)
    if biz.city.strip():
        cand_filters.append(LocalLead.city.ilike(f"%{biz.city.strip()}%"))

    cand_q = db.query(LocalLead).filter(LocalLead.tenant_id == tenant_id)
    if cand_filters:
        cand_q = cand_q.filter(or_(*cand_filters))
    existing_candidates = cand_q.limit(200).all()

    match_kind, matched_lead, sim_score, match_reason = evaluate_duplicate_match(
        business_name=biz.business_name,
        city=biz.city,
        state=biz.state,
        address=biz.address,
        phone_e164=e164,
        domain=domain_norm,
        google_place_id=gp_id,
        source_name=biz.source_name,
        external_source_id=ext_id,
        candidates=existing_candidates,
    )

    suppressed = (
        db.query(LocalLeadSuppression)
        .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == e164)
        .first()
        if e164
        else None
    )

    if match_kind == "EXACT" and matched_lead is not None:
        # Enriquecer apenas lacunas ausentes sem sobrescrever origem Google restrita sobre dados abertos nem alterar consentimentos
        if not matched_lead.address and biz.address:
            matched_lead.address = sanitize_text(biz.address)[:350]
        if not matched_lead.website and biz.website:
            matched_lead.website = sanitize_text(biz.website)[:500]
            matched_lead.domain_normalized = domain_norm
        if not matched_lead.email and email_clean:
            matched_lead.email = email_clean
        if not matched_lead.postal_code and biz.postal_code:
            matched_lead.postal_code = sanitize_text(biz.postal_code)[:24]
        if gp_id and not matched_lead.google_place_id:
            matched_lead.google_place_id = gp_id
        if getattr(biz, "google_maps_url", "") and not matched_lead.google_maps_url:
            matched_lead.google_maps_url = sanitize_text(biz.google_maps_url)[:500]
        if not matched_lead.phone_e164 and e164:
            matched_lead.phone_original = phone_info["phone_original"]
            matched_lead.phone_e164 = e164
            matched_lead.phone_country = phone_info["phone_country"]
            matched_lead.phone_type = phone_info["phone_type"]
            matched_lead.phone_valid = phone_info["phone_valid"]
            if matched_lead.phone_verification_status != "WHATSAPP_CONFIRMED":
                matched_lead.phone_verification_status = phone_info["phone_verification_status"]

        new_score, new_bd = calculate_local_lead_quality_score(
            business_name=matched_lead.business_name,
            category=matched_lead.category,
            phone_valid=bool(matched_lead.phone_valid),
            address=matched_lead.address,
            city=matched_lead.city,
            website=matched_lead.website,
            email=matched_lead.email or "",
            source_name=matched_lead.source_name,
            source_url=matched_lead.source_url,
            discovered_at=matched_lead.discovered_at,
        )
        matched_lead.qualification_score = new_score
        matched_lead.score_breakdown_json = json.dumps(new_bd)
        if suppressed:
            matched_lead.whatsapp_status = "OPT_OUT"
            matched_lead.status = "OPT_OUT"
        matched_lead.updated_at = _utc_naive_now()
        return matched_lead, True, False

    score, breakdown = calculate_local_lead_quality_score(
        business_name=biz.business_name,
        category=biz.category,
        phone_valid=phone_info["phone_valid"],
        address=biz.address,
        city=biz.city,
        website=biz.website,
        email=email_clean,
        source_name=biz.source_name,
        source_url=biz.source_url,
        discovered_at=biz.discovered_at,
    )

    initial_status = (
        "OPT_OUT"
        if suppressed
        else ("QUALIFIED" if phone_info["phone_valid"] and score >= 60 else ("INCOMPLETE" if not phone_info["phone_valid"] else "NEW"))
    )
    wa_status = "OPT_OUT" if suppressed else "UNVERIFIED"

    # Termos Google Maps Platform: lat/lng & dados não-ID limitados a 30 dias
    base_days = max(30, int(cfg.retention_days or 180))
    if ret_policy == "GOOGLE_MAPS_PLATFORM_LIMITED":
        retention_days = min(30, base_days)
    else:
        retention_days = base_days
    retention_dt = _utc_naive_now() + timedelta(days=retention_days)

    is_possible_dup = match_kind == "POSSIBLE" and matched_lead is not None
    # Se fingerprint ou phone colidirem com chave unique em possível duplicidade rara, garantimos unicidade sem crash
    if fp and any(getattr(x, "dedupe_fingerprint", None) == fp for x in existing_candidates):
        fp = f"{fp[:140]}|{uuid.uuid4().hex[:8]}"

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
        phone_verification_status=phone_info["phone_verification_status"],
        whatsapp_status=wa_status,
        address=sanitize_text(biz.address)[:350],
        city=sanitize_text(biz.city)[:120],
        state=sanitize_text(biz.state)[:40],
        country=sanitize_text(country_val)[:80],
        postal_code=sanitize_text(biz.postal_code)[:24],
        website=sanitize_text(biz.website)[:500],
        email=email_clean,
        google_place_id=gp_id,
        external_source_id=sanitize_text(ext_id)[:160],
        domain_normalized=domain_norm,
        duplicate_status="POSSIBLE_DUPLICATE" if is_possible_dup else "UNIQUE",
        duplicate_of_lead_id=matched_lead.id if is_possible_dup else None,
        duplicate_similarity_score=sim_score if is_possible_dup else 0.0,
        duplicate_reason=match_reason[:255] if is_possible_dup else "",
        google_maps_url=sanitize_text(getattr(biz, "google_maps_url", "") or "")[:500],
        retention_policy_type=ret_policy,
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
        data_origin=f"GOOGLE_PLACES_API" if biz.source_name.lower() == "google_places" else "REAL_PUBLIC_DISCOVERY",
        dedupe_fingerprint=fp,
        search_job_id=search_job_id,
    )
    db.add(lead)
    db.flush()
    return lead, False, is_possible_dup


def run_local_discovery_search(
    db: Session,
    *,
    tenant_id: int,
    actor: str,
    city: str = "",
    state: str = "",
    country: str = "Brasil",
    category: str = "",
    subcategory: str = "",
    query_text: str = "",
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

    parsed_q = parse_natural_prospecting_query(
        query_text=query_text,
        city=city or cfg.default_city,
        state=state,
        country=country or getattr(cfg, "default_country", "Brasil") or "Brasil",
        category=category,
    )
    city = parsed_q["city"] or cfg.default_city
    state = parsed_q["state"]
    country = parsed_q["country"] or "Brasil"
    category = parsed_q["category"] or "Comércio e Serviços"
    if not city.strip() or not category.strip():
        raise ValueError("Informe o que deseja encontrar (categoria/termo) e a cidade.")

    selected_sources = [s.lower() for s in (sources or ["openstreetmap", "website"])]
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
            country=sanitize_text(country)[:80],
            category=sanitize_text(category)[:120],
            subcategory=sanitize_text(subcategory)[:120],
            query_text=sanitize_text(query_text)[:255],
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
            "execution_time_ms": 0.0,
            "found_count": 0,
            "new_count": 0,
            "duplicate_count": 0,
            "possible_duplicate_count": 0,
            "incomplete_count": 0,
            "valid_phone_count": 0,
            "email_found_count": 0,
            "with_website_count": 0,
            "leads": [],
            "connectors": {},
            "source_summary": {},
            "errors": [],
            "message": "Pesquisa está pausada; retome para executar coleta.",
        }

    t_start = time.perf_counter()
    osm_conn = (connectors_override or {}).get("openstreetmap") or OpenStreetMapConnector(db)
    web_conn = (connectors_override or {}).get("website") or WebsiteConnector(db)
    dir_conn = (connectors_override or {}).get("directory") or DirectoryConnector(db, directory_url=directory_url)
    gp_conn = (connectors_override or {}).get("google_places") or GooglePlacesConnector(db, tenant_id=tenant_id)

    discovered: list[DiscoveredBusiness] = []
    connector_report: dict[str, Any] = {}
    source_summary: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    if "google_places" in selected_sources:
        ts_gp = time.perf_counter()
        if hasattr(gp_conn, "is_usable") and not gp_conn.is_usable():
            gp_items = gp_conn.discover(
                city=city,
                state=state,
                country=country,
                category=category,
                subcategory=subcategory,
                radius_km=radius_km,
                max_results=limit,
                query_text=query_text,
            )
            connector_report["google_places"] = {**gp_conn.descriptor(), "items": 0}
            source_summary["google_places"] = {
                "display_name": "Google Places API (New)",
                "free_source": False,
                "status": gp_conn.last_status,
                "returned": 0,
                "duration_ms": round((time.perf_counter() - ts_gp) * 1000, 1),
                "error": gp_conn.last_error,
            }
            if gp_conn.last_error:
                errors.append(f"google_places ({gp_conn.last_status}): {gp_conn.last_error}")
        else:
            gp_items = gp_conn.discover(
                city=city,
                state=state,
                country=country,
                category=category,
                subcategory=subcategory,
                radius_km=radius_km,
                max_results=limit,
                query_text=query_text,
            )
            discovered.extend(gp_items)
            connector_report["google_places"] = {**gp_conn.descriptor(), "items": len(gp_items)}
            source_summary["google_places"] = {
                "display_name": "Google Places API (New)",
                "free_source": False,
                "status": gp_conn.last_status,
                "returned": len(gp_items),
                "duration_ms": round((time.perf_counter() - ts_gp) * 1000, 1),
                "error": gp_conn.last_error,
            }
            if gp_conn.last_error:
                errors.append(f"google_places ({gp_conn.last_status}): {gp_conn.last_error}")

    if "openstreetmap" in selected_sources:
        ts_osm = time.perf_counter()
        osm_kw = {
            "city": city,
            "state": state,
            "category": category,
            "subcategory": subcategory,
            "radius_km": radius_km,
            "max_results": limit,
        }
        # Suporta assinatura estendida country quando não mockado legado
        try:
            osm_items = osm_conn.discover(country=country, **osm_kw)
        except TypeError:
            osm_items = osm_conn.discover(**osm_kw)
        discovered.extend(osm_items)
        desc_osm = osm_conn.descriptor()
        connector_report["openstreetmap"] = {**desc_osm, "items": len(osm_items)}
        source_summary["openstreetmap"] = {
            "display_name": "OpenStreetMap (Nominatim + Overpass + Photon)",
            "free_source": True,
            "status": desc_osm.get("status", "READY"),
            "returned": len(osm_items),
            "duration_ms": round((time.perf_counter() - ts_osm) * 1000, 1),
            "error": osm_conn.last_error,
            "sub_sources": getattr(osm_conn, "sub_sources_report", {}),
        }
        if osm_conn.last_error:
            errors.append(f"openstreetmap: {osm_conn.last_error}")

    if "directory" in selected_sources:
        ts_dir = time.perf_counter()
        dir_items = dir_conn.discover(
            city=city,
            state=state,
            category=category,
            subcategory=subcategory,
            radius_km=radius_km,
            max_results=max(1, limit - len(discovered)) if discovered else limit,
        )
        discovered.extend(dir_items)
        desc_dir = dir_conn.descriptor()
        connector_report["directory"] = {**desc_dir, "items": len(dir_items)}
        source_summary["directory"] = {
            "display_name": "Diretório Aberto Configurado",
            "free_source": True,
            "status": desc_dir.get("status", "UNCONFIGURED"),
            "returned": len(dir_items),
            "duration_ms": round((time.perf_counter() - ts_dir) * 1000, 1),
            "error": dir_conn.last_error if dir_conn.last_status != "UNCONFIGURED" else "",
        }
        if dir_conn.last_error and dir_conn.last_status != "UNCONFIGURED":
            errors.append(f"directory: {dir_conn.last_error}")

    if "website" in selected_sources:
        ts_web = time.perf_counter()
        web_items = web_conn.discover(
            city=city,
            state=state,
            category=category,
            subcategory=subcategory,
            max_results=limit,
            seed_urls=seed_urls,
        )
        discovered.extend(web_items)
        enriched = 0
        for item in discovered:
            if (not item.phone_original or not getattr(item, "email", "")) and item.website and enriched < min(10, limit):
                try:
                    ext = web_conn.extract_from_url(
                        item.website,
                        default_category=item.category,
                        default_city=item.city,
                        default_state=item.state,
                    )
                    if ext:
                        if not item.phone_original and ext.phone_original:
                            item.phone_original = ext.phone_original
                        if not getattr(item, "email", "") and getattr(ext, "email", ""):
                            item.email = ext.email
                        if ext.address and not item.address:
                            item.address = ext.address
                        if ext.postal_code and not item.postal_code:
                            item.postal_code = ext.postal_code
                        if getattr(ext, "public_whatsapp_link_found", False):
                            item.public_whatsapp_link_found = True
                    enriched += 1
                except Exception:
                    pass
        desc_web = web_conn.descriptor()
        connector_report["website"] = {**desc_web, "items": len(web_items), "enriched": enriched}
        source_summary["website"] = {
            "display_name": "Sites Empresariais Públicos (robots.txt)",
            "free_source": True,
            "status": desc_web.get("status", "READY"),
            "returned": len(web_items),
            "enriched": enriched,
            "duration_ms": round((time.perf_counter() - ts_web) * 1000, 1),
            "error": "",
        }

    ingested: list[LocalLead] = []
    new_cnt = 0
    dup_cnt = 0
    possible_dup_cnt = 0
    incomplete_cnt = 0
    valid_phone_cnt = 0
    email_found_cnt = 0
    with_website_cnt = 0

    for biz in discovered[:limit]:
        lead, is_exact_dup, is_possible_dup = _ingest_discovered_business(
            db,
            tenant_id=tenant_id,
            cfg=cfg,
            biz=biz,
            search_job_id=search_job.id,
        )
        if is_exact_dup:
            dup_cnt += 1
        else:
            new_cnt += 1
        if is_possible_dup:
            possible_dup_cnt += 1
        if not lead.phone_valid:
            incomplete_cnt += 1
        else:
            valid_phone_cnt += 1
        if getattr(lead, "email", ""):
            email_found_cnt += 1
        if lead.website:
            with_website_cnt += 1
        ingested.append(lead)

    exec_ms = round((time.perf_counter() - t_start) * 1000, 1)
    search_job.found_count = len(ingested)
    search_job.new_count = new_cnt
    search_job.duplicate_count = dup_cnt
    search_job.possible_duplicate_count = possible_dup_cnt
    search_job.incomplete_count = incomplete_cnt
    search_job.valid_phone_count = valid_phone_cnt
    search_job.email_found_count = email_found_cnt
    search_job.execution_time_ms = exec_ms
    search_job.source_summary_json = json.dumps(source_summary, ensure_ascii=False)
    search_job.error_message = "; ".join(errors)[:500]
    search_job.last_run_at = _utc_naive_now()
    search_job.status = "ACTIVE" if schedule_cron.strip() else "COMPLETED"
    db.commit()

    helpful_explanation = ""
    if not ingested:
        helpful_explanation = (
            f"Nenhuma empresa foi retornada para '{category}' em {city}"
            + (f"-{state}" if state else "")
            + ". Verifique se o nome da categoria/cidade está correto, tente ampliar o raio ou habilite o Google Places se autorizado."
        )

    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="LOCAL_LEADS_DISCOVERY_RUN",
        resource_type="local_prospecting_search",
        resource_id=str(search_job.id),
        details={"city": city, "category": category, "found": len(ingested), "new": new_cnt, "duplicates": dup_cnt, "possible_duplicates": possible_dup_cnt},
    )

    return {
        "search_id": search_job.id,
        "status": search_job.status,
        "query_resolved": parsed_q,
        "execution_time_ms": exec_ms,
        "found_count": len(ingested),
        "new_count": new_cnt,
        "duplicate_count": dup_cnt,
        "possible_duplicate_count": possible_dup_cnt,
        "incomplete_count": incomplete_cnt,
        "valid_phone_count": valid_phone_cnt,
        "email_found_count": email_found_cnt,
        "with_website_count": with_website_cnt,
        "leads": [_serialize_lead(l) for l in ingested],
        "connectors": connector_report,
        "source_summary": source_summary,
        "errors": errors,
        "helpful_explanation": helpful_explanation,
    }


def enrich_local_lead_from_website(db: Session, *, tenant_id: int, lead_id: int, actor: str) -> dict[str, Any]:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")
    if not (lead.website or "").strip():
        raise ValueError("Empresa não possui site oficial cadastrado para enriquecimento público.")
    web = WebsiteConnector(db)
    ext = web.extract_from_url(
        lead.website,
        default_category=lead.category,
        default_city=lead.city,
        default_state=lead.state,
    )
    if not ext:
        return {
            "ok": False,
            "status": web.last_status,
            "message": web.last_error or "Não foi possível extrair contatos do site oficial.",
            "lead": _serialize_lead(lead),
        }

    updated_fields: list[str] = []
    if not lead.phone_e164 and ext.phone_original:
        p = normalize_phone(ext.phone_original, lead.country or "Brasil")
        lead.phone_original = p["phone_original"]
        lead.phone_e164 = p["phone_e164"]
        lead.phone_country = p["phone_country"]
        lead.phone_type = p["phone_type"]
        lead.phone_valid = p["phone_valid"]
        if lead.phone_verification_status != "WHATSAPP_CONFIRMED":
            lead.phone_verification_status = p["phone_verification_status"]
        updated_fields.append("telefone")
    if not lead.email and getattr(ext, "email", ""):
        lead.email = ext.email
        updated_fields.append("email")
    if not lead.address and ext.address:
        lead.address = sanitize_text(ext.address)[:350]
        updated_fields.append("endereco")
    if not lead.postal_code and ext.postal_code:
        lead.postal_code = sanitize_text(ext.postal_code)[:24]
        updated_fields.append("cep")

    score, bd = calculate_local_lead_quality_score(
        business_name=lead.business_name,
        category=lead.category,
        phone_valid=bool(lead.phone_valid),
        address=lead.address,
        city=lead.city,
        website=lead.website,
        email=lead.email or "",
        source_name=lead.source_name,
        source_url=lead.source_url,
        discovered_at=lead.discovered_at,
    )
    lead.qualification_score = score
    lead.score_breakdown_json = json.dumps(bd)
    lead.updated_at = _utc_naive_now()
    db.commit()
    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="LOCAL_LEAD_WEBSITE_ENRICHED",
        resource_type="local_lead",
        resource_id=str(lead.id),
        details={"updated_fields": updated_fields},
    )
    return {
        "ok": True,
        "status": "ENRICHED",
        "updated_fields": updated_fields,
        "public_whatsapp_link_found": bool(getattr(ext, "public_whatsapp_link_found", False)),
        "message": (
            f"Campos atualizados do site público: {', '.join(updated_fields)}."
            if updated_fields
            else "Site consultado conforme robots.txt sem novos campos além dos já registrados."
        ),
        "lead": _serialize_lead(lead),
    }


def resolve_possible_duplicate(
    db: Session,
    *,
    tenant_id: int,
    lead_id: int,
    action: str,
    actor: str,
) -> dict[str, Any]:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")
    act = action.strip().upper()
    if act == "CONFIRM_UNIQUE":
        lead.duplicate_status = "UNIQUE"
        lead.duplicate_of_lead_id = None
        lead.duplicate_similarity_score = 0.0
        lead.duplicate_reason = f"Confirmado como empresa distinta por {actor}"
        db.commit()
        return {"ok": True, "action": "CONFIRM_UNIQUE", "lead": _serialize_lead(lead)}

    if act == "MERGE_INTO_EXISTING" and lead.duplicate_of_lead_id:
        target = db.query(LocalLead).filter(LocalLead.id == lead.duplicate_of_lead_id, LocalLead.tenant_id == tenant_id).first()
        if not target:
            raise LookupError("Registro principal vinculado não encontrado.")
        if not target.phone_e164 and lead.phone_e164:
            target.phone_original = lead.phone_original
            target.phone_e164 = lead.phone_e164
            target.phone_country = lead.phone_country
            target.phone_type = lead.phone_type
            target.phone_valid = lead.phone_valid
            if target.phone_verification_status != "WHATSAPP_CONFIRMED":
                target.phone_verification_status = lead.phone_verification_status
        if not target.email and lead.email:
            target.email = lead.email
        if not target.website and lead.website:
            target.website = lead.website
            target.domain_normalized = lead.domain_normalized
        if not target.address and lead.address:
            target.address = lead.address
        lead.duplicate_status = "MERGED"
        lead.status = "NOT_INTERESTED"
        db.commit()
        return {"ok": True, "action": "MERGE_INTO_EXISTING", "target_lead_id": target.id, "lead": _serialize_lead(target)}

    raise ValueError("Ação de deduplicação inválida (use CONFIRM_UNIQUE ou MERGE_INTO_EXISTING).")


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
    confirm_send: bool = True,
    send_now: bool = False,
    provider: WhatsAppProvider | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")
    if not confirm_send:
        raise ValueError("Confirmação explícita ('CONFIRMAR ENVIO') é obrigatória antes de prosseguir com a comunicação.")

    cfg = get_or_create_local_config(db, tenant_id)
    idem = (idempotency_key or f"{tenant_id}:{lead.id}:{channel}:{uuid.uuid4().hex[:12]}").strip()[:120]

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
            "manual_whatsapp_link": WhatsAppProvider.build_individual_chat_link(
                lead.phone_e164,
                existing_q.rendered_message,
                default_region=getattr(lead, "country", "BR") or "BR",
            ),
        }

    existing_ix = (
        db.query(LocalLeadInteraction)
        .filter(
            LocalLeadInteraction.tenant_id == tenant_id,
            LocalLeadInteraction.idempotency_key == idem,
            LocalLeadInteraction.status != "BLOCKED",
        )
        .first()
    )
    if existing_ix and idempotency_key:
        wa_link = (
            WhatsAppProvider.build_individual_chat_link(
                lead.phone_e164,
                existing_ix.message_preview or "",
                default_region=getattr(lead, "country", "BR") or "BR",
            )
            if existing_ix.channel in ("WHATSAPP_MANUAL_LINK", "WHATSAPP_OFFICIAL", "WHATSAPP_EVOLUTION")
            else ""
        )
        return {
            "idempotent_replay": True,
            "ok": existing_ix.status != "FAILED",
            "interaction_id": existing_ix.id,
            "status": existing_ix.status,
            "delivery_status": existing_ix.delivery_status,
            "external_message_id": existing_ix.external_message_id,
            "rendered_message": existing_ix.message_preview,
            "manual_whatsapp_link": wa_link,
        }

    is_messaging = channel in ("WHATSAPP_OFFICIAL", "WHATSAPP_EVOLUTION", "WHATSAPP_MANUAL_LINK", "EMAIL")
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
            delivery_status="BLOCKED",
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
            delivery_status="BLOCKED",
            idempotency_key=idem,
            error_detail="Bloqueado: consentimento verificável ausente.",
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        raise PermissionError("Comunicação bloqueada: registre o consentimento verificável do destinatário antes do contato.")

    if is_messaging:
        norm_check = WhatsAppProvider.validate_and_format_phone(
            lead.phone_e164 or lead.phone_original,
            default_region=getattr(lead, "country", "BR") or "BR",
        )
        if not norm_check.get("phone_valid") or not norm_check.get("phone_e164"):
            raise ValueError(norm_check.get("validation_reason") or "Lead sem telefone válido no padrão internacional E.164.")
        if not lead.phone_e164:
            lead.phone_e164 = norm_check["phone_e164"]
            lead.phone_valid = True

    rendered_msg = _clean_whatsapp_message(custom_message)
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
        tpl_rendered, _ = validate_and_render_template(
            tpl.body_text,
            {
                "nome_empresa": lead.business_name,
                "categoria": lead.category,
                "cidade": lead.city,
                "nome_operador": operator_name or actor.split("@")[0],
            },
        )
        if not rendered_msg:
            rendered_msg = _clean_whatsapp_message(tpl_rendered)

    if not rendered_msg:
        if channel in ("WHATSAPP_MANUAL_LINK", "WHATSAPP_OFFICIAL", "WHATSAPP_EVOLUTION"):
            raise ValueError("Escreva uma mensagem ou selecione um modelo aprovado antes de gerar ou enviar no WhatsApp.")
        rendered_msg = f"Olá {lead.business_name}, contato autorizado de {operator_name or actor.split('@')[0]} ({lead.city}). Caso não deseje receber mensagens, responda SAIR."

    if channel in ("INTERNAL_NOTE", "PHONE_CALL"):
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg,
            status="SENT",
            delivery_status="RECORDED",
            confirmed_by_operator=True,
            idempotency_key=idem,
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        return {"status": "SENT", "delivery_status": "RECORDED", "interaction_id": ix.id, "rendered_message": rendered_msg}

    if channel == "WHATSAPP_MANUAL_LINK":
        # Modo assistido: prepara o link wa.me validado (status PREPARED) sem abrir nem marcar como enviado!
        link_info = WhatsAppProvider.build_validated_link_payload(
            lead.phone_e164,
            rendered_msg,
            default_region=getattr(lead, "country", "BR") or "BR",
            require_message=True,
        )
        if not link_info.get("valid") or not link_info.get("whatsapp_link"):
            raise ValueError(link_info.get("error") or "Não foi possível gerar um link WhatsApp válido para este contato.")

        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel="WHATSAPP_MANUAL_LINK",
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg,
            status="PREPARED_MANUAL",
            delivery_status="PREPARED",
            confirmed_by_operator=False,
            idempotency_key=idem,
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        return {
            "status": "PREPARED_MANUAL",
            "delivery_status": "PREPARED",
            "manual_mode": True,
            "auto_sent": False,
            "interaction_id": ix.id,
            "rendered_message": rendered_msg,
            "phone_e164": link_info["phone_e164"],
            "digits": link_info["digits"],
            "manual_whatsapp_link": link_info["whatsapp_link"],
            "message": "Mensagem preparada no Modo Assistido. Clique em Abrir WhatsApp para iniciar no aplicativo.",
        }

    # Fluxo WHATSAPP_OFFICIAL / WHATSAPP_EVOLUTION
    is_evolution = channel == "WHATSAPP_EVOLUTION"
    if cfg.global_messaging_paused:
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg,
            status="BLOCKED",
            delivery_status="BLOCKED",
            idempotency_key=idem,
            error_detail="Mensageria global pausada pelo operador.",
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        raise PermissionError("Fila global de comunicação está pausada nas configurações.")

    wa_provider = provider or (EvolutionWhatsAppProvider(db, tenant_id) if is_evolution else OfficialMetaWhatsAppProvider(db, tenant_id))
    provider_ready = wa_provider.is_connected_and_operational() if is_evolution else wa_provider.is_configured()
    if not provider_ready:
        link_info = WhatsAppProvider.build_validated_link_payload(
            lead.phone_e164,
            rendered_msg,
            default_region=getattr(lead, "country", "BR") or "BR",
            require_message=True,
        )
        err_msg = (
            "WhatsApp Evolution não conectado via QR Code. Escaneie o QR Code na aba Conectar WhatsApp ou use o Modo Assistido."
            if is_evolution
            else "Credenciais oficiais WhatsApp Cloud API não configuradas. Use link individual manual."
        )
        ix = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg,
            status="PENDING_CONFIGURATION",
            delivery_status="PENDING_CONFIGURATION",
            idempotency_key=idem,
            error_detail=err_msg,
            created_by=actor,
        )
        db.add(ix)
        db.commit()
        return {
            "status": "PENDING_CONFIGURATION",
            "delivery_status": "PENDING_CONFIGURATION",
            "auto_send_enabled": False,
            "interaction_id": ix.id,
            "rendered_message": rendered_msg,
            "manual_whatsapp_link": link_info.get("whatsapp_link", ""),
            "message": (
                "Evolution API aguardando leitura do QR Code. Escaneie na aba Conectar WhatsApp (QR Code) ou use o Modo Assistido."
                if is_evolution
                else "WhatsApp oficial PENDING_CONFIGURATION: envio automático desativado; utilize o Modo Assistido ou configure a API Oficial."
            ),
        }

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
    direct_sent_day = (
        db.query(LocalLeadInteraction)
        .filter(
            LocalLeadInteraction.tenant_id == tenant_id,
            LocalLeadInteraction.channel.in_(["WHATSAPP_OFFICIAL", "WHATSAPP_EVOLUTION"]),
            LocalLeadInteraction.status == "SENT",
            LocalLeadInteraction.provider_accepted_at >= now_naive - timedelta(days=1),
        )
        .count()
    )
    if max(day_count, direct_sent_day) >= max(1, int(cfg.daily_message_limit or 30)):
        raise PermissionError("Limite diário operacional de mensagens atingido.")

    hour_count = (
        db.query(LocalCommunicationQueue)
        .filter(
            LocalCommunicationQueue.tenant_id == tenant_id,
            LocalCommunicationQueue.status == "SENT",
            LocalCommunicationQueue.updated_at >= now_naive - timedelta(hours=1),
        )
        .count()
    )
    direct_sent_hr = (
        db.query(LocalLeadInteraction)
        .filter(
            LocalLeadInteraction.tenant_id == tenant_id,
            LocalLeadInteraction.channel.in_(["WHATSAPP_OFFICIAL", "WHATSAPP_EVOLUTION"]),
            LocalLeadInteraction.status == "SENT",
            LocalLeadInteraction.provider_accepted_at >= now_naive - timedelta(hours=1),
        )
        .count()
    )
    if max(hour_count, direct_sent_hr) >= max(1, int(cfg.hourly_message_limit or 10)):
        raise PermissionError("Limite por hora operacional de mensagens atingido.")

    # Envio direto imediato quando acionado explicitamente pelo operador (OFFICIAL_WABA_SEND, EVOLUTION_SEND ou send_now=True)
    if send_now or interaction_type in ("OFFICIAL_WABA_SEND", "EVOLUTION_SEND"):
        send_res = wa_provider.send_message(
            to_e164=lead.phone_e164 or "",
            text=rendered_msg,
            idempotency_key=idem,
        )
        if send_res.get("ok"):
            msg_ref = str(send_res.get("message_reference") or "")
            ix = LocalLeadInteraction(
                tenant_id=tenant_id,
                lead_id=lead.id,
                channel=channel,
                interaction_type=interaction_type,
                template_id=template_id,
                message_reference=msg_ref,
                external_message_id=msg_ref,
                message_preview=rendered_msg,
                status="SENT",
                delivery_status="ACCEPTED_BY_PROVIDER",
                provider_accepted_at=now_naive,
                confirmed_by_operator=True,
                idempotency_key=idem,
                created_by=actor,
            )
            db.add(ix)
            if lead.status in ("NEW", "QUALIFIED", "AUTHORIZED"):
                lead.status = "CONTACTED"
                lead.updated_at = now_naive
            db.commit()
            db.refresh(ix)
            record_audit_log(
                db,
                tenant_id=tenant_id,
                user_id=None,
                actor=actor,
                action="WHATSAPP_EVOLUTION_SENT" if is_evolution else "WHATSAPP_OFFICIAL_SENT",
                resource_type="lead_interaction",
                resource_id=str(ix.id),
                details={"lead_id": lead.id, "external_message_id": msg_ref, "channel": channel},
            )
            return {
                "ok": True,
                "interaction_id": ix.id,
                "status": "SENT",
                "delivery_status": "ACCEPTED_BY_PROVIDER",
                "external_message_id": msg_ref,
                "rendered_message": rendered_msg,
                "message": (
                    f"Mensagem enviada via WhatsApp conectado (Evolution ID: {msg_ref})."
                    if is_evolution
                    else f"Envio aceito pela API oficial da Meta (ID: {msg_ref}). Acompanhe entrega e leitura no Histórico."
                ),
            }
        err_msg = str(send_res.get("error") or "Falha no envio pela API oficial Meta.")
        ix_fail = LocalLeadInteraction(
            tenant_id=tenant_id,
            lead_id=lead.id,
            channel=channel,
            interaction_type=interaction_type,
            template_id=template_id,
            message_preview=rendered_msg,
            status="FAILED",
            delivery_status="FAILED",
            failed_at=now_naive,
            confirmed_by_operator=True,
            idempotency_key=idem,
            error_detail=err_msg[:400],
            created_by=actor,
        )
        db.add(ix_fail)
        db.commit()
        db.refresh(ix_fail)
        return {
            "ok": False,
            "interaction_id": ix_fail.id,
            "status": "FAILED",
            "delivery_status": "FAILED",
            "rendered_message": rendered_msg,
            "error": err_msg,
            "message": err_msg,
        }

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
    ix = LocalLeadInteraction(
        tenant_id=tenant_id,
        lead_id=lead.id,
        channel=channel,
        interaction_type=interaction_type,
        template_id=template_id,
        message_preview=rendered_msg,
        status="QUEUED",
        delivery_status="QUEUED",
        confirmed_by_operator=True,
        idempotency_key=idem,
        created_by=actor,
    )
    db.add(ix)
    db.commit()
    db.refresh(q_item)
    return {
        "queue_id": q_item.id,
        "interaction_id": ix.id,
        "status": "QUEUED",
        "delivery_status": "QUEUED",
        "within_business_hours": in_hours,
        "scheduled_for": sched_time.isoformat(),
        "rendered_message": rendered_msg,
        "manual_whatsapp_link": WhatsAppProvider.build_individual_chat_link(
            lead.phone_e164,
            rendered_msg,
            default_region=getattr(lead, "country", "BR") or "BR",
        ),
    }


def mark_manual_whatsapp_opened(
    db: Session,
    *,
    tenant_id: int,
    interaction_id: int,
    actor: str,
) -> dict[str, Any]:
    ix = (
        db.query(LocalLeadInteraction)
        .filter(LocalLeadInteraction.id == interaction_id, LocalLeadInteraction.tenant_id == tenant_id)
        .first()
    )
    if not ix:
        raise LookupError("Registro de interação não encontrado.")
    if ix.channel != "WHATSAPP_MANUAL_LINK":
        raise ValueError("Abertura manual disponível apenas para interações do Modo Assistido.")
    if ix.delivery_status != "MANUAL_CONFIRMED_SENT":
        ix.delivery_status = "WHATSAPP_OPENED"
        db.commit()
    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="WHATSAPP_MANUAL_LINK_OPENED",
        resource_type="lead_interaction",
        resource_id=str(ix.id),
        details={"lead_id": ix.lead_id},
    )
    return {
        "ok": True,
        "interaction_id": ix.id,
        "status": ix.status,
        "delivery_status": ix.delivery_status,
        "confirmed_by_operator": bool(ix.confirmed_by_operator),
        "message": "WhatsApp aberto. Revise a mensagem e conclua o envio no aplicativo.",
    }


def confirm_manual_whatsapp_sent(
    db: Session,
    *,
    tenant_id: int,
    interaction_id: int,
    actor: str,
    note: str = "",
) -> dict[str, Any]:
    ix = (
        db.query(LocalLeadInteraction)
        .filter(LocalLeadInteraction.id == interaction_id, LocalLeadInteraction.tenant_id == tenant_id)
        .first()
    )
    if not ix:
        raise LookupError("Registro de interação não encontrado.")
    if ix.channel not in ("WHATSAPP_MANUAL_LINK", "WHATSAPP_OFFICIAL"):
        raise ValueError("Confirmação manual disponível apenas para interações WhatsApp.")
    now = _utc_naive_now()
    ix.status = "SENT"
    ix.delivery_status = "MANUAL_CONFIRMED_SENT"
    ix.confirmed_by_operator = True
    ix.provider_accepted_at = now
    if note.strip():
        ix.error_detail = f"Obs. operador: {sanitize_text(note.strip())[:240]}"

    lead = db.query(LocalLead).filter(LocalLead.id == ix.lead_id, LocalLead.tenant_id == tenant_id).first()
    if lead and lead.status in ("NEW", "QUALIFIED", "AUTHORIZED"):
        lead.status = "CONTACTED"
        lead.updated_at = now

    db.commit()
    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="WHATSAPP_MANUAL_SENT_CONFIRMED",
        resource_type="lead_interaction",
        resource_id=str(ix.id),
        details={"lead_id": ix.lead_id},
    )
    return {
        "ok": True,
        "interaction_id": ix.id,
        "status": ix.status,
        "delivery_status": ix.delivery_status,
        "confirmed_by_operator": True,
        "message": "Envio manual confirmado pelo usuário e registrado no histórico.",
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
                    delivery_status="BLOCKED",
                    idempotency_key=f"{item.idempotency_key}:blocked",
                    error_detail=item.last_error,
                    created_by=actor,
                )
            )
            blocked += 1
            continue

        item_provider = provider or (
            EvolutionWhatsAppProvider(db, tenant_id)
            if item.channel == "WHATSAPP_EVOLUTION"
            else OfficialMetaWhatsAppProvider(db, tenant_id)
        )
        if not (item_provider.is_connected_and_operational() if item.channel == "WHATSAPP_EVOLUTION" else item_provider.is_configured()):
            item.status = "PENDING_CONFIGURATION"
            item.last_error = "Evolution API desconectada." if item.channel == "WHATSAPP_EVOLUTION" else "WhatsApp Cloud API não configurado."
            deferred += 1
            continue

        item.attempts += 1
        res = item_provider.send_message(to_e164=lead.phone_e164 or "", text=item.rendered_message, idempotency_key=item.idempotency_key)
        if res.get("ok"):
            item.status = "SENT"
            item.last_error = ""
            if lead.status in ("NEW", "QUALIFIED", "AUTHORIZED"):
                lead.status = "CONTACTED"
            msg_ref = str(res.get("message_reference") or "")
            # Atualiza registro original da fila ou cria novo registro ACCEPTED_BY_PROVIDER rastreável
            orig_ix = (
                db.query(LocalLeadInteraction)
                .filter(
                    LocalLeadInteraction.tenant_id == tenant_id,
                    LocalLeadInteraction.idempotency_key == item.idempotency_key,
                )
                .first()
            )
            if orig_ix and orig_ix.status == "QUEUED":
                orig_ix.status = "SENT"
                orig_ix.delivery_status = "ACCEPTED_BY_PROVIDER"
                orig_ix.message_reference = msg_ref
                orig_ix.external_message_id = msg_ref
                orig_ix.provider_accepted_at = now_naive
            else:
                db.add(
                    LocalLeadInteraction(
                        tenant_id=tenant_id,
                        lead_id=lead.id,
                        channel=item.channel,
                        interaction_type="TEMPLATE_SEND",
                        template_id=item.template_id,
                        message_reference=msg_ref,
                        external_message_id=msg_ref,
                        message_preview=item.rendered_message,
                        status="SENT",
                        delivery_status="ACCEPTED_BY_PROVIDER",
                        provider_accepted_at=now_naive,
                        confirmed_by_operator=True,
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
                    delivery_status="FAILED",
                    failed_at=now_naive,
                    idempotency_key=f"{item.idempotency_key}:fail:{item.attempts}",
                    error_detail=item.last_error,
                    created_by=actor,
                )
            )
            failed += 1

    db.commit()
    return {"processed": len(due), "sent": sent, "blocked": blocked, "deferred": deferred, "failed": failed}


def get_whatsapp_hub_overview(db: Session, tenant_id: int) -> dict[str, Any]:
    """Retorna visão executiva real da Central de WhatsApp separando preparação, abertura manual, confirmação manual, aceitação na API, entrega, leitura e falha."""
    wa = OfficialMetaWhatsAppProvider(db, tenant_id)
    internal_approved_cnt = (
        db.query(LocalMessageTemplate)
        .filter(
            LocalMessageTemplate.tenant_id == tenant_id,
            LocalMessageTemplate.is_active == True,  # noqa: E712
            LocalMessageTemplate.approved_by_operator == True,  # noqa: E712
        )
        .count()
    )
    wa_status = wa.get_status(internal_approved_templates_count=internal_approved_cnt)
    evo_status = EvolutionWhatsAppProvider(db, tenant_id).get_status()

    interactions = (
        db.query(LocalLeadInteraction)
        .filter(
            LocalLeadInteraction.tenant_id == tenant_id,
            LocalLeadInteraction.channel.in_(["WHATSAPP_OFFICIAL", "WHATSAPP_EVOLUTION", "WHATSAPP_MANUAL_LINK"]),
        )
        .order_by(LocalLeadInteraction.id.desc())
        .limit(200)
        .all()
    )
    queue_pending = (
        db.query(LocalCommunicationQueue)
        .filter(
            LocalCommunicationQueue.tenant_id == tenant_id,
            LocalCommunicationQueue.status.in_(["QUEUED", "PROCESSING", "PENDING_CONFIGURATION"]),
        )
        .count()
    )

    lead_ids = sorted({ix.lead_id for ix in interactions})
    leads_map = {}
    if lead_ids:
        for ld in db.query(LocalLead).filter(LocalLead.tenant_id == tenant_id, LocalLead.id.in_(lead_ids)).all():
            leads_map[ld.id] = ld

    accepted_cnt = sum(1 for ix in interactions if (ix.delivery_status or "") in ("ACCEPTED_BY_PROVIDER", "DELIVERED", "READ"))
    delivered_cnt = sum(1 for ix in interactions if (ix.delivery_status or "") in ("DELIVERED", "READ"))
    read_cnt = sum(1 for ix in interactions if (ix.delivery_status or "") == "READ")
    failed_cnt = sum(1 for ix in interactions if ix.status == "FAILED" or (ix.delivery_status or "") == "FAILED")
    prepared_only_cnt = sum(1 for ix in interactions if (ix.delivery_status or "") == "PREPARED")
    whatsapp_opened_cnt = sum(1 for ix in interactions if (ix.delivery_status or "") in ("WHATSAPP_OPENED", "MANUAL_OPENED"))
    manual_opened_cnt = prepared_only_cnt + whatsapp_opened_cnt
    manual_confirmed_cnt = sum(1 for ix in interactions if (ix.delivery_status or "") == "MANUAL_CONFIRMED_SENT")
    inbound_cnt = sum(1 for ix in interactions if (ix.direction or "OUTBOUND") == "INBOUND")

    # Conversas agrupadas por lead (mais recentes primeiro)
    conv_map: dict[int, dict[str, Any]] = {}
    for ix in interactions:
        ld = leads_map.get(ix.lead_id)
        if not ld:
            continue
        if ld.id not in conv_map:
            conv_map[ld.id] = {
                "lead_id": ld.id,
                "business_name": ld.business_name,
                "phone_e164": ld.phone_e164,
                "whatsapp_status": ld.whatsapp_status,
                "phone_verification_status": ld.phone_verification_status,
                "last_message_preview": ix.message_preview or ix.error_detail,
                "last_delivery_status": ix.delivery_status or ix.status,
                "last_direction": ix.direction or "OUTBOUND",
                "last_at": ix.created_at.isoformat() if ix.created_at else None,
                "messages": [],
            }
        conv_map[ld.id]["messages"].append(
            {
                "id": ix.id,
                "channel": ix.channel,
                "direction": ix.direction or "OUTBOUND",
                "status": ix.status,
                "delivery_status": ix.delivery_status or ix.status,
                "message_preview": ix.message_preview,
                "external_message_id": ix.external_message_id,
                "confirmed_by_operator": bool(ix.confirmed_by_operator),
                "error_detail": ix.error_detail,
                "created_by": ix.created_by,
                "created_at": ix.created_at.isoformat() if ix.created_at else None,
            }
        )

    history = [
        {
            "id": ix.id,
            "lead_id": ix.lead_id,
            "business_name": leads_map[ix.lead_id].business_name if ix.lead_id in leads_map else f"Lead #{ix.lead_id}",
            "phone_e164": leads_map[ix.lead_id].phone_e164 if ix.lead_id in leads_map else "",
            "channel": ix.channel,
            "direction": ix.direction or "OUTBOUND",
            "status": ix.status,
            "delivery_status": ix.delivery_status or ix.status,
            "message_preview": ix.message_preview,
            "external_message_id": ix.external_message_id,
            "confirmed_by_operator": bool(ix.confirmed_by_operator),
            "error_detail": ix.error_detail,
            "created_by": ix.created_by,
            "created_at": ix.created_at.isoformat() if ix.created_at else None,
        }
        for ix in interactions
    ]

    return {
        "whatsapp_status": wa_status,
        "evolution_status": evo_status,
        "metrics": {
            "accepted_by_provider": accepted_cnt,
            "delivered": delivered_cnt,
            "read": read_cnt,
            "failed": failed_cnt,
            "pending": queue_pending,
            "prepared_only": prepared_only_cnt,
            "whatsapp_opened": whatsapp_opened_cnt,
            "manual_prepared": manual_opened_cnt,
            "manual_confirmed_sent": manual_confirmed_cnt,
            "inbound_replies": inbound_cnt,
        },
        "conversations": list(conv_map.values()),
        "history": history,
    }


def list_whatsapp_contacts(db: Session, tenant_id: int) -> list[dict[str, Any]]:
    """Lista contatos unificados do tenant (LocalLeads + CRMLeads disponíveis para preparar no WhatsApp)."""
    local_rows = (
        db.query(LocalLead)
        .filter(LocalLead.tenant_id == tenant_id)
        .order_by(LocalLead.id.desc())
        .limit(250)
        .all()
    )
    crm_rows = (
        db.query(CRMLead)
        .filter(CRMLead.tenant_id == tenant_id)
        .order_by(CRMLead.id.desc())
        .limit(150)
        .all()
    )

    items: list[dict[str, Any]] = []
    linked_crm_ids: set[int] = set()
    existing_e164s: set[str] = set()

    for ld in local_rows:
        if ld.crm_lead_id:
            linked_crm_ids.add(ld.crm_lead_id)
        if ld.phone_e164:
            existing_e164s.add(ld.phone_e164)
        has_phone = bool(ld.phone_valid and ld.phone_e164)
        is_opt_out = ld.whatsapp_status == "OPT_OUT" or ld.status == "OPT_OUT"
        has_consent = ld.whatsapp_status in ("CONSENT_RECORDED", "WHATSAPP_CONFIRMED") and not is_opt_out
        eligible = has_phone and not is_opt_out
        reason = (
            "Contato bloqueado por opt-out LGPD."
            if is_opt_out
            else ("Sem telefone válido (E.164)." if not has_phone else ("Autorizado (LGPD ativo)." if has_consent else "Requer registro de consentimento/base legal LGPD antes do envio."))
        )
        items.append(
            {
                "contact_key": f"local:{ld.id}",
                "source_table": "LOCAL",
                "local_lead_id": ld.id,
                "crm_lead_id": ld.crm_lead_id,
                "business_name": ld.business_name,
                "city": ld.city,
                "state": ld.state,
                "phone_original": ld.phone_original,
                "phone_e164": ld.phone_e164,
                "phone_country": ld.phone_country or "BR",
                "phone_valid": bool(ld.phone_valid),
                "has_valid_phone": has_phone,
                "has_lgpd_consent": has_consent,
                "eligible_for_whatsapp": eligible,
                "eligibility_reason": reason,
                "phone_verification_status": ld.phone_verification_status or "PHONE_MISSING",
                "whatsapp_status": ld.whatsapp_status,
                "status": ld.status,
            }
        )

    for crm in crm_rows:
        if crm.id in linked_crm_ids:
            continue
        norm = normalize_phone(crm.phone or "", "BR")
        e164 = norm.get("phone_e164")
        if e164 and e164 in existing_e164s:
            continue
        has_phone = bool(norm.get("phone_valid") and e164)
        is_opt_out = bool(crm.opt_out)
        has_consent = bool(crm.consent_lgpd and not is_opt_out)
        wa_st = "OPT_OUT" if is_opt_out else ("CONSENT_RECORDED" if has_consent else "UNVERIFIED")
        eligible = has_phone and not is_opt_out
        reason = (
            "Contato bloqueado por opt-out LGPD."
            if is_opt_out
            else ("Sem telefone válido (E.164)." if not has_phone else ("Autorizado (LGPD ativo)." if has_consent else "Requer registro de consentimento/base legal LGPD antes do envio."))
        )
        items.append(
            {
                "contact_key": f"crm:{crm.id}",
                "source_table": "CRM",
                "local_lead_id": None,
                "crm_lead_id": crm.id,
                "business_name": crm.company_name or crm.full_name or f"CRM #{crm.id}",
                "city": "",
                "state": "",
                "phone_original": crm.phone or "",
                "phone_e164": e164,
                "phone_country": norm.get("phone_country") or "BR",
                "phone_valid": bool(norm.get("phone_valid")),
                "has_valid_phone": has_phone,
                "has_lgpd_consent": has_consent,
                "eligible_for_whatsapp": eligible,
                "eligibility_reason": reason,
                "phone_verification_status": norm.get("phone_verification_status") or "PHONE_MISSING",
                "whatsapp_status": wa_st,
                "status": "OPT_OUT" if crm.opt_out else (crm.qualification_status or "NEW"),
            }
        )
    return items


def prepare_whatsapp_contact_from_crm(
    db: Session,
    *,
    tenant_id: int,
    crm_lead_id: int,
    actor: str,
) -> dict[str, Any]:
    """Sincroniza um CRMLead existente para uso auditável no WhatsApp sem criar módulo paralelo nem presumir consentimento."""
    crm = db.query(CRMLead).filter(CRMLead.id == crm_lead_id, CRMLead.tenant_id == tenant_id).first()
    if not crm:
        raise LookupError("Lead do CRM não encontrado neste workspace.")

    existing = (
        db.query(LocalLead)
        .filter(LocalLead.tenant_id == tenant_id, LocalLead.crm_lead_id == crm.id)
        .first()
    )
    norm = normalize_phone(crm.phone or "", "BR")
    e164 = norm.get("phone_e164")

    if not existing and e164:
        existing = (
            db.query(LocalLead)
            .filter(LocalLead.tenant_id == tenant_id, LocalLead.phone_e164 == e164)
            .first()
        )
        if existing and not existing.crm_lead_id:
            existing.crm_lead_id = crm.id
            db.commit()

    if existing:
        if norm.get("phone_valid") and e164 and not existing.phone_e164:
            existing.phone_e164 = e164
            existing.phone_original = norm.get("phone_original") or ""
            existing.phone_country = norm.get("phone_country") or "BR"
            existing.phone_valid = True
            if existing.phone_verification_status in ("PHONE_MISSING", "PHONE_FOUND"):
                existing.phone_verification_status = "WHATSAPP_UNVERIFIED"
            db.commit()
        return _serialize_lead(existing)

    suppressed = (
        db.query(LocalLeadSuppression)
        .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == e164)
        .first()
        if e164
        else None
    )
    is_opt_out = bool(crm.opt_out or suppressed)
    has_crm_consent = bool(crm.consent_lgpd and not is_opt_out)
    wa_st = "OPT_OUT" if is_opt_out else ("CONSENT_RECORDED" if has_crm_consent else "UNVERIFIED")
    st_val = "OPT_OUT" if is_opt_out else ("AUTHORIZED" if has_crm_consent else ("QUALIFIED" if norm.get("phone_valid") else "INCOMPLETE"))
    bname = sanitize_text(crm.company_name or crm.full_name or f"Contato CRM #{crm.id}")[:220]

    ld = LocalLead(
        tenant_id=tenant_id,
        business_name=bname,
        category="CRM / Atendimento",
        phone_original=norm.get("phone_original") or "",
        phone_e164=e164,
        phone_country=norm.get("phone_country") or "BR",
        phone_type=norm.get("phone_type") or "UNKNOWN",
        phone_valid=bool(norm.get("phone_valid")),
        phone_verification_status=norm.get("phone_verification_status") or "PHONE_MISSING",
        whatsapp_status=wa_st,
        city="",
        state="",
        country="Brasil",
        email=sanitize_text(crm.email or "")[:255],
        source_name="crm",
        source_url=f"/crm/leads/{crm.id}",
        qualification_score=int(crm.lead_score or (65 if norm.get("phone_valid") else 25)),
        status=st_val,
        crm_lead_id=crm.id,
        dedupe_fingerprint=build_dedupe_fingerprint(bname, "", ""),
    )
    db.add(ld)
    db.flush()
    if has_crm_consent:
        db.add(
            LocalLeadConsent(
                tenant_id=tenant_id,
                lead_id=ld.id,
                consent_status="GRANTED",
                consent_source=sanitize_text(crm.consent_source or "CRM LGPD")[:160],
                consent_evidence=f"Sincronizado do CRM Lead #{crm.id} ({sanitize_text(crm.consent_source or 'Consentimento CRM')})",
                purpose=sanitize_text(crm.purpose_description or "Atendimento comercial autorizado")[:255],
                legal_basis=sanitize_text(crm.legal_basis or "CONSENTIMENTO_TITULAR")[:80],
                recorded_by=actor,
            )
        )
    db.commit()
    db.refresh(ld)
    return _serialize_lead(ld)


def create_or_update_manual_whatsapp_contact(
    db: Session,
    *,
    tenant_id: int,
    business_name: str,
    phone: str,
    country: str = "Brasil",
    city: str = "",
    state: str = "",
    grant_consent: bool = False,
    consent_source: str = "",
    consent_evidence: str = "",
    consent_purpose: str = "Atendimento comercial autorizado via WhatsApp",
    actor: str,
) -> dict[str, Any]:
    """Cadastra ou localiza contato individual validado (ex.: teste autorizado ou cliente direto) respeitando opt-out e LGPD."""
    clean_name = sanitize_text(business_name)[:220]
    if not clean_name:
        raise ValueError("Informe o nome da empresa ou contato.")
    norm = normalize_phone(phone, default_region=country or "Brasil")
    if not norm.get("phone_valid") or not norm.get("phone_e164"):
        raise ValueError(norm.get("validation_reason") or "Telefone inválido no formato internacional/nacional.")
    e164 = str(norm["phone_e164"])

    sup = (
        db.query(LocalLeadSuppression)
        .filter(LocalLeadSuppression.tenant_id == tenant_id, LocalLeadSuppression.phone_e164 == e164)
        .first()
    )
    if sup and grant_consent:
        raise PermissionError("Número bloqueado por Opt-out ativo na lista de supressão.")

    ld = (
        db.query(LocalLead)
        .filter(LocalLead.tenant_id == tenant_id, LocalLead.phone_e164 == e164)
        .first()
    )
    if not ld:
        ld = LocalLead(
            tenant_id=tenant_id,
            business_name=clean_name,
            category="Contato Direto WhatsApp",
            phone_original=norm.get("phone_original") or "",
            phone_e164=e164,
            phone_country=norm.get("phone_country") or "BR",
            phone_type=norm.get("phone_type") or "UNKNOWN",
            phone_valid=True,
            phone_verification_status="WHATSAPP_UNVERIFIED",
            whatsapp_status="OPT_OUT" if sup else "UNVERIFIED",
            city=sanitize_text(city)[:120],
            state=sanitize_text(state)[:40],
            country=sanitize_text(country or "Brasil")[:80],
            source_name="manual",
            qualification_score=70,
            status="OPT_OUT" if sup else "QUALIFIED",
            dedupe_fingerprint=build_dedupe_fingerprint(clean_name, city, state),
        )
        db.add(ld)
        db.commit()
        db.refresh(ld)

    if grant_consent:
        if not consent_source.strip() or not consent_evidence.strip():
            raise ValueError("Informe a origem e a evidência da autorização para registrar consentimento LGPD.")
        record_lead_consent(
            db,
            tenant_id=tenant_id,
            lead_id=ld.id,
            consent_status="GRANTED",
            consent_source=consent_source,
            consent_evidence=consent_evidence,
            purpose=consent_purpose or "Atendimento comercial autorizado via WhatsApp",
            actor=actor,
        )
        db.refresh(ld)

    return _serialize_lead(ld)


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
        "phone_verification_status",
        "whatsapp_status",
        "email",
        "city",
        "state",
        "address",
        "website",
        "source_name",
        "source_url",
        "google_place_id",
        "qualification_score",
        "status",
        "legal_basis",
        "discovered_at",
    ])
    for r in rows:
        # Política Google Maps Platform: não redistribuir conteúdo protegido Google em exportação CSV; exportar apenas place_id/status
        is_gp_restricted = (getattr(r, "retention_policy_type", "") == "GOOGLE_MAPS_PLATFORM_LIMITED") and (r.source_name or "").lower() == "google_places"
        writer.writerow([
            r.id,
            _csv_safe(r.business_name if not is_gp_restricted else f"[Google Place Reference: {r.google_place_id or r.id}]"),
            _csv_safe(r.category),
            _csv_safe("" if is_gp_restricted else (r.phone_e164 or "")),
            _csv_safe(r.phone_verification_status or "PHONE_MISSING"),
            _csv_safe(r.whatsapp_status),
            _csv_safe(r.email or ""),
            _csv_safe(r.city),
            _csv_safe(r.state),
            _csv_safe("" if is_gp_restricted else r.address),
            _csv_safe("" if is_gp_restricted else r.website),
            _csv_safe(r.source_name),
            _csv_safe(r.source_url),
            _csv_safe(r.google_place_id or ""),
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


def promote_local_lead_to_crm(
    db: Session,
    *,
    tenant_id: int,
    lead_id: int,
    actor: str,
    assigned_to_email: str = "",
    pipeline_stage: str = "NEW_LEAD",
    classification: str = "",
) -> dict[str, Any]:
    lead = db.query(LocalLead).filter(LocalLead.id == lead_id, LocalLead.tenant_id == tenant_id).first()
    if not lead:
        raise LookupError("Lead local não encontrado.")
    if lead.crm_lead_id:
        existing_crm = db.query(CRMLead).filter(CRMLead.id == lead.crm_lead_id, CRMLead.tenant_id == tenant_id).first()
        if existing_crm:
            if assigned_to_email.strip() and not getattr(existing_crm, "assigned_to_email", ""):
                existing_crm.assigned_to_email = sanitize_text(assigned_to_email.strip())[:255]
                db.commit()
            return {"crm_lead_id": existing_crm.id, "already_promoted": True}

    # Evitar duplicação no CRM caso o mesmo telefone E.164 ou email empresarial já exista
    existing_by_contact = None
    if lead.phone_e164:
        existing_by_contact = (
            db.query(CRMLead)
            .filter(CRMLead.tenant_id == tenant_id, CRMLead.phone == lead.phone_e164)
            .first()
        )
    if not existing_by_contact and getattr(lead, "email", ""):
        existing_by_contact = (
            db.query(CRMLead)
            .filter(CRMLead.tenant_id == tenant_id, CRMLead.email == lead.email)
            .first()
        )
    if existing_by_contact:
        lead.crm_lead_id = existing_by_contact.id
        db.commit()
        return {"crm_lead_id": existing_by_contact.id, "already_promoted": True}

    slug_base = re.sub(r"[^a-z0-9]+", ".", (lead.business_name or "empresa").lower()).strip(".")[:40] or "contato"
    lead_email = (getattr(lead, "email", "") or "").strip()
    final_email = lead_email if "@" in lead_email else f"contato+{lead.id}.{slug_base}@sem-email-informado.local"
    qual_status = classification.strip().upper() if classification.strip() else ("QUALIFIED" if lead.qualification_score >= 60 else "NEW")
    stage_val = pipeline_stage.strip().upper() if pipeline_stage.strip() else "NEW_LEAD"
    assignee = sanitize_text(assigned_to_email.strip() or getattr(lead, "assigned_to_email", "") or "")[:255]

    # Nunca marca consentimento WhatsApp automaticamente: só True quando CONSENT_RECORDED ativo
    has_consent = lead.whatsapp_status == "CONSENT_RECORDED" and lead.status != "OPT_OUT"
    discovered_str = lead.discovered_at.strftime("%Y-%m-%d") if lead.discovered_at else _utc_naive_now().strftime("%Y-%m-%d")

    crm_lead = CRMLead(
        tenant_id=tenant_id,
        full_name=lead.business_name,
        email=final_email,
        phone=lead.phone_e164 or lead.phone_original,
        company_name=lead.business_name,
        source_channel=f"Local Leads AI ({lead.source_name})",
        lead_score=lead.qualification_score,
        qualification_status=qual_status,
        pipeline_stage=stage_val,
        data_origin="REAL",
        consent_lgpd=has_consent,
        consent_source=f"Local Leads ({lead.whatsapp_status})",
        opt_out=(lead.status == "OPT_OUT"),
        legal_basis=lead.legal_basis,
        purpose_description=lead.purpose,
        assigned_to_email=assignee,
        notes=f"Descoberto em {discovered_str} | Fonte: {lead.source_name} ({lead.source_url}) | Endereço: {lead.address}, {lead.city}-{lead.state}",
    )
    db.add(crm_lead)
    db.flush()
    lead.crm_lead_id = crm_lead.id
    if assignee:
        lead.assigned_to_email = assignee
    db.commit()
    record_audit_log(
        db,
        tenant_id=tenant_id,
        user_id=None,
        actor=actor,
        action="LOCAL_LEAD_PROMOTED_TO_CRM",
        resource_type="local_lead",
        resource_id=str(lead.id),
        details={"crm_lead_id": crm_lead.id, "consent_lgpd": has_consent},
    )
    return {"crm_lead_id": crm_lead.id, "already_promoted": False}


def promote_local_leads_batch_to_crm(
    db: Session,
    *,
    tenant_id: int,
    lead_ids: list[int],
    actor: str,
    assigned_to_email: str = "",
    pipeline_stage: str = "NEW_LEAD",
    classification: str = "",
) -> dict[str, Any]:
    promoted: list[int] = []
    already_existing: list[int] = []
    not_found: list[int] = []
    for lid in lead_ids[:100]:
        try:
            r = promote_local_lead_to_crm(
                db,
                tenant_id=tenant_id,
                lead_id=int(lid),
                actor=actor,
                assigned_to_email=assigned_to_email,
                pipeline_stage=pipeline_stage,
                classification=classification,
            )
            if r.get("already_promoted"):
                already_existing.append(r["crm_lead_id"])
            else:
                promoted.append(r["crm_lead_id"])
        except LookupError:
            not_found.append(int(lid))
    return {
        "ok": True,
        "promoted_count": len(promoted),
        "already_in_crm_count": len(already_existing),
        "not_found_count": len(not_found),
        "crm_lead_ids": promoted + already_existing,
    }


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
    gp_conn = GooglePlacesConnector(db, tenant_id=tenant_id)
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

    with_phone = sum(1 for l in leads if (l.phone_original or "").strip() or l.phone_valid)
    valid_phones = sum(1 for l in leads if l.phone_valid)
    wa_confirmed = sum(1 for l in leads if getattr(l, "phone_verification_status", "") == "WHATSAPP_CONFIRMED")

    return {
        "kpis": {
            "total_businesses": len(leads),
            "new_leads": sum(1 for l in leads if l.status == "NEW"),
            "qualified_leads": sum(1 for l in leads if l.status == "QUALIFIED"),
            "with_phone": with_phone,
            "with_website": sum(1 for l in leads if bool((l.website or "").strip())),
            "with_public_email": sum(1 for l in leads if bool((getattr(l, "email", "") or "").strip())),
            "valid_phones": valid_phones,
            "unverified_whatsapp_phones": max(0, valid_phones - wa_confirmed),
            "whatsapp_confirmed": wa_confirmed,
            "possible_duplicates": sum(1 for l in leads if getattr(l, "duplicate_status", "") == "POSSIBLE_DUPLICATE"),
            "incomplete_contacts": sum(1 for l in leads if not l.phone_valid),
            "consents_registered": consents_active,
            "authorized_contacts": sum(1 for l in leads if l.whatsapp_status == "CONSENT_RECORDED" and l.status != "OPT_OUT"),
            "conversions": sum(1 for l in leads if l.status == "CONVERTED"),
            "opt_outs_suppressed": suppressed_count,
            "duplication_rate_pct": dup_rate_pct,
            "last_execution_at": last_run,
        },
        "whatsapp_status": wa_status,
        "connectors": [gp_conn.descriptor(), osm_desc, web_desc, dir_desc],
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
