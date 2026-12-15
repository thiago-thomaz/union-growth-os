from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import secrets
import time
import urllib.parse
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret, encrypt_secret, mask_secret, sanitize_text
from app.models.entities import IntegrationAuditEvent, IntegrationConnection

logger = logging.getLogger("union_growth_os.local_leads.whatsapp")

_OPT_OUT_KEYWORDS = {"sair", "parar", "pare", "stop", "cancelar", "descadastrar", "remover"}


class WhatsAppProvider(ABC):
    """Interface abstrata para provedores de WhatsApp (API Oficial Meta Cloud, Evolution API v2 e link manual wa.me)."""

    @abstractmethod
    def get_status(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def send_message(
        self,
        *,
        to_e164: str,
        text: str,
        idempotency_key: str = "",
        meta_template_name: str = "",
        meta_language_code: str = "pt_BR",
        meta_body_params: list[str] | None = None,
    ) -> dict[str, Any]:
        ...

    @staticmethod
    def validate_and_format_phone(raw_phone: str | None, default_region: str = "BR") -> dict[str, Any]:
        from app.services.local_leads.phone_and_scoring import normalize_phone

        return normalize_phone(raw_phone, default_region=default_region)

    @staticmethod
    def _clean_outbound_text(text: str | None) -> str:
        raw = str(text or "")
        # Preserva acentos, emojis e quebras de linha, removendo apenas caracteres de controle inválidos.
        cleaned = "".join(ch for ch in raw if ch in ("\n", "\r", "\t") or ord(ch) >= 32)
        return cleaned.strip()

    @staticmethod
    def build_validated_link_payload(
        to_phone: str | None,
        text: str = "",
        *,
        default_region: str = "BR",
        require_message: bool = False,
    ) -> dict[str, Any]:
        norm = WhatsAppProvider.validate_and_format_phone(to_phone, default_region=default_region)
        msg = WhatsAppProvider._clean_outbound_text(text)
        if not norm.get("phone_valid") or not norm.get("phone_e164"):
            return {
                "valid": False,
                "phone_original": norm.get("phone_original", ""),
                "phone_e164": None,
                "phone_country": norm.get("phone_country", ""),
                "digits": "",
                "whatsapp_link": "",
                "message": msg,
                "error": norm.get("validation_reason") or "Telefone inválido para gerar link WhatsApp (informe DDD/código do país).",
            }
        digits = "".join(ch for ch in str(norm["phone_e164"]) if ch.isdigit())
        if len(digits) < 8:
            return {
                "valid": False,
                "phone_original": norm.get("phone_original", ""),
                "phone_e164": norm.get("phone_e164"),
                "phone_country": norm.get("phone_country", ""),
                "digits": digits,
                "whatsapp_link": "",
                "message": msg,
                "error": "Número sem DDI/DDD completos para abrir no WhatsApp.",
            }
        if require_message and not msg:
            return {
                "valid": False,
                "phone_original": norm.get("phone_original", ""),
                "phone_e164": norm.get("phone_e164"),
                "phone_country": norm.get("phone_country", ""),
                "digits": digits,
                "whatsapp_link": "",
                "message": "",
                "error": "Escreva uma mensagem válida antes de gerar o link do WhatsApp.",
            }
        if msg:
            encoded = urllib.parse.quote(msg, safe="", encoding="utf-8")
            url = f"https://wa.me/{digits}?text={encoded}"
        else:
            url = f"https://wa.me/{digits}"
        return {
            "valid": True,
            "phone_original": norm.get("phone_original", ""),
            "phone_e164": norm.get("phone_e164"),
            "phone_country": norm.get("phone_country", ""),
            "digits": digits,
            "whatsapp_link": url,
            "message": msg,
            "error": "",
        }

    @staticmethod
    def build_individual_chat_link(
        to_e164: str | None,
        text: str = "",
        *,
        default_region: str = "BR",
        require_message: bool = False,
    ) -> str:
        res = WhatsAppProvider.build_validated_link_payload(
            to_e164,
            text,
            default_region=default_region,
            require_message=require_message,
        )
        return str(res.get("whatsapp_link") or "")


class OfficialMetaWhatsAppProvider(WhatsAppProvider):
    """
    Implementação oficial Meta WhatsApp Cloud API (v21.0).
    Sem credenciais válidas: nunca simula envio e opera com segurança no Modo Assistido (wa.me).
    """

    def __init__(self, db: Session | None = None, tenant_id: int | None = None):
        self.db = db
        self.tenant_id = tenant_id
        self._row: IntegrationConnection | None = None
        self._creds = self._load_credentials()

    def _load_credentials(self) -> dict[str, Any]:
        if self.db and self.tenant_id:
            row = (
                self.db.query(IntegrationConnection)
                .filter(
                    IntegrationConnection.tenant_id == self.tenant_id,
                    IntegrationConnection.provider_key == "whatsapp_business",
                )
                .first()
            )
            self._row = row
            if row and row.encrypted_credentials and row.status != "DISCONNECTED":
                try:
                    raw = decrypt_secret(row.encrypted_credentials)
                    data = json.loads(raw) if raw else {}
                    if isinstance(data, dict):
                        token = str(
                            data.get("permanent_access_token")
                            or data.get("access_token")
                            or data.get("system_user_access_token")
                            or ""
                        ).strip()
                        pn_id = str(data.get("phone_number_id") or "").strip()
                        waba_id = str(data.get("waba_id") or "").strip()
                        app_secret = str(data.get("app_secret") or "").strip()
                        verify_token = str(data.get("verify_token") or "").strip()
                        return {
                            "access_token": token,
                            "phone_number_id": pn_id,
                            "waba_id": waba_id,
                            "app_secret": app_secret,
                            "verify_token": verify_token,
                            "display_phone_number": str(data.get("display_phone_number") or row.account_identifier or ""),
                            "verified_name": str(data.get("verified_name") or ""),
                            "quality_rating": str(data.get("quality_rating") or ""),
                            "meta_templates_count": int(data.get("meta_templates_count") or 0),
                            "meta_approved_templates_count": int(data.get("meta_approved_templates_count") or 0),
                            "permissions_granted": list(data.get("permissions_granted") or []),
                            "source": "TENANT_INTEGRATION_VAULT",
                        }
                except Exception:
                    pass

        env_tok = (settings.WHATSAPP_BUSINESS_TOKEN or "").strip()
        env_pn = (settings.WHATSAPP_PHONE_NUMBER_ID or "").strip()
        if env_tok or env_pn:
            return {
                "access_token": env_tok,
                "phone_number_id": env_pn,
                "waba_id": "",
                "app_secret": (settings.WHATSAPP_APP_SECRET or "").strip(),
                "verify_token": (settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN or "").strip(),
                "display_phone_number": "",
                "verified_name": "",
                "quality_rating": "",
                "meta_templates_count": 0,
                "meta_approved_templates_count": 0,
                "source": "ENVIRONMENT_CONFIG",
            }
        return {}

    def is_configured(self) -> bool:
        return bool(self._creds.get("access_token") and self._creds.get("phone_number_id"))

    def is_connected_and_operational(self) -> bool:
        if not self.is_configured():
            return False
        if self._row:
            return (self._row.status or "").upper() in ("CONNECTED", "AUTHENTICATED")
        return True

    def get_status(self, *, internal_approved_templates_count: int = 0) -> dict[str, Any]:
        token = str(self._creds.get("access_token") or "")
        pn_id = str(self._creds.get("phone_number_id") or "")
        waba_id = str(self._creds.get("waba_id") or "")
        app_secret = str(self._creds.get("app_secret") or settings.WHATSAPP_APP_SECRET or "")
        verify_token = str(self._creds.get("verify_token") or settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN or "")
        raw_status = (self._row.status or "").upper() if self._row else ("CONNECTED" if (token and pn_id) else "PENDING_CREDENTIALS")
        last_error = (self._row.last_error or "") if self._row else ""
        last_tested = self._row.last_tested_at.isoformat() if (self._row and self._row.last_tested_at) else None
        approved_cnt = int(self._creds.get("meta_approved_templates_count") or 0)
        tpl_total = int(self._creds.get("meta_templates_count") or 0)
        permissions_granted = list(self._creds.get("permissions_granted") or [])

        configured = self.is_configured()
        connected = bool(configured and raw_status == "CONNECTED")

        missing_fields: list[str] = []
        if not token:
            missing_fields.append("Token Permanente da Meta API")
        if not pn_id:
            missing_fields.append("ID do Número Comercial (Phone Number ID)")
        if not waba_id:
            missing_fields.append("ID da Conta WhatsApp Business (WABA ID — opcional para templates)")
        if not verify_token or not app_secret:
            missing_fields.append("App Secret e Verify Token (para webhooks de entrega/leitura)")

        if raw_status == "ERROR" and (token or pn_id):
            conn_state = "ERRO_AUTENTICACAO"
            conn_label = "Erro de autenticação"
        elif not token and not pn_id:
            conn_state = "CREDENCIAIS_AUSENTES"
            conn_label = "Modo assistido (Credenciais ausentes)"
        elif token and not pn_id:
            conn_state = "NUMERO_EMPRESARIAL_PENDENTE"
            conn_label = "Número empresarial pendente"
        elif pn_id and not token:
            conn_state = "CONFIGURACAO_INCOMPLETA"
            conn_label = "Configuração incompleta (token ausente)"
        elif connected and waba_id and tpl_total > 0 and approved_cnt == 0:
            conn_state = "TEMPLATE_PENDENTE"
            conn_label = "Template pendente na Meta"
        elif connected or (configured and not self._row):
            conn_state = "INTEGRACAO_OPERACIONAL"
            conn_label = "API oficial conectada e operacional"
        else:
            conn_state = "API_OFICIAL_CONECTADA" if configured else "MODO_ASSISTIDO"
            conn_label = "Credenciais salvas — clique em Testar Conexão" if configured else "Modo assistido"

        webhook_url = f"{settings.PUBLIC_URL.rstrip('/')}/api/v1/webhooks/whatsapp"
        setup_steps = [
            {
                "step": 1,
                "key": "credentials",
                "title": "Credenciais Meta Cloud API",
                "done": bool(token and pn_id),
                "description": "Token de acesso permanente e ID do número comercial no Meta Developers.",
            },
            {
                "step": 2,
                "key": "business_number",
                "title": "Número empresarial validado",
                "done": bool(connected and pn_id),
                "description": self._creds.get("display_phone_number") or "Validação em tempo real na Graph API v21.0.",
            },
            {
                "step": 3,
                "key": "templates",
                "title": "Modelos de mensagem aprovados",
                "done": bool(approved_cnt > 0 or internal_approved_templates_count > 0),
                "description": (
                    f"{approved_cnt} template(s) Meta aprovado(s) • {internal_approved_templates_count} modelo(s) interno(s) aprovado(s)"
                    if (approved_cnt > 0 or internal_approved_templates_count > 0)
                    else "Aprove pelo menos 1 modelo interno ou template na Meta WABA (mensagens livres seguem liberadas no Modo Assistido)."
                ),
            },
            {
                "step": 4,
                "key": "webhook",
                "title": "Webhook de entrega, leitura e opt-out",
                "done": bool(verify_token and app_secret),
                "description": "Recebe confirmações de entregue/lida e comando SAIR automaticamente.",
            },
        ]

        return {
            "provider": "OfficialMetaWhatsAppCloudAPI",
            "status": "CONNECTED" if connected or (configured and not self._row) else "PENDING_CONFIGURATION",
            "connection_state": conn_state,
            "connection_state_label": conn_label,
            "mode": "OFFICIAL_CLOUD_API" if (connected or (configured and not self._row)) else "ASSISTED_MANUAL",
            "auto_send_enabled": bool(connected or (configured and not self._row)),
            "credentials_source": self._creds.get("source") if configured else "NONE",
            "manual_mode_available": True,
            "has_token": bool(token),
            "masked_token": mask_secret(token) if token else "",
            "has_phone_number_id": bool(pn_id),
            "phone_number_id_masked": mask_secret(pn_id) if pn_id else "",
            "has_waba_id": bool(waba_id),
            "waba_id_masked": mask_secret(waba_id) if waba_id else "",
            "business_phone_display": self._creds.get("display_phone_number") or "",
            "verified_name": self._creds.get("verified_name") or "",
            "quality_rating": self._creds.get("quality_rating") or "",
            "meta_templates_count": tpl_total,
            "meta_approved_templates_count": approved_cnt,
            "internal_approved_templates_count": internal_approved_templates_count,
            "permissions_granted": permissions_granted,
            "missing_fields": missing_fields,
            "webhook_url": webhook_url,
            "webhook_configured": bool(verify_token and app_secret),
            "verify_token_configured": bool(verify_token),
            "app_secret_configured": bool(app_secret),
            "last_tested_at": last_tested,
            "last_error": last_error,
            "setup_steps": setup_steps,
            "notice": (
                f"WhatsApp Cloud API oficial ativa ({self._creds.get('display_phone_number') or 'número conectado'})."
                if connected or (configured and not self._row)
                else "WhatsApp operando no Modo Assistido (wa.me): gere e abra a mensagem no WhatsApp e confirme manualmente após concluir o envio."
            ),
        }

    def configure(
        self,
        *,
        phone_number_id: str,
        waba_id: str = "",
        access_token: str = "",
        app_secret: str = "",
        verify_token: str = "",
        actor: str = "",
    ) -> dict[str, Any]:
        if not self.db or not self.tenant_id:
            raise ValueError("Sessão/tenant obrigatório para configurar WhatsApp.")

        row = (
            self.db.query(IntegrationConnection)
            .filter(
                IntegrationConnection.tenant_id == self.tenant_id,
                IntegrationConnection.provider_key == "whatsapp_business",
            )
            .first()
        )
        existing_creds = dict(self._creds or {})
        final_token = (access_token or "").strip() or str(existing_creds.get("access_token") or "").strip()
        final_pn = (phone_number_id or "").strip() or str(existing_creds.get("phone_number_id") or "").strip()
        final_waba = (waba_id or "").strip() or str(existing_creds.get("waba_id") or "").strip()
        final_secret = (app_secret or "").strip() or str(existing_creds.get("app_secret") or "").strip()
        final_verify = (verify_token or "").strip() or str(existing_creds.get("verify_token") or "").strip()

        if not row:
            row = IntegrationConnection(
                tenant_id=self.tenant_id,
                provider_key="whatsapp_business",
                provider_name="WhatsApp Business Cloud API (Oficial Meta)",
                category="Mensageria & Comercial",
                scopes_json=json.dumps(["whatsapp_business_messaging", "whatsapp_business_management"]),
            )
            self.db.add(row)
            self.db.commit()
            self.db.refresh(row)

        payload = {
            "phone_number_id": final_pn,
            "waba_id": final_waba,
            "permanent_access_token": final_token,
            "app_secret": final_secret,
            "verify_token": final_verify,
            "display_phone_number": existing_creds.get("display_phone_number", ""),
            "verified_name": existing_creds.get("verified_name", ""),
            "quality_rating": existing_creds.get("quality_rating", ""),
            "meta_templates_count": existing_creds.get("meta_templates_count", 0),
            "meta_approved_templates_count": existing_creds.get("meta_approved_templates_count", 0),
            "updated_by": sanitize_text(actor),
        }
        row.encrypted_credentials = encrypt_secret(json.dumps(payload, ensure_ascii=False))
        row.masked_credentials_preview = mask_secret(final_token or final_pn)
        row.account_identifier = existing_creds.get("display_phone_number") or mask_secret(final_pn)
        row.status = "AUTHENTICATED" if (final_token and final_pn) else "PENDING_CREDENTIALS"
        row.last_error = ""
        row.updated_at = datetime.now(timezone.utc)
        self.db.commit()

        self._row = row
        self._creds = self._load_credentials()
        if final_token and final_pn:
            return self.validate_connection()
        return {"ok": False, "validation": None, "status": self.get_status(), "message": "Credenciais parciais salvas com criptografia. Preencha token e Phone Number ID para validar."}

    def disconnect(self) -> dict[str, Any]:
        if not self.db or not self.tenant_id:
            return self.get_status()
        row = (
            self.db.query(IntegrationConnection)
            .filter(
                IntegrationConnection.tenant_id == self.tenant_id,
                IntegrationConnection.provider_key == "whatsapp_business",
            )
            .first()
        )
        if row:
            row.encrypted_credentials = ""
            row.masked_credentials_preview = ""
            row.account_identifier = ""
            row.status = "DISCONNECTED"
            row.last_error = "Desconectado manualmente — operando em Modo Assistido."
            row.updated_at = datetime.now(timezone.utc)
            self.db.commit()
        self._row = row
        self._creds = {}
        return self.get_status()

    def validate_connection(self) -> dict[str, Any]:
        token = str(self._creds.get("access_token") or "").strip()
        pn_id = str(self._creds.get("phone_number_id") or "").strip()
        waba_id = str(self._creds.get("waba_id") or "").strip()

        if not token or not pn_id:
            if self._row:
                self._row.status = "PENDING_CREDENTIALS"
                self._row.last_error = "Informe Access Token permanente e Phone Number ID oficiais."
                self._row.last_tested_at = datetime.now(timezone.utc)
                self.db.commit()
            return {
                "ok": False,
                "message": "Credenciais oficiais ausentes (Token e/ou ID do número comercial).",
                "status": self.get_status(),
            }

        headers = {"Authorization": f"Bearer {token}"}
        permissions_granted: list[str] = []
        try:
            with httpx.Client(timeout=10.0) as client:
                pn_resp = client.get(
                    f"https://graph.facebook.com/v21.0/{pn_id}",
                    params={"fields": "id,display_phone_number,verified_name,quality_rating"},
                    headers=headers,
                )
                if pn_resp.status_code != 200:
                    err_txt = ""
                    try:
                        err_txt = str((pn_resp.json().get("error") or {}).get("message") or "")[:200]
                    except Exception:
                        err_txt = pn_resp.text[:180]
                    if self._row:
                        self._row.status = "ERROR"
                        self._row.last_error = f"Meta API HTTP {pn_resp.status_code}: {err_txt}"
                        self._row.last_tested_at = datetime.now(timezone.utc)
                        self.db.commit()
                    return {
                        "ok": False,
                        "message": f"Falha na autenticação ou número empresarial inválido (HTTP {pn_resp.status_code}): {err_txt}",
                        "status": self.get_status(),
                    }
                pn_data = pn_resp.json() or {}

                # Verificar permissões concedidas ao token quando endpoint disponível
                try:
                    perm_resp = client.get("https://graph.facebook.com/v21.0/me/permissions", headers=headers)
                    if perm_resp.status_code == 200:
                        pdata = (perm_resp.json() or {}).get("data") or []
                        permissions_granted = [
                            str(p.get("permission"))
                            for p in pdata
                            if str(p.get("status") or "").lower() == "granted" and p.get("permission")
                        ]
                        declined = [
                            str(p.get("permission"))
                            for p in pdata
                            if str(p.get("status") or "").lower() == "declined" and p.get("permission")
                        ]
                        if "whatsapp_business_messaging" in declined:
                            if self._row:
                                self._row.status = "ERROR"
                                self._row.last_error = "Permissão obrigatória whatsapp_business_messaging recusada na Meta."
                                self._row.last_tested_at = datetime.now(timezone.utc)
                                self.db.commit()
                            return {
                                "ok": False,
                                "message": "Permissão whatsapp_business_messaging recusada no token Meta.",
                                "status": self.get_status(),
                            }
                except Exception:
                    pass

                tpl_total = 0
                approved_cnt = 0
                if waba_id:
                    tpl_resp = client.get(
                        f"https://graph.facebook.com/v21.0/{waba_id}/message_templates",
                        params={"limit": 25},
                        headers=headers,
                    )
                    if tpl_resp.status_code == 200:
                        tpls = (tpl_resp.json() or {}).get("data") or []
                        tpl_total = len(tpls)
                        approved_cnt = sum(1 for t in tpls if str(t.get("status") or "").upper() == "APPROVED")

            if self._row and self.db:
                raw_json = decrypt_secret(self._row.encrypted_credentials) if self._row.encrypted_credentials else "{}"
                try:
                    stored = json.loads(raw_json) if raw_json else {}
                except Exception:
                    stored = {}
                stored.update(
                    {
                        "display_phone_number": str(pn_data.get("display_phone_number") or ""),
                        "verified_name": str(pn_data.get("verified_name") or ""),
                        "quality_rating": str(pn_data.get("quality_rating") or ""),
                        "meta_templates_count": tpl_total,
                        "meta_approved_templates_count": approved_cnt,
                        "permissions_granted": permissions_granted,
                    }
                )
                self._row.encrypted_credentials = encrypt_secret(json.dumps(stored, ensure_ascii=False))
                self._row.account_identifier = str(pn_data.get("display_phone_number") or self._row.account_identifier or "")
                self._row.status = "CONNECTED"
                self._row.last_error = ""
                self._row.last_tested_at = datetime.now(timezone.utc)
                self.db.add(
                    IntegrationAuditEvent(
                        tenant_id=self.tenant_id or 1,
                        connector_key="whatsapp_business",
                        event_type="TEST_CONNECTION",
                        classification="CONECTADA",
                        status_code=200,
                        latency_ms=1,
                        scopes_summary="whatsapp_business_messaging",
                        message=f"Número WhatsApp Business validado: {pn_data.get('display_phone_number') or mask_secret(pn_id)}",
                    )
                )
                self.db.commit()
                self._creds = self._load_credentials()

            return {
                "ok": True,
                "message": f"WhatsApp Cloud API validado ({pn_data.get('display_phone_number') or 'número verificado'}).",
                "status": self.get_status(),
            }
        except httpx.HTTPError as exc:
            if self._row and self.db:
                self._row.status = "ERROR"
                self._row.last_error = f"Falha de rede na Meta API: {str(exc)[:180]}"
                self._row.last_tested_at = datetime.now(timezone.utc)
                self.db.commit()
            return {
                "ok": False,
                "message": f"Erro de conexão ao validar WhatsApp Cloud API: {str(exc)[:180]}",
                "status": self.get_status(),
            }

    def send_message(
        self,
        *,
        to_e164: str,
        text: str,
        idempotency_key: str = "",
        meta_template_name: str = "",
        meta_language_code: str = "pt_BR",
        meta_body_params: list[str] | None = None,
    ) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "PENDING_CONFIGURATION",
                "delivery_status": "PENDING_CONFIGURATION",
                "transient": False,
                "error": "Envio automático bloqueado: credenciais oficiais WhatsApp Business ausentes.",
            }

        digits = "".join(ch for ch in (to_e164 or "") if ch.isdigit())
        if not digits:
            return {
                "ok": False,
                "status": "FAILED",
                "delivery_status": "FAILED",
                "transient": False,
                "error": "Número E.164 inválido para envio.",
            }

        url = f"https://graph.facebook.com/v21.0/{self._creds['phone_number_id']}/messages"
        headers = {
            "Authorization": f"Bearer {self._creds['access_token']}",
            "Content-Type": "application/json",
        }
        if meta_template_name.strip():
            comps = []
            if meta_body_params:
                comps.append(
                    {
                        "type": "body",
                        "parameters": [{"type": "text", "text": str(p)[:300]} for p in meta_body_params],
                    }
                )
            payload: dict[str, Any] = {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": digits,
                "type": "template",
                "template": {
                    "name": meta_template_name.strip(),
                    "language": {"code": meta_language_code or "pt_BR"},
                    **({"components": comps} if comps else {}),
                },
            }
        else:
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
                    "delivery_status": "FAILED",
                    "transient": True,
                    "error": f"Erro transitório API oficial WhatsApp (HTTP {resp.status_code}).",
                }
            if resp.status_code >= 400:
                meta_err = ""
                try:
                    meta_err = str((resp.json().get("error") or {}).get("message") or "")[:180]
                except Exception:
                    meta_err = ""
                return {
                    "ok": False,
                    "status": "FAILED",
                    "delivery_status": "FAILED",
                    "transient": False,
                    "error": f"Rejeição API oficial WhatsApp (HTTP {resp.status_code}){': ' + meta_err if meta_err else '.'}",
                }
            body = resp.json()
            msg_id = ""
            if isinstance(body.get("messages"), list) and body["messages"]:
                msg_id = str(body["messages"][0].get("id") or "")
            return {
                "ok": True,
                "status": "SENT",
                "delivery_status": "ACCEPTED_BY_PROVIDER",
                "transient": False,
                "message_reference": msg_id or idempotency_key,
            }
        except httpx.HTTPError as exc:
            return {
                "ok": False,
                "status": "FAILED",
                "delivery_status": "FAILED",
                "transient": True,
                "error": f"Falha transitória de rede ao chamar WhatsApp Cloud API: {str(exc)[:180]}",
            }


def verify_meta_webhook_signature(app_secret: str, raw_body: bytes, signature_header: str) -> bool:
    """Valida assinatura HMAC-SHA256 oficial da Meta (`X-Hub-Signature-256: sha256=...`)."""
    secret = (app_secret or "").strip()
    sig = (signature_header or "").strip()
    if not secret or not sig.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


def verify_whatsapp_webhook_challenge(db: Session, *, mode: str, verify_token: str, challenge: str) -> str | None:
    if mode != "subscribe" or not verify_token:
        return None
    if settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN and hmac.compare_digest(verify_token, settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN):
        return challenge
    conns = db.query(IntegrationConnection).filter(IntegrationConnection.provider_key == "whatsapp_business").all()
    for c in conns:
        if not c.encrypted_credentials:
            continue
        try:
            data = json.loads(decrypt_secret(c.encrypted_credentials) or "{}")
            vt = str(data.get("verify_token") or "").strip()
            if vt and hmac.compare_digest(verify_token, vt):
                return challenge
        except Exception:
            continue
    return None


def _resolve_webhook_tenant_context(
    db: Session,
    *,
    raw_body: bytes,
    signature_header: str,
    phone_number_id: str,
) -> int | None:
    """Identifica tenant autor do phone_number_id e valida X-Hub-Signature-256 obrigatoriamente."""
    conns = db.query(IntegrationConnection).filter(IntegrationConnection.provider_key == "whatsapp_business").all()
    for c in conns:
        if not c.encrypted_credentials:
            continue
        try:
            data = json.loads(decrypt_secret(c.encrypted_credentials) or "{}")
        except Exception:
            continue
        if phone_number_id and str(data.get("phone_number_id") or "").strip() != phone_number_id:
            continue
        secret = str(data.get("app_secret") or settings.WHATSAPP_APP_SECRET or "").strip()
        if secret and verify_meta_webhook_signature(secret, raw_body, signature_header):
            return c.tenant_id

    if settings.WHATSAPP_APP_SECRET and verify_meta_webhook_signature(settings.WHATSAPP_APP_SECRET, raw_body, signature_header):
        for c in conns:
            try:
                data = json.loads(decrypt_secret(c.encrypted_credentials) or "{}")
                if phone_number_id and str(data.get("phone_number_id") or "").strip() == phone_number_id:
                    return c.tenant_id
            except Exception:
                continue
        return 1 if conns or settings.WHATSAPP_PHONE_NUMBER_ID else None
    return None


def process_whatsapp_webhook_payload(
    db: Session,
    *,
    raw_body: bytes,
    signature_header: str,
) -> dict[str, Any]:
    """
    Processa notificações oficiais da Meta WhatsApp Cloud API com:
    - Validação criptográfica obrigatória HMAC-SHA256 (X-Hub-Signature-256)
    - Atualização idempotente de status (`delivered`, `read`, `failed`)
    - Confirmação real de WhatsApp no lead apenas quando há entrega/leitura/resposta real
    - Registro de mensagens recebidas e opt-out automático por palavra-chave SAIR/PARAR/STOP
    """
    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except Exception as exc:
        raise ValueError(f"JSON inválido no webhook WhatsApp: {exc}")

    entries = payload.get("entry") or []
    if not isinstance(entries, list):
        raise ValueError("Payload webhook inválido.")

    first_pn_id = ""
    for ent in entries:
        for ch in (ent.get("changes") or []):
            val = ch.get("value") or {}
            pn = str((val.get("metadata") or {}).get("phone_number_id") or "").strip()
            if pn:
                first_pn_id = pn
                break
        if first_pn_id:
            break

    tenant_id = _resolve_webhook_tenant_context(
        db,
        raw_body=raw_body,
        signature_header=signature_header,
        phone_number_id=first_pn_id,
    )
    if tenant_id is None:
        raise PermissionError("Assinatura X-Hub-Signature-256 inválida ou configuração de app_secret ausente.")

    from app.models.entities import LocalLead, LocalLeadInteraction
    from app.services.local_leads.engine import record_lead_opt_out
    from app.services.local_leads.phone_and_scoring import normalize_phone

    statuses_updated = 0
    inbound_recorded = 0
    auto_opt_outs = 0
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for ent in entries:
        for ch in (ent.get("changes") or []):
            val = ch.get("value") or {}
            for st in (val.get("statuses") or []):
                wamid = str(st.get("id") or "").strip()
                st_type = str(st.get("status") or "").lower().strip()
                if not wamid:
                    continue
                ix = (
                    db.query(LocalLeadInteraction)
                    .filter(
                        LocalLeadInteraction.tenant_id == tenant_id,
                        (LocalLeadInteraction.external_message_id == wamid) | (LocalLeadInteraction.message_reference == wamid),
                    )
                    .order_by(LocalLeadInteraction.id.desc())
                    .first()
                )
                if not ix:
                    continue
                if st_type == "sent" and ix.delivery_status in ("PREPARED", "QUEUED"):
                    ix.delivery_status = "ACCEPTED_BY_PROVIDER"
                    ix.provider_accepted_at = ix.provider_accepted_at or now
                    statuses_updated += 1
                elif st_type == "delivered" and ix.delivery_status != "READ":
                    ix.delivery_status = "DELIVERED"
                    ix.delivered_at = ix.delivered_at or now
                    statuses_updated += 1
                    ld = db.query(LocalLead).filter(LocalLead.id == ix.lead_id, LocalLead.tenant_id == tenant_id).first()
                    if ld:
                        ld.phone_verification_status = "WHATSAPP_CONFIRMED"
                elif st_type == "read":
                    ix.delivery_status = "READ"
                    ix.delivered_at = ix.delivered_at or now
                    ix.read_at = ix.read_at or now
                    statuses_updated += 1
                    ld = db.query(LocalLead).filter(LocalLead.id == ix.lead_id, LocalLead.tenant_id == tenant_id).first()
                    if ld:
                        ld.phone_verification_status = "WHATSAPP_CONFIRMED"
                elif st_type == "failed":
                    ix.status = "FAILED"
                    ix.delivery_status = "FAILED"
                    ix.failed_at = ix.failed_at or now
                    errs = st.get("errors") or []
                    if errs:
                        ix.error_detail = str(errs[0].get("message") or errs[0].get("title") or "Falha webhook Meta")[:400]
                    statuses_updated += 1

            for msg in (val.get("messages") or []):
                wamid = str(msg.get("id") or "").strip()
                from_raw = str(msg.get("from") or "").strip()
                text_body = str((msg.get("text") or {}).get("body") or "").strip()
                if not wamid or not from_raw:
                    continue
                dup_in = (
                    db.query(LocalLeadInteraction)
                    .filter(
                        LocalLeadInteraction.tenant_id == tenant_id,
                        LocalLeadInteraction.idempotency_key == f"in:{wamid}",
                    )
                    .first()
                )
                if dup_in:
                    continue
                norm = normalize_phone(f"+{from_raw.lstrip('+')}", "BR")
                e164 = norm.get("phone_e164")
                lead = None
                if e164:
                    lead = db.query(LocalLead).filter(LocalLead.tenant_id == tenant_id, LocalLead.phone_e164 == e164).first()
                if not lead:
                    continue

                lead.phone_verification_status = "WHATSAPP_CONFIRMED"
                db.add(
                    LocalLeadInteraction(
                        tenant_id=tenant_id,
                        lead_id=lead.id,
                        channel="WHATSAPP_OFFICIAL",
                        interaction_type="INBOUND_REPLY",
                        direction="INBOUND",
                        external_message_id=wamid,
                        message_reference=wamid,
                        message_preview=WhatsAppProvider._clean_outbound_text(text_body),
                        status="SENT",
                        delivery_status="RECEIVED_INBOUND",
                        idempotency_key=f"in:{wamid}",
                        created_by="whatsapp_webhook",
                    )
                )
                inbound_recorded += 1
                clean_kw = re.sub(r"[^a-z]+", "", text_body.lower())
                if clean_kw in _OPT_OUT_KEYWORDS:
                    record_lead_opt_out(
                        db,
                        tenant_id=tenant_id,
                        lead_id=lead.id,
                        reason=f"Opt-out automático por resposta WhatsApp: '{text_body[:40]}'",
                        source="WHATSAPP_WEBHOOK_INBOUND",
                        actor="whatsapp_webhook",
                    )
                    auto_opt_outs += 1

    db.commit()
    return {
        "ok": True,
        "tenant_id": tenant_id,
        "statuses_updated": statuses_updated,
        "inbound_recorded": inbound_recorded,
        "auto_opt_outs": auto_opt_outs,
    }


def _safe_evolution_instance_name(raw_name: str | None, tenant_id: int) -> str:
    prefix = re.sub(r"[^a-zA-Z0-9_-]+", "", (settings.EVOLUTION_DEFAULT_INSTANCE_PREFIX or "ugos").strip()) or "ugos"
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", (raw_name or "").strip()).strip("-_")
    if not cleaned:
        return f"{prefix}-t{tenant_id}"
    return cleaned[:64]


def _normalize_qr_data_url(b64: str | None) -> str:
    val = str(b64 or "").strip()
    if not val:
        return ""
    if val.startswith("data:image/"):
        return val
    return f"data:image/png;base64,{val}"


def _extract_evo_state(payload: Any) -> str:
    if not isinstance(payload, dict):
        return ""
    inst = payload.get("instance") if isinstance(payload.get("instance"), dict) else {}
    return str(
        inst.get("state")
        or inst.get("connectionStatus")
        or payload.get("state")
        or payload.get("connectionStatus")
        or ""
    ).lower().strip()


class EvolutionWhatsAppProvider(WhatsAppProvider):
    """
    Provedor WhatsApp via Evolution API v2 (QR Code / Baileys) com isolamento por tenant,
    bloqueio autoritativo de opt-out/LGPD e alternância transparente com Modo Assistido e API Oficial Meta.
    """

    def __init__(self, db: Session | None = None, tenant_id: int | None = None):
        self.db = db
        self.tenant_id = tenant_id or 1
        self._row: IntegrationConnection | None = None
        self._creds = self._load_credentials()

    def _load_credentials(self) -> dict[str, Any]:
        if self.db and self.tenant_id:
            row = (
                self.db.query(IntegrationConnection)
                .filter(
                    IntegrationConnection.tenant_id == self.tenant_id,
                    IntegrationConnection.provider_key == "whatsapp_evolution",
                )
                .first()
            )
            self._row = row
            if row and row.encrypted_credentials and row.status != "DISCONNECTED":
                try:
                    raw = decrypt_secret(row.encrypted_credentials)
                    data = json.loads(raw) if raw else {}
                    if isinstance(data, dict):
                        api_url = str(data.get("api_url") or settings.EVOLUTION_API_URL or "").strip().rstrip("/")
                        api_key = str(data.get("api_key") or settings.EVOLUTION_API_KEY or "").strip()
                        inst = _safe_evolution_instance_name(
                            data.get("instance_name") or row.account_identifier,
                            self.tenant_id,
                        )
                        return {
                            "api_url": api_url,
                            "api_key": api_key,
                            "instance_name": inst,
                            "custom_server": bool(data.get("api_url")),
                            "webhook_secret": str(data.get("webhook_secret") or "").strip(),
                            "connected_number": str(data.get("connected_number") or "").strip(),
                            "profile_name": str(data.get("profile_name") or "").strip(),
                            "connection_state": str(data.get("connection_state") or "").lower().strip(),
                            "risk_acknowledged": bool(data.get("risk_acknowledged")),
                            "qrcode_base64": str(data.get("qrcode_base64") or ""),
                            "pairing_code": str(data.get("pairing_code") or ""),
                            "qr_generated_at": int(data.get("qr_generated_at") or 0),
                            "source": "TENANT_INTEGRATION_VAULT",
                        }
                except Exception:
                    pass

        env_url = (settings.EVOLUTION_API_URL or "").strip().rstrip("/")
        env_key = (settings.EVOLUTION_API_KEY or "").strip()
        if env_url and env_key:
            return {
                "api_url": env_url,
                "api_key": env_key,
                "instance_name": _safe_evolution_instance_name("", self.tenant_id),
                "custom_server": False,
                "webhook_secret": "",
                "connected_number": "",
                "profile_name": "",
                "connection_state": "",
                "risk_acknowledged": False,
                "qrcode_base64": "",
                "pairing_code": "",
                "qr_generated_at": 0,
                "source": "SERVER_ENVIRONMENT",
            }
        return {}

    def _upsert_connection(
        self,
        *,
        creds_dict: dict[str, Any],
        status_val: str,
        last_error: str = "",
        actor: str = "system",
    ) -> IntegrationConnection | None:
        if not self.db:
            return None
        row = (
            self.db.query(IntegrationConnection)
            .filter(
                IntegrationConnection.tenant_id == self.tenant_id,
                IntegrationConnection.provider_key == "whatsapp_evolution",
            )
            .first()
        )
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        enc = encrypt_secret(json.dumps(creds_dict))
        inst = str(creds_dict.get("instance_name") or _safe_evolution_instance_name("", self.tenant_id))
        if not row:
            row = IntegrationConnection(
                tenant_id=self.tenant_id,
                provider_key="whatsapp_evolution",
                provider_name="WhatsApp QR Code (Evolution API v2)",
                category="Mensageria & Comercial",
                status=status_val,
                account_identifier=inst,
                scopes_json=json.dumps(["whatsapp:qrcode", "whatsapp:send", "whatsapp:webhook"], ensure_ascii=False),
                masked_credentials_preview=mask_secret(inst) if inst else "",
                encrypted_credentials=enc,
                last_tested_at=now,
                last_error=last_error[:400],
            )
            self.db.add(row)
        else:
            row.status = status_val
            row.account_identifier = inst
            row.encrypted_credentials = enc
            row.last_tested_at = now
            row.last_error = last_error[:400]
        self.db.add(
            IntegrationAuditEvent(
                tenant_id=self.tenant_id,
                connector_key="whatsapp_evolution",
                event_type=f"EVOLUTION_{status_val}",
                classification="GRATUITA_OPERACIONAL",
                status_code=502 if "ERR" in status_val.upper() else 200,
                latency_ms=1,
                scopes_summary="whatsapp:qrcode,whatsapp:send,whatsapp:webhook",
                message=last_error[:300] or f"Instância {inst}: {status_val}",
                evidence_json=json.dumps({"actor": actor, "instance": inst, "status": status_val}),
            )
        )
        self.db.commit()
        self.db.refresh(row)
        self._row = row
        self._creds = self._load_credentials()
        return row

    def is_configured(self) -> bool:
        return bool(self._creds.get("api_url") and self._creds.get("api_key"))

    def is_connected_and_operational(self) -> bool:
        if not self.is_configured():
            return False
        if not self._row:
            return False
        st = (self._row.status or "").upper()
        c_state = str(self._creds.get("connection_state") or "").lower()
        return st in ("CONNECTED", "AUTHENTICATED") or c_state == "open"

    def get_status(self) -> dict[str, Any]:
        api_url = str(self._creds.get("api_url") or "")
        api_key = str(self._creds.get("api_key") or "")
        inst = str(self._creds.get("instance_name") or _safe_evolution_instance_name("", self.tenant_id))
        raw_status = (self._row.status or "").upper() if self._row else "UNCONFIGURED"
        c_state = str(self._creds.get("connection_state") or "").lower()
        connected = bool(self.is_configured() and (raw_status in ("CONNECTED", "AUTHENTICATED") or c_state == "open"))
        if not self.is_configured():
            state = "NAO_CONFIGURADO"
            state_label = "Servidor Evolution não configurado"
        elif connected:
            state = "CONECTADO"
            state_label = "WhatsApp conectado (Evolution API v2)"
        elif raw_status in ("AUTHENTICATING", "CONNECTING") or c_state == "connecting":
            state = "AGUARDANDO_QR"
            state_label = "Aguardando leitura do QR Code"
        elif raw_status == "ERROR":
            state = "ERRO_CONEXAO"
            state_label = "Erro na sessão Evolution API"
        else:
            state = "DESCONECTADO"
            state_label = "Pronto para gerar QR Code"

        webhook_secret = str(self._creds.get("webhook_secret") or "")
        webhook_url = (
            f"{settings.PUBLIC_URL.rstrip('/')}/api/v1/webhooks/evolution/{self.tenant_id}"
            + (f"?token={webhook_secret}" if webhook_secret else "")
        )
        return {
            "provider": "EVOLUTION_API_V2",
            "configured": self.is_configured(),
            "connected": connected,
            "auto_send_enabled": connected,
            "connection_state": state,
            "connection_state_label": state_label,
            "raw_state": c_state or ("open" if connected else "close"),
            "instance_name": inst,
            "server_managed": bool(settings.EVOLUTION_API_URL and not self._creds.get("custom_server")),
            "has_custom_server": bool(self._creds.get("custom_server")),
            "api_url_masked": mask_secret(api_url) if api_url else "",
            "has_api_key": bool(api_key),
            "connected_number": str(self._creds.get("connected_number") or ""),
            "profile_name": str(self._creds.get("profile_name") or ""),
            "risk_acknowledged": bool(self._creds.get("risk_acknowledged")),
            "qrcode_base64": str(self._creds.get("qrcode_base64") or "") if state == "AGUARDANDO_QR" else "",
            "pairing_code": str(self._creds.get("pairing_code") or "") if state == "AGUARDANDO_QR" else "",
            "last_error": (self._row.last_error or "") if self._row else "",
            "last_tested_at": self._row.last_tested_at.isoformat() if (self._row and self._row.last_tested_at) else None,
            "webhook_url": webhook_url,
        }

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"apikey": api_key, "Content-Type": "application/json"}

    def _sync_webhook(self, client: httpx.Client, api_url: str, api_key: str, inst: str, secret_tok: str) -> None:
        wh_url = f"{settings.PUBLIC_URL.rstrip('/')}/api/v1/webhooks/evolution/{self.tenant_id}?token={secret_tok}"
        try:
            client.post(
                f"{api_url}/webhook/set/{urllib.parse.quote(inst)}",
                headers=self._headers(api_key),
                json={
                    "webhook": {
                        "enabled": True,
                        "url": wh_url,
                        "webhookByEvents": False,
                        "webhookBase64": False,
                        "events": ["QRCODE_UPDATED", "CONNECTION_UPDATE", "MESSAGES_UPSERT", "MESSAGES_UPDATE", "SEND_MESSAGE"],
                    }
                },
            )
        except Exception as exc:
            logger.debug("Webhook sync aviso (%s): %s", inst, exc)

    def _fetch_instance_profile(self, client: httpx.Client, api_url: str, api_key: str, inst: str) -> tuple[str, str]:
        try:
            r = client.get(f"{api_url}/instance/fetchInstances", headers=self._headers(api_key))
            if r.status_code != 200:
                return "", ""
            items = r.json()
            if not isinstance(items, list):
                return "", ""
            for item in items:
                if not isinstance(item, dict):
                    continue
                inner = item.get("instance") if isinstance(item.get("instance"), dict) else item
                name = str(item.get("name") or inner.get("instanceName") or inner.get("name") or "")
                if name != inst:
                    continue
                owner = str(item.get("ownerJid") or item.get("owner") or inner.get("owner") or item.get("number") or "")
                digits = "".join(ch for ch in owner.split("@")[0] if ch.isdigit())
                num_fmt = f"+{digits}" if digits else ""
                prof = str(item.get("profileName") or inner.get("profileName") or "")
                return num_fmt, prof
        except Exception:
            pass
        return "", ""

    def connect_or_generate_qr(
        self,
        *,
        instance_name: str = "",
        api_url: str = "",
        api_key: str = "",
        risk_acknowledged: bool = False,
        actor: str = "system",
    ) -> dict[str, Any]:
        if not risk_acknowledged and not self._creds.get("risk_acknowledged"):
            raise ValueError(
                "Confirme a ciência de risco antes de ativar a integração via QR Code (use um chip dedicado/secundário)."
            )

        clean_custom_url = (api_url or "").strip().rstrip("/")
        if clean_custom_url:
            from app.core.security import validate_public_http_url

            ok_ssrf, ssrf_reason = validate_public_http_url(clean_custom_url)
            if not ok_ssrf:
                raise ValueError(f"URL Evolution inválida: {ssrf_reason}")

        target_url = (clean_custom_url or str(self._creds.get("api_url") or "") or (settings.EVOLUTION_API_URL or "")).strip().rstrip("/")
        target_key = (api_key or str(self._creds.get("api_key") or "") or (settings.EVOLUTION_API_KEY or "")).strip()
        if not target_url or not target_key:
            raise ValueError(
                "Servidor Evolution API não configurado no servidor e nenhuma URL/API Key externa foi informada."
            )

        inst = _safe_evolution_instance_name(instance_name or self._creds.get("instance_name"), self.tenant_id)
        wh_secret = str(self._creds.get("webhook_secret") or "") or secrets.token_urlsafe(24)

        try:
            with httpx.Client(timeout=18.0) as client:
                qr_b64 = ""
                pairing_code = ""
                code_str = ""
                state = "connecting"

                # 1. Verifica se a instância já existe
                r_st = client.get(
                    f"{target_url}/instance/connectionState/{urllib.parse.quote(inst)}",
                    headers=self._headers(target_key),
                )
                if r_st.status_code == 401:
                    creds = {
                        "api_url": clean_custom_url,
                        "api_key": target_key if api_key else "",
                        "instance_name": inst,
                        "webhook_secret": wh_secret,
                        "connection_state": "error",
                        "risk_acknowledged": True,
                    }
                    self._upsert_connection(
                        creds_dict=creds,
                        status_val="ERROR",
                        last_error="API Key da Evolution API recusada (HTTP 401).",
                        actor=actor,
                    )
                    return {"ok": False, "connected": False, "state": "error", "message": "Chave da Evolution API recusada (401).", "status": self.get_status()}

                if r_st.status_code == 404:
                    # Cria nova instância com QR Code
                    r_create = client.post(
                        f"{target_url}/instance/create",
                        headers=self._headers(target_key),
                        json={
                            "instanceName": inst,
                            "integration": "WHATSAPP-BAILEYS",
                            "qrcode": True,
                        },
                    )
                    if r_create.status_code not in (200, 201):
                        err_txt = r_create.text[:220]
                        self._upsert_connection(
                            creds_dict={
                                "api_url": clean_custom_url,
                                "api_key": target_key if (api_key or self._creds.get("custom_server")) else "",
                                "instance_name": inst,
                                "webhook_secret": wh_secret,
                                "connection_state": "error",
                                "risk_acknowledged": True,
                            },
                            status_val="ERROR",
                            last_error=f"Falha ao criar instância Evolution (HTTP {r_create.status_code}): {err_txt}",
                            actor=actor,
                        )
                        return {
                            "ok": False,
                            "connected": False,
                            "state": "error",
                            "message": f"Evolution API retornou HTTP {r_create.status_code} ao criar instância.",
                            "status": self.get_status(),
                        }
                    cj = r_create.json()
                    qr_obj = cj.get("qrcode") if isinstance(cj.get("qrcode"), dict) else {}
                    qr_b64 = _normalize_qr_data_url(qr_obj.get("base64") or cj.get("base64"))
                    pairing_code = str(qr_obj.get("pairingCode") or cj.get("pairingCode") or "")
                    code_str = str(qr_obj.get("code") or cj.get("code") or "")
                    state = _extract_evo_state(cj) or "connecting"
                elif r_st.status_code == 200:
                    state = _extract_evo_state(r_st.json()) or "close"

                if state != "open" and not qr_b64:
                    for _attempt in range(2):
                        r_conn = client.get(
                            f"{target_url}/instance/connect/{urllib.parse.quote(inst)}",
                            headers=self._headers(target_key),
                        )
                        if r_conn.status_code == 200:
                            con_j = r_conn.json()
                            state = _extract_evo_state(con_j) or state or "connecting"
                            qr_b64 = _normalize_qr_data_url(con_j.get("base64") or (con_j.get("qrcode") or {}).get("base64"))
                            pairing_code = str(con_j.get("pairingCode") or (con_j.get("qrcode") or {}).get("pairingCode") or "")
                            code_str = str(con_j.get("code") or (con_j.get("qrcode") or {}).get("code") or "")
                            if qr_b64 or pairing_code or state == "open":
                                break
                        time.sleep(0.4)

                num_fmt, prof = ("", "")
                if state == "open":
                    num_fmt, prof = self._fetch_instance_profile(client, target_url, target_key, inst)
                    qr_b64 = ""
                    pairing_code = ""
                elif qr_b64 or pairing_code:
                    state = "connecting"

                self._sync_webhook(client, target_url, target_key, inst, wh_secret)

                creds_save = {
                    "api_url": clean_custom_url,
                    "api_key": target_key if (api_key or clean_custom_url) else "",
                    "instance_name": inst,
                    "webhook_secret": wh_secret,
                    "connected_number": num_fmt,
                    "profile_name": prof,
                    "connection_state": state,
                    "risk_acknowledged": True,
                    "qrcode_base64": qr_b64 if state != "open" else "",
                    "pairing_code": pairing_code if state != "open" else "",
                    "qr_generated_at": int(time.time()) if qr_b64 else 0,
                }
                db_st = "CONNECTED" if state == "open" else "AUTHENTICATING"
                self._upsert_connection(creds_dict=creds_save, status_val=db_st, last_error="", actor=actor)
                msg = (
                    f"WhatsApp conectado ({num_fmt or inst}) via Evolution API!"
                    if state == "open"
                    else "QR Code gerado! Abra o WhatsApp Business no celular -> Aparelhos conectados -> Conectar aparelho e aponte para o código."
                )
                return {
                    "ok": True,
                    "connected": state == "open",
                    "state": state,
                    "instance_name": inst,
                    "qrcode_base64": qr_b64,
                    "pairing_code": pairing_code,
                    "qr_code_text": code_str,
                    "connected_number": num_fmt,
                    "profile_name": prof,
                    "message": msg,
                    "status": self.get_status(),
                }
        except Exception as exc:
            self._upsert_connection(
                creds_dict={
                    "api_url": clean_custom_url,
                    "api_key": target_key if (api_key or clean_custom_url) else "",
                    "instance_name": inst,
                    "webhook_secret": wh_secret,
                    "connection_state": "error",
                    "risk_acknowledged": True,
                },
                status_val="ERROR",
                last_error=f"Erro de comunicação com Evolution API: {exc}",
                actor=actor,
            )
            return {
                "ok": False,
                "connected": False,
                "state": "error",
                "message": f"Não foi possível conectar ao servidor Evolution API: {exc}",
                "status": self.get_status(),
            }

    def refresh_connection_state(self) -> dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "connected": False, "state": "unconfigured", "status": self.get_status()}
        api_url = str(self._creds["api_url"])
        api_key = str(self._creds["api_key"])
        inst = str(self._creds["instance_name"])
        try:
            with httpx.Client(timeout=10.0) as client:
                r = client.get(
                    f"{api_url}/instance/connectionState/{urllib.parse.quote(inst)}",
                    headers=self._headers(api_key),
                )
                if r.status_code == 404:
                    if self._row:
                        saved = dict(self._creds)
                        saved["connection_state"] = "close"
                        saved["qrcode_base64"] = ""
                        saved["pairing_code"] = ""
                        saved["qr_generated_at"] = 0
                        saved.pop("source", None)
                        saved.pop("custom_server", None)
                        if not self._creds.get("custom_server"):
                            saved["api_url"] = ""
                            saved["api_key"] = ""
                        self._upsert_connection(creds_dict=saved, status_val="PENDING_CREDENTIALS", last_error="")
                    return {"ok": True, "connected": False, "state": "close", "status": self.get_status()}
                if r.status_code != 200:
                    return {"ok": False, "connected": False, "state": "error", "message": f"HTTP {r.status_code}", "status": self.get_status()}
                state = _extract_evo_state(r.json()) or "close"
                num_fmt = str(self._creds.get("connected_number") or "")
                prof = str(self._creds.get("profile_name") or "")
                qr_b64 = str(self._creds.get("qrcode_base64") or "")
                p_code = str(self._creds.get("pairing_code") or "")
                qr_ts = int(self._creds.get("qr_generated_at") or 0)
                if state == "open":
                    num_fmt, prof = self._fetch_instance_profile(client, api_url, api_key, inst)
                    qr_b64 = ""
                    p_code = ""
                    qr_ts = 0
                elif state == "connecting" and (not qr_b64 or (time.time() - qr_ts) > 40):
                    r_conn = client.get(
                        f"{api_url}/instance/connect/{urllib.parse.quote(inst)}",
                        headers=self._headers(api_key),
                    )
                    if r_conn.status_code == 200:
                        con_j = r_conn.json()
                        new_qr = _normalize_qr_data_url(con_j.get("base64") or (con_j.get("qrcode") or {}).get("base64"))
                        new_pc = str(con_j.get("pairingCode") or (con_j.get("qrcode") or {}).get("pairingCode") or "")
                        if new_qr:
                            qr_b64 = new_qr
                            qr_ts = int(time.time())
                        if new_pc:
                            p_code = new_pc
                elif state == "close":
                    qr_b64 = ""
                    p_code = ""
                    qr_ts = 0

                if self._row:
                    saved = {
                        "api_url": str(self._creds.get("api_url") or "") if self._creds.get("custom_server") else "",
                        "api_key": str(self._creds.get("api_key") or "") if self._creds.get("custom_server") else "",
                        "instance_name": inst,
                        "webhook_secret": str(self._creds.get("webhook_secret") or ""),
                        "connected_number": num_fmt,
                        "profile_name": prof,
                        "connection_state": state,
                        "risk_acknowledged": bool(self._creds.get("risk_acknowledged")),
                        "qrcode_base64": qr_b64,
                        "pairing_code": p_code,
                        "qr_generated_at": qr_ts,
                    }
                    db_st = "CONNECTED" if state == "open" else ("PENDING_CREDENTIALS" if state == "close" else "AUTHENTICATING")
                    self._upsert_connection(creds_dict=saved, status_val=db_st, last_error="")
                return {
                    "ok": True,
                    "connected": state == "open",
                    "state": state,
                    "qrcode_base64": qr_b64,
                    "pairing_code": p_code,
                    "status": self.get_status(),
                }
        except Exception as exc:
            return {"ok": False, "connected": False, "state": "error", "message": str(exc), "status": self.get_status()}

    def disconnect_and_logout(self, actor: str = "system") -> dict[str, Any]:
        api_url = str(self._creds.get("api_url") or "")
        api_key = str(self._creds.get("api_key") or "")
        inst = str(self._creds.get("instance_name") or _safe_evolution_instance_name("", self.tenant_id))
        if api_url and api_key:
            try:
                with httpx.Client(timeout=10.0) as client:
                    client.delete(f"{api_url}/instance/logout/{urllib.parse.quote(inst)}", headers=self._headers(api_key))
                    client.delete(f"{api_url}/instance/delete/{urllib.parse.quote(inst)}", headers=self._headers(api_key))
            except Exception:
                pass
        if self.db:
            row = (
                self.db.query(IntegrationConnection)
                .filter(
                    IntegrationConnection.tenant_id == self.tenant_id,
                    IntegrationConnection.provider_key == "whatsapp_evolution",
                )
                .first()
            )
            if row:
                row.status = "DISCONNECTED"
                row.encrypted_credentials = ""
                row.last_error = ""
                self.db.add(
                    IntegrationAuditEvent(
                        tenant_id=self.tenant_id,
                        connector_key="whatsapp_evolution",
                        event_type="EVOLUTION_DISCONNECTED",
                        classification="GRATUITA_OPERACIONAL",
                        status_code=200,
                        latency_ms=1,
                        scopes_summary="whatsapp:qrcode,whatsapp:send",
                        message=f"Sessão WhatsApp ({inst}) desconectada pelo operador.",
                        evidence_json=json.dumps({"actor": actor, "instance": inst}),
                    )
                )
                self.db.commit()
        self._row = None
        self._creds = self._load_credentials()
        return {"ok": True, "message": "Sessão WhatsApp (Evolution API) desconectada.", "status": self.get_status()}

    def send_message(
        self,
        *,
        to_e164: str,
        text: str,
        idempotency_key: str = "",
        meta_template_name: str = "",
        meta_language_code: str = "pt_BR",
        meta_body_params: list[str] | None = None,
    ) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "ok": False,
                "status": "PENDING_CONFIGURATION",
                "error": "Evolution API não configurada.",
                "transient": False,
            }
        if not self.is_connected_and_operational():
            return {
                "ok": False,
                "status": "DISCONNECTED",
                "error": "WhatsApp não está conectado via QR Code. Conecte na aba Conectar WhatsApp (QR Code).",
                "transient": False,
            }
        digits = "".join(ch for ch in (to_e164 or "") if ch.isdigit())
        clean_text = self._clean_outbound_text(text)
        if len(digits) < 8 or not clean_text:
            return {"ok": False, "status": "FAILED", "error": "Telefone ou mensagem inválidos para envio.", "transient": False}

        api_url = str(self._creds["api_url"])
        api_key = str(self._creds["api_key"])
        inst = str(self._creds["instance_name"])
        try:
            with httpx.Client(timeout=20.0) as client:
                r = client.post(
                    f"{api_url}/message/sendText/{urllib.parse.quote(inst)}",
                    headers=self._headers(api_key),
                    json={"number": digits, "text": clean_text},
                )
            if r.status_code in (200, 201):
                rj = r.json()
                key_obj = rj.get("key") if isinstance(rj.get("key"), dict) else {}
                msg_ref = str(key_obj.get("id") or rj.get("id") or "").strip()
                if not msg_ref:
                    return {
                        "ok": False,
                        "status": "FAILED",
                        "error": "Evolution API retornou HTTP 200/201 sem identificador real de mensagem.",
                        "transient": False,
                    }
                return {
                    "ok": True,
                    "status": "ACCEPTED_BY_PROVIDER",
                    "message_reference": msg_ref,
                    "provider": "EVOLUTION_API_V2",
                }
            transient = r.status_code in (429, 500, 502, 503, 504)
            return {
                "ok": False,
                "status": "FAILED",
                "error": f"Evolution API HTTP {r.status_code}: {r.text[:220]}",
                "transient": transient,
            }
        except Exception as exc:
            return {
                "ok": False,
                "status": "FAILED",
                "error": f"Erro de rede ao enviar via Evolution API: {exc}",
                "transient": True,
            }


def process_evolution_webhook_payload(
    db: Session,
    *,
    tenant_id: int,
    token_provided: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Processa eventos Evolution API v2 (CONNECTION_UPDATE, MESSAGES_UPSERT, MESSAGES_UPDATE) com token por tenant e opt-out automático SAIR."""
    row = (
        db.query(IntegrationConnection)
        .filter(
            IntegrationConnection.tenant_id == tenant_id,
            IntegrationConnection.provider_key == "whatsapp_evolution",
        )
        .first()
    )
    if not row or not row.encrypted_credentials or row.status == "DISCONNECTED":
        raise PermissionError("Webhook Evolution rejeitado: integração não ativa neste tenant.")
    try:
        creds = json.loads(decrypt_secret(row.encrypted_credentials) or "{}")
    except Exception:
        creds = {}
    expected_tok = str(creds.get("webhook_secret") or "").strip()
    if not expected_tok or not token_provided or not hmac.compare_digest(expected_tok, token_provided.strip()):
        raise PermissionError("Token do webhook Evolution inválido.")

    event = str(payload.get("event") or "").upper().replace(".", "_").strip()
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    from app.models.entities import LocalLead, LocalLeadInteraction
    from app.services.local_leads.engine import record_lead_opt_out
    from app.services.local_leads.phone_and_scoring import normalize_phone

    statuses_updated = 0
    inbound_recorded = 0
    auto_opt_outs = 0

    if event == "CONNECTION_UPDATE":
        st = str((data or {}).get("state") or "").lower().strip()
        if st:
            creds["connection_state"] = st
            if st in ("open", "close"):
                creds["qrcode_base64"] = ""
                creds["pairing_code"] = ""
                creds["qr_generated_at"] = 0
            row.encrypted_credentials = encrypt_secret(json.dumps(creds))
            row.status = "CONNECTED" if st == "open" else ("DISCONNECTED" if st == "close" else "AUTHENTICATING")
            row.last_tested_at = now
            statuses_updated += 1

    elif event == "QRCODE_UPDATED":
        qr_obj = (data or {}).get("qrcode") if isinstance((data or {}).get("qrcode"), dict) else (data or {})
        qr_val = _normalize_qr_data_url(qr_obj.get("base64") or (data or {}).get("base64"))
        if qr_val:
            creds["connection_state"] = "connecting"
            creds["qrcode_base64"] = qr_val
            creds["pairing_code"] = str(qr_obj.get("pairingCode") or "")
            creds["qr_generated_at"] = int(time.time())
            row.encrypted_credentials = encrypt_secret(json.dumps(creds))
            row.status = "AUTHENTICATING"
            row.last_tested_at = now
            statuses_updated += 1

    elif event == "MESSAGES_UPDATE":
        updates = data if isinstance(data, list) else [data]
        for upd in updates:
            if not isinstance(upd, dict):
                continue
            key_obj = upd.get("key") if isinstance(upd.get("key"), dict) else {}
            msg_id = str(key_obj.get("id") or upd.get("keyId") or upd.get("id") or "").strip()
            st_raw = str(upd.get("status") or (upd.get("update") or {}).get("status") or "").upper().strip()
            if not msg_id:
                continue
            ix = (
                db.query(LocalLeadInteraction)
                .filter(
                    LocalLeadInteraction.tenant_id == tenant_id,
                    (LocalLeadInteraction.external_message_id == msg_id) | (LocalLeadInteraction.message_reference == msg_id),
                )
                .order_by(LocalLeadInteraction.id.desc())
                .first()
            )
            if not ix:
                continue
            if st_raw in ("DELIVERY_ACK", "3", "DELIVERED") and ix.delivery_status != "READ":
                ix.delivery_status = "DELIVERED"
                ix.delivered_at = ix.delivered_at or now
                statuses_updated += 1
            elif st_raw in ("READ", "4", "PLAYED", "5"):
                ix.delivery_status = "READ"
                ix.delivered_at = ix.delivered_at or now
                ix.read_at = ix.read_at or now
                statuses_updated += 1

    elif event == "MESSAGES_UPSERT":
        msgs = data if isinstance(data, list) else [data]
        for msg in msgs:
            if not isinstance(msg, dict):
                continue
            key_obj = msg.get("key") if isinstance(msg.get("key"), dict) else {}
            if key_obj.get("fromMe"):
                continue
            msg_id = str(key_obj.get("id") or "").strip()
            jid = str(key_obj.get("remoteJid") or "").strip()
            if not msg_id or not jid or "@g.us" in jid:
                continue
            m_obj = msg.get("message") if isinstance(msg.get("message"), dict) else {}
            text_body = str(
                m_obj.get("conversation")
                or (m_obj.get("extendedTextMessage") or {}).get("text")
                or ""
            ).strip()
            digits = "".join(ch for ch in jid.split("@")[0] if ch.isdigit())
            if not digits:
                continue
            dup = (
                db.query(LocalLeadInteraction)
                .filter(LocalLeadInteraction.tenant_id == tenant_id, LocalLeadInteraction.idempotency_key == f"evo-in:{msg_id}")
                .first()
            )
            if dup:
                continue
            norm = normalize_phone(f"+{digits}", "BR")
            e164 = norm.get("phone_e164")
            lead = (
                db.query(LocalLead).filter(LocalLead.tenant_id == tenant_id, LocalLead.phone_e164 == e164).first()
                if e164
                else None
            )
            if not lead:
                continue
            lead.phone_verification_status = "WHATSAPP_CONFIRMED"
            db.add(
                LocalLeadInteraction(
                    tenant_id=tenant_id,
                    lead_id=lead.id,
                    channel="WHATSAPP_EVOLUTION",
                    interaction_type="INBOUND_REPLY",
                    direction="INBOUND",
                    external_message_id=msg_id,
                    message_reference=msg_id,
                    message_preview=WhatsAppProvider._clean_outbound_text(text_body),
                    status="SENT",
                    delivery_status="RECEIVED_INBOUND",
                    idempotency_key=f"evo-in:{msg_id}",
                    created_by="evolution_webhook",
                )
            )
            inbound_recorded += 1
            clean_kw = re.sub(r"[^a-z]+", "", text_body.lower())
            if clean_kw in _OPT_OUT_KEYWORDS:
                record_lead_opt_out(
                    db,
                    tenant_id=tenant_id,
                    lead_id=lead.id,
                    reason=f"Opt-out automático por resposta WhatsApp: '{text_body[:40]}'",
                    source="EVOLUTION_WEBHOOK_INBOUND",
                    actor="evolution_webhook",
                )
                auto_opt_outs += 1

    db.commit()
    return {
        "ok": True,
        "event": event,
        "tenant_id": tenant_id,
        "statuses_updated": statuses_updated,
        "inbound_recorded": inbound_recorded,
        "auto_opt_outs": auto_opt_outs,
    }
