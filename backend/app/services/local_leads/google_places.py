from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret, encrypt_secret, mask_secret, sanitize_text
from app.models.entities import IntegrationAuditEvent, IntegrationConnection

logger = logging.getLogger("union_growth_os.local_leads.google_places")

GOOGLE_PLACES_TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
GOOGLE_PLACES_DETAILS_BASE_URL = "https://places.googleapis.com/v1/places"

# Campos mínimos controlados por SKU (Google Places API New)
FIELD_MASK_PRO_ONLY = (
    "places.id,"
    "places.displayName,"
    "places.formattedAddress,"
    "places.location,"
    "places.types,"
    "places.primaryType,"
    "places.googleMapsUri,"
    "nextPageToken"
)
FIELD_MASK_ENTERPRISE_CONTACT = (
    "places.id,"
    "places.displayName,"
    "places.formattedAddress,"
    "places.location,"
    "places.types,"
    "places.primaryType,"
    "places.nationalPhoneNumber,"
    "places.internationalPhoneNumber,"
    "places.websiteUri,"
    "places.googleMapsUri,"
    "nextPageToken"
)
FIELD_MASK_PLACE_DETAILS_ENTERPRISE = (
    "id,displayName,formattedAddress,location,nationalPhoneNumber,"
    "internationalPhoneNumber,websiteUri,googleMapsUri,primaryType"
)

GOOGLE_PLACES_STATUS_LABELS: dict[str, str] = {
    "NAO_CONFIGURADO": "NÃO CONFIGURADO",
    "AGUARDANDO_CREDENCIAIS": "AGUARDANDO CREDENCIAIS",
    "AGUARDANDO_AUTORIZACAO_COBRANCA": "AGUARDANDO AUTORIZAÇÃO DE COBRANÇA",
    "CONFIGURADO": "CONFIGURADO",
    "TESTE_CONEXAO_APROVADO": "TESTE DE CONEXÃO APROVADO",
    "ERRO_CONFIGURACAO": "ERRO DE CONFIGURAÇÃO",
    "DESATIVADO": "DESATIVADO",
}

GOOGLE_PLACES_FINANCIAL_DISCLOSURE: dict[str, Any] = {
    "apis_needed": [
        "Places API (New) — places.googleapis.com (obrigatória para Text Search e Place Details)",
    ],
    "fields_queried": {
        "modo_economico_pro": [
            "places.id",
            "places.displayName",
            "places.formattedAddress",
            "places.location",
            "places.types / primaryType",
            "places.googleMapsUri",
        ],
        "modo_comercial_enterprise": [
            "todos os campos Pro acima",
            "places.nationalPhoneNumber",
            "places.internationalPhoneNumber",
            "places.websiteUri",
        ],
    },
    "skus_triggered": [
        {
            "sku": "Text Search Pro",
            "tier": "Pro",
            "free_monthly_cap": "5.000 requisições/mês",
            "price_per_1000_usd": 32.00,
            "trigger": "Busca textual sem telefone/site no FieldMask",
        },
        {
            "sku": "Text Search Enterprise",
            "tier": "Enterprise",
            "free_monthly_cap": "1.000 requisições/mês",
            "price_per_1000_usd": 35.00,
            "trigger": "Busca textual incluindo nationalPhoneNumber / internationalPhoneNumber / websiteUri",
        },
        {
            "sku": "Place Details Essentials (IDs Only)",
            "tier": "IDs Only",
            "free_monthly_cap": "Ilimitado",
            "price_per_1000_usd": 0.00,
            "trigger": "Somente Place ID (armazenável indefinidamente conforme Termos GMP)",
        },
        {
            "sku": "Place Details Enterprise",
            "tier": "Enterprise",
            "free_monthly_cap": "1.000 requisições/mês",
            "price_per_1000_usd": 20.00,
            "trigger": "Detalhamento por Place ID incluindo telefone/site",
        },
    ],
    "cost_estimate_per_volume": [
        {"volume_searches": 100, "estimated_results": "até 2.000 empresas", "within_free_cap": True, "estimated_cost_usd": 0.00},
        {"volume_searches": 1000, "estimated_results": "até 20.000 empresas", "within_free_cap": True, "estimated_cost_usd": 0.00, "note": "Dentro da cota gratuita mensal de 1.000 chamadas Enterprise"},
        {"volume_searches": 2000, "estimated_results": "até 40.000 empresas", "within_free_cap": False, "estimated_cost_usd": 35.00, "note": "1.000 grátis + 1.000 cobradas no SKU Text Search Enterprise ($35/1.000)"},
        {"volume_searches": 5000, "estimated_results": "até 100.000 empresas", "within_free_cap": False, "estimated_cost_usd": 140.00, "note": "1.000 grátis + 4.000 cobradas no SKU Text Search Enterprise"},
    ],
    "free_alternatives": [
        "OpenStreetMap (Nominatim estruturado + Overpass + Photon ODbL) — 100% gratuito",
        "Sites públicos empresariais (via robots.txt) — 100% gratuito",
        "Diretório aberto JSON configurado pelo workspace — 100% gratuito",
    ],
    "retention_terms_notice": (
        "Termos Google Maps Platform: Place IDs podem ser armazenados indefinidamente; "
        "coordenadas lat/lng têm cache máximo de 30 dias; conteúdo Google Maps não pode ser "
        "redistribuído/exportado como base própria permanente."
    ),
}


def _load_gp_connection(db: Session, tenant_id: int) -> tuple[IntegrationConnection | None, dict[str, Any]]:
    row = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tenant_id, IntegrationConnection.provider_key == "google_places")
        .first()
    )
    if not row or not row.encrypted_credentials:
        return row, {}
    try:
        raw = decrypt_secret(row.encrypted_credentials)
        data = json.loads(raw) if raw else {}
        return row, data if isinstance(data, dict) else {}
    except Exception:
        return row, {}


def _today_usage_calls(db: Session, tenant_id: int) -> int:
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).replace(tzinfo=None)
    return (
        db.query(IntegrationAuditEvent)
        .filter(
            IntegrationAuditEvent.tenant_id == tenant_id,
            IntegrationAuditEvent.connector_key == "google_places",
            IntegrationAuditEvent.event_type == "PLACES_API_CALL",
            IntegrationAuditEvent.created_at >= today_start,
        )
        .count()
    )


def get_google_places_governance_status(db: Session, tenant_id: int) -> dict[str, Any]:
    row, creds = _load_gp_connection(db, tenant_id)
    api_key = str(creds.get("api_key") or "").strip() or str(settings.GOOGLE_PLACES_API_KEY or "").strip()
    source = "TENANT_VAULT" if str(creds.get("api_key") or "").strip() else ("ENVIRONMENT" if (settings.GOOGLE_PLACES_API_KEY or "").strip() else "NONE")
    billing_authorized = bool(creds.get("billing_authorized", False)) or (source == "ENVIRONMENT" and bool(settings.GOOGLE_PLACES_BILLING_AUTHORIZED))
    enabled = bool(creds.get("enabled", True))
    include_contact_fields = bool(creds.get("include_contact_fields", True))
    daily_limit = max(1, min(500, int(creds.get("max_calls_per_day") or settings.GOOGLE_PLACES_DAILY_CALL_LIMIT or 25)))
    calls_today = _today_usage_calls(db, tenant_id)

    raw_db_status = (row.status or "").upper() if row else ""
    last_error = row.last_error if row else ""
    last_tested_at = row.last_tested_at.isoformat() if (row and row.last_tested_at) else None

    if row and raw_db_status == "DISCONNECTED":
        state_code = "DESATIVADO"
    elif not enabled and (api_key or row):
        state_code = "DESATIVADO"
    elif raw_db_status == "ERROR" and api_key:
        state_code = "ERRO_CONFIGURACAO"
    elif not api_key and not row:
        state_code = "NAO_CONFIGURADO"
    elif not api_key:
        state_code = "AGUARDANDO_CREDENCIAIS"
    elif not billing_authorized:
        state_code = "AGUARDANDO_AUTORIZACAO_COBRANCA"
    elif raw_db_status == "CONNECTED" and row and row.last_tested_at:
        state_code = "TESTE_CONEXAO_APROVADO"
    else:
        state_code = "CONFIGURADO"

    usable_for_search = state_code in ("CONFIGURADO", "TESTE_CONEXAO_APROVADO")
    return {
        "provider_key": "google_places",
        "provider_name": "Google Places API (New) — Oficial",
        "state_code": state_code,
        "state_label": GOOGLE_PLACES_STATUS_LABELS[state_code],
        "has_api_key": bool(api_key),
        "masked_api_key": mask_secret(api_key) if api_key else "",
        "credentials_source": source,
        "billing_authorized": billing_authorized,
        "enabled": enabled,
        "usable_for_search": usable_for_search,
        "include_contact_fields": include_contact_fields,
        "sku_profile": "Text Search Enterprise" if include_contact_fields else "Text Search Pro",
        "daily_call_limit": daily_limit,
        "calls_used_today": calls_today,
        "last_tested_at": last_tested_at,
        "last_error": last_error,
        "financial_disclosure": GOOGLE_PLACES_FINANCIAL_DISCLOSURE,
    }


def configure_google_places(
    db: Session,
    *,
    tenant_id: int,
    api_key: str = "",
    billing_authorized: bool = False,
    enabled: bool = True,
    include_contact_fields: bool = True,
    max_calls_per_day: int = 25,
    actor: str = "",
) -> dict[str, Any]:
    row, existing = _load_gp_connection(db, tenant_id)
    if not row:
        row = IntegrationConnection(
            tenant_id=tenant_id,
            provider_key="google_places",
            provider_name="Google Places API (New) — Oficial",
            category="Prospecção & Mapas",
            status="UNCONFIGURED",
            scopes_json=json.dumps(["places:searchText", "places:getDetails"]),
        )
        db.add(row)
        db.commit()
        db.refresh(row)

    final_key = api_key.strip() or str(existing.get("api_key") or "").strip()
    payload = {
        "api_key": final_key,
        "billing_authorized": bool(billing_authorized),
        "enabled": bool(enabled),
        "include_contact_fields": bool(include_contact_fields),
        "max_calls_per_day": max(1, min(500, int(max_calls_per_day or 25))),
        "updated_by": sanitize_text(actor),
    }
    row.encrypted_credentials = encrypt_secret(json.dumps(payload, ensure_ascii=False))
    row.masked_credentials_preview = mask_secret(final_key) if final_key else ""
    row.last_error = ""
    if not enabled:
        row.status = "DISCONNECTED"
    elif not final_key:
        row.status = "PENDING_CREDENTIALS"
    elif not billing_authorized:
        row.status = "AUTHENTICATED"
    else:
        row.status = "AUTHENTICATED"
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return get_google_places_governance_status(db, tenant_id)


def disconnect_google_places(db: Session, *, tenant_id: int) -> dict[str, Any]:
    row, _ = _load_gp_connection(db, tenant_id)
    if row:
        row.encrypted_credentials = ""
        row.masked_credentials_preview = ""
        row.status = "DISCONNECTED"
        row.last_error = "Desativado manualmente pelo administrador."
        row.updated_at = datetime.now(timezone.utc)
        db.commit()
    return get_google_places_governance_status(db, tenant_id)


def _map_google_api_error(status_code: int, body_text: str) -> tuple[str, str]:
    err_status = ""
    err_msg = ""
    try:
        parsed = json.loads(body_text or "{}")
        err_obj = parsed.get("error") or {}
        err_status = str(err_obj.get("status") or "").upper()
        err_msg = str(err_obj.get("message") or "")[:220]
    except Exception:
        err_msg = (body_text or "")[:220]

    code = err_status or (
        "UNAUTHENTICATED" if status_code == 401 else
        "PERMISSION_DENIED" if status_code == 403 else
        "RESOURCE_EXHAUSTED" if status_code == 429 else
        "INVALID_ARGUMENT" if status_code == 400 else
        f"HTTP_{status_code}"
    )
    pt_hints = {
        "UNAUTHENTICATED": "Chave de API Google Places inválida ou ausente (UNAUTHENTICATED).",
        "PERMISSION_DENIED": "Permissão negada no Google Cloud: verifique se a 'Places API (New)' e o faturamento estão habilitados e se não há restrição de IP/chave (PERMISSION_DENIED).",
        "RESOURCE_EXHAUSTED": "Cota ou limite de requisições do Google Places atingido (RESOURCE_EXHAUSTED).",
        "INVALID_ARGUMENT": "Parâmetros inválidos na consulta do Google Places (INVALID_ARGUMENT).",
    }
    msg = pt_hints.get(code, f"Erro Google Places ({code}): {err_msg}")
    if err_msg and code in pt_hints:
        msg = f"{pt_hints[code]} Detalhe: {err_msg}"
    return code, msg


def test_google_places_connection(db: Session, *, tenant_id: int) -> dict[str, Any]:
    gov = get_google_places_governance_status(db, tenant_id)
    if not gov["has_api_key"]:
        return {
            "ok": False,
            "status_code": "AGUARDANDO_CREDENCIAIS",
            "message": "Informe uma Google Places API Key antes de testar a conexão.",
            "governance": gov,
        }
    if not gov["billing_authorized"]:
        return {
            "ok": False,
            "status_code": "AGUARDANDO_AUTORIZACAO_COBRANCA",
            "message": "Conexão bloqueada pelo controle financeiro: confirme expressamente a autorização de uso/faturamento Google antes de executar chamadas.",
            "governance": gov,
        }
    if not gov["enabled"]:
        return {
            "ok": False,
            "status_code": "DESATIVADO",
            "message": "Integração Google Places está desativada neste workspace.",
            "governance": gov,
        }

    row, creds = _load_gp_connection(db, tenant_id)
    api_key = str(creds.get("api_key") or settings.GOOGLE_PLACES_API_KEY or "").strip()
    t0 = time.perf_counter()
    # Chamada mínima Essentials IDs Only (custo $0 / ilimitado) para validar credenciais sem gastar cota Enterprise!
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "places.id",
    }
    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                GOOGLE_PLACES_TEXT_SEARCH_URL,
                headers=headers,
                json={"textQuery": "Bauru, SP, Brasil", "pageSize": 1},
            )
        lat_ms = int((time.perf_counter() - t0) * 1000)
        if resp.status_code == 200:
            if row:
                row.status = "CONNECTED"
                row.last_error = ""
                row.last_tested_at = datetime.now(timezone.utc)
                db.commit()
            db.add(
                IntegrationAuditEvent(
                    tenant_id=tenant_id,
                    connector_key="google_places",
                    event_type="TEST_CONNECTION",
                    classification="CONECTADA",
                    status_code=200,
                    latency_ms=lat_ms,
                    scopes_summary="places.id (Essentials IDs Only)",
                    message="Teste Google Places API (New) aprovado sem cobrança Enterprise.",
                    evidence_json=json.dumps({"sku": "Text Search Essentials (IDs Only)"}),
                )
            )
            db.commit()
            return {
                "ok": True,
                "status_code": "TESTE_CONEXAO_APROVADO",
                "latency_ms": lat_ms,
                "message": "Conexão oficial Google Places API (New) validada com sucesso.",
                "governance": get_google_places_governance_status(db, tenant_id),
            }
        err_code, err_msg = _map_google_api_error(resp.status_code, resp.text)
        if row:
            row.status = "ERROR"
            row.last_error = err_msg[:450]
            row.last_tested_at = datetime.now(timezone.utc)
            db.commit()
        return {
            "ok": False,
            "status_code": "ERRO_CONFIGURACAO",
            "api_error_code": err_code,
            "message": err_msg,
            "governance": get_google_places_governance_status(db, tenant_id),
        }
    except httpx.TimeoutException:
        msg = "Timeout ao conectar à Google Places API (New)."
        if row:
            row.status = "ERROR"
            row.last_error = msg
            row.last_tested_at = datetime.now(timezone.utc)
            db.commit()
        return {"ok": False, "status_code": "TIMEOUT", "message": msg, "governance": get_google_places_governance_status(db, tenant_id)}
    except httpx.HTTPError as exc:
        msg = f"Falha de conexão com Google Places API: {str(exc)[:180]}"
        if row:
            row.status = "ERROR"
            row.last_error = msg
            row.last_tested_at = datetime.now(timezone.utc)
            db.commit()
        return {"ok": False, "status_code": "CONNECTION_ERROR", "message": msg, "governance": get_google_places_governance_status(db, tenant_id)}


class GooglePlacesConnector:
    """
    Conector oficial Google Places API (New) via Text Search & Place Details.
    Respeita bloqueio financeiro prévio, limite diário de chamadas, FieldMask explícito,
    paginação controlada e políticas de retenção Google Maps Platform.
    """

    source_name = "google_places"
    collection_method = "GOOGLE_PLACES_API_NEW_OFFICIAL"
    rate_limit_seconds = 0.25

    def __init__(self, db: Session, *, tenant_id: int):
        self.db = db
        self.tenant_id = tenant_id
        self.last_status = "NAO_CONFIGURADO"
        self.last_error = ""
        self.api_calls_made = 0
        self.sku_used = "Text Search Enterprise"
        self._gov = get_google_places_governance_status(db, tenant_id)
        self.last_status = self._gov["state_code"]

    def is_usable(self) -> bool:
        return bool(self._gov.get("usable_for_search"))

    def descriptor(self) -> dict[str, Any]:
        return {
            "source_name": self.source_name,
            "display_name": "Google Places API (New)",
            "collection_method": self.collection_method,
            "status": self.last_status,
            "status_label": GOOGLE_PLACES_STATUS_LABELS.get(self.last_status, self.last_status),
            "last_error": self.last_error,
            "api_calls_made": self.api_calls_made,
            "sku_used": self.sku_used,
            "free_source": False,
        }

    def fetch_place_details(self, place_id: str) -> dict[str, Any] | None:
        if not self.is_usable():
            self.last_error = "Google Places não autorizado/configurado."
            return None
        row, creds = _load_gp_connection(self.db, self.tenant_id)
        api_key = str(creds.get("api_key") or settings.GOOGLE_PLACES_API_KEY or "").strip()
        if not api_key:
            return None
        headers = {
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": FIELD_MASK_PLACE_DETAILS_ENTERPRISE,
        }
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.get(f"{GOOGLE_PLACES_DETAILS_BASE_URL}/{place_id}", headers=headers)
            self.api_calls_made += 1
            if resp.status_code != 200:
                code, msg = _map_google_api_error(resp.status_code, resp.text)
                self.last_status = code
                self.last_error = msg
                return None
            return resp.json()
        except httpx.TimeoutException:
            self.last_status = "TIMEOUT"
            self.last_error = "Timeout ao consultar Place Details na API Google."
            return None
        except httpx.HTTPError as exc:
            self.last_status = "UNAVAILABLE"
            self.last_error = f"Falha HTTP no Place Details: {str(exc)[:180]}"
            return None

    def discover(
        self,
        *,
        city: str,
        state: str,
        country: str = "Brasil",
        category: str,
        subcategory: str = "",
        radius_km: float | None = None,
        max_results: int = 20,
        query_text: str = "",
    ):
        from app.services.local_leads.connectors import DiscoveredBusiness

        self._gov = get_google_places_governance_status(self.db, self.tenant_id)
        self.last_status = self._gov["state_code"]
        if not self._gov["usable_for_search"]:
            reasons = {
                "NAO_CONFIGURADO": "Google Places não configurado neste workspace (fontes gratuitas seguem operando).",
                "AGUARDANDO_CREDENCIAIS": "Google Places aguardando API Key.",
                "AGUARDANDO_AUTORIZACAO_COBRANCA": "Google Places aguarda autorização expressa de cobrança/uso.",
                "DESATIVADO": "Google Places desativado pelo administrador.",
                "ERRO_CONFIGURACAO": self._gov.get("last_error") or "Erro prévio de configuração no Google Places.",
            }
            self.last_error = reasons.get(self.last_status, "Google Places indisponível.")
            return []

        if self._gov["calls_used_today"] >= self._gov["daily_call_limit"]:
            self.last_status = "DAILY_LIMIT_REACHED"
            self.last_error = f"Limite diário preventivo de {self._gov['daily_call_limit']} chamadas Google Places atingido hoje."
            return []

        _row, creds = _load_gp_connection(self.db, self.tenant_id)
        api_key = str(creds.get("api_key") or settings.GOOGLE_PLACES_API_KEY or "").strip()
        include_contact = bool(creds.get("include_contact_fields", True))
        field_mask = FIELD_MASK_ENTERPRISE_CONTACT if include_contact else FIELD_MASK_PRO_ONLY
        self.sku_used = "Text Search Enterprise" if include_contact else "Text Search Pro"

        text_q = (query_text or "").strip()
        if not text_q:
            loc = ", ".join(p for p in [city.strip(), state.strip(), country.strip()] if p)
            term = f"{category.strip()} {subcategory.strip()}".strip()
            text_q = f"{term} em {loc}".strip() if loc else term

        limit = max(1, min(60, int(max_results or 20)))
        out: list[DiscoveredBusiness] = []
        page_token: str | None = None
        pages = 0
        now = datetime.now(timezone.utc)

        while len(out) < limit and pages < 3:
            if self._gov["calls_used_today"] + self.api_calls_made >= self._gov["daily_call_limit"]:
                break
            pages += 1
            body: dict[str, Any] = {
                "textQuery": text_q,
                "languageCode": "pt-BR",
                "pageSize": min(20, limit - len(out)),
            }
            if page_token:
                body["pageToken"] = page_token

            headers = {
                "Content-Type": "application/json",
                "X-Goog-Api-Key": api_key,
                "X-Goog-FieldMask": field_mask,
            }
            t0 = time.perf_counter()
            try:
                with httpx.Client(timeout=15.0) as client:
                    resp = client.post(GOOGLE_PLACES_TEXT_SEARCH_URL, headers=headers, json=body)
                self.api_calls_made += 1
                lat_ms = int((time.perf_counter() - t0) * 1000)
                self.db.add(
                    IntegrationAuditEvent(
                        tenant_id=self.tenant_id,
                        connector_key="google_places",
                        event_type="PLACES_API_CALL",
                        classification="CONECTADA" if resp.status_code == 200 else "ERRO",
                        status_code=resp.status_code,
                        latency_ms=lat_ms,
                        scopes_summary=self.sku_used,
                        message=f"Text Search página {pages}: {text_q[:80]}",
                    )
                )
                self.db.commit()
            except httpx.TimeoutException:
                self.last_status = "TIMEOUT"
                self.last_error = "Timeout ao consultar Google Places API (New)."
                return out
            except httpx.HTTPError as exc:
                self.last_status = "CONNECTION_ERROR"
                self.last_error = f"Falha de conexão com Google Places API: {str(exc)[:180]}"
                return out

            if resp.status_code != 200:
                code, msg = _map_google_api_error(resp.status_code, resp.text)
                self.last_status = code
                self.last_error = msg
                return out

            payload = resp.json() or {}
            places = payload.get("places") or []
            if not places and pages == 1:
                self.last_status = "ZERO_RESULTS"
                self.last_error = "Google Places não retornou resultados para esta consulta (ZERO_RESULTS)."
                return []

            for p in places:
                if len(out) >= limit:
                    break
                pid = str(p.get("id") or "").strip()
                disp = p.get("displayName") or {}
                bname = str(disp.get("text") if isinstance(disp, dict) else disp or "").strip()
                if not bname:
                    continue
                loc_obj = p.get("location") or {}
                phone = str(p.get("internationalPhoneNumber") or p.get("nationalPhoneNumber") or "").strip()
                maps_uri = str(p.get("googleMapsUri") or "").strip()
                site = str(p.get("websiteUri") or "").strip()
                addr = str(p.get("formattedAddress") or "").strip()
                ptype = str(p.get("primaryType") or (p.get("types") or [""])[0] or "").strip()

                out.append(
                    DiscoveredBusiness(
                        business_name=bname[:220],
                        category=category,
                        subcategory=subcategory or ptype[:120],
                        phone_original=phone[:80],
                        address=addr[:350],
                        city=city,
                        state=state,
                        country=country or "Brasil",
                        website=site[:500],
                        google_place_id=pid[:160],
                        external_source_id=pid[:160],
                        google_maps_url=maps_uri[:500],
                        latitude=float(loc_obj["latitude"]) if loc_obj.get("latitude") is not None else None,
                        longitude=float(loc_obj["longitude"]) if loc_obj.get("longitude") is not None else None,
                        source_url=maps_uri or (f"https://www.google.com/maps/place/?q=place_id:{pid}" if pid else ""),
                        source_name="google_places",
                        retention_policy_type="GOOGLE_MAPS_PLATFORM_LIMITED",
                        discovered_at=now,
                        raw_extra={"place_id": pid, "sku": self.sku_used, "sub_source": "Google Places API (New)"},
                    )
                )

            page_token = payload.get("nextPageToken")
            if not page_token:
                break
            time.sleep(0.25)

        self.last_status = "READY" if out else "ZERO_RESULTS"
        self.last_error = "" if out else "Google Places não retornou estabelecimentos."
        return out
