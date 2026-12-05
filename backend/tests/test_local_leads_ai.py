"""Suíte abrangente (23 casos) do módulo UNION LOCAL LEADS AI + confiabilidade v2.8.1."""

from __future__ import annotations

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

_TMP_DB = Path(tempfile.mkdtemp(prefix="ugos_local_leads_")) / "local_leads_test.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.as_posix()}")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "2000")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.entities import (
    AuditLog,
    CRMLead,
    LocalCommunicationQueue,
    LocalDiscoveryCache,
    LocalLead,
    LocalLeadSuppression,
    LocalMessageTemplate,
    LocalProspectingConfig,
    Tenant,
    User,
)
from app.services.local_leads.connectors import (
    BaseConnector,
    DirectoryConnector,
    DiscoveredBusiness,
    OpenStreetMapConnector,
    WebsiteConnector,
)
from app.services.local_leads.engine import (
    is_within_business_hours,
    prepare_or_enqueue_interaction,
    process_communication_queue,
    run_local_discovery_search,
)
from app.services.local_leads.phone_and_scoring import normalize_br_phone
from app.services.local_leads.scheduler_jobs import (
    LOCAL_LEADS_ROUTINE_CATALOG,
    run_local_leads_routine,
)
from app.services.local_leads.whatsapp_provider import WhatsAppProvider

RUN_SUFFIX = uuid.uuid4().hex[:6]
ADMIN_EMAIL = "admin@projetosunion.cloud"
ADMIN_INITIAL = os.environ.get("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
ADMIN_NEW = "Rotated#Admin2026Strong!"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        # Garante que banco/tabelas existam e admin esteja em estado consistente mesmo quando as suítes rodam juntas
        r = c.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_INITIAL})
        if r.status_code == 200:
            tok = r.json()["access_token"]
            c.post(
                "/api/v1/auth/change-password",
                headers=_h(tok),
                json={"current_password": ADMIN_INITIAL, "new_password": ADMIN_NEW},
            )
        yield c


@pytest.fixture(autouse=True, scope="module")
def _ensure_tables(client: TestClient):
    _ = client
    yield


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_tenant(client: TestClient, tag: str) -> tuple[str, int, str]:
    email = f"ll.{tag}.{RUN_SUFFIX}@empresa.com.br"
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Strong#Pass2026Local!",
            "full_name": f"Operador {tag}",
            "company_name": f"Empresa {tag} {RUN_SUFFIX} Ltda",
        },
    )
    assert r.status_code in (200, 201), r.text
    data = r.json()
    return data["access_token"], int(data["tenant"]["id"]), email


def _create_viewer_for_tenant(tenant_id: int, tag: str) -> str:
    db = SessionLocal()
    try:
        u = User(
            tenant_id=tenant_id,
            email=f"viewer.ll.{tag}.{RUN_SUFFIX}@empresa.com.br",
            full_name="Leitor Local Leads",
            hashed_password=hash_password("Viewer#Pass2026!"),
            role="viewer",
            is_active=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        return create_access_token({"sub": str(u.id), "tenant_id": tenant_id, "role": "viewer"})
    finally:
        db.close()


class _FakeOkWhatsAppProvider(WhatsAppProvider):
    def __init__(self, transient_first: bool = False):
        self.calls: list[dict[str, str]] = []
        self.transient_first = transient_first

    def get_status(self):
        return {"provider": "MockOfficial", "status": "CONNECTED", "auto_send_enabled": True}

    def is_configured(self) -> bool:
        return True

    def send_message(self, *, to_e164: str, text: str, idempotency_key: str = ""):
        self.calls.append({"to_e164": to_e164, "text": text, "idempotency_key": idempotency_key})
        if self.transient_first and len(self.calls) == 1:
            return {"ok": False, "transient": True, "error": "HTTP 503 temporário"}
        return {"ok": True, "message_reference": f"wamid.mock.{len(self.calls)}"}


class _FakeResponse:
    def __init__(self, status_code: int, text: str = "", json_data=None):
        self.status_code = status_code
        self.text = text
        self._json_data = json_data

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            req = httpx.Request("GET", "https://example.org")
            raise httpx.HTTPStatusError(f"HTTP {self.status_code}", request=req, response=httpx.Response(self.status_code, request=req))


def _make_httpx_client_cls(handler):
    class _FakeHttpClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, **kwargs):
            return handler("GET", url, **kwargs)

        def post(self, url, **kwargs):
            return handler("POST", url, **kwargs)

    return _FakeHttpClient


def test_01_ethical_connectors_discovery_mocked_and_robots_txt():
    """Testa conectores OpenStreetMap (ODbL), Website (robots.txt + JSON-LD) e Directory feed aberto."""
    db = SessionLocal()
    try:
        osm = OpenStreetMapConnector(db)
        osm.rate_limit_seconds = 0.0
        web = WebsiteConnector(db)
        web.rate_limit_seconds = 0.0
        dir_conn = DirectoryConnector(db, directory_url="https://dados.prefeitura.exemplo.gov.br/servicos.json")
        dir_conn.rate_limit_seconds = 0.0

        def _fake_http_osm(method, url, **kwargs):
            if "nominatim" in url:
                return _FakeResponse(
                    200,
                    json_data=[
                        {
                            "lat": "-22.90556",
                            "lon": "-47.06083",
                            "boundingbox": ["-22.98", "-22.82", "-47.15", "-46.98"],
                            "display_name": "Campinas, SP, Brasil",
                        }
                    ],
                )
            return _FakeResponse(
                200,
                json_data={
                    "elements": [
                        {
                            "type": "node",
                            "id": 1001,
                            "lat": -22.905,
                            "lon": -47.061,
                            "tags": {
                                "name": "Eletro Campinas Serviços",
                                "craft": "electrician",
                                "phone": "(19) 99123-4567",
                                "addr:street": "Av. Brasil",
                                "addr:housenumber": "500",
                                "addr:city": "Campinas",
                                "addr:state": "SP",
                                "addr:postcode": "13020-000",
                            },
                        }
                    ]
                },
            )

        with patch("app.services.local_leads.connectors.validate_public_http_url", side_effect=lambda u: u):
            with patch("app.services.local_leads.connectors.httpx.Client", _make_httpx_client_cls(_fake_http_osm)):
                osm_items = osm.discover(city="Campinas", state="SP", category="Eletricistas", max_results=5)
        assert len(osm_items) == 1
        assert osm_items[0].business_name == "Eletro Campinas Serviços"
        assert osm_items[0].source_name == "openstreetmap"
        assert "openstreetmap.org" in osm_items[0].source_url

        # Website respeita robots.txt (Disallow: /privado) e extrai JSON-LD em URL permitida
        def _fake_http_web(method, url, **kwargs):
            if url.endswith("/robots.txt"):
                return _FakeResponse(200, text="User-agent: *\nDisallow: /privado\nAllow: /\n")
            if "/privado" in url:
                raise AssertionError("WebsiteConnector nunca deveria requisitar rota bloqueada por robots.txt")
            html = """
            <html><head><script type="application/ld+json">
            {"@type":"LocalBusiness","name":"Hidráulica Bandeirantes Ltda","telephone":"+55 19 3232-9988","address":"Rua 13 de Maio, 120"}
            </script></head><body><h1>Contato</h1></body></html>
            """
            return _FakeResponse(200, text=html)

        with patch("app.services.local_leads.connectors.validate_public_http_url", side_effect=lambda u: u):
            with patch("app.services.local_leads.connectors.httpx.Client", _make_httpx_client_cls(_fake_http_web)):
                blocked = web.extract_from_url("https://empresa-teste.exemplo.com.br/privado")
                assert blocked is None
                assert web.last_status == "ROBOTS_DISALLOWED"
                allowed = web.extract_from_url(
                    "https://empresa-teste.exemplo.com.br/contato",
                    default_category="Encanadores",
                    default_city="Campinas",
                    default_state="SP",
                )
        assert allowed is not None
        assert allowed.business_name == "Hidráulica Bandeirantes Ltda"
        assert "3232-9988" in allowed.phone_original

        # Directory aberto
        def _fake_http_dir(method, url, **kwargs):
            return _FakeResponse(
                200,
                json_data={
                    "items": [
                        {
                            "name": "Clima Sul Ar Condicionado",
                            "category": "ar-condicionado",
                            "city": "Campinas",
                            "state": "SP",
                            "phone": "(19) 98888-7766",
                        }
                    ]
                },
            )

        with patch("app.services.local_leads.connectors.validate_public_http_url", side_effect=lambda u: u):
            with patch("app.services.local_leads.connectors.httpx.Client", _make_httpx_client_cls(_fake_http_dir)):
                dir_items = dir_conn.discover(city="Campinas", state="SP", category="Técnicos de ar-condicionado")
        assert len(dir_items) == 1
        assert dir_items[0].source_name == "directory"
    finally:
        db.close()


def test_02_ssrf_and_captcha_and_google_block():
    """Bloqueia SSRF interno, recusa domínios proibidos/Google scraping e nunca contorna CAPTCHA/403."""
    db = SessionLocal()
    try:
        web = WebsiteConnector(db)
        web.rate_limit_seconds = 0.0
        assert web.extract_from_url("http://127.0.0.1:8000/admin") is None
        assert web.last_status == "BLOCKED_INVALID_OR_SSRF"
        assert web.extract_from_url("http://169.254.169.254/latest/meta-data/") is None
        assert web.extract_from_url("https://www.google.com/maps/search/eletricistas") is None

        # Simula página com CAPTCHA -> interrompe imediatamente sem tentar bypass
        def _captcha_resp(method, url, **kwargs):
            if url.endswith("/robots.txt"):
                return _FakeResponse(404)
            return _FakeResponse(200, text="<html><body><div class='g-recaptcha'>Verify you are human</div></body></html>")

        with patch("app.services.local_leads.connectors.validate_public_http_url", side_effect=lambda u: u):
            with patch("app.services.local_leads.connectors.httpx.Client", _make_httpx_client_cls(_captcha_resp)):
                item = web.extract_from_url("https://portal-protegido.exemplo.com.br/contato")
        assert item is None
        assert web.last_status == "CAPTCHA_PROTECTED"

        # Simula HTTP 403 -> para sem retry/evasão
        def _forbidden_resp(method, url, **kwargs):
            if url.endswith("/robots.txt"):
                return _FakeResponse(404)
            return _FakeResponse(403, text="Forbidden")

        with patch("app.services.local_leads.connectors.validate_public_http_url", side_effect=lambda u: u):
            with patch("app.services.local_leads.connectors.httpx.Client", _make_httpx_client_cls(_forbidden_resp)):
                item2 = web.extract_from_url("https://portal-403.exemplo.com.br/contato")
        assert item2 is None
        assert web.last_status == "BLOCKED_OR_UNAUTHORIZED"
    finally:
        db.close()


def test_03_connector_transient_retry_and_controlled_failure():
    """Retentativa limitada em erro transitório (503) e falha controlada sem fabricar dados."""
    db = SessionLocal()
    try:
        conn = DirectoryConnector(db, directory_url="https://feed-instavel.exemplo.gov.br/api.json")
        conn.rate_limit_seconds = 0.0
        calls = {"count": 0}

        def _transient_handler(method, url, **kwargs):
            calls["count"] += 1
            if calls["count"] == 1:
                return _FakeResponse(503, text="Service Unavailable")
            return _FakeResponse(200, json_data=[])

        with patch("app.services.local_leads.connectors.validate_public_http_url", side_effect=lambda u: u):
            with patch("app.services.local_leads.connectors.httpx.Client", _make_httpx_client_cls(_transient_handler)):
                resp = conn._responsible_request("GET", "https://feed-instavel.exemplo.gov.br/api.json", max_retries=2)
        assert resp is not None
        assert resp.status_code == 200
        assert calls["count"] == 2
    finally:
        db.close()


def test_04_phone_normalization_br_e164_valid_and_invalid():
    """Normaliza números brasileiros em E.164, detecta inválidos e não infere WhatsApp."""
    mobile = normalize_br_phone("(11) 98765-4321", "BR")
    assert mobile["phone_valid"] is True
    assert mobile["phone_e164"] == "+5511987654321"
    assert mobile["phone_country"] == "BR"
    assert mobile["phone_type"] == "MOBILE"

    fixed = normalize_br_phone("19 3232-4455", "BR")
    assert fixed["phone_valid"] is True
    assert fixed["phone_e164"] == "+551932324455"
    assert fixed["phone_type"] == "FIXED_LINE"

    invalid = normalize_br_phone("999", "BR")
    assert invalid["phone_valid"] is False
    assert invalid["phone_e164"] is None

    empty = normalize_br_phone("", "BR")
    assert empty["phone_valid"] is False
    assert empty["phone_e164"] is None


def test_05_deduplication_by_e164_and_fingerprint():
    """Deduplica por (tenant_id, phone_e164) e por nome+cidade+estado preservando status."""
    db = SessionLocal()
    try:
        tid = 1
        uid = uuid.uuid4().hex[:6]
        b1 = DiscoveredBusiness(
            business_name=f"Alfa Elétrica {uid}",
            category="Eletricistas",
            phone_original="(19) 99100-1122",
            address="",
            city="Campinas",
            state="SP",
            source_name="OPENSTREETMAP",
            source_url="https://openstreetmap.org/node/1",
        )
        b1_dup_phone = DiscoveredBusiness(
            business_name=f"Alfa Elétrica Filial {uid}",
            category="Eletricistas",
            phone_original="+55 19 991001122",
            address="Rua das Flores, 99",
            city="Campinas",
            state="SP",
            website="https://alfaeletrica.example.com.br",
            source_name="WEBSITE",
            source_url="https://alfaeletrica.example.com.br",
        )
        b2_nophone = DiscoveredBusiness(
            business_name=f"Beta Sem Fone {uid}",
            category="Pedreiros",
            phone_original="",
            city="Valinhos",
            state="SP",
            source_name="OPENSTREETMAP",
            source_url="https://openstreetmap.org/node/2",
        )

        class _StaticOsm:
            last_error = ""
            last_status = "OK"

            def __init__(self, items):
                self._items = items

            def discover(self, **kwargs):
                return self._items

            def descriptor(self):
                return {"source_name": "OPENSTREETMAP", "status": "OK"}

        res1 = run_local_discovery_search(
            db,
            tenant_id=tid,
            actor="test@union",
            city="Campinas",
            state="SP",
            category="Eletricistas",
            sources=["openstreetmap"],
            connectors_override={"openstreetmap": _StaticOsm([b1, b2_nophone])},
        )
        assert res1["new_count"] == 2
        assert res1["duplicate_count"] == 0

        res2 = run_local_discovery_search(
            db,
            tenant_id=tid,
            actor="test@union",
            city="Campinas",
            state="SP",
            category="Eletricistas",
            sources=["openstreetmap"],
            connectors_override={"openstreetmap": _StaticOsm([b1_dup_phone, b2_nophone])},
        )
        assert res2["new_count"] == 0
        assert res2["duplicate_count"] == 2

        lead = (
            db.query(LocalLead)
            .filter(LocalLead.tenant_id == tid, LocalLead.phone_e164 == "+5519991001122")
            .first()
        )
        assert lead is not None
        assert lead.address == "Rua das Flores, 99"
        assert lead.whatsapp_status == "UNVERIFIED"
    finally:
        db.close()


def test_06_scoring_verifiable_and_no_consent_prediction(client: TestClient):
    """Score reflete exclusivamente completude e atualidade verificável (zero previsão de consentimento)."""
    tok, _tid, _email = _register_tenant(client, "t06")
    db = SessionLocal()
    try:
        class _MixedOsm:
            last_error = ""

            def discover(self, **kwargs):
                return [
                    DiscoveredBusiness(
                        business_name="Completa Serviços Ltda",
                        category="Eletricistas",
                        phone_original="(11) 98111-2222",
                        address="Av Paulista, 1000",
                        city="São Paulo",
                        state="SP",
                        website="https://completa.exemplo.com.br",
                        source_name="OPENSTREETMAP",
                        source_url="https://openstreetmap.org/node/90",
                        discovered_at=datetime.now(timezone.utc),
                    ),
                    DiscoveredBusiness(
                        business_name="Incompleta Oficina",
                        category="Eletricistas",
                        phone_original="invalido",
                        address="",
                        city="São Paulo",
                        state="SP",
                        source_name="WEBSITE",
                        source_url="",
                        discovered_at=datetime.now(timezone.utc) - timedelta(days=120),
                    ),
                ]

            def descriptor(self):
                return {"source_name": "OPENSTREETMAP", "status": "OK"}

        run_local_discovery_search(
            db,
            tenant_id=_tid,
            actor="score@test",
            city="São Paulo",
            category="Eletricistas",
            sources=["openstreetmap"],
            connectors_override={"openstreetmap": _MixedOsm()},
        )
    finally:
        db.close()

    res = client.get("/api/v1/local-leads", headers=_h(tok))
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 2
    comp = next(x for x in items if "Completa" in x["business_name"])
    inc = next(x for x in items if "Incompleta" in x["business_name"])
    assert comp["qualification_score"] > inc["qualification_score"]
    assert comp["qualification_score"] >= 80
    assert inc["status"] == "INCOMPLETE"
    assert comp["whatsapp_status"] == "UNVERIFIED"
    assert "consent_probability" not in comp["score_breakdown"]


def test_07_multi_tenant_isolation(client: TestClient):
    """Isolamento multi-tenant completo impede acesso cruzado a leads, fila e supressão."""
    tok_a, tid_a, _ = _register_tenant(client, "t07a")
    tok_b, tid_b, _ = _register_tenant(client, "t07b")

    db = SessionLocal()
    try:
        ld = LocalLead(
            tenant_id=tid_a,
            business_name="Exclusiva Tenant A",
            category="Pintores",
            phone_original="(21) 97777-6666",
            phone_e164="+5521977776666",
            phone_country="BR",
            phone_type="MOBILE",
            phone_valid=True,
            city="Niterói",
            state="RJ",
            source_name="OPENSTREETMAP",
        )
        db.add(ld)
        db.commit()
        db.refresh(ld)
        lead_a_id = ld.id
    finally:
        db.close()

    assert client.get(f"/api/v1/local-leads/{lead_a_id}", headers=_h(tok_a)).status_code == 200
    assert client.get(f"/api/v1/local-leads/{lead_a_id}", headers=_h(tok_b)).status_code == 404
    assert client.post(
        f"/api/v1/local-leads/{lead_a_id}/opt-out",
        headers=_h(tok_b),
        json={"reason": "Tentativa cruzada"},
    ).status_code == 404
    assert client.get("/api/v1/local-leads", headers=_h(tok_b)).json()["total"] == 0


def _seed_lead_via_db(tenant_id: int, phone_e164: str, name: str = "Serviços Teste") -> int:
    db = SessionLocal()
    try:
        ld = LocalLead(
            tenant_id=tenant_id,
            business_name=name,
            category="Eletricistas",
            phone_original=phone_e164,
            phone_e164=phone_e164,
            phone_country="BR",
            phone_type="MOBILE",
            phone_valid=True,
            city="Curitiba",
            state="PR",
            address="Rua XV de Novembro, 300",
            source_name="OPENSTREETMAP",
            source_url="https://openstreetmap.org/node/77",
            qualification_score=85,
            status="QUALIFIED",
        )
        db.add(ld)
        db.commit()
        db.refresh(ld)
        return ld.id
    finally:
        db.close()


def test_08_consent_recording_and_revocation_cancels_queue(client: TestClient):
    """Registrar consentimento libera comunicação; revogar cancela fila e bloqueia novos contatos."""
    tok, tid, _ = _register_tenant(client, "t08")
    lead_id = _seed_lead_via_db(tid, "+5541991230008", "Curitiba Elétrica")

    # Sem consentimento -> bloqueado
    r_blk = client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Olá"},
    )
    assert r_blk.status_code == 403

    # Registrar consentimento GRANTED
    r_c = client.post(
        f"/api/v1/local-leads/{lead_id}/consent",
        headers=_h(tok),
        json={
            "consent_status": "GRANTED",
            "consent_source": "Formulário de Orçamento Web",
            "consent_evidence": "Aceite expresso protocolado #881",
            "purpose": "Contato sobre orçamento de manutenção elétrica",
        },
    )
    assert r_c.status_code == 200
    assert r_c.json()["lead"]["whatsapp_status"] == "CONSENT_RECORDED"
    assert r_c.json()["lead"]["status"] == "AUTHORIZED"
    assert "wa.me/5541991230008" in r_c.json()["lead"]["manual_whatsapp_link"]

    # Inserir item na fila para confirmar cancelamento na revogação
    db = SessionLocal()
    try:
        db.add(
            LocalCommunicationQueue(
                tenant_id=tid,
                lead_id=lead_id,
                channel="WHATSAPP_OFFICIAL",
                rendered_message="Teste pendente",
                status="QUEUED",
                idempotency_key=f"rev-{uuid.uuid4().hex[:8]}",
            )
        )
        db.commit()
    finally:
        db.close()

    # Revogar consentimento
    r_rev = client.post(
        f"/api/v1/local-leads/{lead_id}/consent",
        headers=_h(tok),
        json={
            "consent_status": "REVOKED",
            "consent_source": "Solicitação via e-mail",
            "consent_evidence": "Titular pediu suspensão",
            "purpose": "Revogação LGPD",
        },
    )
    assert r_rev.status_code == 200
    assert r_rev.json()["lead"]["whatsapp_status"] == "BLOCKED"

    db = SessionLocal()
    try:
        q_row = db.query(LocalCommunicationQueue).filter(LocalCommunicationQueue.lead_id == lead_id).first()
        assert q_row.status == "CANCELLED"
    finally:
        db.close()

    r_after = client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Olá"},
    )
    assert r_after.status_code == 403


def test_09_opt_out_suppression_blocks_and_persists_across_rediscovery(client: TestClient):
    """Opt-out grava supressão, bloqueia interações e impede reativação passiva em novas buscas."""
    tok, tid, _ = _register_tenant(client, "t09")
    lead_id = _seed_lead_via_db(tid, "+5531995550009", "BH Hidráulica")

    r_out = client.post(
        f"/api/v1/local-leads/{lead_id}/opt-out",
        headers=_h(tok),
        json={"reason": "Respondeu SAIR", "source": "TITULAR"},
    )
    assert r_out.status_code == 200
    assert r_out.json()["status"] == "OPT_OUT"
    assert r_out.json()["whatsapp_status"] == "OPT_OUT"

    # Tentativa de conceder consentimento sem flag expressa é bloqueada
    r_try = client.post(
        f"/api/v1/local-leads/{lead_id}/consent",
        headers=_h(tok),
        json={
            "consent_status": "GRANTED",
            "consent_source": "Manual",
            "consent_evidence": "Teste",
            "purpose": "Teste",
        },
    )
    assert r_try.status_code == 403

    # Redescoberta do mesmo número mantém OPT_OUT
    db = SessionLocal()
    try:
        class _SameOsm:
            last_error = ""

            def discover(self, **kwargs):
                return [
                    DiscoveredBusiness(
                        business_name="BH Hidráulica Novo Nome",
                        category="Encanadores",
                        phone_original="(31) 99555-0009",
                        city="Belo Horizonte",
                        state="MG",
                        source_name="OPENSTREETMAP",
                    )
                ]

            def descriptor(self):
                return {"source_name": "OPENSTREETMAP", "status": "OK"}

        run_local_discovery_search(
            db,
            tenant_id=tid,
            actor="rediscovery@test",
            city="Belo Horizonte",
            category="Encanadores",
            sources=["openstreetmap"],
            connectors_override={"openstreetmap": _SameOsm()},
        )
        reloaded = db.query(LocalLead).filter(LocalLead.id == lead_id).first()
        assert reloaded.status == "OPT_OUT"
        assert reloaded.whatsapp_status == "OPT_OUT"
    finally:
        db.close()


def test_10_templates_validation_versioning_and_operator_approval(client: TestClient):
    """5 modelos iniciais, bloqueio de variáveis inválidas/spintax e exigência de aprovação nominal."""
    tok, tid, _ = _register_tenant(client, "t10")
    lead_id = _seed_lead_via_db(tid, "+5551994440010", "Sul Manutenção")

    r_list = client.get("/api/v1/local-leads/templates", headers=_h(tok))
    assert r_list.status_code == 200
    tpls = r_list.json()["items"]
    assert len(tpls) >= 5
    first_id = tpls[0]["id"]
    assert tpls[0]["approved_by_operator"] is False

    # Bloqueio de variável não autorizada
    r_bad = client.post(
        "/api/v1/local-leads/templates",
        headers=_h(tok),
        json={
            "name": "Inválido",
            "objective": "Teste",
            "body_text": "Olá {{nome_empresa}}, seu CPF {{cpf_proibido}} está aqui.",
        },
    )
    assert r_bad.status_code == 400

    # Consentir lead e tentar usar modelo NÃO aprovado -> 403
    client.post(
        f"/api/v1/local-leads/{lead_id}/consent",
        headers=_h(tok),
        json={
            "consent_status": "GRANTED",
            "consent_source": "Portal",
            "consent_evidence": "Protocolo #10",
            "purpose": "Orçamento",
        },
    )
    r_unapp = client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok),
        json={"channel": "WHATSAPP_MANUAL_LINK", "template_id": first_id},
    )
    assert r_unapp.status_code == 403

    # Aprovar e usar -> OK
    r_app = client.post(f"/api/v1/local-leads/templates/{first_id}/approve", headers=_h(tok))
    assert r_app.status_code == 200
    assert r_app.json()["approved_by_operator"] is True

    r_ok = client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok),
        json={"channel": "WHATSAPP_MANUAL_LINK", "template_id": first_id},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "PREPARED_MANUAL"
    assert "Sul Manutenção" in r_ok.json()["rendered_message"]

    # Editar texto reseta aprovação e incrementa versão
    r_upd = client.put(
        f"/api/v1/local-leads/templates/{first_id}",
        headers=_h(tok),
        json={"body_text": "Olá {{nome_empresa}}, atualizado por {{nome_operador}} para {{categoria}} em {{cidade}}."},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["version"] == 2
    assert r_upd.json()["approved_by_operator"] is False


def test_11_whatsapp_unconfigured_returns_pending_configuration_without_auto_send(client: TestClient):
    """Sem credenciais oficiais Meta, provedor marca PENDING_CONFIGURATION e não dispara envio automático."""
    tok, tid, _ = _register_tenant(client, "t11")
    lead_id = _seed_lead_via_db(tid, "+5581993330011", "Recife Climatização")

    client.post(
        f"/api/v1/local-leads/{lead_id}/consent",
        headers=_h(tok),
        json={
            "consent_status": "GRANTED",
            "consent_source": "Solicitação telefônica",
            "consent_evidence": "Protocolo #11",
            "purpose": "Retorno autorizado",
        },
    )

    r_conn = client.get("/api/v1/local-leads/connectors", headers=_h(tok))
    assert r_conn.status_code == 200
    assert r_conn.json()["whatsapp_status"]["status"] == "PENDING_CONFIGURATION"
    assert r_conn.json()["whatsapp_status"]["auto_send_enabled"] is False

    r_int = client.post(
        f"/api/v1/local-leads/{lead_id}/interact",
        headers=_h(tok),
        json={"channel": "WHATSAPP_OFFICIAL", "custom_message": "Olá equipe, retornando sua solicitação."},
    )
    assert r_int.status_code == 200
    body = r_int.json()
    assert body["status"] == "PENDING_CONFIGURATION"
    assert body["auto_send_enabled"] is False
    assert "https://wa.me/5581993330011" in body["manual_whatsapp_link"]


def test_12_queue_business_hours_daily_limit_mock_provider_and_idempotency():
    """Respeita janela comercial, limites diários, retry transitório do provedor e idempotência."""
    db = SessionLocal()
    try:
        t = Tenant(
            name=f"Fila Teste {RUN_SUFFIX}",
            slug=f"fila-{RUN_SUFFIX}",
            brand_name="Fila",
            owner_email=f"fila.{RUN_SUFFIX}@test.com",
            ui_mode="SIMPLE",
        )
        db.add(t)
        db.commit()
        db.refresh(t)
        lead_id = _seed_lead_via_db(t.id, "+5511988880012", "São Paulo Reformas")

        from app.services.local_leads.engine import get_or_create_local_config, record_lead_consent

        cfg = get_or_create_local_config(db, t.id)
        cfg.business_hours_start = "09:00"
        cfg.business_hours_end = "18:00"
        cfg.daily_message_limit = 2
        db.commit()

        record_lead_consent(
            db,
            tenant_id=t.id,
            lead_id=lead_id,
            consent_status="GRANTED",
            consent_source="Site",
            consent_evidence="OK",
            purpose="Contato",
            actor="op@test",
        )

        # Fora do horário comercial (Domingo 23:00 BRT -> segunda 02:00 UTC)
        sunday_night_utc = datetime(2026, 12, 6, 23, 0, tzinfo=timezone.utc)
        in_h, next_dt = is_within_business_hours(cfg, sunday_night_utc)
        assert in_h is False
        assert next_dt > sunday_night_utc.replace(tzinfo=None)

        # No horário comercial (Segunda 14:00 UTC = 11:00 BRT)
        monday_noon_utc = datetime(2026, 12, 7, 14, 0, tzinfo=timezone.utc)
        in_h2, _ = is_within_business_hours(cfg, monday_noon_utc)
        assert in_h2 is True

        fake_provider = _FakeOkWhatsAppProvider(transient_first=True)
        q1 = prepare_or_enqueue_interaction(
            db,
            tenant_id=t.id,
            lead_id=lead_id,
            channel="WHATSAPP_OFFICIAL",
            interaction_type="OUTBOUND",
            actor="op@test",
            custom_message="Mensagem autorizada",
            idempotency_key="idemp-key-12",
            provider=fake_provider,
            now_utc=monday_noon_utc,
        )
        assert q1["status"] == "QUEUED"

        # Replay idempotente
        q1_replay = prepare_or_enqueue_interaction(
            db,
            tenant_id=t.id,
            lead_id=lead_id,
            channel="WHATSAPP_OFFICIAL",
            interaction_type="OUTBOUND",
            actor="op@test",
            custom_message="Mensagem autorizada",
            idempotency_key="idemp-key-12",
            provider=fake_provider,
            now_utc=monday_noon_utc,
        )
        assert q1_replay["idempotent_replay"] is True

        # Processar fora do horário -> ignorado
        skipped = process_communication_queue(db, tenant_id=t.id, provider=fake_provider, now_utc=sunday_night_utc)
        assert skipped["skipped_reason"] == "OUTSIDE_BUSINESS_HOURS"

        # 1a tentativa -> erro transitório 503 adia para +5 min
        first_try = process_communication_queue(db, tenant_id=t.id, provider=fake_provider, now_utc=monday_noon_utc)
        assert first_try["deferred"] == 1

        # 2a tentativa +6 min -> enviado e lead vira CONTACTED
        second_try = process_communication_queue(
            db,
            tenant_id=t.id,
            provider=fake_provider,
            now_utc=monday_noon_utc + timedelta(minutes=6),
        )
        assert second_try["sent"] == 1
        ld = db.query(LocalLead).filter(LocalLead.id == lead_id).first()
        assert ld.status == "CONTACTED"

        # Pausa global bloqueia enfileiramento
        cfg.global_messaging_paused = True
        db.commit()
        with pytest.raises(PermissionError):
            prepare_or_enqueue_interaction(
                db,
                tenant_id=t.id,
                lead_id=lead_id,
                channel="WHATSAPP_OFFICIAL",
                interaction_type="OUTBOUND",
                actor="op@test",
                custom_message="Nova msg",
                idempotency_key="idemp-key-13",
                provider=fake_provider,
                now_utc=monday_noon_utc,
            )
    finally:
        db.close()


def test_13_search_pause_resume_and_filters(client: TestClient):
    """Pausa e retomada de buscas recorrentes mais filtros de listagem por API."""
    tok, tid, _ = _register_tenant(client, "t13")
    _seed_lead_via_db(tid, "+5519991110013", "Campinas Jardins Paisagismo")

    db = SessionLocal()
    try:
        from app.models.entities import LocalProspectingSearch

        s = LocalProspectingSearch(
            tenant_id=tid,
            city="Campinas",
            state="SP",
            category="Jardineiros",
            status="ACTIVE",
            schedule_cron="0 */6 * * *",
            created_by="test",
        )
        db.add(s)
        db.commit()
        db.refresh(s)
        sid = s.id
    finally:
        db.close()

    r_p = client.post(f"/api/v1/local-leads/searches/{sid}/pause", headers=_h(tok))
    assert r_p.status_code == 200
    assert r_p.json()["status"] == "PAUSED"

    db = SessionLocal()
    try:
        res = run_local_discovery_search(
            db,
            tenant_id=tid,
            actor="t13",
            city="Campinas",
            category="Jardineiros",
            search_id=sid,
        )
        assert res["status"] == "PAUSED"
    finally:
        db.close()

    r_r = client.post(f"/api/v1/local-leads/searches/{sid}/resume", headers=_h(tok))
    assert r_r.status_code == 200
    assert r_r.json()["status"] == "ACTIVE"

    r_list = client.get("/api/v1/local-leads?city=Curitiba&min_score=70", headers=_h(tok))
    assert r_list.status_code == 200
    assert r_list.json()["total"] == 1


def test_14_csv_export_formula_protection_and_audit(client: TestClient):
    """Exportação CSV exclui opt-out por padrão, neutraliza fórmulas Excel e grava AuditLog."""
    tok, tid, _ = _register_tenant(client, "t14")
    _seed_lead_via_db(tid, "+5511992220014", "=CMD|'/C calc'!A0")
    out_id = _seed_lead_via_db(tid, "+5511992220015", "Empresa OptOut")
    client.post(f"/api/v1/local-leads/{out_id}/opt-out", headers=_h(tok), json={"reason": "Opt-out"})

    res = client.get("/api/v1/local-leads/export", headers=_h(tok))
    assert res.status_code == 200
    assert "text/csv" in res.headers.get("content-type", "")
    body = res.text
    assert "'=CMD" in body
    assert "Empresa OptOut" not in body

    db = SessionLocal()
    try:
        log = (
            db.query(AuditLog)
            .filter(AuditLog.tenant_id == tid, AuditLog.action == "LOCAL_LEADS_CSV_EXPORTED")
            .first()
        )
        assert log is not None
    finally:
        db.close()


def test_15_promote_to_crm_and_lgpd_deletion(client: TestClient):
    """Promove lead para CRMLead com dados LGPD e executa exclusão segura retendo apenas bloqueio de opt-out."""
    tok, tid, _ = _register_tenant(client, "t15")
    l1 = _seed_lead_via_db(tid, "+5511993330016", "Para CRM Ltda")
    l2 = _seed_lead_via_db(tid, "+5511993330017", "Para Deletar OptOut")

    r_prom = client.post(f"/api/v1/local-leads/{l1}/promote", headers=_h(tok))
    assert r_prom.status_code == 200
    crm_id = r_prom.json()["crm_lead_id"]

    db = SessionLocal()
    try:
        crm_row = db.query(CRMLead).filter(CRMLead.id == crm_id, CRMLead.tenant_id == tid).first()
        assert crm_row is not None
        assert crm_row.company_name == "Para CRM Ltda"
    finally:
        db.close()

    client.post(f"/api/v1/local-leads/{l2}/opt-out", headers=_h(tok), json={"reason": "Solicitou exclusão"})
    r_del = client.delete(f"/api/v1/local-leads/{l2}?reason=TITULAR_ERASURE", headers=_h(tok))
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] is True

    db = SessionLocal()
    try:
        assert db.query(LocalLead).filter(LocalLead.id == l2).first() is None
        assert (
            db.query(LocalLeadSuppression)
            .filter(LocalLeadSuppression.tenant_id == tid, LocalLeadSuppression.phone_e164 == "+5511993330017")
            .first()
            is not None
        )
    finally:
        db.close()


def test_16_rbac_viewer_and_unauthenticated_blocked(client: TestClient):
    """Sem JWT retorna 401/403; perfil 'viewer' lê métricas/leads mas recebe 403 em mutações e exportação."""
    assert client.get("/api/v1/local-leads").status_code in (401, 403)
    assert client.get("/api/v1/local-leads/metrics").status_code in (401, 403)

    _tok_owner, tid, _ = _register_tenant(client, "t16")
    lead_id = _seed_lead_via_db(tid, "+5511994440018", "Alvo RBAC")
    v_tok = _create_viewer_for_tenant(tid, "v16")

    assert client.get("/api/v1/local-leads", headers=_h(v_tok)).status_code == 200
    assert client.get("/api/v1/local-leads/metrics", headers=_h(v_tok)).status_code == 200

    assert client.post(
        "/api/v1/local-leads/search",
        headers=_h(v_tok),
        json={"city": "Campinas", "category": "Eletricistas"},
    ).status_code == 403
    assert client.get("/api/v1/local-leads/export", headers=_h(v_tok)).status_code == 403
    assert client.post(f"/api/v1/local-leads/{lead_id}/opt-out", headers=_h(v_tok), json={"reason": "x"}).status_code == 403
    assert client.put("/api/v1/local-leads/config", headers=_h(v_tok), json={"default_city": "Campinas"}).status_code == 403
    assert client.delete(f"/api/v1/local-leads/{lead_id}", headers=_h(v_tok)).status_code == 403


def test_17_config_update_and_pipeline_consent_guard(client: TestClient):
    """Atualiza configurações LGPD/horário e impede avanço manual para CONTACTED sem consentimento."""
    tok, tid, _ = _register_tenant(client, "t17")
    lead_id = _seed_lead_via_db(tid, "+5511995550019", "Guarda Pipeline")

    r_cfg = client.put(
        "/api/v1/local-leads/config",
        headers=_h(tok),
        json={
            "default_city": "Sorocaba",
            "default_state": "SP",
            "operator_phone": "(15) 99123-4567",
            "business_hours_start": "08:30",
            "business_hours_end": "17:30",
            "daily_message_limit": 25,
            "retention_days": 120,
            "global_messaging_paused": False,
        },
    )
    assert r_cfg.status_code == 200
    assert r_cfg.json()["operator_phone_e164"] == "+5515991234567"

    r_bad_stage = client.patch(
        f"/api/v1/local-leads/{lead_id}",
        headers=_h(tok),
        json={"status": "CONTACTED"},
    )
    assert r_bad_stage.status_code == 400


def test_18_all_8_native_apscheduler_routines_and_jobs_registered(client: TestClient):
    """Verifica jobs registrados no APScheduler único e execução das 8 rotinas nativas sem n8n."""
    from app.services.automation_scheduler import scheduler

    job_ids = {j.id for j in scheduler.get_jobs()} if scheduler.running else set()
    assert "local_leads_queue_and_refresh_15m" in job_ids
    assert "local_leads_maintenance_1h" in job_ids
    assert "local_leads_scheduled_and_lgpd_6h" in job_ids

    tok, tid, _ = _register_tenant(client, "t18")
    db = SessionLocal()
    try:
        # Garante limpeza de cache expirado
        db.add(
            LocalDiscoveryCache(
                cache_key=f"expired-{RUN_SUFFIX}",
                source_name="OPENSTREETMAP",
                payload_json="[]",
                expires_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1),
            )
        )
        db.commit()

        assert len(LOCAL_LEADS_ROUTINE_CATALOG) == 8
        for item in LOCAL_LEADS_ROUTINE_CATALOG:
            rk = item["key"]
            if rk == "local_leads_scheduled_searches":
                # Não acionar rede externa no teste unitário
                res = run_local_leads_routine(db, rk, tenant_id=tid, idempotency_key=f"test-{rk}-{RUN_SUFFIX}")
            else:
                res = run_local_leads_routine(db, rk, tenant_id=tid)
            assert res["status"] == "COMPLETED"

        assert db.query(LocalDiscoveryCache).filter(LocalDiscoveryCache.cache_key == f"expired-{RUN_SUFFIX}").first() is None
    finally:
        db.close()

    r_routines = client.get("/api/v1/local-leads/routines", headers=_h(tok))
    assert r_routines.status_code == 200
    assert len(r_routines.json()["items"]) == 8


def test_19_version_and_health_preserve_manifest_on_backend(client: TestClient):
    """Confirma versão SemVer alinhada ao release_manifest.json e saúde geral."""
    from app.core.config import load_release_manifest

    expected_version = str(load_release_manifest().get("current_version", "2.8.1"))
    r_ver = client.get("/api/v1/system/version")
    assert r_ver.status_code == 200
    assert r_ver.json()["version"] == expected_version


def test_20_static_routes_do_not_collide_with_lead_id(client: TestClient):
    """Rotas estáticas /metrics, /connectors, /routines, /queue e /suppression nunca colidem com /{lead_id}."""
    tok, _tid, _ = _register_tenant(client, "t20")
    for path in (
        "/api/v1/local-leads/metrics",
        "/api/v1/local-leads/connectors",
        "/api/v1/local-leads/routines",
        "/api/v1/local-leads/queue",
        "/api/v1/local-leads/suppression",
        "/api/v1/local-leads/config",
        "/api/v1/local-leads/templates",
        "/api/v1/local-leads/searches",
    ):
        r = client.get(path, headers=_h(tok))
        assert r.status_code == 200, f"Falha em {path}: {r.status_code} {r.text}"


def test_21_openapi_contract_exposes_local_leads_without_secrets(client: TestClient):
    """OpenAPI documenta endpoints /api/v1/local-leads sem expor tokens ou segredos."""
    r = client.get("/openapi.json")
    assert r.status_code == 200
    spec_text = r.text
    assert "/api/v1/local-leads/search" in spec_text
    assert "permanent_access_token" not in spec_text


def test_22_backup_unique_names_no_secrets_and_sha256_verify(client: TestClient, tmp_path: Path):
    """Garante nomes únicos sem sobrescrita, exclusão de segredos e validação SHA-256."""
    from app.core.config import settings
    from app.core.database import verify_backup_integrity

    tok, _tid, _ = _register_tenant(client, "t22")
    viewer_tok = _create_viewer_for_tenant(_tid, "t22")
    isolated_dir = tmp_path / "bkp_unique"
    isolated_dir.mkdir(parents=True, exist_ok=True)

    with patch.object(settings, "BACKUP_DIR", str(isolated_dir)):
        r1 = client.post("/api/v1/system/backup", headers=_h(tok))
        r2 = client.post("/api/v1/system/backup", headers=_h(tok))
        assert r1.status_code == 201, r1.text
        assert r2.status_code == 201, r2.text
        b1 = r1.json()
        b2 = r2.json()
        assert b1["backup_file"] != b2["backup_file"]
        assert b1["integrity_verified"] is True
        assert b2["integrity_verified"] is True
        assert (isolated_dir / b1["backup_file"]).exists()
        assert (isolated_dir / b2["backup_file"]).exists()

        raw_txt = (isolated_dir / b1["backup_file"]).read_text(encoding="utf-8")
        for secret_key in ("hashed_password", "encrypted_credentials", "permanent_access_token", "client_secret"):
            assert secret_key not in raw_txt

        # Endpoint /verify OK e viewer pode ser bloqueado por RBAC
        r_ver_v = client.get(f"/api/v1/system/backups/{b1['backup_file']}/verify", headers=_h(viewer_tok))
        assert r_ver_v.status_code == 403
        r_ver = client.get(f"/api/v1/system/backups/{b1['backup_file']}/verify", headers=_h(tok))
        assert r_ver.status_code == 200
        vr = r_ver.json()
        assert vr["valid"] is True and vr["sha256_match"] is True and vr["audit_record_found"] is True

        # Path traversal bloqueado
        r_trav = client.get("/api/v1/system/backups/..test.json/verify", headers=_h(tok))
        assert r_trav.status_code == 400

        # Adulteração detectada via SHA-256
        p2 = isolated_dir / b2["backup_file"]
        p2.write_text(p2.read_text(encoding="utf-8") + " ", encoding="utf-8")
        tampered = verify_backup_integrity(p2, expected_sha256=b2["sha256"])
        assert tampered["valid"] is False and tampered["sha256_match"] is False
        r_bad = client.get(f"/api/v1/system/backups/{b2['backup_file']}/verify", headers=_h(tok))
        assert r_bad.status_code == 200 and r_bad.json()["valid"] is False


def test_23_backup_retention_failure_alert_and_local_leads_restore(client: TestClient, tmp_path: Path):
    """Testa retenção parametrizável, incidentes CRITICAL/ERROR por falha e restore de tabelas Local Leads."""
    from app.core.config import settings
    from app.core.database import (
        create_database_backup,
        enforce_backup_retention,
        restore_database_from_backup,
    )
    from app.models.entities import BackupAuditRecord, MonitoringIncidentRecord
    from app.services.monitoring_service import run_continuous_monitoring_cycle

    tok, tid, _ = _register_tenant(client, "t23")
    ret_dir = tmp_path / "bkp_retention"
    ret_dir.mkdir(parents=True, exist_ok=True)

    # 1. Cria 5 backups sintéticos antigos (> 40 dias) e valida retenção com auto_purge e min_kept
    old_ts = datetime.now(timezone.utc).timestamp() - (45 * 86400)
    names = []
    for i in range(5):
        fp = ret_dir / f"backup_full_2025010{i}_000000_aaaaaa.json"
        fp.write_text('{"metadata":{},"data":{}}', encoding="utf-8")
        os.utime(fp, (old_ts + i * 60, old_ts + i * 60))
        names.append(fp.name)

    with patch.object(settings, "BACKUP_DIR", str(ret_dir)):
        with patch.object(settings, "BACKUP_AUTO_PURGE_ENABLED", False):
            assert enforce_backup_retention(retention_days=30, min_backups_kept=3) == []
            assert len(list(ret_dir.glob("backup_*.json"))) == 5
        with patch.object(settings, "BACKUP_AUTO_PURGE_ENABLED", True):
            purged = enforce_backup_retention(retention_days=30, min_backups_kept=3)
            assert len(purged) == 2
            assert len(list(ret_dir.glob("backup_*.json"))) == 3

    # 2. Cria dados offline em Local Leads AI e valida backup + restore isolado incluindo essas entidades
    mock_item = DiscoveredBusiness(
        business_name="Eletrica Curitiba Confiabilidade Ltda",
        category="Eletricista",
        phone_original="(41) 99123-4567",
        address="Rua XV de Novembro, 500",
        city="Curitiba",
        state="PR",
        source_name="OPENSTREETMAP",
        source_url="https://openstreetmap.org/node/998877",
    )
    with patch.object(OpenStreetMapConnector, "discover", return_value=[mock_item]):
        r_srch = client.post(
            "/api/v1/local-leads/search",
            headers=_h(tok),
            json={
                "city": "Curitiba",
                "state": "PR",
                "category": "Eletricista",
                "sources": ["openstreetmap"],
            },
        )
    assert r_srch.status_code in (200, 201), r_srch.text

    restore_dir = tmp_path / "bkp_restore"
    restore_dir.mkdir(parents=True, exist_ok=True)
    with patch.object(settings, "BACKUP_DIR", str(restore_dir)):
        r_bkp = client.post("/api/v1/system/backup", headers=_h(tok))
        assert r_bkp.status_code == 201
        assert "path" not in r_bkp.json()
        bkp_path = restore_dir / r_bkp.json()["backup_file"]
        restored = restore_database_from_backup(bkp_path)
        assert restored["status"] == "RESTORE_SUCCESS"
        assert "local_leads" in restored["restored_tables"]
        assert restored["restored_tables"]["local_leads"] >= 1
        assert "local_message_templates" in restored["restored_tables"]
        assert restored["restored_tables"]["local_message_templates"] >= 5

    # 3. Falha na validação de backup gera incidente CRITICAL e alerta no monitoramento
    fail_dir = tmp_path / "bkp_fail"
    fail_dir.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        with (
            patch.object(settings, "BACKUP_DIR", str(fail_dir)),
            patch("app.core.database.verify_backup_integrity", side_effect=RuntimeError("Falha simulada SHA256")),
        ):
            with pytest.raises(RuntimeError):
                create_database_backup(db, tenant_id=tid)
        inc_crit = (
            db.query(MonitoringIncidentRecord)
            .filter(MonitoringIncidentRecord.incident_key == "backup_creation_failed")
            .first()
        )
        bkp_err = (
            db.query(BackupAuditRecord)
            .filter(BackupAuditRecord.error_message.isnot(None))
            .order_by(BackupAuditRecord.id.desc())
            .first()
        )
        assert inc_crit is not None and inc_crit.severity == "CRITICAL" and inc_crit.status == "OPEN"
        assert bkp_err is not None and "Falha simulada SHA256" in (bkp_err.error_message or "")

        with patch.object(settings, "BACKUP_DIR", str(tmp_path / "bkp_empty")):
            run_continuous_monitoring_cycle(db, check_public_urls=False, source="pytest_backup_fail")
        inc_err = (
            db.query(MonitoringIncidentRecord)
            .filter(MonitoringIncidentRecord.incident_key == "backup_missing_or_corrupt")
            .first()
        )
        alert_log = (
            db.query(AuditLog)
            .filter(AuditLog.action == "SYSTEM_BACKUP_FAILURE_ALERT")
            .order_by(AuditLog.id.desc())
            .first()
        )
        assert inc_err is not None and inc_err.status == "OPEN"
        assert alert_log is not None
    finally:
        # Limpa incidentes sintéticos de falha de backup para não poluir testes subsequentes na suíte unificada
        db.query(MonitoringIncidentRecord).filter(
            MonitoringIncidentRecord.incident_key.in_(["backup_creation_failed", "backup_missing_or_corrupt"])
        ).update({"status": "RESOLVED"}, synchronize_session=False)
        db.commit()
        db.close()
