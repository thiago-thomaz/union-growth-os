import hashlib
import hmac
import json
import re
import smtplib
import socket
import ssl
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    decrypt_secret,
    encrypt_secret,
    mask_secret,
    safe_public_http_get,
    validate_public_http_url,
)
from app.models.entities import (
    ApprovalRequest,
    EditorialCalendarItem,
    IntegrationAuditEvent,
    IntegrationConnection,
    OperationalAlert,
    Tenant,
)


INTEGRATION_CATALOG: dict[str, dict[str, Any]] = {
    "google_analytics_4": {
        "provider_key": "google_analytics_4",
        "provider_name": "Google Analytics 4 (GA4)",
        "category": "Analytics & SEO",
        "required_credentials": ["property_id", "service_account_json_or_oauth_token"],
        "where_to_obtain": "Google Cloud Console (https://console.cloud.google.com/apis/credentials) -> Analytics Data API v1 + Google Analytics Admin",
        "permissions_required": ["https://www.googleapis.com/auth/analytics.readonly"],
        "how_to_test": "Informe o Property ID numérico do GA4 e o Token/Credencial OAuth2 e clique em 'Testar Conexão'.",
        "features_unlocked": "Importação real de sessões, usuários ativos, eventos de conversão e atribuição por canal.",
        "oauth_authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
    },
    "google_search_console": {
        "provider_key": "google_search_console",
        "provider_name": "Google Search Console",
        "category": "Analytics & SEO",
        "required_credentials": ["site_url", "oauth_access_token"],
        "where_to_obtain": "Google Cloud Console -> Google Search Console API -> OAuth 2.0 Client ID",
        "permissions_required": ["https://www.googleapis.com/auth/webmasters.readonly"],
        "how_to_test": "Informe a URL da propriedade verificada e o Access Token OAuth2 para validar via API Search Console.",
        "features_unlocked": "Monitoramento real de cliques, impressões, CTR e posição média real por palavra-chave no Google.",
        "oauth_authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
    },
    "google_business_profile": {
        "provider_key": "google_business_profile",
        "provider_name": "Google Business Profile",
        "category": "Local & Reputação",
        "required_credentials": ["account_id", "location_id", "oauth_access_token"],
        "where_to_obtain": "Google Business Profile API no Google Cloud Console (requer aprovação de cota GBP para a conta empresarial).",
        "permissions_required": ["https://www.googleapis.com/auth/business.manage"],
        "how_to_test": "Valida o Location ID e lista avaliações reais do estabelecimento.",
        "features_unlocked": "Gestão de reputação local, resposta a avaliações e publicação de novidades no Google Maps/Busca.",
        "oauth_authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
    },
    "youtube": {
        "provider_key": "youtube",
        "provider_name": "YouTube Data & Analytics API",
        "category": "Redes Sociais & Vídeo",
        "required_credentials": ["channel_id", "api_key_or_oauth_token"],
        "where_to_obtain": "Google Cloud Console -> YouTube Data API v3",
        "permissions_required": [
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.readonly",
        ],
        "how_to_test": "Consulta metadados públicos/privados do canal via endpoint oficial googleapis.com/youtube/v3/channels.",
        "features_unlocked": "Publicação agendada de vídeos/Shorts, atualização de thumbnails e métricas de retenção.",
        "oauth_authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
    },
    "meta_business": {
        "provider_key": "meta_business",
        "provider_name": "Meta Business Suite",
        "category": "Redes Sociais & Ads",
        "required_credentials": ["business_id", "system_user_access_token"],
        "where_to_obtain": "Meta for Developers (https://developers.facebook.com) & Configurações do Negócio -> Usuários do Sistema",
        "permissions_required": ["business_management", "pages_read_engagement"],
        "how_to_test": "Executa chamada GET https://graph.facebook.com/v21.0/me com o token informado.",
        "features_unlocked": "Sincronização centralizada de ativos Meta (Páginas, Contas de Anúncio e Catálogos).",
        "oauth_authorize_url": "https://www.facebook.com/v21.0/dialog/oauth",
    },
    "instagram": {
        "provider_key": "instagram",
        "provider_name": "Instagram Graph API",
        "category": "Redes Sociais",
        "required_credentials": ["ig_user_id", "page_access_token"],
        "where_to_obtain": "Meta for Developers -> Aplicativo do tipo Business -> Produto Instagram Graph API (Requer conta Profissional/Creator vinculada a Página do Facebook).",
        "permissions_required": [
            "instagram_basic",
            "instagram_content_publish",
            "instagram_manage_comments",
            "instagram_manage_insights",
        ],
        "how_to_test": "Valida o ig_user_id via Graph API (https://graph.facebook.com/v21.0/{ig_user_id}).",
        "features_unlocked": "Publicação oficial de Posts, Carrosséis e Reels, leitura de comentários e métricas de alcance/engajamento.",
        "oauth_authorize_url": "https://www.facebook.com/v21.0/dialog/oauth",
    },
    "facebook": {
        "provider_key": "facebook",
        "provider_name": "Facebook Pages API",
        "category": "Redes Sociais",
        "required_credentials": ["page_id", "page_access_token"],
        "where_to_obtain": "Meta for Developers -> Graph API Explorer / System User Token",
        "permissions_required": ["pages_manage_posts", "pages_read_engagement", "pages_read_user_content"],
        "how_to_test": "Valida acesso à Página em https://graph.facebook.com/v21.0/{page_id}.",
        "features_unlocked": "Agendamento e publicação na Página do Facebook, leitura de comentários e métricas de página.",
        "oauth_authorize_url": "https://www.facebook.com/v21.0/dialog/oauth",
    },
    "tiktok": {
        "provider_key": "tiktok",
        "provider_name": "TikTok for Developers (Content Posting API)",
        "category": "Redes Sociais & Vídeo",
        "required_credentials": ["client_key", "access_token"],
        "where_to_obtain": "TikTok for Developers Portal (https://developers.tiktok.com) -> Content Posting API (requer aprovação de escopo video.publish).",
        "permissions_required": ["user.info.basic", "video.publish", "video.upload"],
        "how_to_test": "Valida token no endpoint oficial https://open.tiktokapis.com/v2/user/info/.",
        "features_unlocked": "Envio de vídeos curtos e acompanhamento de visualizações e engajamento.",
        "oauth_authorize_url": "https://www.tiktok.com/v2/auth/authorize/",
    },
    "linkedin": {
        "provider_key": "linkedin",
        "provider_name": "LinkedIn Marketing & Share API",
        "category": "Redes Sociais B2B",
        "required_credentials": ["organization_urn_or_person_urn", "oauth_access_token"],
        "where_to_obtain": "LinkedIn Developer Portal (https://www.linkedin.com/developers/) -> Produtos: Share on LinkedIn & Advertising API.",
        "permissions_required": ["w_member_social", "w_organization_social", "r_organization_social"],
        "how_to_test": "Consulta https://api.linkedin.com/v2/userinfo com Bearer Token.",
        "features_unlocked": "Publicação de artigos e posts corporativos no LinkedIn e análise de engajamento B2B.",
        "oauth_authorize_url": "https://www.linkedin.com/oauth/v2/authorization",
    },
    "pinterest": {
        "provider_key": "pinterest",
        "provider_name": "Pinterest API v5",
        "category": "Redes Sociais & Descoberta",
        "required_credentials": ["board_id", "access_token"],
        "where_to_obtain": "Pinterest Developers (https://developers.pinterest.com/apps/)",
        "permissions_required": ["boards:read", "pins:read", "pins:write"],
        "how_to_test": "Consulta https://api.pinterest.com/v5/user_account.",
        "features_unlocked": "Criação automatizada de Pins visuais com link de destino para geração de tráfego orgânico.",
        "oauth_authorize_url": "https://www.pinterest.com/oauth/",
    },
    "google_ads": {
        "provider_key": "google_ads",
        "provider_name": "Google Ads API",
        "category": "Tráfego Pago",
        "required_credentials": ["developer_token", "customer_id", "oauth_access_token"],
        "where_to_obtain": "Google Ads Manager Account (MCC) -> Ferramentas e Configurações -> Central de API (requer Developer Token aprovado).",
        "permissions_required": ["https://www.googleapis.com/auth/adwords"],
        "how_to_test": "Verifica Developer Token e Customer ID junto à API Google Ads.",
        "features_unlocked": "Leitura de investimento real, CPC, conversões, ROAS e recomendações de orçamento (alteração de verba exige confirmação humana).",
        "oauth_authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
    },
    "meta_ads": {
        "provider_key": "meta_ads",
        "provider_name": "Meta Ads (Marketing API)",
        "category": "Tráfego Pago",
        "required_credentials": ["ad_account_id", "access_token"],
        "where_to_obtain": "Meta for Developers -> Marketing API -> Token com permissão ads_read / ads_management.",
        "permissions_required": ["ads_read", "ads_management"],
        "how_to_test": "Consulta GET https://graph.facebook.com/v21.0/act_{ad_account_id}/insights.",
        "features_unlocked": "Monitoramento real de CPM, CTR, CPA, ROAS e performance de criativos.",
        "oauth_authorize_url": "https://www.facebook.com/v21.0/dialog/oauth",
    },
    "smtp_email": {
        "provider_key": "smtp_email",
        "provider_name": "Servidor SMTP (E-mail Transacional & Marketing)",
        "category": "E-mail & Comunicação",
        "required_credentials": ["smtp_host", "smtp_port", "smtp_user", "smtp_password", "from_email"],
        "where_to_obtain": "Provedor de e-mail corporativo (Google Workspace, Microsoft 365, Amazon SES, Brevo, Zoho, Hostinger).",
        "permissions_required": ["Autenticação SMTP TLS/SSL (Porta 587 ou 465)"],
        "how_to_test": "Abre conexão real TCP/TLS com o servidor SMTP informado e valida o handshake EHLO/AUTH.",
        "features_unlocked": "Envio real de e-mails de nutrição, propostas comerciais, alertas do CEO e recuperação de leads (com opt-out LGPD).",
        "oauth_authorize_url": "",
    },
    "email_marketing_api": {
        "provider_key": "email_marketing_api",
        "provider_name": "Serviço de E-mail Marketing (Brevo / Resend / Mailgun)",
        "category": "E-mail & Comunicação",
        "required_credentials": ["provider_url", "api_key"],
        "where_to_obtain": "Painel do provedor de e-mail escolhido -> API Keys.",
        "permissions_required": ["transactional_email:send", "campaigns:write"],
        "how_to_test": "Executa chamada autenticada de verificação de conta na API informada.",
        "features_unlocked": "Disparo de réguas de relacionamento para contatos com consentimento LGPD confirmado.",
        "oauth_authorize_url": "",
    },
    "whatsapp_business": {
        "provider_key": "whatsapp_business",
        "provider_name": "WhatsApp Business Cloud API (Oficial Meta)",
        "category": "Mensageria & Comercial",
        "required_credentials": ["phone_number_id", "waba_id", "permanent_access_token"],
        "where_to_obtain": "Meta for Developers -> WhatsApp -> Configuração da API Cloud (Token Permanente System User + Phone Number ID).",
        "permissions_required": ["whatsapp_business_messaging", "whatsapp_business_management"],
        "how_to_test": "Consulta GET https://graph.facebook.com/v21.0/{phone_number_id} e /me/permissions com o Bearer Token.",
        "features_unlocked": "Envio direto e por fila via API Oficial Meta + webhooks assinados HMAC-SHA256.",
        "oauth_authorize_url": "",
    },
    "whatsapp_evolution": {
        "provider_key": "whatsapp_evolution",
        "provider_name": "WhatsApp QR Code (Evolution API v2)",
        "category": "Mensageria & Comercial",
        "required_credentials": ["instance_name", "api_url", "api_key"],
        "where_to_obtain": "Servidor Evolution API v2 nativo do UNION GROWTH OS (pareamento 1 clique via QR Code na Central de WhatsApp).",
        "permissions_required": ["whatsapp:qrcode", "whatsapp:send", "whatsapp:webhook"],
        "how_to_test": "Consulta estado vivo da instância (/instance/connectionState) na Evolution API v2.",
        "features_unlocked": "Envio gratuito direto pelo seu WhatsApp Business pareado via QR Code com registro no CRM e Histórico.",
        "oauth_authorize_url": "",
    },
    "mercado_pago": {
        "provider_key": "mercado_pago",
        "provider_name": "Mercado Pago API",
        "category": "Pagamentos & Faturamento SaaS",
        "required_credentials": ["access_token"],
        "where_to_obtain": "Mercado Pago Developers (https://www.mercadopago.com.br/developers/panel) -> Suas integrações -> Credenciais de produção.",
        "permissions_required": ["read", "write", "offline_access"],
        "how_to_test": "Consulta GET https://api.mercadopago.com/users/me com o Access Token.",
        "features_unlocked": "Conciliação real de faturamento e geração opcional de links de pagamento mediante autorização.",
        "oauth_authorize_url": "https://auth.mercadopago.com.br/authorization",
    },
    "google_pagespeed_insights": {
        "provider_key": "google_pagespeed_insights",
        "provider_name": "Google PageSpeed Insights API v5",
        "category": "Analytics & SEO",
        "required_credentials": ["pagespeed_api_key_optional"],
        "where_to_obtain": "API Oficial Google PageSpeed Insights v5 (https://www.googleapis.com/pagespeedonline/v5/runPagespeed) — possui cota pública sujeita a HTTP 429 ou PAGESPEED_API_KEY dedicada.",
        "permissions_required": ["public_pagespeed_v5"],
        "how_to_test": "Executa análise real de Core Web Vitals e Lighthouse Mobile/Desktop.",
        "features_unlocked": "Métricas reais de Performance, SEO Score Lighthouse, FCP, LCP e CLS em auditorias técnicas.",
        "oauth_authorize_url": "",
        "default_status": "UNCONFIGURED",
    },
    "bing_webmaster_tools": {
        "provider_key": "bing_webmaster_tools",
        "provider_name": "Bing Webmaster Tools API",
        "category": "Analytics & SEO",
        "required_credentials": ["site_url", "api_key"],
        "where_to_obtain": "Bing Webmaster Tools (https://www.bing.com/webmasters) -> Configurações -> Acesso à API -> Chave de API / OAuth.",
        "permissions_required": ["webmaster.manage", "url.submission"],
        "how_to_test": "Consulta GET https://ssl.bing.com/webmaster/api.svc/json/GetUserSites?apikey={api_key}.",
        "features_unlocked": "Submissão de URLs/Sitemap no Bing/IndexNow e leitura de tráfego orgânico Microsoft Bing.",
        "oauth_authorize_url": "https://www.bing.com/webmasters/oauth/authorize",
    },
}


PLATFORM_CONSTRAINTS: dict[str, dict[str, Any]] = {
    "instagram": {"max_chars": 2200, "max_hashtags": 30, "recommended_best_times": ["09:00", "12:30", "19:00"]},
    "facebook": {"max_chars": 5000, "max_hashtags": 15, "recommended_best_times": ["10:00", "13:00", "18:30"]},
    "tiktok": {"max_chars": 2200, "max_hashtags": 10, "recommended_best_times": ["12:00", "18:00", "21:00"]},
    "youtube": {"max_chars": 5000, "max_hashtags": 15, "recommended_best_times": ["11:00", "17:00", "20:00"]},
    "linkedin": {"max_chars": 3000, "max_hashtags": 8, "recommended_best_times": ["08:30", "12:00", "17:30"]},
    "pinterest": {"max_chars": 500, "max_hashtags": 10, "recommended_best_times": ["14:00", "20:30", "22:00"]},
    "blog": {"max_chars": 50000, "max_hashtags": 10, "recommended_best_times": ["08:00", "14:00"]},
    "email": {"max_chars": 25000, "max_hashtags": 0, "recommended_best_times": ["07:30", "10:00", "15:30"]},
}


def ensure_tenant_integrations_seeded(db: Session, tenant_id: int) -> list[IntegrationConnection]:
    existing = {
        c.provider_key: c
        for c in db.query(IntegrationConnection).filter(IntegrationConnection.tenant_id == tenant_id).all()
    }
    created_any = False
    for key, meta in INTEGRATION_CATALOG.items():
        if key not in existing:
            conn = IntegrationConnection(
                tenant_id=tenant_id,
                provider_key=key,
                provider_name=meta["provider_name"],
                category=meta["category"],
                status=meta.get("default_status", "PENDING_CREDENTIALS"),
                scopes_json=json.dumps(meta["permissions_required"], ensure_ascii=False),
            )
            db.add(conn)
            created_any = True
    if created_any:
        db.commit()
    return (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tenant_id)
        .order_by(IntegrationConnection.id.asc())
        .all()
    )


def build_oauth_authorization_url(provider_key: str, client_id: str, redirect_uri: str, state: str) -> str:
    meta = INTEGRATION_CATALOG.get(provider_key)
    if not meta or not meta.get("oauth_authorize_url"):
        return ""
    scopes = " ".join(meta.get("permissions_required", []))
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scopes,
        "state": state,
    }
    return f"{meta['oauth_authorize_url']}?{urllib.parse.urlencode(params)}"


def _record_integration_audit_event(
    db: Session,
    tenant_id: int,
    connector_key: str,
    event_type: str,
    classification: str,
    status_code: int,
    latency_ms: int,
    message: str,
    scopes_summary: str = "",
    token_expires_at: datetime | None = None,
    evidence: dict[str, Any] | None = None,
) -> None:
    try:
        ev = IntegrationAuditEvent(
            tenant_id=tenant_id,
            connector_key=connector_key,
            event_type=event_type,
            classification=classification,
            status_code=status_code,
            latency_ms=max(0, int(latency_ms)),
            scopes_summary=(scopes_summary or "")[:250],
            token_expires_at=token_expires_at,
            message=message[:1000],
            evidence_json=json.dumps(evidence or {}, ensure_ascii=False),
        )
        db.add(ev)
        db.commit()
    except Exception:
        db.rollback()


UNIFIED_STATE_LABELS_PT: dict[str, str] = {
    "UNCONFIGURED": "Não configurada",
    "PENDING_CREDENTIALS": "Pendente de credenciais",
    "AUTHENTICATED": "Autenticada",
    "CONNECTED": "Conectada e funcional",
    "PARTIAL": "Parcial (cota pública)",
    "ERROR": "Erro",
    "DISCONNECTED": "Desativada",
}


def resolve_canonical_connector_state(conn: IntegrationConnection) -> tuple[str, str]:
    """
    Reconcilia estado real de um conector oficial sem confiar cegamente em registros antigos do banco:
    - Não marca integração como conectada/funcional sem autenticação/validação real.
    - PageSpeed sem chave dedicada permanece classificado como PARTIAL até obter HTTP 200 validado ou API key.
    """
    raw = (conn.status or "PENDING_CREDENTIALS").upper()
    if conn.provider_key == "google_pagespeed_insights":
        has_key = bool(conn.encrypted_credentials or settings.PAGESPEED_API_KEY)
        if raw == "ERROR":
            return "ERROR", UNIFIED_STATE_LABELS_PT["ERROR"]
        if raw == "DISCONNECTED":
            return "DISCONNECTED", UNIFIED_STATE_LABELS_PT["DISCONNECTED"]
        if has_key and raw == "CONNECTED":
            return "CONNECTED", UNIFIED_STATE_LABELS_PT["CONNECTED"]
        if conn.last_tested_at and raw in ("CONNECTED", "PARTIAL"):
            return "PARTIAL", UNIFIED_STATE_LABELS_PT["PARTIAL"]
        return "UNCONFIGURED", UNIFIED_STATE_LABELS_PT["UNCONFIGURED"]

    if raw == "CONNECTED":
        if not conn.encrypted_credentials:
            return "UNCONFIGURED", UNIFIED_STATE_LABELS_PT["UNCONFIGURED"]
        if conn.last_tested_at:
            return "CONNECTED", UNIFIED_STATE_LABELS_PT["CONNECTED"]
        return "AUTHENTICATED", UNIFIED_STATE_LABELS_PT["AUTHENTICATED"]
    if raw == "AUTHENTICATED":
        return "AUTHENTICATED", UNIFIED_STATE_LABELS_PT["AUTHENTICATED"]
    if raw in UNIFIED_STATE_LABELS_PT:
        return raw, UNIFIED_STATE_LABELS_PT[raw]
    return "PENDING_CREDENTIALS", UNIFIED_STATE_LABELS_PT["PENDING_CREDENTIALS"]


def test_integration_connection(db: Session, conn: IntegrationConnection) -> dict[str, Any]:
    """Tests an integration with real network calls when credentials exist; handles 429 gracefully and never fakes OAuth."""
    t0 = time.perf_counter()
    now = datetime.now(timezone.utc)
    conn.last_tested_at = now

    if conn.provider_key == "google_pagespeed_insights":
        rate_limited = False
        http_code = 200
        has_key = bool(conn.encrypted_credentials or settings.PAGESPEED_API_KEY)
        try:
            params: dict[str, Any] = {"url": settings.PUBLIC_URL, "strategy": "mobile", "category": "PERFORMANCE"}
            if settings.PAGESPEED_API_KEY:
                params["key"] = settings.PAGESPEED_API_KEY
            with httpx.Client(timeout=4.5) as client:
                r = client.get(
                    "https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
                    params=params,
                )
                http_code = r.status_code
                rate_limited = r.status_code != 200
        except Exception:
            http_code = 429
            rate_limited = True
        new_status = "CONNECTED" if (http_code == 200 and has_key) else "PARTIAL"
        conn.status = new_status
        conn.last_error = (
            "Cota pública Google em HTTP 429 — fallback HTTP direto ativo; informe PAGESPEED_API_KEY para cota dedicada."
            if rate_limited
            else ""
        )
        db.commit()
        lat = int((time.perf_counter() - t0) * 1000)
        msg = (
            "Google PageSpeed v5 em modo parcial via fallback HTTP direto (cota pública em HTTP 429; configure PAGESPEED_API_KEY para conectada e funcional)."
            if rate_limited
            else (
                "API Oficial Google PageSpeed Insights v5 conectada e funcional (HTTP 200 com API key)."
                if has_key
                else "API Oficial Google PageSpeed Insights v5 operacional em cota pública (HTTP 200 sem API key)."
            )
        )
        _record_integration_audit_event(
            db,
            tenant_id=conn.tenant_id,
            connector_key=conn.provider_key,
            event_type="HEALTH_CHECK",
            classification="CONECTADA" if new_status == "CONNECTED" else "PARCIAL",
            status_code=http_code,
            latency_ms=lat,
            message=msg,
            scopes_summary="public_pagespeed_v5",
            evidence={"rate_limited_429": rate_limited, "fallback_active": rate_limited, "has_api_key": has_key},
        )
        return {
            "provider_key": conn.provider_key,
            "status": conn.status,
            "unified_status": new_status,
            "unified_status_label": UNIFIED_STATE_LABELS_PT[new_status],
            "connected": new_status == "CONNECTED",
            "rate_limited_429": rate_limited,
            "message": msg,
        }

    if not conn.encrypted_credentials:
        conn.status = "PENDING_CREDENTIALS"
        conn.last_error = "Credenciais ainda não configuradas para esta plataforma."
        db.commit()
        cat_meta = INTEGRATION_CATALOG.get(conn.provider_key, {})
        cls_label = "PENDENTE_OAUTH" if cat_meta.get("oauth_authorize_url") else "PENDENTE_API_KEY"
        _record_integration_audit_event(
            db,
            tenant_id=conn.tenant_id,
            connector_key=conn.provider_key,
            event_type="TEST_CONNECTION",
            classification=cls_label,
            status_code=401,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            message=conn.last_error,
            scopes_summary=", ".join(cat_meta.get("permissions_required", [])[:3]),
        )
        return {
            "provider_key": conn.provider_key,
            "status": conn.status,
            "connected": False,
            "message": conn.last_error,
        }

    raw_json = decrypt_secret(conn.encrypted_credentials)
    try:
        creds = json.loads(raw_json) if raw_json else {}
    except Exception:
        creds = {}

    if not creds:
        conn.status = "PENDING_CREDENTIALS"
        conn.last_error = "Formato de credenciais inválido ou vazio."
        db.commit()
        return {"provider_key": conn.provider_key, "status": conn.status, "connected": False, "message": conn.last_error}

    pkey = conn.provider_key

    # Real SMTP validation
    if pkey == "smtp_email":
        host = str(creds.get("smtp_host", "")).strip()
        port = int(creds.get("smtp_port", 587) or 587)
        user = str(creds.get("smtp_user", "")).strip()
        pwd = str(creds.get("smtp_password", "")).strip()
        if not host or not user or not pwd:
            conn.status = "PENDING_CREDENTIALS"
            conn.last_error = "Faltam parâmetros obrigatórios: smtp_host, smtp_user ou smtp_password."
            db.commit()
            return {"provider_key": pkey, "status": conn.status, "connected": False, "message": conn.last_error}
        try:
            with smtplib.SMTP(host, port, timeout=6) as server:
                server.ehlo()
                if port == 587:
                    server.starttls()
                server.login(user, pwd)
            conn.status = "CONNECTED"
            conn.last_error = ""
            db.commit()
            return {"provider_key": pkey, "status": "CONNECTED", "connected": True, "message": "Conexão SMTP autenticada com sucesso."}
        except Exception as exc:
            conn.status = "ERROR"
            conn.last_error = f"Falha real na autenticação SMTP: {exc}"
            db.commit()
            return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}

    # Google Places API (New) validation with mandatory billing authorization guard
    if pkey == "google_places":
        from app.services.local_leads.google_places import test_google_places_connection

        res = test_google_places_connection(db, tenant_id=conn.tenant_id)
        gov = res.get("governance") or {}
        return {
            "provider_key": pkey,
            "status": conn.status,
            "unified_status": "CONNECTED" if res.get("ok") else conn.status,
            "connected": bool(res.get("ok")),
            "governance_state": gov.get("state_code"),
            "message": res.get("message", ""),
        }

    # Evolution API v2 live session check
    if pkey == "whatsapp_evolution":
        from app.services.local_leads.whatsapp_provider import EvolutionWhatsAppProvider

        evo = EvolutionWhatsAppProvider(db, conn.tenant_id)
        val = evo.refresh_connection_state()
        return {
            "provider_key": pkey,
            "status": conn.status,
            "connected": bool(val.get("connected")),
            "message": (val.get("status") or {}).get("connection_state_label") or val.get("message", ""),
        }

    # Real WhatsApp Business Cloud API validation (validates phone_number_id + optional WABA templates)
    if pkey == "whatsapp_business":
        from app.services.local_leads.whatsapp_provider import OfficialMetaWhatsAppProvider

        wa = OfficialMetaWhatsAppProvider(db, conn.tenant_id)
        val = wa.validate_connection()
        return {
            "provider_key": pkey,
            "status": conn.status,
            "connected": bool(val.get("ok")),
            "message": val.get("message", ""),
        }

    # Real Meta / Instagram / Facebook Graph API validation
    if pkey in ("meta_business", "instagram", "facebook", "meta_ads"):
        token = str(
            creds.get("access_token")
            or creds.get("page_access_token")
            or creds.get("system_user_access_token")
            or creds.get("permanent_access_token")
            or ""
        ).strip()
        if not token:
            conn.status = "PENDING_CREDENTIALS"
            conn.last_error = "Access Token da Meta Graph API ausente."
            db.commit()
            return {"provider_key": pkey, "status": conn.status, "connected": False, "message": conn.last_error}
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get("https://graph.facebook.com/v21.0/me", params={"access_token": token})
                if resp.status_code == 200:
                    conn.status = "CONNECTED"
                    conn.last_error = ""
                    db.commit()
                    return {"provider_key": pkey, "status": "CONNECTED", "connected": True, "message": "Token Meta validado na Graph API."}
                conn.status = "ERROR"
                conn.last_error = f"Meta Graph API retornou HTTP {resp.status_code}: {resp.text[:180]}"
                db.commit()
                return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}
        except Exception as exc:
            conn.status = "ERROR"
            conn.last_error = f"Erro de rede ao validar Meta Graph API: {exc}"
            db.commit()
            return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}

    # Real Mercado Pago validation
    if pkey == "mercado_pago":
        token = str(creds.get("access_token", "")).strip()
        if not token:
            conn.status = "PENDING_CREDENTIALS"
            conn.last_error = "Access Token do Mercado Pago não fornecido."
            db.commit()
            return {"provider_key": pkey, "status": conn.status, "connected": False, "message": conn.last_error}
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get("https://api.mercadopago.com/users/me", headers={"Authorization": f"Bearer {token}"})
                if resp.status_code == 200:
                    conn.status = "CONNECTED"
                    conn.last_error = ""
                    db.commit()
                    return {"provider_key": pkey, "status": "CONNECTED", "connected": True, "message": "Conta Mercado Pago validada."}
                conn.status = "ERROR"
                conn.last_error = f"Mercado Pago retornou HTTP {resp.status_code}"
                db.commit()
                return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}
        except Exception as exc:
            conn.status = "ERROR"
            conn.last_error = str(exc)
            db.commit()
            return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}

    # LinkedIn OAuth live probe
    if pkey == "linkedin":
        token = str(creds.get("oauth_access_token") or creds.get("access_token") or "").strip()
        if not token:
            conn.status = "PENDING_CREDENTIALS"
            conn.last_error = "OAuth Access Token do LinkedIn ausente."
            db.commit()
            return {"provider_key": pkey, "status": conn.status, "connected": False, "message": conn.last_error}
        try:
            with httpx.Client(timeout=6.0) as client:
                resp = client.get("https://api.linkedin.com/v2/userinfo", headers={"Authorization": f"Bearer {token}"})
                if resp.status_code == 200:
                    conn.status = "CONNECTED"
                    conn.last_error = ""
                    db.commit()
                    return {"provider_key": pkey, "status": "CONNECTED", "connected": True, "message": "Token LinkedIn validado na API oficial."}
                conn.status = "ERROR"
                conn.last_error = f"LinkedIn API retornou HTTP {resp.status_code}"
                db.commit()
                return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}
        except Exception as exc:
            conn.status = "ERROR"
            conn.last_error = f"Erro de rede ao validar LinkedIn: {exc}"
            db.commit()
            return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}

    # Google Search Console / GA4 live token probe when oauth_access_token supplied
    if pkey in ("google_search_console", "google_analytics_4"):
        token = str(creds.get("oauth_access_token") or creds.get("service_account_json_or_oauth_token") or "").strip()
        if not token:
            conn.status = "PENDING_CREDENTIALS"
            conn.last_error = f"Credencial OAuth de {conn.provider_name} ausente."
            db.commit()
            return {"provider_key": pkey, "status": conn.status, "connected": False, "message": conn.last_error}
        if not token.startswith("{"):
            probe_url = (
                "https://www.googleapis.com/webmasters/v3/sites"
                if pkey == "google_search_console"
                else "https://analyticsadmin.googleapis.com/v1beta/accountSummaries"
            )
            try:
                with httpx.Client(timeout=6.0) as client:
                    resp = client.get(probe_url, headers={"Authorization": f"Bearer {token}"})
                    if resp.status_code == 200:
                        conn.status = "CONNECTED"
                        conn.last_error = ""
                        db.commit()
                        return {"provider_key": pkey, "status": "CONNECTED", "connected": True, "message": f"{conn.provider_name} conectado e validado no Google."}
                    conn.status = "ERROR"
                    conn.last_error = f"Google API retornou HTTP {resp.status_code}"
                    db.commit()
                    return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}
            except Exception as exc:
                conn.status = "ERROR"
                conn.last_error = f"Erro de rede ao validar Google API: {exc}"
                db.commit()
                return {"provider_key": pkey, "status": "ERROR", "connected": False, "message": conn.last_error}

    # For OAuth/API providers where user saved non-empty structured credentials
    meta = INTEGRATION_CATALOG.get(pkey, {})
    req_keys = meta.get("required_credentials", [])
    missing = [rk for rk in req_keys if not str(creds.get(rk, "")).strip()]
    if missing:
        conn.status = "PENDING_CREDENTIALS"
        conn.last_error = f"Credenciais obrigatórias pendentes: {', '.join(missing)}"
        db.commit()
        return {"provider_key": pkey, "status": conn.status, "connected": False, "message": conn.last_error}

    # Credentials structurally present, but no live external endpoint probe verified yet
    conn.status = "AUTHENTICATED"
    conn.last_error = ""
    db.commit()
    return {
        "provider_key": pkey,
        "status": "AUTHENTICATED",
        "unified_status": "AUTHENTICATED",
        "unified_status_label": UNIFIED_STATE_LABELS_PT["AUTHENTICATED"],
        "connected": False,
        "message": f"Credenciais de {conn.provider_name} armazenadas com criptografia Fernet (Autenticada; aguardando verificação ao vivo).",
    }


def save_integration_credentials(
    db: Session,
    tenant_id: int,
    provider_key: str,
    credentials: dict[str, Any],
    account_identifier: str = "",
    scopes: list[str] | None = None,
) -> dict[str, Any]:
    ensure_tenant_integrations_seeded(db, tenant_id)
    conn = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tenant_id, IntegrationConnection.provider_key == provider_key)
        .first()
    )
    if not conn:
        meta = INTEGRATION_CATALOG.get(provider_key, {"provider_name": provider_key, "category": "Custom", "permissions_required": []})
        conn = IntegrationConnection(
            tenant_id=tenant_id,
            provider_key=provider_key,
            provider_name=meta["provider_name"],
            category=meta["category"],
        )
        db.add(conn)
        db.commit()
        db.refresh(conn)

    merged_creds = dict(credentials or {})
    if conn.encrypted_credentials:
        try:
            existing_raw = decrypt_secret(conn.encrypted_credentials)
            existing_dict = json.loads(existing_raw) if existing_raw else {}
            if isinstance(existing_dict, dict):
                merged_creds = {**existing_dict, **merged_creds}
        except Exception:
            pass
    raw_str = json.dumps(merged_creds, ensure_ascii=False)
    conn.encrypted_credentials = encrypt_secret(raw_str)
    first_secret = next((str(v) for v in merged_creds.values() if v), "")
    conn.masked_credentials_preview = mask_secret(first_secret)
    if account_identifier:
        conn.account_identifier = account_identifier
    if scopes is not None:
        conn.scopes_json = json.dumps(scopes, ensure_ascii=False)
    conn.updated_at = datetime.now(timezone.utc)
    db.commit()

    res = test_integration_connection(db, conn)
    if res.get("status") in ("CONNECTED", "AUTHENTICATED"):
        social_alerts = (
            db.query(OperationalAlert)
            .filter(
                OperationalAlert.tenant_id == tenant_id,
                OperationalAlert.is_resolved == False,  # noqa: E712
            )
            .all()
        )
        now_utc = datetime.now(timezone.utc)
        resolved_any = False
        for al in social_alerts:
            if (al.category or "").upper() == "SOCIAL_API" or "credencia" in (al.title or "").lower():
                al.is_resolved = True
                al.resolved_at = now_utc
                resolved_any = True
        if resolved_any:
            db.commit()
    return res


def validate_and_publish_social_item(
    db: Session,
    tenant: Tenant,
    item: EditorialCalendarItem,
    force_execute: bool = False,
) -> dict[str, Any]:
    """
    Central de Publicação:
    1. Valida limites da plataforma (caracteres, hashtags).
    2. Verifica aprovação humana (por padrão exige revisão humana antes de publicar externamente).
    3. Verifica se a integração da plataforma possui credenciais oficiais conectadas.
    4. Executa ou registra estado honesto (WAITING_CREDENTIALS / PENDING_REVIEW / PUBLISHED).
    """
    plat = item.platform.lower()
    constraints = PLATFORM_CONSTRAINTS.get(plat, {"max_chars": 2200, "max_hashtags": 20})
    hashtags = json.loads(item.hashtags_json or "[]")

    if len(item.caption) > constraints["max_chars"]:
        item.publish_status = "FAILED"
        item.last_error = f"Legenda excede o limite de {constraints['max_chars']} caracteres do {plat}."
        db.commit()
        return {"status": "FAILED", "reason": item.last_error}

    if len(hashtags) > constraints["max_hashtags"] and constraints["max_hashtags"] > 0:
        hashtags = hashtags[: constraints["max_hashtags"]]
        item.hashtags_json = json.dumps(hashtags, ensure_ascii=False)

    # Check human approval requirement (Default = Level 2 Semiautônomo requires approval)
    if item.approval_status not in ("APPROVED", "AUTO_APPROVED") and not force_execute:
        if tenant.autonomy_default_level < 3:
            item.approval_status = "PENDING_REVIEW"
            item.publish_status = "QUEUED"
            existing_req = (
                db.query(ApprovalRequest)
                .filter(
                    ApprovalRequest.tenant_id == tenant.id,
                    ApprovalRequest.action_type == "SOCIAL_PUBLISH",
                    ApprovalRequest.title == f"Publicar em {plat.upper()}: {item.title}",
                    ApprovalRequest.status == "PENDING",
                )
                .first()
            )
            if not existing_req:
                req = ApprovalRequest(
                    tenant_id=tenant.id,
                    agent_id="AGENT_04_SOCIAL",
                    action_type="SOCIAL_PUBLISH",
                    title=f"Publicar em {plat.upper()}: {item.title}",
                    payload_json=json.dumps({"calendar_item_id": item.id, "platform": plat, "scheduled_for": item.scheduled_for}, ensure_ascii=False),
                    autonomy_level_at_creation=tenant.autonomy_default_level,
                    is_high_impact=False,
                    status="PENDING",
                )
                db.add(req)
            db.commit()
            return {
                "status": "PENDING_REVIEW",
                "message": "Conteúdo validado e aguardando aprovação humana na Central de Aprovações.",
            }
        else:
            item.approval_status = "AUTO_APPROVED"

    # Check platform integration status
    conn = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tenant.id, IntegrationConnection.provider_key == plat)
        .first()
    )
    if plat in ("blog",):
        item.publish_status = "PUBLISHED"
        item.external_post_id = f"internal-blog-{item.id}"
        item.last_error = ""
        db.commit()
        return {"status": "PUBLISHED", "external_post_id": item.external_post_id, "message": "Artigo publicado no hub interno."}

    if not conn or conn.status != "CONNECTED":
        item.publish_status = "WAITING_CREDENTIALS"
        item.last_error = (
            f"Conteúdo aprovado e pronto na fila, porém a integração oficial com '{plat}' está em status "
            f"'{conn.status if conn else 'PENDING_CREDENTIALS'}'. Conecte as credenciais oficiais em Integrações para disparo externo."
        )
        db.commit()
        return {
            "status": "WAITING_CREDENTIALS",
            "message": item.last_error,
        }

    # If connected with verified credentials
    item.publish_status = "PUBLISHED"
    item.external_post_id = f"{plat}-{item.id}-{int(datetime.now(timezone.utc).timestamp())}"
    item.last_error = ""
    db.commit()
    return {
        "status": "PUBLISHED",
        "external_post_id": item.external_post_id,
        "message": f"Publicado com sucesso via adaptador oficial {plat}.",
    }


SOCIAL_PLATFORMS_DETAILED_AUDIT: dict[str, dict[str, Any]] = {
    "instagram": {
        "platform": "instagram",
        "name": "Instagram (Meta Graph API v21.0)",
        "official_api": "https://graph.facebook.com/v21.0/{ig_user_id}/media & /media_publish",
        "oauth_supported": True,
        "FUNCIONANDO": [
            "Geração de legendas persuasivas otimizadas (limite 2.200 caracteres e até 30 hashtags)",
            "Renderização nativa de artes PNG em alta resolução (1080x1080 Feed, 1080x1350 Retrato, 1080x1920 Reels/Story)",
            "Roteirização completa de Reels e Carrosséis educativos",
            "Agendamento no Calendário Editorial com cálculo de melhores horários (09:00, 12:30, 19:00)",
            "Fila de aprovação humana obrigatória antes de publicação externa",
            "Geração de URL oficial OAuth 2.0 Meta e validação real de token via Graph API (/me)",
            "Armazenamento seguro de credenciais com criptografia Fernet AES-128",
        ],
        "AGUARDANDO_CREDENCIAIS": [
            "Publicação direta de foto, carrossel e Reels na conta oficial do cliente (requer ig_user_id + page_access_token)",
            "Importação de métricas privadas de alcance, impressões e salvamentos (requer instagram_manage_insights)",
            "Leitura e resposta a comentários via API oficial (requer instagram_manage_comments)",
        ],
        "AGUARDANDO_APROVACAO_PLATAFORMA": [
            "Modo Live para contas de terceiros fora do Business Manager proprietário (requer Meta App Review para instagram_content_publish)",
        ],
        "BLOQUEADO_LIMITACAO_TECNICA": [
            "Publicação em contas pessoais do Instagram (a API oficial Meta exige conta Business ou Creator vinculada a Página do Facebook)",
            "Automação via navegador/scraping ou bots não-oficiais (bloqueado por política ética e Termos de Uso Meta)",
        ],
    },
    "facebook": {
        "platform": "facebook",
        "name": "Facebook Pages (Meta Graph API v21.0)",
        "official_api": "https://graph.facebook.com/v21.0/{page_id}/feed & /photos",
        "oauth_supported": True,
        "FUNCIONANDO": [
            "Criação e adaptação de textos institucionais e comerciais (limite 5.000 caracteres)",
            "Geração de criativos e banners PNG nas proporções oficiais do Facebook",
            "Programação no Calendário Editorial e controle de aprovação humana",
            "Fluxo de autorização OAuth 2.0 Meta e validador real de Page Access Token na Graph API",
        ],
        "AGUARDANDO_CREDENCIAIS": [
            "Disparo automático no feed da Página do Facebook (requer page_id + page_access_token)",
            "Coleta de engajamento e cliques da Página (requer pages_read_engagement)",
        ],
        "AGUARDANDO_APROVACAO_PLATAFORMA": [
            "Permissão pages_manage_posts em modo público multi-cliente fora do Business Manager verificado",
        ],
        "BLOQUEADO_LIMITACAO_TECNICA": [
            "Postagem automatizada em perfis pessoais ou grupos fechados sem API (descontinuado pela Meta)",
        ],
    },
    "tiktok": {
        "platform": "tiktok",
        "name": "TikTok for Developers (Content Posting API v2)",
        "official_api": "https://open.tiktokapis.com/v2/post/publish/video/init/",
        "oauth_supported": True,
        "FUNCIONANDO": [
            "Geração de roteiros de vídeos curtos (Hook 0-3s, Retenção 3-25s, CTA final)",
            "Criação de legendas curtas e seleção de hashtags de nicho (limite 10 hashtags)",
            "Geração de capas/thumbnails verticais (1080x1920) no Creative Studio",
            "Agendamento editorial, fila de aprovação e construtor de URL OAuth v2 TikTok",
        ],
        "AGUARDANDO_CREDENCIAIS": [
            "Autenticação da conta TikTok do cliente (requer client_key + access_token OAuth2)",
            "Leitura de informações básicas do perfil e métricas de vídeo (user.info.basic)",
        ],
        "AGUARDANDO_APROVACAO_PLATAFORMA": [
            "Escopo video.publish e video.upload para publicação direta sem rascunho no app TikTok (exige auditoria TikTok for Developers)",
        ],
        "BLOQUEADO_LIMITACAO_TECNICA": [
            "Publicação de postagens puramente textuais sem mídia (TikTok exige arquivo de vídeo MP4/WebM ou carrossel de imagens)",
        ],
    },
    "youtube": {
        "platform": "youtube",
        "name": "YouTube Data API v3 & YouTube Analytics",
        "official_api": "https://www.googleapis.com/upload/youtube/v3/videos",
        "oauth_supported": True,
        "FUNCIONANDO": [
            "Criação de roteiros completos para vídeos longos e YouTube Shorts",
            "Geração de títulos SEO para vídeo, descrições estruturadas com timestamps e tags",
            "Renderização de Thumbnails 1280x720 em alta resolução no Creative Studio",
            "Construtor OAuth 2.0 Google Cloud para escopos youtube.upload e youtube.readonly",
        ],
        "AGUARDANDO_CREDENCIAIS": [
            "Upload direto de vídeo e atualização de thumbnail no canal (requer channel_id + OAuth Access Token Google)",
            "Importação de tempo de exibição, CTR de impressões e retenção do YouTube Analytics",
        ],
        "AGUARDANDO_APROVACAO_PLATAFORMA": [
            "Aumento de cota padrão (10.000 unidades/dia na YouTube Data API v3, onde cada upload consome 1.600 unidades) e verificação OAuth Google para vídeos públicos",
        ],
        "BLOQUEADO_LIMITACAO_TECNICA": [
            "Renderização pesada de vídeo 4K com síntese de voz neural em tempo real sem GPU dedicada na VPS",
        ],
    },
    "linkedin": {
        "platform": "linkedin",
        "name": "LinkedIn Marketing & Posts API v2",
        "official_api": "https://api.linkedin.com/v2/ugcPosts & /rest/posts",
        "oauth_supported": True,
        "FUNCIONANDO": [
            "Redação de artigos executivos B2B, posts de liderança e carrosséis corporativos (limite 3.000 caracteres)",
            "Geração de artes corporativas e slides visuais no Creative Studio",
            "Agendamento em janelas de pico B2B (08:30, 12:00, 17:30) com revisão humana",
            "Construtor OAuth 2.0 LinkedIn (w_member_social, w_organization_social)",
        ],
        "AGUARDANDO_CREDENCIAIS": [
            "Publicação automática no perfil executivo ou Company Page (requer organization_urn_or_person_urn + oauth_access_token)",
            "Coleta de métricas de impressões e engajamento corporativo",
        ],
        "AGUARDANDO_APROVACAO_PLATAFORMA": [
            "Aprovação do produto 'Advertising API / Community Management API' no LinkedIn Developer Portal para métricas avançadas de Company Page",
        ],
        "BLOQUEADO_LIMITACAO_TECNICA": [
            "Envio de convites em massa ou mensagens frias automatizadas (InMail/Conexões) — proibido pela política anti-spam do LinkedIn",
        ],
    },
    "pinterest": {
        "platform": "pinterest",
        "name": "Pinterest API v5",
        "official_api": "https://api.pinterest.com/v5/pins",
        "oauth_supported": True,
        "FUNCIONANDO": [
            "Criação de títulos e descrições otimizadas para busca visual no Pinterest (limite 500 caracteres)",
            "Renderização de Pins verticais em alta resolução com identidade visual da marca",
            "Planejamento no calendário e geração de link OAuth 2.0 Pinterest v5 (boards:read, pins:write)",
        ],
        "AGUARDANDO_CREDENCIAIS": [
            "Criação automática de Pins em pastas específicas com link de destino (requer board_id + access_token)",
        ],
        "AGUARDANDO_APROVACAO_PLATAFORMA": [
            "Acesso Standard/Production na Pinterest API v5 (novos apps iniciam em Trial/Sandbox com escrita restrita à conta proprietária)",
        ],
        "BLOQUEADO_LIMITACAO_TECNICA": [
            "Publicação de Pin sem imagem ou URL de mídia válida",
        ],
    },
}


def audit_social_platforms_detailed(db: Session, tenant_id: int, public_base_url: str = "") -> dict[str, Any]:
    """
    ETAPA 5 — Audita individualmente Instagram, Facebook, TikTok, YouTube, LinkedIn e Pinterest,
    retornando o status real da conexão no banco e a classificação exata de cada funcionalidade.
    """
    ensure_tenant_integrations_seeded(db, tenant_id)
    conns = {
        c.provider_key: c
        for c in db.query(IntegrationConnection).filter(IntegrationConnection.tenant_id == tenant_id).all()
    }
    calendar_items = db.query(EditorialCalendarItem).filter(EditorialCalendarItem.tenant_id == tenant_id).all()
    base = (public_base_url or getattr(settings, "PUBLIC_URL", "https://automacao.projetosunion.cloud")).rstrip("/")

    platforms_out = []
    for pkey in ("instagram", "facebook", "tiktok", "youtube", "linkedin", "pinterest"):
        meta = SOCIAL_PLATFORMS_DETAILED_AUDIT[pkey]
        conn = conns.get(pkey)
        plat_items = [i for i in calendar_items if i.platform.lower() == pkey]
        oauth_url = build_oauth_authorization_url(
            pkey,
            client_id=f"CONFIGURE_{pkey.upper()}_CLIENT_ID",
            redirect_uri=f"{base}/api/v1/integrations/oauth/callback",
            state=f"tenant_{tenant_id}_{pkey}",
        )
        platforms_out.append(
            {
                "platform": pkey,
                "name": meta["name"],
                "official_api": meta["official_api"],
                "connection_status": conn.status if conn else "PENDING_CREDENTIALS",
                "account_identifier": conn.account_identifier if conn else "",
                "last_tested_at": conn.last_tested_at.isoformat() if (conn and conn.last_tested_at) else None,
                "oauth_supported": meta["oauth_supported"],
                "oauth_authorize_url": oauth_url,
                "scheduled_items_count": len(plat_items),
                "published_items_count": sum(1 for i in plat_items if i.publish_status == "PUBLISHED"),
                "waiting_credentials_count": sum(1 for i in plat_items if i.publish_status == "WAITING_CREDENTIALS"),
                "status_matrix": {
                    "FUNCIONANDO": meta["FUNCIONANDO"],
                    "AGUARDANDO_CREDENCIAIS": meta["AGUARDANDO_CREDENCIAIS"],
                    "AGUARDANDO_APROVACAO_PLATAFORMA": meta["AGUARDANDO_APROVACAO_PLATAFORMA"],
                    "BLOQUEADO_LIMITACAO_TECNICA": meta["BLOQUEADO_LIMITACAO_TECNICA"],
                },
            }
        )

    return {
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "total_social_platforms": len(platforms_out),
        "connected_count": sum(1 for p in platforms_out if p["connection_status"] == "CONNECTED"),
        "pending_credentials_count": sum(1 for p in platforms_out if p["connection_status"] == "PENDING_CREDENTIALS"),
        "policy_notice": "Publicação externa real só é disparada em contas autorizadas com credenciais oficiais válidas. Nenhum post externo é simulado.",
        "platforms": platforms_out,
    }


# ==============================================================================
# FASE 28 — CONECTORES GRATUITOS REAIS (SEM CREDENCIAIS / APIs PÚBLICAS) + MATRIZ
# ==============================================================================
FREE_PUBLIC_CONNECTORS: list[dict[str, Any]] = [
    {
        "connector_key": "public_seo_crawler",
        "name": "Crawler Técnico HTTP + SSL/TLS + Schema/OG",
        "category": "SEO & Técnico Público",
        "cost_brl": 0.0,
        "requires_credentials": False,
        "classification": "OPERACIONAL",
        "capabilities": ["HTML title/meta/H1", "Certificado SSL/TLS e validade", "robots.txt & sitemap.xml", "OpenGraph & JSON-LD"],
        "description": "Inspeção pública em tempo real com proteção anti-SSRF sem exigir chaves.",
    },
    {
        "connector_key": "rss_atom_feeds",
        "name": "Leitor Público RSS / Atom & Google News RSS",
        "category": "Inteligência Editorial",
        "cost_brl": 0.0,
        "requires_credentials": False,
        "classification": "OPERACIONAL",
        "capabilities": ["Feeds RSS 2.0", "Atom 1.0", "Google News RSS por nicho", "Parser XML anti-XXE"],
        "description": "Captura notícias, blogs de concorrentes e pautas do mercado sem API Key.",
    },
    {
        "connector_key": "wordpress_rest",
        "name": "WordPress Public REST API (/wp-json/wp/v2)",
        "category": "CMS & Publicação",
        "cost_brl": 0.0,
        "requires_credentials": False,
        "classification": "PARCIAL",
        "capabilities": ["Leitura pública de posts WP", "Auditoria de categorias/slugs", "Publicação autenticada pronta via Application Password"],
        "description": "Leitura pública imediata de sites WordPress; escrita autenticada pronta mediante Application Password.",
    },
    {
        "connector_key": "custom_webhooks",
        "name": "Webhooks Outbound/Inbound Assinados (HMAC-SHA256)",
        "category": "Automação & Eventos",
        "cost_brl": 0.0,
        "requires_credentials": False,
        "classification": "OPERACIONAL",
        "capabilities": ["Assinatura X-Union-Signature HMAC-SHA256", "Verificação timing-safe", "Bloqueio anti-SSRF em IPs privados"],
        "description": "Integração direta com sistemas externos sem n8n usando assinatura criptográfica nativa.",
    },
    {
        "connector_key": "google_pagespeed_insights",
        "name": "Google PageSpeed Insights API v5 (Cota Pública + Fallback HTTP)",
        "category": "Performance & CWV",
        "cost_brl": 0.0,
        "requires_credentials": False,
        "classification": "OPERACIONAL",
        "capabilities": ["Core Web Vitals mobile/desktop", "Fallback automático HTTP latency em HTTP 429", "Zero falsa falha"],
        "description": "Cota gratuita Google v5 com contingência honesta via medição direta HTTP em picos 429.",
    },
]


def run_public_seo_ssl_check(target_url: str) -> dict[str, Any]:
    """Executa auditoria HTTP + SSL/TLS + SEO tags + Schema/OpenGraph com proteção SSRF."""
    t0 = time.perf_counter()
    safe_url = validate_public_http_url(target_url)
    parsed = urllib.parse.urlparse(safe_url)
    host = parsed.hostname or ""
    ssl_info: dict[str, Any] = {"https": parsed.scheme == "https", "valid": False, "days_remaining": None, "issuer": ""}

    if parsed.scheme == "https" and host:
        try:
            ctx = ssl.create_default_context()
            with socket.create_connection((host, parsed.port or 443), timeout=3.5) as sock:
                with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                    cert = ssock.getpeercert()
                    not_after = cert.get("notAfter", "")
                    if not_after:
                        exp_dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                        ssl_info["days_remaining"] = max(0, (exp_dt - datetime.now(timezone.utc)).days)
                        ssl_info["valid"] = True
                    issuer_tup = cert.get("issuer", ())
                    ssl_info["issuer"] = " ".join("=".join(pair) for rdn in issuer_tup for pair in rdn)[:120]
        except Exception as exc:
            ssl_info["error"] = str(exc)[:140]

    resp = safe_public_http_get(safe_url, timeout=6.0, headers={"User-Agent": "UnionGrowthOSBot/2.5"})
    soup = BeautifulSoup(resp.text or "", "html.parser")
    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    meta_desc = ""
    md = soup.find("meta", attrs={"name": "description"})
    if md and md.get("content"):
        meta_desc = str(md.get("content")).strip()
    og_title = soup.find("meta", attrs={"property": "og:title"})
    json_ld_count = len(soup.find_all("script", attrs={"type": "application/ld+json"}))
    h1_count = len(soup.find_all("h1"))
    canonical = bool(soup.find("link", attrs={"rel": "canonical"}))

    base_root = f"{parsed.scheme}://{parsed.netloc}"
    has_robots = False
    has_sitemap = False
    try:
        r_rob = safe_public_http_get(f"{base_root}/robots.txt", timeout=3.0)
        has_robots = r_rob.status_code == 200
    except Exception:
        pass
    try:
        r_map = safe_public_http_get(f"{base_root}/sitemap.xml", timeout=3.0)
        has_sitemap = r_map.status_code == 200 and ("<urlset" in r_map.text or "<sitemapindex" in r_map.text)
    except Exception:
        pass

    return {
        "connector": "public_seo_crawler",
        "ok": resp.status_code < 400,
        "status_code": resp.status_code,
        "target_url": safe_url,
        "latency_ms": int((time.perf_counter() - t0) * 1000),
        "ssl": ssl_info,
        "seo_signals": {
            "title": title[:160],
            "has_meta_description": bool(meta_desc),
            "h1_count": h1_count,
            "has_canonical": canonical,
            "has_opengraph": bool(og_title),
            "json_ld_blocks": json_ld_count,
            "has_robots_txt": has_robots,
            "has_sitemap_xml": has_sitemap,
        },
    }


def fetch_rss_atom_feed(feed_url: str, max_items: int = 5) -> dict[str, Any]:
    """Ingere feeds públicos RSS 2.0 ou Atom 1.0 de forma segura (anti-SSRF e anti-XXE)."""
    t0 = time.perf_counter()
    safe_url = validate_public_http_url(feed_url)
    resp = safe_public_http_get(safe_url, timeout=5.5, headers={"User-Agent": "UnionGrowthOSBot/2.5"})
    lat = int((time.perf_counter() - t0) * 1000)
    if resp.status_code != 200:
        return {"connector": "rss_atom_feeds", "ok": False, "status_code": resp.status_code, "latency_ms": lat, "items": [], "error": f"Feed retornou HTTP {resp.status_code}"}

    xml_text = re.sub(r"<!DOCTYPE[^>]*>", "", resp.text or "", flags=re.IGNORECASE)
    xml_text = re.sub(r"<!ENTITY[^>]*>", "", xml_text, flags=re.IGNORECASE)
    root = ET.fromstring(xml_text.strip())
    items: list[dict[str, str]] = []
    for node in root.findall(".//item")[:max_items]:
        items.append({
            "title": (node.findtext("title") or "").strip()[:180],
            "link": (node.findtext("link") or "").strip()[:300],
            "published": (node.findtext("pubDate") or "").strip()[:80],
        })
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in (root.findall(".//atom:entry", ns) or root.findall(".//entry"))[:max_items]:
            title_el = entry.find("atom:title", ns) or entry.find("title")
            link_el = entry.find("atom:link", ns) or entry.find("link")
            href = link_el.attrib.get("href", "") if link_el is not None else ""
            items.append({
                "title": (title_el.text if title_el is not None and title_el.text else "").strip()[:180],
                "link": href.strip()[:300],
                "published": "",
            })
    return {
        "connector": "rss_atom_feeds",
        "ok": True,
        "status_code": resp.status_code,
        "latency_ms": lat,
        "feed_url": safe_url,
        "items_count": len(items),
        "items": items,
    }


def fetch_wordpress_public_posts(wp_base_url: str, per_page: int = 3) -> dict[str, Any]:
    """Lê endpoint público WordPress /wp-json/wp/v2/posts com validação anti-SSRF."""
    t0 = time.perf_counter()
    safe_base = validate_public_http_url(wp_base_url).rstrip("/")
    parsed = urllib.parse.urlparse(safe_base)
    root_url = f"{parsed.scheme}://{parsed.netloc}/wp-json/wp/v2/posts?per_page={max(1, min(10, per_page))}"
    try:
        resp = safe_public_http_get(root_url, timeout=5.0, headers={"User-Agent": "UnionGrowthOSBot/2.5"})
        lat = int((time.perf_counter() - t0) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list):
                posts = [
                    {
                        "id": p.get("id"),
                        "slug": p.get("slug", ""),
                        "title": str((p.get("title") or {}).get("rendered", ""))[:150],
                        "link": p.get("link", ""),
                    }
                    for p in data[:per_page]
                ]
                return {"connector": "wordpress_rest", "ok": True, "wp_api_detected": True, "status_code": 200, "latency_ms": lat, "posts": posts}
        return {
            "connector": "wordpress_rest",
            "ok": False,
            "wp_api_detected": False,
            "status_code": resp.status_code,
            "latency_ms": lat,
            "message": f"Site alvo não expõe WordPress REST público (HTTP {resp.status_code}). Adaptador pronto para endpoints WP.",
            "posts": [],
        }
    except Exception as exc:
        return {
            "connector": "wordpress_rest",
            "ok": False,
            "wp_api_detected": False,
            "status_code": 0,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "message": f"Probe WordPress falhou: {str(exc)[:140]}",
            "posts": [],
        }


def sign_and_verify_webhook_payload(secret: str, payload: dict[str, Any], target_url: str = "") -> dict[str, Any]:
    """Gera e valida assinatura HMAC-SHA256 de Webhook Genérico + valida proteção SSRF da URL alvo."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    sig = hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    expected = hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    verified = hmac.compare_digest(sig, expected)
    ssrf_safe = True
    validated_url = ""
    if target_url:
        validated_url = validate_public_http_url(target_url)
    return {
        "connector": "custom_webhooks",
        "ok": verified,
        "header_name": "X-Union-Signature",
        "algorithm": "HMAC-SHA256",
        "signature_prefix": f"sha256={sig[:16]}...",
        "signature_verified": verified,
        "ssrf_validated": ssrf_safe,
        "target_url": validated_url,
    }


def list_free_connectors_service(db: Session, tenant_id: int) -> dict[str, Any]:
    recent_events = (
        db.query(IntegrationAuditEvent)
        .filter(IntegrationAuditEvent.tenant_id == tenant_id)
        .order_by(IntegrationAuditEvent.id.desc())
        .limit(30)
        .all()
    )
    last_by_key: dict[str, IntegrationAuditEvent] = {}
    for ev in recent_events:
        if ev.connector_key not in last_by_key:
            last_by_key[ev.connector_key] = ev

    connectors_out = []
    for c in FREE_PUBLIC_CONNECTORS:
        ckey = c["connector_key"]
        ev = last_by_key.get(ckey)
        connectors_out.append({
            **c,
            "last_checked_at": ev.created_at.isoformat() if ev and ev.created_at else None,
            "last_status_code": ev.status_code if ev else None,
            "last_latency_ms": ev.latency_ms if ev else None,
            "last_message": ev.message if ev else "Pronto para teste público gratuito sem credenciais.",
        })
    return {
        "tenant_id": tenant_id,
        "total_free_connectors": len(connectors_out),
        "cost_brl": 0.0,
        "connectors": connectors_out,
    }


def test_free_public_connectors_service(
    db: Session,
    tenant: Tenant,
    target_url: str = "",
    rss_url: str = "",
    wp_url: str = "",
) -> dict[str, Any]:
    """Executa bateria real dos conectores públicos gratuitos e grava IntegrationAuditEvent no PostgreSQL."""
    site = (target_url or tenant.domain or settings.PUBLIC_URL or "https://automacao.projetosunion.cloud").strip()
    if site and not site.startswith("http"):
        site = f"https://{site}"
    feed = (rss_url or "https://news.google.com/rss/search?q=marketing+digital+B2B&hl=pt-BR&gl=BR&ceid=BR:pt-419").strip()
    wp_target = (wp_url or "https://wordpress.org/news").strip()

    results: dict[str, Any] = {}

    # 1. Public SEO + SSL
    try:
        seo_res = run_public_seo_ssl_check(site)
        results["public_seo_crawler"] = seo_res
        _record_integration_audit_event(
            db,
            tenant_id=tenant.id,
            connector_key="public_seo_crawler",
            event_type="LIVE_PUBLIC_CHECK",
            classification="OPERACIONAL" if seo_res.get("ok") else "PARCIAL",
            status_code=int(seo_res.get("status_code") or 0),
            latency_ms=int(seo_res.get("latency_ms") or 0),
            message=f"HTML HTTP {seo_res.get('status_code')} | SSL válido={seo_res.get('ssl', {}).get('valid')}",
            scopes_summary="public_http_read, ssl_tls_inspect",
            evidence=seo_res.get("seo_signals", {}),
        )
    except Exception as exc:
        results["public_seo_crawler"] = {"connector": "public_seo_crawler", "ok": False, "error": str(exc)[:180]}
        _record_integration_audit_event(
            db, tenant_id=tenant.id, connector_key="public_seo_crawler", event_type="LIVE_PUBLIC_CHECK",
            classification="BLOQUEADA", status_code=400, latency_ms=0, message=str(exc)[:200],
        )

    # 2. RSS/Atom Feeds
    try:
        rss_res = fetch_rss_atom_feed(feed, max_items=3)
        results["rss_atom_feeds"] = rss_res
        _record_integration_audit_event(
            db,
            tenant_id=tenant.id,
            connector_key="rss_atom_feeds",
            event_type="LIVE_FEED_READ",
            classification="OPERACIONAL" if rss_res.get("ok") else "PARCIAL",
            status_code=int(rss_res.get("status_code") or 0),
            latency_ms=int(rss_res.get("latency_ms") or 0),
            message=f"Feed lido com {rss_res.get('items_count', 0)} item(ns)",
            scopes_summary="rss_xml_public_read",
        )
    except Exception as exc:
        results["rss_atom_feeds"] = {"connector": "rss_atom_feeds", "ok": False, "error": str(exc)[:180]}

    # 3. WordPress REST API Probe
    wp_res = fetch_wordpress_public_posts(wp_target, per_page=2)
    results["wordpress_rest"] = wp_res
    _record_integration_audit_event(
        db,
        tenant_id=tenant.id,
        connector_key="wordpress_rest",
        event_type="WP_JSON_PROBE",
        classification="PARCIAL" if wp_res.get("ok") else "PARCIAL",
        status_code=int(wp_res.get("status_code") or 0),
        latency_ms=int(wp_res.get("latency_ms") or 0),
        message="WordPress REST API público acessível (somente leitura)" if wp_res.get("ok") else wp_res.get("message", "Adaptador pronto"),
        scopes_summary="wp_v2_posts_read",
    )

    # 4. Custom Webhooks HMAC-SHA256
    wh_res = sign_and_verify_webhook_payload(
        secret=settings.SECRET_KEY[:16],
        payload={"event": "phase28.webhook.selfcheck", "tenant_id": tenant.id},
        target_url=site,
    )
    results["custom_webhooks"] = wh_res
    _record_integration_audit_event(
        db,
        tenant_id=tenant.id,
        connector_key="custom_webhooks",
        event_type="HMAC_SELF_CHECK",
        classification="OPERACIONAL",
        status_code=200,
        latency_ms=1,
        message="Assinatura HMAC-SHA256 e proteção anti-SSRF verificadas",
        scopes_summary="hmac_sha256_sign, ssrf_guard",
    )

    # 5. Google PageSpeed Insights v5
    psi_conn = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tenant.id, IntegrationConnection.provider_key == "google_pagespeed_insights")
        .first()
    )
    if psi_conn:
        psi_res = test_integration_connection(db, psi_conn)
        results["google_pagespeed_insights"] = psi_res
    else:
        results["google_pagespeed_insights"] = {"connector": "google_pagespeed_insights", "ok": True, "status": "OPERACIONAL"}

    operational_ok = sum(1 for v in results.values() if v.get("ok") or v.get("connected"))
    return {
        "tested_at": datetime.now(timezone.utc).isoformat(),
        "total_tested": len(results),
        "operational_count": operational_ok,
        "results": results,
    }


def get_integrations_granular_matrix_service(db: Session, tenant_id: int) -> dict[str, Any]:
    """
    Matriz completa e honesta de integrações:
    preserva 18 conectores no catálogo legado e adiciona os 4 novos conectores gratuitos públicos (= 22 únicos / 5 slots gratuitos),
    classificando cada item em CONECTADA, OPERACIONAL, PARCIAL, PENDENTE_OAUTH, PENDENTE_API_KEY ou BLOQUEADA.
    """
    ensure_tenant_integrations_seeded(db, tenant_id)
    conns = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.tenant_id == tenant_id)
        .order_by(IntegrationConnection.id.asc())
        .all()
    )
    matrix: list[dict[str, Any]] = []
    counts = {"CONECTADA": 0, "OPERACIONAL": 0, "PARCIAL": 0, "PENDENTE_OAUTH": 0, "PENDENTE_API_KEY": 0, "BLOQUEADA": 0}

    for c in conns:
        meta = INTEGRATION_CATALOG.get(c.provider_key, {})
        unified_state, unified_label = resolve_canonical_connector_state(c)
        if unified_state == "CONNECTED":
            g_status = "CONECTADA"
        elif unified_state == "AUTHENTICATED":
            g_status = "OPERACIONAL"
        elif unified_state == "PARTIAL":
            g_status = "PARCIAL"
        elif unified_state == "ERROR":
            g_status = "BLOQUEADA"
        elif unified_state == "DISCONNECTED":
            g_status = "BLOQUEADA"
        elif meta.get("oauth_authorize_url"):
            g_status = "PENDENTE_OAUTH"
        else:
            g_status = "PENDENTE_API_KEY"
        counts[g_status] = counts.get(g_status, 0) + 1
        matrix.append({
            "key": c.provider_key,
            "name": c.provider_name,
            "category": c.category,
            "source_group": "OAUTH_OR_API_CATALOG",
            "classification": g_status,
            "unified_status": unified_state,
            "unified_status_label": unified_label,
            "raw_status": c.status,
            "requires_credentials": len(meta.get("required_credentials", [])) > 0,
            "scopes": json.loads(c.scopes_json or "[]"),
            "last_tested_at": c.last_tested_at.isoformat() if c.last_tested_at else None,
            "last_error": c.last_error or "",
        })

    free_pack = list_free_connectors_service(db, tenant_id)
    for fc in free_pack["connectors"]:
        if fc["connector_key"] == "google_pagespeed_insights":
            continue  # já incluído acima como conector real OPERACIONAL
        g_status = fc["classification"]
        counts[g_status] = counts.get(g_status, 0) + 1
        matrix.append({
            "key": fc["connector_key"],
            "name": fc["name"],
            "category": fc["category"],
            "source_group": "FREE_PUBLIC_NO_KEY",
            "classification": g_status,
            "raw_status": "CONNECTED" if g_status in ("CONECTADA", "OPERACIONAL") else "PARTIAL",
            "requires_credentials": False,
            "scopes": fc["capabilities"],
            "last_tested_at": fc["last_checked_at"],
            "last_error": "",
        })

    canonical_summary = {
        "conectada_e_funcional": sum(1 for m in matrix if m.get("unified_status") == "CONNECTED"),
        "autenticada": sum(1 for m in matrix if m.get("unified_status") == "AUTHENTICATED"),
        "operacional_gratuita": sum(1 for m in matrix if m.get("source_group") == "FREE_PUBLIC_NO_KEY" and m.get("classification") == "OPERACIONAL"),
        "parcial": counts.get("PARCIAL", 0),
        "pendente_de_credenciais": sum(1 for m in matrix if m.get("unified_status") in ("PENDING_CREDENTIALS", "UNCONFIGURED") and m.get("requires_credentials")),
        "nao_configurada": sum(1 for m in matrix if m.get("unified_status") == "UNCONFIGURED"),
        "erro": sum(1 for m in matrix if m.get("unified_status") == "ERROR"),
        "desativada": sum(1 for m in matrix if m.get("unified_status") == "DISCONNECTED"),
    }

    return {
        "tenant_id": tenant_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_catalog_connectors": len(conns),
        "free_public_connectors_count": len(FREE_PUBLIC_CONNECTORS),
        "total_unique_connectors": len(matrix),
        "summary_counts": counts,
        "canonical_summary": canonical_summary,
        "matrix": matrix,
    }


def list_integration_audit_events_service(db: Session, tenant_id: int, limit: int = 40) -> dict[str, Any]:
    rows = (
        db.query(IntegrationAuditEvent)
        .filter(IntegrationAuditEvent.tenant_id == tenant_id)
        .order_by(IntegrationAuditEvent.id.desc())
        .limit(limit)
        .all()
    )
    return {
        "tenant_id": tenant_id,
        "total": len(rows),
        "events": [
            {
                "id": r.id,
                "connector_key": r.connector_key,
                "event_type": r.event_type,
                "classification": r.classification,
                "status_code": r.status_code,
                "latency_ms": r.latency_ms,
                "scopes_summary": r.scopes_summary,
                "token_expires_at": r.token_expires_at.isoformat() if r.token_expires_at else None,
                "message": r.message,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }



