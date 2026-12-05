from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any

import phonenumbers
from phonenumbers import PhoneNumberFormat, PhoneNumberType, number_type

_TYPE_LABELS = {
    PhoneNumberType.MOBILE: "MOBILE",
    PhoneNumberType.FIXED_LINE: "FIXED_LINE",
    PhoneNumberType.FIXED_LINE_OR_MOBILE: "FIXED_LINE_OR_MOBILE",
    PhoneNumberType.TOLL_FREE: "TOLL_FREE",
    PhoneNumberType.VOIP: "VOIP",
    PhoneNumberType.SHARED_COST: "SHARED_COST",
    PhoneNumberType.PERSONAL_NUMBER: "PERSONAL_NUMBER",
}


def normalize_br_phone(raw_phone: str | None, default_region: str = "BR") -> dict[str, Any]:
    """
    Normaliza telefones brasileiros via `phonenumbers`.
    NUNCA infere ou testa presença de WhatsApp a partir da validade estrutural do número.
    """
    original = (raw_phone or "").strip()
    if not original:
        return {
            "phone_original": "",
            "phone_e164": None,
            "phone_country": "",
            "phone_type": "UNKNOWN",
            "phone_valid": False,
            "validation_reason": "Telefone ausente",
        }

    # Extrair o primeiro número caso o campo público traga múltiplos separados por '/' ou ';'
    candidate = re.split(r"[;/|]", original)[0].strip()
    try:
        parsed = phonenumbers.parse(candidate, default_region)
    except phonenumbers.NumberParseException as exc:
        return {
            "phone_original": original[:80],
            "phone_e164": None,
            "phone_country": "",
            "phone_type": "INVALID",
            "phone_valid": False,
            "validation_reason": f"Formato inválido: {exc}",
        }

    is_possible = phonenumbers.is_possible_number(parsed)
    is_valid = phonenumbers.is_valid_number(parsed)
    region = phonenumbers.region_code_for_number(parsed) or ""
    ptype = _TYPE_LABELS.get(number_type(parsed), "UNKNOWN")

    if not is_valid:
        return {
            "phone_original": original[:80],
            "phone_e164": None,
            "phone_country": region,
            "phone_type": ptype,
            "phone_valid": False,
            "validation_reason": "Número possível porém estruturalmente inválido" if is_possible else "Número inválido",
        }

    e164 = phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
    return {
        "phone_original": original[:80],
        "phone_e164": e164,
        "phone_country": region,
        "phone_type": ptype,
        "phone_valid": True,
        "validation_reason": "Válido (estruturalmente verificado)",
    }


def _fold_text(value: str) -> str:
    txt = unicodedata.normalize("NFKD", (value or "").strip().lower())
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def build_dedupe_fingerprint(business_name: str, city: str, state: str = "") -> str:
    parts = [_fold_text(business_name), _fold_text(city), _fold_text(state)]
    joined = "|".join(p for p in parts if p)
    return joined[:160]


def calculate_local_lead_quality_score(
    *,
    business_name: str,
    category: str,
    phone_valid: bool,
    address: str,
    city: str,
    website: str,
    source_name: str,
    source_url: str,
    discovered_at: datetime | None,
) -> tuple[int, dict[str, int]]:
    """
    Score de qualidade exclusivamente sobre atributos verificáveis (0–100).
    Nunca representa probabilidade de consentimento para comunicação.
    """
    breakdown: dict[str, int] = {
        "business_name": 15 if len((business_name or "").strip()) >= 2 else 0,
        "category": 10 if bool((category or "").strip()) else 0,
        "valid_phone": 25 if phone_valid else 0,
        "address": 15 if len((address or "").strip()) >= 5 else (6 if bool((city or "").strip()) else 0),
        "website": 15 if (website or "").strip().lower().startswith(("http://", "https://")) else 0,
        "reliable_source": 10 if (source_name and source_url) else (5 if source_name else 0),
        "data_recency": 0,
    }
    if discovered_at:
        dt = discovered_at if discovered_at.tzinfo else discovered_at.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - dt
        if age <= timedelta(days=30):
            breakdown["data_recency"] = 10
        elif age <= timedelta(days=90):
            breakdown["data_recency"] = 5

    total = max(0, min(100, sum(breakdown.values())))
    return total, breakdown
