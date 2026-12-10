from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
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
    """Interface abstrata para provedor oficial de WhatsApp (zero APIs não oficiais)."""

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
