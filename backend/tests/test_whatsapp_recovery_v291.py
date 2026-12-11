"""Suíte obrigatória — Recuperação Funcional WhatsApp (v2.9.1 / Seção 8 — 18 cenários)."""

from __future__ import annotations

import os
import sys
import tempfile
import urllib.parse
import uuid
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

_TMP_DB = Path(tempfile.mkdtemp(prefix="ugos_v291_")) / "v291_recovery.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.as_posix()}")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "3000")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal
from app.main import app
from app.models.entities import CRMLead, LocalLead, LocalLeadInteraction
from app.services.local_leads.whatsapp_provider import WhatsAppProvider

RUN_SUFFIX = uuid.uuid4().hex[:6]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, tag: str) -> tuple[str, int, str]:
    em = f"v291.{tag}.{RUN_SUFFIX}@empresa.com.br"
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": em,
            "password": "Strong#V291Pass!",
            "full_name": f"Operador {tag}",
            "company_name": f"Empresa {tag} {RUN_SUFFIX} Ltda",
        },
    )
    assert r.status_code in (200, 201), r.text
    d = r.json()
    return d["access_token"], int(d["tenant"]["id"]), em


class _FakeResp:
    def __init__(self, status_code: int, text: str = "", json_data=None, headers=None, url: str = "https://graph.facebook.com"):
        self.status_code = status_code
        self.text = text
        self._json = json_data
        self.headers = headers or {}
        self.url = url

    def json(self):
        return self._json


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


def test_01_valid_invalid_phone_formatting_country_and_wame_links(client: TestClient):
    """
    Cobre itens 1, 2, 3, 4, 5, 6, 7 e 8 da Seção 8:
    telefone válido, inválido, acentos, emojis, mensagem longa (>900 chars sem truncar),
    link wa.me UTF-8, número sem código do país e número com formatação.
    """
    # 1. Telefone válido e número sem DDI (resolvido para BR +55)
    p_no_cc = WhatsAppProvider.build_validated_link_payload("(14) 99123-4567", "Olá!", default_region="BR", require_message=True)
    assert p_no_cc["valid"] is True
    assert p_no_cc["phone_e164"] == "+5514991234567"
    assert p_no_cc["digits"] == "5514991234567"
    assert p_no_cc["whatsapp_link"].startswith("https://wa.me/5514991234567?text=")

    # 8. Número com caracteres extras/separadores
    p_fmt = WhatsAppProvider.build_validated_link_payload("+55 (14) 3218-0544", "Teste", default_region="BR", require_message=True)
    assert p_fmt["valid"] is True and p_fmt["digits"] == "551432180544"
    assert "(" not in p_fmt["whatsapp_link"].split("?")[0] and "+" not in p_fmt["whatsapp_link"].split("?")[0]

    # 2. Telefone inválido e link vazio bloqueados
    assert WhatsAppProvider.build_validated_link_payload("123", "Oi", require_message=True)["valid"] is False
    assert WhatsAppProvider.build_validated_link_payload("telefone-invalido", "Oi")["whatsapp_link"] == ""
    assert WhatsAppProvider.build_validated_link_payload("+5514991234567", "   ", require_message=True)["valid"] is False

    # 3, 4, 5 & 6. Acentos, emojis e mensagem longa (> 900 chars) via endpoint real sem truncar
    tok, _tid, _ = _register(client, "links_utf8")
    r_val = client.post(
        "/api/v1/local-leads/whatsapp/validate-link",
        headers=_h(tok),
        json={"phone": "(14) 99876-5432", "country": "Brasil", "text": ""},
    )
    assert r_val.status_code == 200 and r_val.json()["valid"] is False

    r_add = client.post(
        "/api/v1/local-leads/whatsapp/contacts/manual",
        headers=_h(tok),
        json={
            "business_name": "Contato Teste Acentos Emojis",
            "phone": "(14) 99876-5432",
            "country": "Brasil",
            "grant_consent": True,
            "consent_source": "Número de teste autorizado",
            "consent_evidence": "Aceite de QA #01",
        },
    )
    assert r_add.status_code == 200, r_add.text
    lead = r_add.json()["lead"]
    assert lead["phone_e164"] == "+5514998765432"
    assert lead["phone_country"] == "BR"
    # Telefone válido jamais afirma WhatsApp confirmado sem entrega/resposta real
    assert lead["whatsapp_confirmed"] is False

    long_tail = "Detalhamento técnico: " + ("Orçamento completo & condições especiais para você — " * 20)
    rich_msg = f"Olá! 🔧🚗 Atenção à promoção de revisão & alinhamento (100% transparente).\n{long_tail}\nResponda SAIR para cancelar."
    assert len(rich_msg) > 900

    r_prep = client.post(
        f"/api/v1/local-leads/{lead['id']}/interact",
        headers=_h(tok),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": rich_msg, "confirm_send": True},
    )
    assert r_prep.status_code == 200, r_prep.text
    pj = r_prep.json()
    assert pj["delivery_status"] == "PREPARED"
    assert pj["rendered_message"] == rich_msg
    assert len(pj["rendered_message"]) > 900
    assert pj["manual_whatsapp_link"].startswith("https://wa.me/5514998765432?text=")
    parsed_qs = urllib.parse.parse_qs(urllib.parse.urlsplit(pj["manual_whatsapp_link"]).query)
    assert parsed_qs["text"][0] == rich_msg


def test_02_consent_opt_out_assisted_lifecycle_crm_bridge_and_history(client: TestClient):
    """
    Cobre itens 9, 10, 15 e 16 da Seção 8:
    contato sem consentimento, opt-out, vínculo CRM preservando LGPD,
    transição PREPARED -> WHATSAPP_OPENED -> MANUAL_CONFIRMED_SENT e histórico completo.
    """
    tok, tid, _ = _register(client, "assisted_flow")

    # Contato sem consentimento -> 403 autoritativo no backend
    r_c1 = client.post(
        "/api/v1/local-leads/whatsapp/contacts/manual",
        headers=_h(tok),
        json={"business_name": "Sem Consentimento Ltda", "phone": "+5514991112200", "grant_consent": False},
    )
    assert r_c1.status_code == 200
    lid1 = r_c1.json()["lead"]["id"]
    r_blk = client.post(
        f"/api/v1/local-leads/{lid1}/interact",
        headers=_h(tok),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Teste sem consentimento", "confirm_send": True},
    )
    assert r_blk.status_code == 403

    # Opt-out bloqueia no backend
    r_c2 = client.post(
        "/api/v1/local-leads/whatsapp/contacts/manual",
        headers=_h(tok),
        json={
            "business_name": "Cliente OptOut",
            "phone": "+5514992223300",
            "grant_consent": True,
            "consent_source": "Form #2",
            "consent_evidence": "Aceite #2",
        },
    )
    lid2 = r_c2.json()["lead"]["id"]
    assert client.post(f"/api/v1/local-leads/{lid2}/opt-out", headers=_h(tok), json={"reason": "SAIR"}).status_code == 200
    assert (
        client.post(
            f"/api/v1/local-leads/{lid2}/interact",
            headers=_h(tok),
            json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Tentativa pós opt-out", "confirm_send": True},
        ).status_code
        == 403
    )

    # CRM Lead com consent_lgpd=True -> sincroniza na Central de WhatsApp e cumpre todo o fluxo assistido
    db = SessionLocal()
    try:
        crm_row = CRMLead(
            tenant_id=tid,
            full_name="Cliente CRM Autorizado",
            email=f"crm.{RUN_SUFFIX}@cliente.com.br",
            phone="(14) 99333-4455",
            company_name="Cliente CRM Autorizado Ltda",
            consent_lgpd=True,
            consent_source="Formulário Site #77",
            opt_out=False,
        )
        db.add(crm_row)
        db.commit()
        db.refresh(crm_row)
        crm_id = crm_row.id
    finally:
        db.close()

    contacts_res = client.get("/api/v1/local-leads/whatsapp/contacts", headers=_h(tok))
    assert contacts_res.status_code == 200
    assert any(c.get("crm_lead_id") == crm_id and c.get("source_table") == "CRM" for c in contacts_res.json()["items"])

    prep_crm = client.post(f"/api/v1/local-leads/whatsapp/crm/{crm_id}/prepare", headers=_h(tok))
    assert prep_crm.status_code == 200
    crm_local_id = prep_crm.json()["lead"]["id"]
    assert prep_crm.json()["lead"]["whatsapp_status"] == "CONSENT_RECORDED"

    # Passo 4 prepare -> mark-opened -> confirm-manual-sent
    r_p = client.post(
        f"/api/v1/local-leads/{crm_local_id}/interact",
        headers=_h(tok),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Olá Cliente CRM! 👍", "confirm_send": True},
    )
    assert r_p.status_code == 200
    ix_id = r_p.json()["interaction_id"]
    assert r_p.json()["delivery_status"] == "PREPARED"

    r_o = client.post(f"/api/v1/local-leads/interactions/{ix_id}/mark-opened", headers=_h(tok))
    assert r_o.status_code == 200
    assert r_o.json()["delivery_status"] == "WHATSAPP_OPENED"
    assert "WhatsApp aberto. Revise a mensagem e conclua o envio no aplicativo." in r_o.json()["message"]

    r_m = client.post(
        f"/api/v1/local-leads/interactions/{ix_id}/confirm-manual-sent",
        headers=_h(tok),
        json={"note": "Concluído no WhatsApp Desktop"},
    )
    assert r_m.status_code == 200 and r_m.json()["delivery_status"] == "MANUAL_CONFIRMED_SENT"

    hub = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok)).json()
    assert hub["metrics"]["manual_confirmed_sent"] >= 1
    assert any(h["id"] == ix_id and h["delivery_status"] == "MANUAL_CONFIRMED_SENT" for h in hub["history"])


def test_03_meta_api_missing_invalid_operational_send_error_and_idempotency(client: TestClient):
    """
    Cobre itens 11, 12, 13, 14 e 17 da Seção 8:
    API sem credenciais, credencial inválida, envio direto operacional + teste autorizado,
    erro real da Meta gravando FAILED e replay idempotente sem duplicar envio.
    """
    tok, _tid, _ = _register(client, "meta_official")

    # 11. Sem credenciais -> lista exatamente o que falta e não bloqueia Modo Assistido
    st0 = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok)).json()["whatsapp_status"]
    assert st0["status"] == "PENDING_CONFIGURATION"
    assert st0["manual_mode_available"] is True
    assert len(st0["missing_fields"]) >= 2
    assert client.post(
        "/api/v1/local-leads/whatsapp/test-send",
        headers=_h(tok),
        json={"to_phone": "+5514998887766", "authorized_test_recipient": True},
    ).status_code == 400

    # 12. Credenciais inválidas -> ERRO_AUTENTICACAO sem vazar token
    secret_tok = f"EAAG_SECRET_NEVER_LEAK_{RUN_SUFFIX}"
    with patch(
        "app.services.local_leads.whatsapp_provider.httpx.Client",
        _fake_client_factory(lambda m, u, **kw: _FakeResp(401, json_data={"error": {"message": "Invalid OAuth token"}})),
    ):
        r_inv = client.post(
            "/api/v1/local-leads/whatsapp/configure",
            headers=_h(tok),
            json={"phone_number_id": "10555666777", "access_token": secret_tok},
        )
    assert r_inv.status_code == 200 and r_inv.json()["ok"] is False
    assert r_inv.json()["status"]["connection_state"] == "ERRO_AUTENTICACAO"
    assert secret_tok not in r_inv.text

    # 13. Credenciais válidas SEM waba_id -> INTEGRACAO_OPERACIONAL (precedência corrigida!) + envio direto e teste autorizado
    sent_calls = {"n": 0}

    def _meta_handler(method, url, **kw):
        if "/me/permissions" in url:
            return _FakeResp(200, json_data={"data": [{"permission": "whatsapp_business_messaging", "status": "granted"}]})
        if "/10555666777" in url and method == "GET":
            return _FakeResp(200, json_data={"display_phone_number": "+55 14 3222-8899", "verified_name": "Union Oficial", "quality_rating": "GREEN"})
        if "/messages" in url and method == "POST":
            sent_calls["n"] += 1
            if sent_calls["n"] == 99:
                return _FakeResp(500)
            return _FakeResp(200, json_data={"messages": [{"id": f"wamid.OK.{sent_calls['n']}"}]})
        return _FakeResp(404)

    with patch("app.services.local_leads.whatsapp_provider.httpx.Client", _fake_client_factory(_meta_handler)):
        r_ok = client.post(
            "/api/v1/local-leads/whatsapp/configure",
            headers=_h(tok),
            json={"phone_number_id": "10555666777", "access_token": secret_tok, "app_secret": "sec", "verify_token": "vt"},
        )
        assert r_ok.status_code == 200 and r_ok.json()["ok"] is True
        assert r_ok.json()["status"]["connection_state"] == "INTEGRACAO_OPERACIONAL"
        assert "whatsapp_business_messaging" in r_ok.json()["status"]["permissions_granted"]

        # Cadastrar contato autorizado e enviar diretamente com idempotency_key
        ld_res = client.post(
            "/api/v1/local-leads/whatsapp/contacts/manual",
            headers=_h(tok),
            json={
                "business_name": "Destinatário Meta Oficial",
                "phone": "+5514994445566",
                "grant_consent": True,
                "consent_source": "Portal Web",
                "consent_evidence": "Protocolo #556",
            },
        )
        lid = ld_res.json()["lead"]["id"]

        idem_k = f"direct-{RUN_SUFFIX}"
        r_send = client.post(
            f"/api/v1/local-leads/{lid}/interact",
            headers=_h(tok),
            json={
                "channel": "WHATSAPP_OFFICIAL",
                "interaction_type": "OFFICIAL_WABA_SEND",
                "custom_message": "Envio direto Meta ✅",
                "idempotency_key": idem_k,
                "send_now": True,
                "confirm_send": True,
            },
        )
        assert r_send.status_code == 200, r_send.text
        sj = r_send.json()
        assert sj["delivery_status"] == "ACCEPTED_BY_PROVIDER"
        assert sj["external_message_id"] == "wamid.OK.1"

        # 17. Replay idempotente NÃO reenvia para Meta!
        r_replay = client.post(
            f"/api/v1/local-leads/{lid}/interact",
            headers=_h(tok),
            json={
                "channel": "WHATSAPP_OFFICIAL",
                "interaction_type": "OFFICIAL_WABA_SEND",
                "custom_message": "Envio direto Meta ✅",
                "idempotency_key": idem_k,
                "send_now": True,
                "confirm_send": True,
            },
        )
        assert r_replay.status_code == 200 and r_replay.json()["idempotent_replay"] is True
        assert sent_calls["n"] == 1

        # Teste explícito para destinatário de teste autorizado
        r_ts = client.post(
            "/api/v1/local-leads/whatsapp/test-send",
            headers=_h(tok),
            json={"to_phone": "(14) 99555-6677", "message": "Teste autorizado", "authorized_test_recipient": True},
        )
        assert r_ts.status_code == 200 and r_ts.json()["delivery_status"] == "ACCEPTED_BY_PROVIDER"

    # 14. Erro da Meta (HTTP 400 template/rejeição) grava FAILED no histórico e devolve HTTP 502 honesto
    with patch(
        "app.services.local_leads.whatsapp_provider.httpx.Client",
        _fake_client_factory(lambda m, u, **kw: _FakeResp(400, json_data={"error": {"message": "(#131047) Re-engagement message"}})),
    ):
        r_fail = client.post(
            f"/api/v1/local-leads/{lid}/interact",
            headers=_h(tok),
            json={
                "channel": "WHATSAPP_OFFICIAL",
                "interaction_type": "OFFICIAL_WABA_SEND",
                "custom_message": "Mensagem que a Meta recusa",
                "send_now": True,
                "confirm_send": True,
            },
        )
    assert r_fail.status_code == 502 and r_fail.json()["delivery_status"] == "FAILED"
    hist = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok)).json()["history"]
    assert any(h["delivery_status"] == "FAILED" and "131047" in (h["error_detail"] or "") for h in hist)

    # Salvar outra credencial via /integrations/connect NÃO apaga app_secret nem verify_token!
    with patch("app.services.local_leads.whatsapp_provider.httpx.Client", _fake_client_factory(_meta_handler)):
        r_intg = client.post(
            "/api/v1/integrations/connect",
            headers=_h(tok),
            json={
                "provider_key": "whatsapp_business",
                "credentials": {"phone_number_id": "10555666777", "waba_id": "20555", "permanent_access_token": secret_tok},
            },
        )
        assert r_intg.status_code == 200 and r_intg.json()["connected"] is True
    st_after = client.get("/api/v1/local-leads/whatsapp/status", headers=_h(tok)).json()["whatsapp_status"]
    assert st_after["app_secret_configured"] is True
    assert st_after["verify_token_configured"] is True


def test_04_strict_tenant_isolation_whatsapp_contacts_and_interactions(client: TestClient):
    """Cobre item 18 da Seção 8: isolamento absoluto multi-tenant nos novos endpoints WhatsApp."""
    tok_a, tid_a, _ = _register(client, "iso_a")
    tok_b, _tid_b, _ = _register(client, "iso_b")

    r_add_a = client.post(
        "/api/v1/local-leads/whatsapp/contacts/manual",
        headers=_h(tok_a),
        json={
            "business_name": "Empresa Exclusiva Tenant A",
            "phone": "+5514997778899",
            "grant_consent": True,
            "consent_source": "Portal A",
            "consent_evidence": "Aceite A",
        },
    )
    lid_a = r_add_a.json()["lead"]["id"]
    r_p_a = client.post(
        f"/api/v1/local-leads/{lid_a}/interact",
        headers=_h(tok_a),
        json={"channel": "WHATSAPP_MANUAL_LINK", "custom_message": "Mensagem secreta A", "confirm_send": True},
    )
    ix_a = r_p_a.json()["interaction_id"]

    # CRM Lead pertencente somente ao Tenant A
    db = SessionLocal()
    try:
        crm_a = CRMLead(
            tenant_id=tid_a,
            full_name="Sigiloso A",
            email=f"sig.{RUN_SUFFIX}@a.com",
            phone="+5514990001122",
            company_name="Sigiloso A Ltda",
        )
        db.add(crm_a)
        db.commit()
        db.refresh(crm_a)
        crm_id_a = crm_a.id
    finally:
        db.close()

    # Tenant B não enxerga contato de A nem consegue abrir/confirmar/preparar nada de A
    contacts_b = client.get("/api/v1/local-leads/whatsapp/contacts", headers=_h(tok_b)).json()["items"]
    assert all(c["business_name"] != "Empresa Exclusiva Tenant A" and c.get("crm_lead_id") != crm_id_a for c in contacts_b)
    assert client.post(f"/api/v1/local-leads/whatsapp/crm/{crm_id_a}/prepare", headers=_h(tok_b)).status_code == 404
    assert client.post(f"/api/v1/local-leads/interactions/{ix_a}/mark-opened", headers=_h(tok_b)).status_code == 404
    assert client.post(f"/api/v1/local-leads/interactions/{ix_a}/confirm-manual-sent", headers=_h(tok_b), json={}).status_code == 404


def test_05_release_manifest_respects_postgres_column_limits():
    """Previne StringDataRightTruncation no PostgreSQL validando todos os limites VARCHAR de ReleaseRecord."""
    import json
    from app.models.entities import ReleaseRecord

    manifest = json.loads((BACKEND_DIR.parent / "release_manifest.json").read_text(encoding="utf-8"))
    for rel in manifest.get("releases", []):
        assert len(str(rel.get("version") or "")) <= ReleaseRecord.version.type.length
        assert len(str(rel.get("git_tag") or "")) <= ReleaseRecord.git_tag.type.length
        assert len(str(rel.get("release_date") or "")) <= ReleaseRecord.release_date.type.length
        assert len(str(rel.get("phase") or "")) <= ReleaseRecord.phase_label.type.length
        assert len(str(rel.get("deploy_status") or "")) <= ReleaseRecord.deploy_status.type.length
        assert len(str(rel.get("title") or "")) <= ReleaseRecord.title.type.length
        assert len(str(rel.get("tests_summary") or "")) <= ReleaseRecord.tests_summary.type.length

