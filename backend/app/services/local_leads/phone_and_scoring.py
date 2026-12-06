from __future__ import annotations

import re
import unicodedata
import urllib.parse
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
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

_COUNTRY_TO_ISO: dict[str, str] = {
    "brasil": "BR",
    "brazil": "BR",
    "br": "BR",
    "portugal": "PT",
    "pt": "PT",
    "estados unidos": "US",
    "eua": "US",
    "usa": "US",
    "united states": "US",
    "us": "US",
    "argentina": "AR",
    "ar": "AR",
    "uruguai": "UY",
    "uy": "UY",
    "paraguai": "PY",
    "py": "PY",
    "chile": "CL",
    "cl": "CL",
    "espanha": "ES",
    "spain": "ES",
    "es": "ES",
}

_SHARED_HOSTING_DOMAINS = {
    "facebook.com",
    "fb.com",
    "instagram.com",
    "linkedin.com",
    "youtube.com",
    "youtu.be",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "linktr.ee",
    "wa.me",
    "api.whatsapp.com",
    "wixsite.com",
    "wordpress.com",
    "blogspot.com",
    "sites.google.com",
    "google.com",
    "maps.google.com",
    "goo.gl",
    "bit.ly",
}

_STOP_BIZ_WORDS = {
    "ltda",
    "me",
    "epp",
    "eireli",
    "sa",
    "s a",
    "comercio",
    "servicos",
    "centro",
    "automotivo",
    "oficina",
    "clinica",
    "empresa",
}


def resolve_country_iso(country: str | None) -> str:
    folded = _fold_text(country or "brasil")
    return _COUNTRY_TO_ISO.get(folded, "BR")


def normalize_phone(raw_phone: str | None, default_region: str = "BR") -> dict[str, Any]:
    """
    Normaliza telefones via `phonenumbers` (suporte BR padrão e países configurados).
    NUNCA infere ou afirma existência de WhatsApp a partir da validade sintática do número.
    """
    region_code = resolve_country_iso(default_region) if len((default_region or "").strip()) > 2 else (default_region or "BR").upper()
    original = (raw_phone or "").strip()
    if not original:
        return {
            "phone_original": "",
            "phone_e164": None,
            "phone_country": "",
            "phone_type": "UNKNOWN",
            "phone_valid": False,
            "phone_verification_status": "PHONE_MISSING",
            "validation_reason": "Telefone ausente",
        }

    # Extrair o primeiro candidato válido caso o campo público traga múltiplos separados por /, ; ou |
    candidates = [c.strip() for c in re.split(r"[;/|]", original) if c.strip()]
    first_reason = ""
    for cand in candidates:
        try:
            parsed = phonenumbers.parse(cand, region_code)
        except phonenumbers.NumberParseException as exc:
            first_reason = first_reason or f"Formato inválido: {exc}"
            continue

        is_possible = phonenumbers.is_possible_number(parsed)
        is_valid = phonenumbers.is_valid_number(parsed)
        region = phonenumbers.region_code_for_number(parsed) or region_code
        ptype = _TYPE_LABELS.get(number_type(parsed), "UNKNOWN")
        if is_valid:
            e164 = phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
            return {
                "phone_original": original[:80],
                "phone_e164": e164,
                "phone_country": region,
                "phone_type": ptype,
                "phone_valid": True,
                "phone_verification_status": "WHATSAPP_UNVERIFIED",
                "validation_reason": "Telefone sintaticamente válido (E.164); WhatsApp não verificado",
            }
        first_reason = first_reason or (
            "Telefone encontrado porém estruturalmente inválido" if is_possible else "Telefone encontrado com formato inválido"
        )

    return {
        "phone_original": original[:80],
        "phone_e164": None,
        "phone_country": region_code if candidates else "",
        "phone_type": "INVALID",
        "phone_valid": False,
        "phone_verification_status": "PHONE_FOUND",
        "validation_reason": first_reason or "Telefone encontrado, porém inválido em E.164",
    }


def normalize_br_phone(raw_phone: str | None, default_region: str = "BR") -> dict[str, Any]:
    return normalize_phone(raw_phone, default_region=default_region)


def _fold_text(value: str) -> str:
    txt = unicodedata.normalize("NFKD", (value or "").strip().lower())
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def fold_text(value: str) -> str:
    return _fold_text(value)


def normalize_domain(website: str | None) -> str:
    raw = (website or "").strip().lower()
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"
    try:
        parsed = urllib.parse.urlparse(raw)
        host = (parsed.netloc or "").split(":")[0].strip().lower()
        if host.startswith("www."):
            host = host[4:]
        if not host or "." not in host:
            return ""
        for shared in _SHARED_HOSTING_DOMAINS:
            if host == shared or host.endswith("." + shared):
                return ""
        return host[:180]
    except Exception:
        return ""


def normalize_address(address: str | None) -> str:
    folded = _fold_text(address or "")
    if not folded:
        return ""
    repl = {
        "av": "avenida",
        "r": "rua",
        "pca": "praca",
        "al": "alameda",
        "trav": "travessa",
        "rod": "rodovia",
        "est": "estrada",
        "n": "",
        "no": "",
        "num": "",
        "nro": "",
    }
    tokens = [repl.get(t, t) for t in folded.split()]
    return " ".join(t for t in tokens if t)


def build_dedupe_fingerprint(business_name: str, city: str, state: str = "") -> str:
    parts = [_fold_text(business_name), _fold_text(city), _fold_text(state)]
    joined = "|".join(p for p in parts if p)
    return joined[:160]


def _business_name_core(name: str) -> str:
    words = [w for w in _fold_text(name).split() if w and w not in _STOP_BIZ_WORDS]
    return " ".join(words) or _fold_text(name)


def compute_name_similarity(name_a: str, name_b: str) -> float:
    fa = _fold_text(name_a)
    fb = _fold_text(name_b)
    if not fa or not fb:
        return 0.0
    if fa == fb:
        return 1.0
    r_full = SequenceMatcher(None, fa, fb).ratio()
    ca = _business_name_core(name_a)
    cb = _business_name_core(name_b)
    r_core = SequenceMatcher(None, ca, cb).ratio() if ca and cb else 0.0
    return round(max(r_full, r_core * 0.96), 4)


def evaluate_duplicate_match(
    *,
    business_name: str,
    city: str,
    state: str = "",
    address: str = "",
    phone_e164: str | None = None,
    domain: str = "",
    google_place_id: str | None = None,
    source_name: str = "",
    external_source_id: str = "",
    candidates: list[Any],
) -> tuple[str, Any | None, float, str]:
    """
    Estratégia multi-critério de correspondência e detecção de possível duplicidade:
    1. Place ID do Google Places
    2. Identificador próprio da fonte (ex: osm_id)
    3. Telefone normalizado em E.164
    4. Domínio empresarial próprio
    5. Nome normalizado + cidade
    6. Similaridade difusa de nome/endereço (marca POSSIBLE_DUPLICATE para revisão sem fusão cega)
    """
    fp = build_dedupe_fingerprint(business_name, city, state)
    norm_addr = normalize_address(address)
    norm_city = _fold_text(city)
    best_possible: tuple[Any | None, float, str] = (None, 0.0, "")

    for ex in candidates:
        if google_place_id and getattr(ex, "google_place_id", None) == google_place_id:
            return "EXACT", ex, 1.0, "Correspondência exata por Google Place ID"

        if (
            external_source_id
            and getattr(ex, "external_source_id", "")
            and getattr(ex, "source_name", "").lower() == (source_name or "").lower()
            and getattr(ex, "external_source_id", "") == external_source_id
        ):
            return "EXACT", ex, 1.0, "Correspondência exata por identificador da fonte"

        if phone_e164 and getattr(ex, "phone_e164", None) == phone_e164:
            return "EXACT", ex, 0.98, "Correspondência exata por telefone E.164"

        ex_city = _fold_text(getattr(ex, "city", "") or "")
        same_city = (not norm_city or not ex_city or norm_city == ex_city)
        sim_name = compute_name_similarity(business_name, getattr(ex, "business_name", "") or "")

        ex_domain = getattr(ex, "domain_normalized", "") or normalize_domain(getattr(ex, "website", ""))
        if domain and ex_domain and domain == ex_domain:
            if same_city and sim_name >= 0.55:
                return "EXACT", ex, 0.94, "Correspondência por domínio empresarial e nome"
            if 0.85 > best_possible[1]:
                best_possible = (ex, 0.85, f"Mesmo domínio empresarial ({domain}) — verificar unidade")

        if fp and getattr(ex, "dedupe_fingerprint", None) == fp:
            ex_addr = normalize_address(getattr(ex, "address", "") or "")
            # Caso dois registros tenham o mesmo nome na cidade, porém endereços claramente distintos (ex.: filiais), marcar como possível duplicado apenas quando ambos têm rua distinta sem telefone igual
            if norm_addr and ex_addr and SequenceMatcher(None, norm_addr, ex_addr).ratio() < 0.45 and not phone_e164:
                if 0.82 > best_possible[1]:
                    best_possible = (ex, 0.82, "Mesmo nome na cidade com endereços distintos (possível filial)")
            else:
                return "EXACT", ex, 0.95, "Correspondência exata por nome e localidade"

        if same_city and sim_name >= 0.78:
            ex_addr = normalize_address(getattr(ex, "address", "") or "")
            addr_sim = SequenceMatcher(None, norm_addr, ex_addr).ratio() if (norm_addr and ex_addr) else 0.0
            score = round(min(0.91, (sim_name * 0.75) + (addr_sim * 0.25) if addr_sim > 0 else sim_name * 0.86), 4)
            if score > best_possible[1]:
                reason = f"Nome semelhante ({int(sim_name * 100)}%)" + (f" e endereço próximo ({int(addr_sim * 100)}%)" if addr_sim >= 0.6 else "")
                best_possible = (ex, score, reason)

        elif same_city and norm_addr and len(norm_addr) >= 10:
            ex_addr = normalize_address(getattr(ex, "address", "") or "")
            if ex_addr and SequenceMatcher(None, norm_addr, ex_addr).ratio() >= 0.90:
                if 0.76 > best_possible[1]:
                    best_possible = (ex, 0.76, "Endereço idêntico ou muito próximo para nomes distintos")

    if best_possible[0] is not None and best_possible[1] >= 0.75:
        return "POSSIBLE", best_possible[0], best_possible[1], best_possible[2]
    return "NONE", None, 0.0, ""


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
    email: str = "",
) -> tuple[int, dict[str, int]]:
    """
    Score de qualidade exclusivamente sobre atributos verificáveis (0–100).
    Nunca representa probabilidade ou existência de consentimento para comunicação.
    """
    breakdown: dict[str, int] = {
        "business_name": 15 if len((business_name or "").strip()) >= 2 else 0,
        "category": 10 if bool((category or "").strip()) else 0,
        "valid_phone": 25 if phone_valid else 0,
        "address": 15 if len((address or "").strip()) >= 5 else (6 if bool((city or "").strip()) else 0),
        "website": 15 if (website or "").strip().lower().startswith(("http://", "https://")) else 0,
        "public_email": 5 if ("@" in (email or "") and "." in (email or "").split("@")[-1]) else 0,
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
