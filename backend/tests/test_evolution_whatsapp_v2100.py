"""Suíte completa Evolution API v2 (QR Code Gratuito + Webhook + LGPD + Multi-tenant — v2.10.0)."""

from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.mkdtemp(prefix="ugos_evo_v2100_")) / "evo_test.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.as_posix()}")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "3000")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import SessionLocal
from app.main import app
from app.models.entities import IntegrationConnection, LocalLead, LocalLeadInteraction

RUN_SUFFIX = uuid.uuid4().hex[:6]


class _FakeResp:
    def __init__(self, status_code: int, json_data: dict | list | None = None, text: str = ""):
        self.status_code = status_code
        self._json = json_data
        self.text = text or ("" if json_data is None else str(json_data))

    def json(self):
        return self._json if self._json is not None else {}


def _fake_client_factory(handler):
    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, headers=None, params=None):
            return handler("GET", url, headers=headers, params=params)

        def post(self, url, headers=None, json=None, data=None):
            return handler("POST", url, headers=headers, json=json)

        def delete(self, url, headers=None):
            return handler("DELETE", url, headers=headers)

    return _FakeClient


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, tag: str) -> tuple[str, int, str]:
    email = f"{tag}.{RUN_SUFFIX}@projetosunion.cloud"
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "QaEvo2100#Pass!Strong",
            "full_name": f"Operador {tag}",
            "company_name": f"Empresa {tag} {RUN_SUFFIX}",
            "lgpd_consent": True,
        },
    )
    assert r.status_code in (200, 201), r.text
    d = r.json()
    return d["access_token"], d["tenant"]["id"], email


def test_01_evolution_risk_guard_ssrf_qr_generation_and_state_transition(client: TestClient):
    """Exige ciência de risco explícita, bloqueia SSRF, gera QR Code Base64 e transita para CONECTADO ao parear."""
    tok, tid, _ = _register(client, "evo_qr")

    # 0. Antes de gerar QR (inclusive após semeadura de catálogo PENDING_CREDENTIALS), estado deve ser DESCONECTADO
    assert client.get("/api/v1/integrations", headers=_h(tok)).status_code == 200
    with patch.object(settings, "EVOLUTION_API_URL", "https://evo.exemplo.projetosunion.cloud"), patch.object(
        settings, "EVOLUTION_API_KEY", "evo-secret-key-test"
    ):
        pre_hub = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok)).json()
        assert pre_hub["evolution_status"]["connection_state"] == "DESCONECTADO"
        assert pre_hub["evolution_status"]["qrcode_base64"] == ""

    # 1. Sem risk_acknowledged -> 400
    r_no_ack = client.post(
        "/api/v1/local-leads/whatsapp/evolution/connect",
        headers=_h(tok),
        json={"risk_acknowledged": False},
    )
    assert r_no_ack.status_code == 400

    # 2. SSRF para URL externa privada/loopback -> 400
    r_ssrf = client.post(
        "/api/v1/local-leads/whatsapp/evolution/connect",
        headers=_h(tok),
        json={
            "risk_acknowledged": True,
            "api_url": "http://127.0.0.1:8080",
            "api_key": "fake-key",
        },
    )
    assert r_ssrf.status_code == 400

    # 3. Fluxo real com servidor Evolution mockado (create -> QR Base64 -> connectionState open)
    evo_state = {"state": "connecting"}
    fake_qr = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="

    def _evo_handler(method, url, **kw):
        if "/instance/connectionState/" in url and method == "GET":
            if evo_state["state"] == "uncreated":
                return _FakeResp(404)
            return _FakeResp(200, {"instance": {"instanceName": f"ugos-t{tid}", "state": evo_state["state"]}})
        if "/instance/create" in url and method == "POST":
            evo_state["state"] = "connecting"
            return _FakeResp(
                201,
                {
                    "instance": {"instanceName": f"ugos-t{tid}", "status": "connecting"},
                    "qrcode": {"pairingCode": "ABCD-1234", "code": "2@XYZ", "base64": f"data:image/png;base64,{fake_qr}"},
                },
            )
        if "/webhook/set/" in url and method == "POST":
            wh_body = kw.get("json") or {}
            assert isinstance(wh_body.get("webhook"), dict) and wh_body["webhook"].get("enabled") is True
            return _FakeResp(200, {"webhook": {"enabled": True}})
        if "/instance/fetchInstances" in url and method == "GET":
            return _FakeResp(200, [{"name": f"ugos-t{tid}", "ownerJid": "5514991234567@s.whatsapp.net", "profileName": "Oficina Conectada"}])
        if "/instance/logout/" in url or "/instance/delete/" in url:
            evo_state["state"] = "uncreated"
            return _FakeResp(200, {"status": "SUCCESS"})
        return _FakeResp(404)

    evo_state["state"] = "uncreated"
    with patch.object(settings, "EVOLUTION_API_URL", "https://evo.exemplo.projetosunion.cloud"), patch.object(
        settings, "EVOLUTION_API_KEY", "evo-secret-key-test"
    ), patch("app.services.local_leads.whatsapp_provider.httpx.Client", _fake_client_factory(_evo_handler)):
        r_conn = client.post(
            "/api/v1/local-leads/whatsapp/evolution/connect",
            headers=_h(tok),
            json={"risk_acknowledged": True},
        )
        assert r_conn.status_code == 200
        cj = r_conn.json()
        assert cj["ok"] is True
        assert cj["connected"] is False
        assert cj["qrcode_base64"].startswith("data:image/png;base64,")
        assert cj["pairing_code"] == "ABCD-1234"
        assert "evo-secret-key-test" not in r_conn.text

        # Enquanto AGUARDANDO_QR, /whatsapp/status preserva o qrcode_base64 para resistir a reloads (F5)
        hub_qr = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok)).json()
        assert hub_qr["evolution_status"]["connection_state"] == "AGUARDANDO_QR"
        assert hub_qr["evolution_status"]["qrcode_base64"].startswith("data:image/png;base64,")

        # Simula escaneamento no celular -> estado muda para open e limpa QR temporário
        evo_state["state"] = "open"
        r_st = client.get("/api/v1/local-leads/whatsapp/evolution/status", headers=_h(tok))
        assert r_st.status_code == 200
        sj = r_st.json()
        assert sj["connected"] is True
        assert sj["status"]["connection_state"] == "CONECTADO"
        assert sj["status"]["qrcode_base64"] == ""
        assert sj["status"]["connected_number"] == "+5514991234567"

        # Status unificado do Hub inclui evolution_status conectado
        hub = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok)).json()
        assert hub["evolution_status"]["connected"] is True

        # Desconectar limpa sessão e retorna para DESCONECTADO
        r_disc = client.post("/api/v1/local-leads/whatsapp/evolution/disconnect", headers=_h(tok))
        assert r_disc.status_code == 200
        assert r_disc.json()["ok"] is True


def test_02_evolution_send_lgpd_optout_idempotency_and_failure(client: TestClient):
    """Bloqueia sem consentimento/opt-out, envia texto real com idempotência e registra FAILED + 502 quando servidor falha."""
    tok, tid, _ = _register(client, "evo_send")

    def _evo_handler(method, url, **kw):
        if "/instance/connectionState/" in url:
            return _FakeResp(200, {"instance": {"instanceName": f"ugos-t{tid}", "state": "open"}})
        if "/instance/fetchInstances" in url:
            return _FakeResp(200, [{"name": f"ugos-t{tid}", "ownerJid": "5514998880000@s.whatsapp.net"}])
        if "/webhook/set/" in url:
            return _FakeResp(200, {"ok": True})
        if "/message/sendText/" in url:
            body = kw.get("json") or {}
            if "FALHAR" in str(body.get("text") or ""):
                return _FakeResp(503, text="Evolution gateway down")
            return _FakeResp(201, {"key": {"id": f"EVO_MSG_{RUN_SUFFIX}", "fromMe": True}})
        return _FakeResp(404)

    with patch.object(settings, "EVOLUTION_API_URL", "https://evo.exemplo.projetosunion.cloud"), patch.object(
        settings, "EVOLUTION_API_KEY", "evo-secret-key-test"
    ), patch("app.services.local_leads.whatsapp_provider.httpx.Client", _fake_client_factory(_evo_handler)):
        r_c = client.post(
            "/api/v1/local-leads/whatsapp/evolution/connect",
            headers=_h(tok),
            json={"risk_acknowledged": True},
        )
        assert r_c.status_code == 200 and r_c.json()["connected"] is True

        # Contato sem consentimento -> 403 bloqueado mesmo com Evolution conectada!
        lead_no_lgpd = client.post(
            "/api/v1/local-leads/whatsapp/contacts/manual",
            headers=_h(tok),
            json={"business_name": "Contato Sem Consentimento Evo", "phone": "(14) 99111-2233", "grant_consent": False},
        ).json()["lead"]
        assert client.post(
            f"/api/v1/local-leads/{lead_no_lgpd['id']}/interact",
            headers=_h(tok),
            json={"channel": "WHATSAPP_EVOLUTION", "interaction_type": "EVOLUTION_SEND", "custom_message": "Oi", "send_now": True},
        ).status_code == 403

        # Contato com consentimento -> envia via Evolution API e registra idempotência
        lead_ok = client.post(
            "/api/v1/local-leads/whatsapp/contacts/manual",
            headers=_h(tok),
            json={
                "business_name": "Contato Autorizado Evo",
                "phone": "(14) 99222-3344",
                "grant_consent": True,
                "consent_source": "Site",
                "consent_evidence": "Form #2100",
            },
        ).json()["lead"]

        idem = f"evo-idem-{RUN_SUFFIX}"
        r_send = client.post(
            f"/api/v1/local-leads/{lead_ok['id']}/interact",
            headers=_h(tok),
            json={
                "channel": "WHATSAPP_EVOLUTION",
                "interaction_type": "EVOLUTION_SEND",
                "custom_message": "Olá! Orçamento Bauru pronto 🔧✅",
                "idempotency_key": idem,
                "send_now": True,
            },
        )
        assert r_send.status_code == 200
        sj = r_send.json()
        assert sj["ok"] is True
        assert sj["delivery_status"] == "ACCEPTED_BY_PROVIDER"
        assert sj["external_message_id"] == f"EVO_MSG_{RUN_SUFFIX}"

        # Replay idempotente
        r_rep = client.post(
            f"/api/v1/local-leads/{lead_ok['id']}/interact",
            headers=_h(tok),
            json={
                "channel": "WHATSAPP_EVOLUTION",
                "interaction_type": "EVOLUTION_SEND",
                "custom_message": "Olá! Orçamento Bauru pronto 🔧✅",
                "idempotency_key": idem,
                "send_now": True,
            },
        )
        assert r_rep.status_code == 200 and r_rep.json()["idempotent_replay"] is True

        # Falha 503 da Evolution retorna 502 e grava FAILED no banco
        r_fail = client.post(
            f"/api/v1/local-leads/{lead_ok['id']}/interact",
            headers=_h(tok),
            json={
                "channel": "WHATSAPP_EVOLUTION",
                "interaction_type": "EVOLUTION_SEND",
                "custom_message": "Mensagem FALHAR teste",
                "send_now": True,
            },
        )
        assert r_fail.status_code == 502
        assert r_fail.json()["delivery_status"] == "FAILED"

        # Teste autorizado direto
        r_ts = client.post(
            "/api/v1/local-leads/whatsapp/evolution/test-send",
            headers=_h(tok),
            json={"to_phone": "(14) 99555-6677", "message": "Teste Evolution direto", "authorized_test_recipient": True},
        )
        assert r_ts.status_code == 200 and r_ts.json()["external_message_id"] == f"EVO_MSG_{RUN_SUFFIX}"

        # Opt-out bloqueia futuro envio via Evolution
        client.post(f"/api/v1/local-leads/{lead_ok['id']}/opt-out", headers=_h(tok), json={"reason": "Pediu sair"})
        assert client.post(
            f"/api/v1/local-leads/{lead_ok['id']}/interact",
            headers=_h(tok),
            json={"channel": "WHATSAPP_EVOLUTION", "interaction_type": "EVOLUTION_SEND", "custom_message": "Tentativa", "send_now": True},
        ).status_code == 403


def test_03_evolution_webhook_token_delivery_read_inbound_sair_and_isolation(client: TestClient):
    """Valida token exclusivo do webhook Evolution, updates de entrega/leitura, resposta SAIR com opt-out automático e isolamento."""
    tok_a, tid_a, _ = _register(client, "evo_wh_a")
    tok_b, tid_b, _ = _register(client, "evo_wh_b")

    def _evo_handler(method, url, **kw):
        if "/instance/connectionState/" in url:
            return _FakeResp(200, {"instance": {"state": "open"}})
        if "/instance/fetchInstances" in url:
            return _FakeResp(200, [])
        if "/webhook/set/" in url:
            return _FakeResp(200, {"ok": True})
        if "/message/sendText/" in url:
            return _FakeResp(201, {"key": {"id": f"EVO_WH_{RUN_SUFFIX}"}})
        return _FakeResp(404)

    with patch.object(settings, "EVOLUTION_API_URL", "https://evo.exemplo.projetosunion.cloud"), patch.object(
        settings, "EVOLUTION_API_KEY", "evo-secret-key-test"
    ), patch("app.services.local_leads.whatsapp_provider.httpx.Client", _fake_client_factory(_evo_handler)):
        client.post("/api/v1/local-leads/whatsapp/evolution/connect", headers=_h(tok_a), json={"risk_acknowledged": True})
        lead_a = client.post(
            "/api/v1/local-leads/whatsapp/contacts/manual",
            headers=_h(tok_a),
            json={
                "business_name": "Cliente Webhook Evo",
                "phone": "+5514993334455",
                "grant_consent": True,
                "consent_source": "Portal",
                "consent_evidence": "Aceite #88",
            },
        ).json()["lead"]
        client.post(
            f"/api/v1/local-leads/{lead_a['id']}/interact",
            headers=_h(tok_a),
            json={"channel": "WHATSAPP_EVOLUTION", "interaction_type": "EVOLUTION_SEND", "custom_message": "Olá cliente", "send_now": True},
        )

    hub_a = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok_a)).json()
    wh_url = hub_a["evolution_status"]["webhook_url"]
    wh_token = wh_url.split("token=")[-1]

    # Token errado -> 403
    r_bad = client.post(
        f"/api/v1/webhooks/evolution/{tid_a}?token=invalido",
        json={"event": "MESSAGES_UPDATE", "data": {"key": {"id": f"EVO_WH_{RUN_SUFFIX}"}, "status": "READ"}},
    )
    assert r_bad.status_code == 403

    # Tenant B não consegue usar token ou endpoint de B para atualizar A
    assert (
        client.post(
            f"/api/v1/webhooks/evolution/{tid_b}?token={wh_token}",
            json={"event": "MESSAGES_UPDATE", "data": {"key": {"id": f"EVO_WH_{RUN_SUFFIX}"}, "status": "READ"}},
        ).status_code
        == 403
    )

    # Delivery / Read válido atualiza histórico
    r_read = client.post(
        f"/api/v1/webhooks/evolution/{tid_a}?token={wh_token}",
        json={"event": "MESSAGES_UPDATE", "data": {"key": {"id": f"EVO_WH_{RUN_SUFFIX}"}, "status": "READ"}},
    )
    assert r_read.status_code == 200 and r_read.json()["statuses_updated"] >= 1

    # Atualização QRCODE_UPDATED via webhook armazena QR atualizado no status do tenant
    with patch.object(settings, "EVOLUTION_API_URL", "https://evo.exemplo.projetosunion.cloud"), patch.object(
        settings, "EVOLUTION_API_KEY", "evo-secret-key-test"
    ):
        r_qr_wh = client.post(
            f"/api/v1/webhooks/evolution/{tid_a}?token={wh_token}",
            json={"event": "QRCODE_UPDATED", "data": {"qrcode": {"base64": "YWJj", "pairingCode": "NEW-9999"}}},
        )
        assert r_qr_wh.status_code == 200 and r_qr_wh.json()["statuses_updated"] == 1
        hub_after_qr = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok_a)).json()
        assert hub_after_qr["evolution_status"]["qrcode_base64"] == "data:image/png;base64,YWJj"

    # Resposta inbound SAIR gera opt-out automático
    r_in = client.post(
        f"/api/v1/webhooks/evolution/{tid_a}?token={wh_token}",
        json={
            "event": "MESSAGES_UPSERT",
            "data": {
                "key": {"id": f"IN_{RUN_SUFFIX}", "fromMe": False, "remoteJid": "5514993334455@s.whatsapp.net"},
                "message": {"conversation": "SAIR"},
            },
        },
    )
    assert r_in.status_code == 200 and r_in.json()["auto_opt_outs"] == 1
    ld_after = client.get(f"/api/v1/local-leads/{lead_a['id']}", headers=_h(tok_a)).json()
    assert ld_after["whatsapp_status"] == "OPT_OUT"
