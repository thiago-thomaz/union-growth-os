from __future__ import annotations

import json
import urllib.parse
from abc import ABC, abstractmethod
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret
from app.models.entities import IntegrationConnection


class WhatsAppProvider(ABC):
    """Interface abstrata para provedor oficial de WhatsApp (zero APIs não oficiais)."""

    @abstractmethod
    def get_status(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def send_message(self, *, to_e164: str, text: str, idempotency_key: str = "") -> dict[str, Any]:
        ...

    @staticmethod
    def build_individual_chat_link(to_e164: str | None, text: str = "") -> str:
        digits = "".join(ch for ch in (to_e164 or "") if ch.isdigit())
        if not digits:
            return ""
        if text:
            return f"https://wa.me/{digits}?text={urllib.parse.quote(text)}"
        return f"https://wa.me/{digits}"


class OfficialMetaWhatsAppProvider(WhatsAppProvider):
    """
    Implementação oficial Meta WhatsApp Cloud API.
    Não presume gratuidade; sem credenciais válidas desativa envio automático e retorna PENDING_CONFIGURATION.
    """

    def __init__(self, db: Session | None = None, tenant_id: int | None = None):
        self.db = db
        self.tenant_id = tenant_id
        self._creds = self._load_credentials()

    def _load_credentials(self) -> dict[str, str]:
        if self.db and self.tenant_id:
            row = (
                self.db.query(IntegrationConnection)
                .filter(
                    IntegrationConnection.tenant_id == self.tenant_id,
                    IntegrationConnection.provider_key == "whatsapp_business",
                )
                .first()
            )
            if row and row.status == "CONNECTED" and row.encrypted_credentials:
                try:
                    raw = decrypt_secret(row.encrypted_credentials)
                    data = json.loads(raw) if raw else {}
                    token = str(data.get("permanent_access_token") or data.get("access_token") or "").strip()
                    pn_id = str(data.get("phone_number_id") or "").strip()
                    waba_id = str(data.get("waba_id") or "").strip()
                    if token and pn_id:
                        return {
                            "access_token": token,
                            "phone_number_id": pn_id,
                            "waba_id": waba_id,
                            "source": "TENANT_INTEGRATION_VAULT",
                        }
                except Exception:
                    pass

        env_tok = (settings.WHATSAPP_BUSINESS_TOKEN or "").strip()
        env_pn = (settings.WHATSAPP_PHONE_NUMBER_ID or "").strip()
        if env_tok and env_pn:
            return {
                "access_token": env_tok,
                "phone_number_id": env_pn,
                "waba_id": "",
                "source": "ENVIRONMENT_CONFIG",
            }
        return {}

    def is_configured(self) -> bool:
        return bool(self._creds.get("access_token") and self._creds.get("phone_number_id"))

    def get_status(self) -> dict[str, Any]:
        configured = self.is_configured()
        return {
            "provider": "OfficialMetaWhatsAppCloudAPI",
            "status": "CONNECTED" if configured else "PENDING_CONFIGURATION",
            "auto_send_enabled": configured,
            "credentials_source": self._creds.get("source") if configured else "NONE",
            "manual_mode_available": True,
            "notice": (
                "Integração oficial Meta Cloud API ativa."
                if configured
                else "Credenciais oficiais do WhatsApp Cloud API não configuradas (PENDING_CONFIGURATION). "
                "Envio automático desativado; utilize o link individual manual após consentimento."
            ),
        }

    def send_message(self, *, to_e164: str, text: str, idempotency_key: str = "") -> dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "PENDING_CONFIGURATION",
                "transient": False,
                "error": "Envio automático bloqueado: credenciais oficiais WhatsApp Business ausentes.",
            }

        digits = "".join(ch for ch in (to_e164 or "") if ch.isdigit())
        if not digits:
            return {
                "ok": False,
                "status": "FAILED",
                "transient": False,
                "error": "Número E.164 inválido para envio.",
            }

        url = f"https://graph.facebook.com/v21.0/{self._creds['phone_number_id']}/messages"
        headers = {
            "Authorization": f"Bearer {self._creds['access_token']}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": digits,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json=payload, headers=headers)
            if resp.status_code in (429, 500, 502, 503, 504):
                return {
                    "ok": False,
                    "status": "FAILED",
                    "transient": True,
                    "error": f"Erro transitório API oficial WhatsApp (HTTP {resp.status_code}).",
                }
            if resp.status_code >= 400:
                return {
                    "ok": False,
                    "status": "FAILED",
                    "transient": False,
                    "error": f"Rejeição permanente API oficial WhatsApp (HTTP {resp.status_code}).",
                }
            body = resp.json()
            msg_id = ""
            if isinstance(body.get("messages"), list) and body["messages"]:
                msg_id = str(body["messages"][0].get("id") or "")
            return {
                "ok": True,
                "status": "SENT",
                "transient": False,
                "message_reference": msg_id or idempotency_key,
            }
        except httpx.HTTPError as exc:
            return {
                "ok": False,
                "status": "FAILED",
                "transient": True,
                "error": f"Falha transitória de rede ao chamar WhatsApp Cloud API: {str(exc)[:180]}",
            }
