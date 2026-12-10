"""Suíte completa (WhatsApp Experience 2.0 + Lead Discovery 2.0 — v2.9.0) cobrindo Seções 16 e 17."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.mkdtemp(prefix="ugos_v290_")) / "v290_test.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.as_posix()}")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "2500")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal
from app.main import app
from app.models.entities import CRMLead, LocalLead, LocalLeadInteraction, LocalProspectingConfig, User
from app.services.local_leads.connectors import (
    DiscoveredBusiness,
    OpenStreetMapConnector,
    WebsiteConnector,
    parse_natural_prospecting_query,
)
from app.services.local_leads.engine import (
    process_communication_queue,
    run_local_discovery_search,
)
from app.services.local_leads.phone_and_scoring import normalize_phone
from app.services.local_leads.scheduler_jobs import run_local_leads_routine
from app.services.local_leads.whatsapp_provider import OfficialMetaWhatsAppProvider

RUN_SUFFIX = uuid.uuid4().hex[:6]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, tag: str) -> tuple[str, int, str]:
    em = f"v290.{tag}.{RUN_SUFFIX}@empresa.com.br"
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": em,
            "password": "Strong#V290Pass!",
            "full_name": f"Gestor {tag}",
            "company_name": f"Empresa {tag} {RUN_SUFFIX} Ltda",
        },
    )
    assert r.status_code in (200, 201), r.text
    d = r.json()
    return d["access_token"], int(d["tenant"]["id"]), em


class _FakeResp:
    def __init__(self, status_code: int, text: str = "", json_data=None, headers=None, url: str = "https://exemplo.com.br"):
        self.status_code = status_code
        self.text = text
        self._json = json_data
        self.headers = headers or {}
        self.url = url

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            req = httpx.Request("GET", self.url)
            raise httpx.HTTPStatusError(f"HTTP {self.status_code}", request=req, response=httpx.Response(self.status_code, request=req))


def _fake_client_factory(handler):
    class _C:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get(self, url, **kw):
            return handler("GET", url, **kw)

        def post(self, url, **kw):
            return handler("POST", url, **kw)

    return _C


def test_01_natural_query_parser_categories_timeouts_and_empty_truth(client: TestClient):
    """Testa parser natural, múltiplas categorias brasileiras, fonte indisponível, timeout e resultado vazio sem inventar dados."""
    p = parse_natural_prospecting_query(query_text="Oficinas mecânicas em Bauru - SP")
    assert p["category"] == "Oficinas mecânicas"
    assert p["city"] == "Bauru"
    assert p["state"] == "SP"

    p2 = parse_natural_prospecting_query(query_text="Clínicas odontológicas em Campinas, SP")
    assert p2["category"] == "Clínicas odontológicas"
    assert p2["city"] == "Campinas" and p2["state"] == "SP"

    tok, tid, _ = _register(client, "search_truth")

    # Simula fonte OpenStreetMap com Timeout em Overpass/Nominatim/Photon -> retorna vazio explicando o motivo real
    def _timeout_handler(method, url, **kw):
        if "nominatim" in url and "q=Bauru" in str(kw.get("params") or ""):
            return _FakeResp(
                200,
                json_data=[{"lat": "-22.31", "lon": "-49.06", "boundingbox": ["-22.4", "-22.2", "-49.2", "-48.9"]}],
            )
        raise httpx.ReadTimeout("Simulated read timeout")

    with patch("app.services.local_leads.connectors.validate_public_http_url", side_effect=lambda u: u):
        with patch("app.services.local_leads.connectors.httpx.Client", _fake_client_factory(_timeout_handler)):
            r_empty = client.post(
                "/api/v1/local-leads/search",
                headers=_h(tok),
                json={"query_text": "Imobiliárias em Bauru - SP", "sources": ["openstreetmap"]},
            )
    assert r_empty.status_code == 200
    body = r_empty.json()
    assert body["found_count"] == 0
    assert body["leads"] == []
    assert body["helpful_explanation"]
    assert body["source_summary"]["openstreetmap"]["status"] == "UNAVAILABLE"
    assert any("openstreetmap" in e.lower() for e in body["errors"])


def test_02_google_places_financial_guard_errors_pagination_and_retention(client: TestClient):
    """
    Testa controle financeiro obrigatório Google Places (NÃO CONFIGURADO / AGUARDANDO CREDENCIAIS /
    AGUARDANDO AUTORIZAÇÃO COBRANÇA), erros oficiais, paginação, conexão válida e políticas de retenção.
    """
    tok, tid, _ = _register(client, "gp_guard")

    # 1. Inicial -> NAO_CONFIGURADO e inclui divulgação financeira completa
    st0 = client.get("/api/v1/local-leads/google-places/status", headers=_h(tok))
    assert st0.status_code == 200
    d0 = st0.json()
    assert d0["state_code"] == "NAO_CONFIGURADO"
    assert d0["billing_authorized"] is False
    assert d0["usable_for_search"] is False
    assert len(d0["financial_disclosure"]["skus_triggered"]) >= 4
    assert len(d0["financial_disclosure"]["free_alternatives"]) >= 3

    # 2. Ausência do Google não bloqueia fontes gratuitas
    mock_osm = [
        DiscoveredBusiness(
            business_name="Auto Mecânica Bauru Gratuita",
            category="Oficinas mecânicas",
            phone_original="(14) 99111-2233",
            address="Av. Nações Unidas, 500",
            city="Bauru",
            state="SP",
            source_name="openstreetmap",
            source_url="https://www.openstreetmap.org/node/101",
        )
    ]
    with patch.object(OpenStreetMapConnector, "discover", return_value=mock_osm):
        r_mixed = client.post(
            "/api/v1/local-leads/search",
            headers=_h(tok),
            json={"query_text": "Oficinas mecânicas em Bauru - SP", "sources": ["google_places", "openstreetmap"]},
        )
    assert r_mixed.status_code == 200
    mj = r_mixed.json()
    assert mj["found_count"] == 1
    assert mj["source_summary"]["google_places"]["status"] == "NAO_CONFIGURADO"
    assert mj["leads"][0]["source_name"] == "openstreetmap"

    # 3. API Key salva SEM autorização de cobrança -> AGUARDANDO_AUTORIZACAO_COBRANCA e teste bloqueado
    cfg1 = client.post(
        "/api/v1/local-leads/google-places/configure",
        headers=_h(tok),
        json={"api_key": "fake-google-places-key-demo", "billing_authorized": False, "enabled": True},
    )
    assert cfg1.status_code == 200
    assert cfg1.json()["state_code"] == "AGUARDANDO_AUTORIZACAO_COBRANCA"
    assert cfg1.json()["usable_for_search"] is False

    t_blocked = client.post("/api/v1/local-leads/google-places/test", headers=_h(tok))
    assert t_blocked.status_code == 200 and t_blocked.json()["ok"] is False
    assert t_blocked.json()["status_code"] == "AGUARDANDO_AUTORIZACAO_COBRANCA"

    # 4. Autorização expressa de cobrança -> TESTE_CONEXAO_APROVADO com mock oficial + erros de autenticação 401/403
    client.post(
        "/api/v1/local-leads/google-places/configure",
        headers=_h(tok),
        json={"api_key": "fake-google-places-key-demo", "billing_authorized": True, "enabled": True, "max_calls_per_day": 10},
    )

    with patch("app.services.local_leads.google_places.httpx.Client", _fake_client_factory(lambda m, u, **kw: _FakeResp(401, json_data={"error": {"status": "UNAUTHENTICATED", "message": "Invalid key"}}))):
        t_err = client.post("/api/v1/local-leads/google-places/test", headers=_h(tok))
        assert t_err.status_code == 200 and t_err.json()["ok"] is False
        assert t_err.json()["api_error_code"] == "UNAUTHENTICATED"

    with patch("app.services.local_leads.google_places.httpx.Client", _fake_client_factory(lambda m, u, **kw: _FakeResp(200, json_data={"places": [{"id": "ChIJ_test"}]}))):
        t_ok = client.post("/api/v1/local-leads/google-places/test", headers=_h(tok))
        assert t_ok.status_code == 200 and t_ok.json()["ok"] is True
        assert t_ok.json()["status_code"] == "TESTE_CONEXAO_APROVADO"

    # 5. Paginação nextPageToken em searchText Google Places + retenção de 30 dias & não redistribuição CSV
    call_idx = {"n": 0}

    def _paginated_places(method, url, **kw):
        call_idx["n"] += 1
        if call_idx["n"] == 1:
            return _FakeResp(
                200,
                json_data={
                    "places": [
                        {
                            "id": "ChIJ_BAURU_01",
                            "displayName": {"text": "Oficina Google Bauru Um"},
                            "formattedAddress": "Rua Duque de Caxias, 100 - Bauru, SP",
                            "nationalPhoneNumber": "(14) 3222-1001",
                            "websiteUri": "https://oficinabaure1.exemplo.com.br",
                            "googleMapsUri": "https://maps.google.com/?cid=101",
                            "location": {"latitude": -22.315, "longitude": -49.06},
                            "primaryType": "car_repair",
                        }
                    ],
                    "nextPageToken": "PAGE_2_TOKEN",
                },
            )
        return _FakeResp(
            200,
            json_data={
                "places": [
                    {
                        "id": "ChIJ_BAURU_02",
                        "displayName": {"text": "Oficina Google Bauru Dois"},
                        "formattedAddress": "Av. Rodrigues Alves, 200 - Bauru, SP",
                        "nationalPhoneNumber": "(14) 3222-1002",
                        "googleMapsUri": "https://maps.google.com/?cid=102",
                        "location": {"latitude": -22.319, "longitude": -49.07},
                        "primaryType": "car_repair",
                    }
                ]
            },
        )

    with patch("app.services.local_leads.google_places.httpx.Client", _fake_client_factory(_paginated_places)):
        r_gp = client.post(
            "/api/v1/local-leads/search",
            headers=_h(tok),
            json={"city": "Bauru", "state": "SP", "category": "Oficinas mecânicas", "max_results": 20, "sources": ["google_places"]},
        )
    assert r_gp.status_code == 200
    gp_body = r_gp.json()
    assert gp_body["found_count"] == 2
    assert call_idx["n"] == 2
    assert all(l["source_name"] == "google_places" for l in gp_body["leads"])
    assert all(l["retention_policy_type"] == "GOOGLE_MAPS_PLATFORM_LIMITED" for l in gp_body["leads"])

    # Exportação CSV respeita retenção/não redistribuição Google Maps Platform
    csv_res = client.get("/api/v1/local-leads/export", headers=_h(tok))
    assert csv_res.status_code == 200
    assert "ChIJ_BAURU_01" in csv_res.text
    assert "Oficina Google Bauru Um" not in csv_res.text  # conteúdo protegido Google não é redistribuído no CSV
    assert "Auto Mecânica Bauru Gratuita" in csv_res.text  # fonte aberta exportada normalmente

    # Simular expiração > 30 dias -> rotina consent_audit purga lat/lng mantendo google_place_id
    db = SessionLocal()
    try:
        gp_row = db.query(LocalLead).filter(LocalLead.tenant_id == tid, LocalLead.google_place_id == "ChIJ_BAURU_01").first()
        gp_row.retention_until = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
        db.commit()
        run_local_leads_routine(db, "local_leads_consent_audit", tenant_id=tid)
        db.refresh(gp_row)
        assert gp_row.latitude is None and gp_row.longitude is None
        assert gp_row.google_place_id == "ChIJ_BAURU_01"
    finally:
        db.close()

    # Desativar limpa credenciais e bloqueia
    disc = client.post("/api/v1/local-leads/google-places/disconnect", headers=_h(tok))
    assert disc.status_code == 200 and disc.json()["state_code"] == "DESATIVADO"


def test_03_smart_deduplication_possible_duplicate_website_email_enrichment_and_crm_batch(client: TestClient):
    """
    Testa deduplicação multi-critério (domínio próprio, sem fusão cega em nome parecido -> POSSIBLE_DUPLICATE),
    enriquecimento de e-mail/telefone em site respeitando robots.txt + redirect seguro, e lote CRM sem auto-consentimento.
    """
    tok, tid, owner_email = _register(client, "dedup_batch")

    # 1. Empresas sem telefone, com site, e possível duplicado por nome parecido sem mesmo telefone
    items_batch_1 = [
        DiscoveredBusiness(
            business_name="Oficina Mecânica União Paulista Ltda",
            category="Oficinas mecânicas",
            phone_original="(14) 3212-8800",
            address="Av. Paulista, 100",
            city="Bauru",
            state="SP",
            website="https://uniao-mecanica.exemplo.com.br",
            source_name="openstreetmap",
            source_url="https://www.openstreetmap.org/node/501",
            external_source_id="node/501",
        ),
        DiscoveredBusiness(
            business_name="Oficina Sem Fone Bauru",
            category="Oficinas mecânicas",
            phone_original="",
            address="Rua Bandeirantes, 22",
            city="Bauru",
            state="SP",
            website="http://semfone.exemplo.com.br",
            source_name="openstreetmap",
            source_url="https://www.openstreetmap.org/node/502",
            external_source_id="node/502",
        ),
    ]
    with patch.object(OpenStreetMapConnector, "discover", return_value=items_batch_1):
        r1 = client.post(
            "/api/v1/local-leads/search",
            headers=_h(tok),
            json={"city": "Bauru", "state": "SP", "category": "Oficinas mecânicas", "sources": ["openstreetmap"]},
        )
    assert r1.status_code == 200 and r1.json()["new_count"] == 2

    # Segunda busca traz empresa de nome muito parecido com telefone distinto -> deve marcar POSSIBLE_DUPLICATE sem auto-merge!
    items_batch_2 = [
        DiscoveredBusiness(
            business_name="Centro Automotivo União Paulista",
            category="Oficinas mecânicas",
            phone_original="(14) 99777-3344",
            address="Av. Paulista, 102",
            city="Bauru",
            state="SP",
            source_name="openstreetmap",
            source_url="https://www.openstreetmap.org/node/503",
            external_source_id="node/503",
        )
    ]
    with patch.object(OpenStreetMapConnector, "discover", return_value=items_batch_2):
        r2 = client.post(
            "/api/v1/local-leads/search",
            headers=_h(tok),
            json={"city": "Bauru", "state": "SP", "category": "Oficinas mecânicas", "sources": ["openstreetmap"]},
        )
    assert r2.status_code == 200
    j2 = r2.json()
    assert j2["possible_duplicate_count"] == 1
    dup_lead = j2["leads"][0]
    assert dup_lead["duplicate_status"] == "POSSIBLE_DUPLICATE"
    assert dup_lead["phone_verification_status"] == "WHATSAPP_UNVERIFIED"
    assert dup_lead["whatsapp_confirmed"] is False

    # Confirmar que são únicas via endpoint de resolução
    r_res = client.post(
        f"/api/v1/local-leads/{dup_lead['id']}/resolve-duplicate",
        headers=_h(tok),
        json={"action": "CONFIRM_UNIQUE"},
    )
    assert r_res.status_code == 200 and r_res.json()["lead"]["duplicate_status"] == "UNIQUE"

    # Enriquecimento do lead sem telefone via WebsiteConnector (redirect HTTP -> HTTPS + mailto + tel)
    semfone = next(x for x in client.get("/api/v1/local-leads?has_phone=false", headers=_h(tok)).json()["items"])

    def _web_enrich_http(method, url, **kw):
        if url.endswith("/robots.txt"):
            return _FakeResp(200, text="User-agent: *\nAllow: /\n")
        if url.startswith("http://"):
            return _FakeResp(301, headers={"location": "https://semfone.exemplo.com.br/contato"}, url=url)
        html = """
        <html><body><h1>Oficina Sem Fone Bauru</h1>
        <a href="tel:+551432004455">Ligar</a>
        <a href="mailto:contato@semfone.exemplo.com.br">Email</a>
        <a href="https://wa.me/5514998887766">WhatsApp</a>
        </body></html>
        """
        return _FakeResp(200, text=html, url=url)

    with patch("app.services.local_leads.connectors.validate_public_http_url", side_effect=lambda u: u):
        with patch("app.services.local_leads.connectors.httpx.Client", _fake_client_factory(_web_enrich_http)):
            r_enr = client.post(f"/api/v1/local-leads/{semfone['id']}/enrich", headers=_h(tok))
    assert r_enr.status_code == 200 and r_enr.json()["ok"] is True
    enr_lead = r_enr.json()["lead"]
    assert enr_lead["phone_e164"] == "+551432004455"
    assert enr_lead["email"] == "contato@semfone.exemplo.com.br"
    # Enriquecimento NÃO marca consentimento automático!
    assert enr_lead["whatsapp_status"] == "UNVERIFIED"

    # Promoção em lote para CRM com responsável e classificação, preservando consent_lgpd=False sem consentimento
    all_ids = [x["id"] for x in client.get("/api/v1/local-leads", headers=_h(tok)).json()["items"]]
    r_batch = client.post(
        "/api/v1/local-leads/promote-batch",
        headers=_h(tok),
        json={"lead_ids": all_ids, "assigned_to_email": owner_email, "pipeline_stage": "QUALIFICATION", "classification": "QUALIFIED"},
    )
    assert r_batch.status_code == 200 and r_batch.json()["promoted_count"] == len(all_ids)
    # Reenvio idempotente não duplica no CRM
    r_batch2 = client.post("/api/v1/local-leads/promote-batch", headers=_h(tok), json={"lead_ids": all_ids})
    assert r_batch2.status_code == 200 and r_batch2.json()["promoted_count"] == 0 and r_batch2.json()["already_in_crm_count"] == len(all_ids)

    db = SessionLocal()
    try:
        crm_rows = db.query(CRMLead).filter(CRMLead.tenant_id == tid).all()
        assert len(crm_rows) == len(all_ids)
        assert all(c.consent_lgpd is False for c in crm_rows)
        assert all(c.assigned_to_email == owner_email for c in crm_rows)
    finally:
        db.close()


def test_04_whatsapp_20_guided_setup_8steps_assisted_manual_and_signed_webhooks(client: TestClient):
    """
    Cobre todos os cenários WhatsApp Seção 17:
    sem credenciais (Modo Assistido), credencial inválida (401), conexão válida, envio manual sem auto-sent + confirmação manual,
    fila + retry + idempotência, webhook GET/POST válido vs assinatura inválida, atualização delivered/read/WHATSAPP_CONFIRMED e opt-out automático SAIR.
    """
    tok_a, tid_a, _ = _register(client, "wa_a")
    tok_b, tid_b, _ = _register(client, "wa_b")

    # 1. Sem credenciais -> MODO_ASSISTIDO / CREDENCIAIS_AUSENTES
    st0 = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok_a))
    assert st0.status_code == 200
    assert st0.json()["whatsapp_status"]["status"] == "PENDING_CONFIGURATION"
    assert st0.json()["whatsapp_status"]["auto_send_enabled"] is False
    assert st0.json()["whatsapp_status"]["connection_state"] == "CREDENCIAIS_AUSENTES"

    # Criar lead em Tenant A e conceder consentimento
    db = SessionLocal()
    try:
        ld = LocalLead(
            tenant_id=tid_a,
            business_name="Oficina WhatsApp Bauru",
            category="Oficinas mecânicas",
            phone_original="(14) 99123-7788",
            phone_e164="+5514991237788",
            phone_country="BR",
            phone_type="MOBILE",
            phone_valid=True,
            phone_verification_status="WHATSAPP_UNVERIFIED",
            city="Bauru",
            state="SP",
            source_name="openstreetmap",
            source_url="https://www.openstreetmap.org/node/991",
            qualification_score=90,
            status="QUALIFIED",
        )
        db.add(ld)
        db.commit()
        db.refresh(ld)
        lead_id = ld.id
    finally:
        db.close()

    # Tentar confirmar envio sem consentimento ou sem confirm_send -> bloqueado
    assert client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok_a),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Oi", "confirm_send": True},
    ).status_code == 403

    client.post(
        f"/api/v1/local-leads/{lead_id}/consent",
        headers=_h(tok_a),
        json={"consent_status": "GRANTED", "consent_source": "Site", "consent_evidence": "Form #290", "purpose": "Orçamento"},
    )
    assert client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok_a),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Oi", "confirm_send": False},
    ).status_code == 400

    # 2. Modo Assistido prepara link (PREPARED) -> marcar abertura (WHATSAPP_OPENED) -> confirmar manualmente (MANUAL_CONFIRMED_SENT)
    r_man = client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok_a),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Olá Oficina WhatsApp Bauru!", "confirm_send": True},
    )
    assert r_man.status_code == 200
    mj = r_man.json()
    assert mj["status"] == "PREPARED_MANUAL"
    assert mj["delivery_status"] == "PREPARED"
    assert mj["auto_sent"] is False
    assert "wa.me/5514991237788" in mj["manual_whatsapp_link"]
    ix_id = mj["interaction_id"]

    r_open = client.post(f"/api/v1/local-leads/interactions/{ix_id}/mark-opened", headers=_h(tok_a))
    assert r_open.status_code == 200 and r_open.json()["delivery_status"] == "WHATSAPP_OPENED"

    # Confirmar envio manual -> muda para MANUAL_CONFIRMED_SENT e incrementa métrica
    r_conf = client.post(
        f"/api/v1/local-leads/interactions/{ix_id}/confirm-manual-sent",
        headers=_h(tok_a),
        json={"note": "Enviado no WhatsApp Web manualmente"},
    )
    assert r_conf.status_code == 200 and r_conf.json()["delivery_status"] == "MANUAL_CONFIRMED_SENT"
    # Multi-tenant isolation na confirmação manual: Tenant B não pode confirmar interação de A
    assert client.post(
        f"/api/v1/local-leads/interactions/{ix_id}/confirm-manual-sent",
        headers=_h(tok_b),
        json={"note": "Tentativa cruzada"},
    ).status_code == 404

    # 3. Configurar Meta API com credencial inválida -> ERRO_AUTENTICACAO
    app_secret = f"meta_app_secret_{RUN_SUFFIX}"
    verify_tok = f"verify_tok_{RUN_SUFFIX}"
    with patch(
        "app.services.local_leads.whatsapp_provider.httpx.Client",
        _fake_client_factory(lambda m, u, **kw: _FakeResp(401, json_data={"error": {"message": "Invalid OAuth token"}})),
    ):
        r_bad = client.post(
            "/api/v1/local-leads/whatsapp/configure",
            headers=_h(tok_a),
            json={
                "phone_number_id": "109988776655",
                "waba_id": "209988776655",
                "access_token": "invalid-meta-token",
                "app_secret": app_secret,
                "verify_token": verify_tok,
            },
        )
    assert r_bad.status_code == 200 and r_bad.json()["ok"] is False
    assert r_bad.json()["status"]["connection_state"] == "ERRO_AUTENTICACAO"

    # 4. Configurar com validação Meta aprovada -> INTEGRACAO_OPERACIONAL
    def _valid_meta_graph(method, url, **kw):
        if "/message_templates" in url:
            return _FakeResp(200, json_data={"data": [{"name": "apresentacao_b2b", "status": "APPROVED"}]})
        if "/109988776655" in url and method == "GET":
            return _FakeResp(200, json_data={"display_phone_number": "+55 14 3200-9900", "verified_name": "Union Automotivo", "quality_rating": "GREEN"})
        if "/messages" in url and method == "POST":
            return _FakeResp(200, json_data={"messages": [{"id": "wamid.HBgMNTU1NDk5MTIzNzc4OBUCABEY"}]})
        return _FakeResp(404)

    with patch("app.services.local_leads.whatsapp_provider.httpx.Client", _fake_client_factory(_valid_meta_graph)):
        r_good = client.post(
            "/api/v1/local-leads/whatsapp/configure",
            headers=_h(tok_a),
            json={
                "phone_number_id": "109988776655",
                "waba_id": "209988776655",
                "access_token": "valid-meta-token-test",
                "app_secret": app_secret,
                "verify_token": verify_tok,
            },
        )
    assert r_good.status_code == 200 and r_good.json()["ok"] is True
    assert r_good.json()["status"]["connection_state"] == "INTEGRACAO_OPERACIONAL"
    assert r_good.json()["status"]["business_phone_display"] == "+55 14 3200-9900"

    # Enfileirar mensagem oficial e processar fila dentro do horário comercial (mocking horário comercial e HTTP Meta)
    q_res = client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok_a),
        json={"channel": "WHATSAPP_OFFICIAL", "custom_message": "Olá via API Oficial", "idempotency_key": f"wa20-{RUN_SUFFIX}"},
    )
    assert q_res.status_code == 200 and q_res.json()["status"] == "QUEUED"

    base_day = (datetime.now(timezone.utc) + timedelta(days=3)).replace(hour=14, minute=0, second=0, microsecond=0)
    while base_day.weekday() >= 5:
        base_day += timedelta(days=1)
    monday_utc = base_day
    db = SessionLocal()
    try:
        prov = OfficialMetaWhatsAppProvider(db, tid_a)
        with patch("app.services.local_leads.whatsapp_provider.httpx.Client", _fake_client_factory(_valid_meta_graph)):
            proc = process_communication_queue(db, tenant_id=tid_a, actor="test", provider=prov, now_utc=monday_utc)
        assert proc["sent"] == 1
        # Separação aceita vs entregue antes do webhook
        hub = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok_a)).json()
        assert hub["metrics"]["accepted_by_provider"] >= 1
        assert hub["metrics"]["delivered"] == 0
    finally:
        db.close()

    # 5. Webhooks GET verify válido vs inválido
    r_wh_bad = client.get("/api/v1/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=errado&hub.challenge=12345")
    assert r_wh_bad.status_code == 403
    r_wh_ok = client.get(f"/api/v1/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token={verify_tok}&hub.challenge=987654")
    assert r_wh_ok.status_code == 200 and r_wh_ok.text == "987654"

    # 6. Webhook POST assinatura inválida -> 403; assinatura válida HMAC-SHA256 atualiza delivered/read e confirma WhatsApp!
    delivered_payload = json.dumps({
        "object": "whatsapp_business_account",
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": "109988776655"},
                    "statuses": [
                        {"id": "wamid.HBgMNTU1NDk5MTIzNzc4OBUCABEY", "status": "delivered"},
                        {"id": "wamid.HBgMNTU1NDk5MTIzNzc4OBUCABEY", "status": "read"},
                    ],
                }
            }]
        }],
    }).encode("utf-8")

    r_sig_bad = client.post(
        "/api/v1/webhooks/whatsapp",
        content=delivered_payload,
        headers={"X-Hub-Signature-256": "sha256=deadbeef", "Content-Type": "application/json"},
    )
    assert r_sig_bad.status_code == 403

    valid_sig = "sha256=" + hmac.new(app_secret.encode("utf-8"), delivered_payload, hashlib.sha256).hexdigest()
    r_sig_ok = client.post(
        "/api/v1/webhooks/whatsapp",
        content=delivered_payload,
        headers={"X-Hub-Signature-256": valid_sig, "Content-Type": "application/json"},
    )
    assert r_sig_ok.status_code == 200 and r_sig_ok.json()["statuses_updated"] == 2

    hub_after = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok_a)).json()
    assert hub_after["metrics"]["delivered"] >= 1
    assert hub_after["metrics"]["read"] >= 1
    lead_detail = client.get(f"/api/v1/local-leads/{lead_id}", headers=_h(tok_a)).json()
    assert lead_detail["whatsapp_confirmed"] is True
    assert lead_detail["phone_verification_status"] == "WHATSAPP_CONFIRMED"

    # 7. Resposta inbound "SAIR" via webhook assinado dispara Opt-Out LGPD automático
    sair_payload = json.dumps({
        "object": "whatsapp_business_account",
        "entry": [{
            "changes": [{
                "value": {
                    "metadata": {"phone_number_id": "109988776655"},
                    "messages": [
                        {"id": f"wamid.in.{RUN_SUFFIX}", "from": "5514991237788", "text": {"body": "SAIR"}}
                    ],
                }
            }]
        }],
    }).encode("utf-8")
    sig_sair = "sha256=" + hmac.new(app_secret.encode("utf-8"), sair_payload, hashlib.sha256).hexdigest()
    r_sair = client.post(
        "/api/v1/webhooks/whatsapp",
        content=sair_payload,
        headers={"X-Hub-Signature-256": sig_sair, "Content-Type": "application/json"},
    )
    assert r_sair.status_code == 200 and r_sair.json()["auto_opt_outs"] == 1
    lead_after_sair = client.get(f"/api/v1/local-leads/{lead_id}", headers=_h(tok_a)).json()
    assert lead_after_sair["status"] == "OPT_OUT"
    assert lead_after_sair["whatsapp_status"] == "OPT_OUT"


def test_05_config_auto_send_disabled_by_default_and_tenant_isolation(client: TestClient):
    """Confirma que envio automático e follow-up vêm DESATIVADOS por padrão e configurações são isoladas por tenant."""
    tok_a, _tid_a, _ = _register(client, "cfg_a")
    tok_b, _tid_b, _ = _register(client, "cfg_b")

    cfg_a = client.get("/api/v1/local-leads/config", headers=_h(tok_a)).json()
    assert cfg_a["auto_send_enabled"] is False
    assert cfg_a["auto_followup_enabled"] is False

    # Tenant A conecta Google Places e WhatsApp; Tenant B continua não configurado!
    client.post(
        "/api/v1/local-leads/google-places/configure",
        headers=_h(tok_a),
        json={"api_key": "fake-key-a", "billing_authorized": True, "enabled": True},
    )
    gp_b = client.get("/api/v1/local-leads/google-places/status", headers=_h(tok_b)).json()
    assert gp_b["state_code"] == "NAO_CONFIGURADO"
    assert gp_b["has_api_key"] is False
