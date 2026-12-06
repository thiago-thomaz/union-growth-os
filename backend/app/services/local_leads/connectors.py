from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
import unicodedata
import urllib.parse
import urllib.robotparser
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import validate_public_http_url
from app.models.entities import LocalDiscoveryCache

logger = logging.getLogger("union_growth_os.local_leads.connectors")

_CAPTCHA_MARKERS = (
    "g-recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "verify you are human",
    "captcha",
    "unusual traffic from your computer",
)

_NON_COMMERCIAL_OSM_CLASSES = {
    "highway",
    "railway",
    "boundary",
    "landuse",
    "natural",
    "waterway",
    "place",
    "aeroway",
}

_NON_COMMERCIAL_OSM_TYPES = {
    "workshop",
    "roof",
    "yes",
    "train_station",
    "bus_stop",
    "apartments",
    "house",
    "residential",
    "industrial",
    "warehouse",
}

_STREET_PREFIXES = (
    "rua ",
    "avenida ",
    "av ",
    "av. ",
    "estrada ",
    "rodovia ",
    "praca ",
    "praça ",
    "travessa ",
    "alameda ",
    "viaduto ",
    "ponte ",
)

_EMAIL_JUNK_SUBSTRINGS = (
    ".png",
    ".jpg",
    ".jpeg",
    ".svg",
    ".webp",
    ".gif",
    "sentry.io",
    "wixpress.com",
    "example.com",
    "example.org",
    "noreply@",
    "no-reply@",
    "donotreply@",
)

# Taxonomia brasileira completa mapeando intenções comerciais para tags oficiais OpenStreetMap
CATEGORY_TO_OSM_SPEC: dict[str, dict[str, Any]] = {
    "oficinas mecanicas": {
        "tags": [
            ("shop", "car_repair"),
            ("craft", "car_repair"),
            ("shop", "tyres"),
            ("shop", "car_parts"),
            ("shop", "motorcycle_repair"),
            ("amenity", "car_repair"),
        ],
        "text_terms": ["oficina mecanica", "auto center", "mecanica", "escapamentos"],
        "keywords": ["oficina", "mecanica", "mecânico", "automotivo", "auto center", "funilaria", "retifica", "escapamento", "injecao"],
        "regex": "mec[aâ]nic|auto.?center|oficina|funilaria|escapament|pneu",
    },
    "mecanicos": {
        "tags": [
            ("shop", "car_repair"),
            ("craft", "car_repair"),
            ("shop", "motorcycle_repair"),
            ("shop", "tyres"),
            ("shop", "car_parts"),
        ],
        "text_terms": ["mecanica", "auto center", "oficina mecanica"],
        "keywords": ["mecanico", "mecânica", "auto mecanica"],
        "regex": "mec[aâ]nic|auto.?center|oficina",
    },
    "clinicas odontologicas": {
        "tags": [("amenity", "dentist"), ("healthcare", "dentist")],
        "text_terms": ["clinica odontologica", "dentista", "odontologia"],
        "keywords": ["odontolog", "dentist", "odonto", "ortodont"],
        "regex": "odonto|dentist|ortodont|implante",
    },
    "restaurantes": {
        "tags": [("amenity", "restaurant"), ("amenity", "fast_food"), ("amenity", "cafe")],
        "text_terms": ["restaurante", "bistro", "churrascaria", "pizzaria"],
        "keywords": ["restaurante", "gastronomia", "pizzaria", "churrascaria", "lanchonete", "bistro"],
        "regex": "restaurante|pizzaria|churrasc|bistr[oô]",
    },
    "contabilidades": {
        "tags": [("office", "accountant"), ("office", "tax_advisor")],
        "text_terms": ["contabilidade", "contador", "escritorio contabil"],
        "keywords": ["contabil", "contador", "contabilidade", "assessoria fiscal"],
        "regex": "cont[aá]bil|contador|contabilidade",
    },
    "imobiliarias": {
        "tags": [("office", "estate_agent"), ("shop", "estate_agent")],
        "text_terms": ["imobiliaria", "corretor de imoveis"],
        "keywords": ["imobiliaria", "imoveis", "corretora"],
        "regex": "imobili[aá]ri|im[oó]veis",
    },
    "clinicas medicas": {
        "tags": [("amenity", "clinic"), ("amenity", "doctors"), ("healthcare", "clinic"), ("healthcare", "doctor")],
        "text_terms": ["clinica medica", "consultorio medico"],
        "keywords": ["clinica medica", "consultorio", "medico", "policlinica"],
        "regex": "cl[ií]nica|m[eé]dic|consult[oó]rio",
    },
    "advocacia": {
        "tags": [("office", "lawyer"), ("office", "notary")],
        "text_terms": ["advocacia", "escritorio de advocacia"],
        "keywords": ["advocacia", "advogado", "juridico"],
        "regex": "advocaci|advogad",
    },
    "academias": {
        "tags": [("leisure", "fitness_centre"), ("leisure", "sports_centre")],
        "text_terms": ["academia", "fitness", "crossfit"],
        "keywords": ["academia", "fitness", "musculacao", "crossfit", "pilates"],
        "regex": "academia|fitness|pilates|crossfit",
    },
    "saloes de beleza": {
        "tags": [("shop", "hairdresser"), ("shop", "beauty"), ("shop", "cosmetics")],
        "text_terms": ["salao de beleza", "barbearia", "estetica"],
        "keywords": ["salao", "beleza", "barbearia", "cabeleireiro", "estetica"],
        "regex": "sal[aã]o|beleza|barbeari|est[eé]tic|cabeleireir",
    },
    "farmacias": {
        "tags": [("amenity", "pharmacy")],
        "text_terms": ["farmacia", "drogaria"],
        "keywords": ["farmacia", "drogaria"],
        "regex": "farm[aá]cia|drogaria",
    },
    "pet shops": {
        "tags": [("shop", "pet"), ("amenity", "veterinary")],
        "text_terms": ["pet shop", "clinica veterinaria"],
        "keywords": ["pet", "veterinari", "banho e tosa"],
        "regex": "pet|veterin[aá]ri",
    },
    "supermercados": {
        "tags": [("shop", "supermarket"), ("shop", "convenience")],
        "text_terms": ["supermercado", "mercado"],
        "keywords": ["supermercado", "mercado", "mercearia", "atacarejo"],
        "regex": "supermercado|mercado",
    },
    "hoteis": {
        "tags": [("tourism", "hotel"), ("tourism", "guest_house")],
        "text_terms": ["hotel", "pousada"],
        "keywords": ["hotel", "pousada", "hospedagem"],
        "regex": "hotel|pousada",
    },
    "eletricistas": {
        "tags": [("craft", "electrician"), ("shop", "electrical")],
        "text_terms": ["eletricista", "eletrica"],
        "keywords": ["eletricista", "eletrica", "instalacoes eletricas"],
        "regex": "el[eé]tric|eletricista|instala[cç][aã]o el[eé]trica",
    },
    "encanadores": {
        "tags": [("craft", "plumber"), ("shop", "bathroom_furnishing")],
        "text_terms": ["encanador", "hidraulica", "desentupidora"],
        "keywords": ["encanador", "hidraulica", "desentup"],
        "regex": "encanador|hidr[aá]ulic|desentup|ca[cç]a.?vazamento",
    },
    "pedreiros": {
        "tags": [("craft", "mason"), ("craft", "builder"), ("craft", "bricklayer"), ("office", "construction_company")],
        "text_terms": ["construtora", "reformas", "pedreiro"],
        "keywords": ["pedreiro", "reforma", "construcao", "empreiteira"],
        "regex": "pedreiro|reforma|constru[cç][aã]o|alvenaria|empreiteira",
    },
    "pintores": {
        "tags": [("craft", "painter"), ("shop", "paint")],
        "text_terms": ["pintura", "loja de tintas"],
        "keywords": ["pintor", "pintura", "tintas"],
        "regex": "pintor|pintura|tinta",
    },
    "tecnicos de ar-condicionado": {
        "tags": [("craft", "hvac"), ("craft", "air_conditioning")],
        "text_terms": ["ar condicionado", "refrigeracao", "climatizacao"],
        "keywords": ["ar condicionado", "climatizacao", "refrigeracao"],
        "regex": "ar[- ]?condicionado|climatiza|refrigera",
    },
    "jardineiros": {
        "tags": [("craft", "gardener"), ("shop", "garden_centre")],
        "text_terms": ["paisagismo", "jardinagem", "floricultura"],
        "keywords": ["jardineiro", "jardinagem", "paisagismo"],
        "regex": "jardineiro|jardinagem|paisagismo",
    },
    "encanadores industriais": {
        "tags": [("craft", "plumber"), ("office", "engineering")],
        "text_terms": ["engenharia hidraulica", "tubulacao"],
        "keywords": ["encanador industrial", "tubulacao"],
        "regex": "hidr[aá]ulic.*industrial|tubula[cç][aã]o|encanador",
    },
    "empresas de limpeza": {
        "tags": [("craft", "cleaning"), ("shop", "laundry"), ("office", "cleaning")],
        "text_terms": ["limpeza", "lavanderia", "higienizacao"],
        "keywords": ["limpeza", "conservacao", "higienizacao", "lavanderia"],
        "regex": "limpeza|conserva[cç][aã]o|higieniza",
    },
    "prestadores de manutencao": {
        "tags": [("craft", "handyman"), ("craft", "locksmith"), ("craft", "carpenter"), ("craft", "welder")],
        "text_terms": ["manutencao", "chaveiro", "serralheria"],
        "keywords": ["manutencao", "chaveiro", "serralheria", "reparo"],
        "regex": "manuten[cç][aã]o|reparo|serralheria|marido de aluguel",
    },
}


def _norm_cat_key(cat: str) -> str:
    t = unicodedata.normalize("NFKD", (cat or "").strip().lower())
    return re.sub(r"\s+", " ", "".join(c for c in t if not unicodedata.combining(c))).strip()


def match_category_osm_spec(category: str, subcategory: str = "") -> dict[str, Any]:
    """Resolve categoria comercial para spec OSM estruturado (tags oficiais + termos de busca)."""
    ck = _norm_cat_key(category)
    if ck in CATEGORY_TO_OSM_SPEC:
        return CATEGORY_TO_OSM_SPEC[ck]

    combined = _norm_cat_key(f"{category} {subcategory}")
    best_spec: dict[str, Any] | None = None
    best_hits = 0
    for key, spec in CATEGORY_TO_OSM_SPEC.items():
        hits = 0
        if key in combined or combined in key:
            hits += 3
        for kw in spec.get("keywords", []):
            if _norm_cat_key(kw) in combined:
                hits += 2
        if hits > best_hits:
            best_hits = hits
            best_spec = spec

    if best_spec:
        return best_spec

    clean_term = re.sub(r"[^a-z0-9\s-]", " ", combined).strip() or "comercio"
    slug = clean_term.replace(" ", "_")
    return {
        "tags": [("shop", slug), ("office", slug), ("amenity", slug)],
        "text_terms": [category.strip(), subcategory.strip()] if subcategory.strip() else [category.strip()],
        "keywords": [clean_term],
        "regex": re.escape((subcategory or category).strip()),
    }


def parse_natural_prospecting_query(
    *,
    query_text: str = "",
    city: str = "",
    state: str = "",
    country: str = "Brasil",
    category: str = "",
) -> dict[str, str]:
    """
    Interpreta consultas naturais como 'Oficinas mecânicas em Bauru - SP' ou campos estruturados.
    Nunca sobrescreve cidade/categoria informadas explicitamente se já estiverem preenchidas,
    a menos que o usuário tenha digitado tudo em `query_text`.
    """
    q = re.sub(r"\s+", " ", (query_text or "").strip())
    res_cat = (category or "").strip()
    res_city = (city or "").strip()
    res_state = (state or "").strip()
    res_country = (country or "Brasil").strip() or "Brasil"

    if q:
        m = re.match(r"^(?P<cat>.+?)\s+(?:em|na|no|para)\s+(?P<loc>.+)$", q, flags=re.IGNORECASE)
        if m:
            if not res_cat:
                res_cat = m.group("cat").strip()
            loc_raw = m.group("loc").strip()
            # Ex: "Bauru - SP", "Bauru, SP, Brasil", "São Paulo - SP"
            loc_parts = [p.strip() for p in re.split(r"[,/]+|\s+-\s+", loc_raw) if p.strip()]
            if loc_parts and not res_city:
                res_city = loc_parts[0]
            if len(loc_parts) >= 2 and not res_state:
                res_state = loc_parts[1][:40]
            if len(loc_parts) >= 3 and (not country or country == "Brasil"):
                res_country = loc_parts[2][:80]
        elif not res_cat:
            res_cat = q

    return {
        "query_text": q,
        "category": res_cat[:120],
        "city": res_city[:120],
        "state": res_state[:40],
        "country": res_country[:80],
    }


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


@dataclass
class DiscoveredBusiness:
    business_name: str
    category: str
    subcategory: str = ""
    phone_original: str = ""
    email: str = ""
    address: str = ""
    city: str = ""
    state: str = ""
    country: str = "Brasil"
    postal_code: str = ""
    website: str = ""
    google_place_id: str = ""
    external_source_id: str = ""
    google_maps_url: str = ""
    retention_policy_type: str = "OPEN_SOURCE_STANDARD"
    public_whatsapp_link_found: bool = False
    latitude: float | None = None
    longitude: float | None = None
    source_url: str = ""
    source_name: str = ""
    discovered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw_extra: dict[str, Any] = field(default_factory=dict)


class BaseConnector(ABC):
    source_name: str = "base"
    collection_method: str = "PUBLIC_API"
    rate_limit_seconds: float = 0.8
    _last_call_by_source: dict[str, float] = {}

    def __init__(self, db: Session | None = None):
        self.db = db
        self.last_status: str = "READY"
        self.last_error: str = ""

    def _respect_rate_limit(self) -> None:
        now = time.monotonic()
        last = self._last_call_by_source.get(self.source_name, 0.0)
        delta = now - last
        if delta < self.rate_limit_seconds:
            time.sleep(min(1.5, self.rate_limit_seconds - delta))
        self._last_call_by_source[self.source_name] = time.monotonic()

    def _cache_get(self, key: str) -> Any | None:
        if not self.db:
            return None
        row = self.db.query(LocalDiscoveryCache).filter(LocalDiscoveryCache.cache_key == key).first()
        if not row:
            return None
        exp = row.expires_at
        if exp and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp and exp < datetime.now(timezone.utc):
            return None
        try:
            return json.loads(row.payload_json)
        except Exception:
            return None

    def _cache_set(self, key: str, payload: Any, ttl_hours: int | None = None) -> None:
        if not self.db:
            return
        ttl = ttl_hours or settings.LOCAL_LEADS_CACHE_TTL_HOURS
        expires = datetime.now(timezone.utc) + timedelta(hours=ttl)
        raw = json.dumps(payload, ensure_ascii=False)
        row = self.db.query(LocalDiscoveryCache).filter(LocalDiscoveryCache.cache_key == key).first()
        if row:
            row.payload_json = raw
            row.expires_at = expires
        else:
            self.db.add(
                LocalDiscoveryCache(
                    cache_key=key,
                    source_name=self.source_name,
                    payload_json=raw,
                    expires_at=expires,
                )
            )
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()

    def _responsible_request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | list[tuple[str, Any]] | None = None,
        data: dict[str, Any] | None = None,
        timeout: float = 12.0,
        max_retries: int = 1,
        max_redirects: int = 0,
    ) -> httpx.Response | None:
        """
        Requisição HTTP responsável: valida SSRF (inclusive em redirects), respeita rate limit
        e tenta novamente apenas falhas transitórias (429/502/503/504/timeout).
        Nunca contorna 403, anti-bot ou CAPTCHA.
        """
        try:
            current_url = validate_public_http_url(url)
        except ValueError as ve:
            self.last_status = "BLOCKED_INVALID_OR_SSRF"
            self.last_error = str(ve)
            return None

        headers = {"User-Agent": settings.LOCAL_LEADS_USER_AGENT, "Accept": "application/json,text/html"}
        for attempt in range(max_retries + 1):
            self._respect_rate_limit()
            try:
                target_url = current_url
                redirects_left = max_redirects
                with httpx.Client(timeout=timeout, follow_redirects=False) as client:
                    while True:
                        if method.upper() == "POST":
                            resp = client.post(target_url, data=data, headers=headers)
                        else:
                            resp = client.get(target_url, params=params if target_url == current_url else None, headers=headers)
                        if resp.status_code in (301, 302, 303, 307, 308) and redirects_left > 0:
                            loc = resp.headers.get("location", "").strip()
                            if not loc:
                                break
                            next_url = urllib.parse.urljoin(target_url, loc)
                            target_url = validate_public_http_url(next_url)
                            redirects_left -= 1
                            continue
                        break

                if resp.status_code in (401, 403, 451):
                    self.last_status = "BLOCKED_OR_UNAUTHORIZED"
                    self.last_error = f"Fonte recusou coleta (HTTP {resp.status_code}). Sem evasão."
                    return None
                if resp.status_code in (429, 502, 503, 504):
                    self.last_status = "RATE_LIMITED" if resp.status_code == 429 else "UNAVAILABLE"
                    self.last_error = f"Erro transitório HTTP {resp.status_code}"
                    if attempt < max_retries:
                        time.sleep(min(2.0, 0.7 * (attempt + 1)))
                        continue
                    return None
                resp.raise_for_status()
                body_low = (resp.text or "")[:8000].lower()
                if any(marker in body_low for marker in _CAPTCHA_MARKERS):
                    self.last_status = "CAPTCHA_PROTECTED"
                    self.last_error = "Recurso protegido por CAPTCHA/anti-bot. Coleta interrompida conforme política."
                    return None
                self.last_status = "READY"
                self.last_error = ""
                return resp
            except ValueError as ve:
                self.last_status = "BLOCKED_INVALID_OR_SSRF"
                self.last_error = str(ve)
                return None
            except httpx.HTTPError as exc:
                self.last_status = "UNAVAILABLE"
                self.last_error = str(exc)[:220]
                if attempt < max_retries:
                    time.sleep(min(1.5, 0.5 * (attempt + 1)))
                    continue
                return None
        return None

    @abstractmethod
    def discover(
        self,
        *,
        city: str,
        state: str,
        category: str,
        subcategory: str = "",
        radius_km: float | None = None,
        max_results: int = 20,
        seed_urls: list[str] | None = None,
    ) -> list[DiscoveredBusiness]:
        ...

    def descriptor(self) -> dict[str, Any]:
        return {
            "source_name": self.source_name,
            "collection_method": self.collection_method,
            "rate_limit_seconds": self.rate_limit_seconds,
            "status": self.last_status,
            "last_error": self.last_error,
        }


class OpenStreetMapConnector(BaseConnector):
    """
    Conector multi-motor oficial OpenStreetMap (licença ODbL):
    1. Resolução geográfica precisa (Nominatim com filtro de país)
    2. Busca rápida por tags estruturadas no Nominatim (viewbox + bounded=1 + extratags=1)
    3. Busca Overpass API com espelhos saudáveis e timeout curto
    4. Fallback Photon (bbox estrito) + enriquecimento lote na OSM API v0.6
    """

    source_name = "openstreetmap"
    collection_method = "OSM_NOMINATIM_OVERPASS_PHOTON_ODBL"
    rate_limit_seconds = 0.65
    NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
    PHOTON_URL = "https://photon.komoot.io/api/"
    OSM_API_BASE = "https://api.openstreetmap.org/api/0.6"
    OVERPASS_URLS = (
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    )

    def __init__(self, db: Session | None = None):
        super().__init__(db)
        self.sub_sources_report: dict[str, dict[str, Any]] = {}

    def _country_code(self, country: str) -> str:
        c = _norm_cat_key(country or "brasil")
        if c in ("brasil", "brazil", "br"):
            return "br"
        if c in ("portugal", "pt"):
            return "pt"
        if c in ("estados unidos", "eua", "usa", "united states", "us"):
            return "us"
        if c in ("argentina", "ar"):
            return "ar"
        return ""

    def _is_inside_target_area(self, lat: float | None, lon: float | None, area: dict[str, Any], radius_km: float | None) -> bool:
        if lat is None or lon is None:
            return True
        max_km = max(12.0, min(60.0, float(radius_km or 25.0)))
        bbox = area.get("bbox")
        if bbox and len(bbox) == 4:
            s, w, n, e = bbox
            pad = 0.08
            if (s - pad) <= lat <= (n + pad) and (w - pad) <= lon <= (e + pad):
                return True
        return _haversine_km(area["lat"], area["lon"], lat, lon) <= max_km

    def _resolve_city_area(self, city: str, state: str, country: str = "Brasil") -> dict[str, Any] | None:
        ck = f"osm:city2:{hashlib.sha256(f'{city}|{state}|{country}'.lower().encode()).hexdigest()[:24]}"
        cached = self._cache_get(ck)
        if cached:
            return cached
        q_parts = [p.strip() for p in (city, state, country) if p and p.strip()]
        q = ", ".join(q_parts)
        params: dict[str, Any] = {"q": q, "format": "jsonv2", "limit": 1, "addressdetails": 1}
        cc = self._country_code(country)
        if cc:
            params["countrycodes"] = cc
        resp = self._responsible_request("GET", self.NOMINATIM_URL, params=params, timeout=10.0, max_retries=1)
        if not resp:
            return None
        try:
            items = resp.json()
        except Exception:
            return None
        if not isinstance(items, list) or not items:
            self.last_status = "CITY_NOT_FOUND"
            self.last_error = f"Localidade '{q}' não localizada no OpenStreetMap Nominatim."
            return None
        top = items[0]
        bb = top.get("boundingbox") or []
        geo = {
            "lat": float(top["lat"]),
            "lon": float(top["lon"]),
            "bbox": [float(bb[0]), float(bb[2]), float(bb[1]), float(bb[3])] if len(bb) == 4 else None,
            "display_name": top.get("display_name", ""),
        }
        self._cache_set(ck, geo, ttl_hours=168)
        return geo

    def _enrich_photon_contacts_from_osm_api(self, items: list[DiscoveredBusiness]) -> None:
        """Busca tags originais (telefone, site, e-mail) na OSM API v0.6 oficial em lote para POIs do Photon."""
        node_ids = [x.external_source_id.split("/")[1] for x in items if x.external_source_id.startswith("node/") and not (x.phone_original and x.website)]
        if not node_ids:
            return
        resp = self._responsible_request(
            "GET",
            f"{self.OSM_API_BASE}/nodes.json",
            params={"nodes": ",".join(node_ids[:25])},
            timeout=8.0,
            max_retries=0,
        )
        if not resp:
            return
        try:
            els = (resp.json() or {}).get("elements", [])
            by_key = {f"node/{el.get('id')}": el.get("tags") or {} for el in els if el.get("id")}
            for biz in items:
                tags = by_key.get(biz.external_source_id)
                if not tags:
                    continue
                if not biz.phone_original:
                    biz.phone_original = (
                        tags.get("contact:phone")
                        or tags.get("phone")
                        or tags.get("contact:mobile")
                        or tags.get("contact:whatsapp")
                        or ""
                    ).strip()[:80]
                if not biz.website:
                    w = (tags.get("contact:website") or tags.get("website") or "").strip()
                    if w and not w.startswith(("http://", "https://")):
                        w = f"https://{w}"
                    biz.website = w[:500]
                if not biz.email:
                    biz.email = (tags.get("contact:email") or tags.get("email") or "").strip()[:255]
        except Exception:
            pass

    def _query_nominatim_structured(
        self,
        *,
        area: dict[str, Any],
        city: str,
        state: str,
        country: str,
        category: str,
        subcategory: str,
        spec: dict[str, Any],
        radius_km: float | None,
        limit: int,
    ) -> list[DiscoveredBusiness]:
        """Consulta Nominatim bounded em viewbox da cidade para tags OSM indexadas (rápido e com extratags)."""
        t0 = time.perf_counter()
        bbox = area.get("bbox")
        if bbox and len(bbox) == 4:
            s, w, n, e = bbox
        else:
            d = max(0.08, min(0.25, (radius_km or 15.0) / 111.0))
            s, w, n, e = area["lat"] - d, area["lon"] - d, area["lat"] + d, area["lon"] + d
        viewbox = f"{w},{n},{e},{s}"
        cc = self._country_code(country)

        queries: list[str] = [f"[{k}={v}]" for k, v in spec.get("tags", [])[:5]]
        for term in spec.get("text_terms", [])[:2]:
            if term:
                queries.append(term)
        if subcategory.strip():
            queries.insert(0, subcategory.strip())

        out: list[DiscoveredBusiness] = []
        seen_ids: set[str] = set()
        now = datetime.now(timezone.utc)
        last_err = ""
        calls_ok = 0

        for q in queries:
            if len(out) >= limit:
                break
            params: dict[str, Any] = {
                "q": q,
                "format": "jsonv2",
                "viewbox": viewbox,
                "bounded": 1,
                "extratags": 1,
                "addressdetails": 1,
                "limit": min(40, limit * 2),
            }
            if cc:
                params["countrycodes"] = cc
            resp = self._responsible_request("GET", self.NOMINATIM_URL, params=params, timeout=9.0, max_retries=0)
            if not resp:
                last_err = self.last_error or last_err
                continue
            calls_ok += 1
            try:
                items = resp.json()
            except Exception:
                continue
            if not isinstance(items, list):
                continue

            for item in items:
                if len(out) >= limit:
                    break
                name = (item.get("name") or "").strip()
                if not name or _norm_cat_key(name) == _norm_cat_key(city):
                    continue
                if any(name.lower().startswith(p) for p in _STREET_PREFIXES):
                    continue
                cat_cls = str(item.get("category") or item.get("class") or "").lower()
                item_type = str(item.get("type") or "").lower()
                if cat_cls in _NON_COMMERCIAL_OSM_CLASSES or (item_type in _NON_COMMERCIAL_OSM_TYPES and cat_cls not in ("shop", "office", "craft", "amenity", "healthcare", "leisure", "tourism")):
                    continue

                lat = float(item["lat"]) if item.get("lat") else None
                lon = float(item["lon"]) if item.get("lon") else None
                if not self._is_inside_target_area(lat, lon, area, radius_km):
                    continue

                osm_t = str(item.get("osm_type") or "node")
                osm_id = item.get("osm_id")
                osm_key = f"{osm_t}/{osm_id}" if osm_id else f"nom/{_norm_cat_key(name)}"
                if osm_key in seen_ids:
                    continue
                seen_ids.add(osm_key)

                ext = item.get("extratags") or {}
                addr = item.get("address") or {}
                phone = (ext.get("contact:phone") or ext.get("phone") or ext.get("contact:mobile") or ext.get("contact:whatsapp") or "").strip()
                website = (ext.get("contact:website") or ext.get("website") or "").strip()
                if website and not website.startswith(("http://", "https://")):
                    website = f"https://{website}"
                email = (ext.get("contact:email") or ext.get("email") or "").strip()
                addr_parts = [p for p in [f"{addr.get('road') or ''} {addr.get('house_number') or ''}".strip(), addr.get("suburb") or ""] if p]

                out.append(
                    DiscoveredBusiness(
                        business_name=name[:220],
                        category=category,
                        subcategory=subcategory or item_type[:120],
                        phone_original=phone[:80],
                        email=email[:255],
                        address=", ".join(addr_parts)[:350],
                        city=str(addr.get("city") or addr.get("town") or addr.get("municipality") or city)[:120],
                        state=str(addr.get("state") or state)[:40],
                        country=str(addr.get("country") or country or "Brasil")[:80],
                        postal_code=str(addr.get("postcode") or "")[:24],
                        website=website[:500],
                        external_source_id=osm_key,
                        latitude=lat,
                        longitude=lon,
                        source_url=f"https://www.openstreetmap.org/{osm_key}" if osm_id else "https://www.openstreetmap.org",
                        source_name=self.source_name,
                        discovered_at=now,
                        raw_extra={"osm_id": osm_key, "provider": "nominatim_structured", "sub_source": "OpenStreetMap (Nominatim)"},
                    )
                )

        self.sub_sources_report["nominatim"] = {
            "status": "OK" if calls_ok > 0 else "UNAVAILABLE",
            "returned": len(out),
            "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
            "error": "" if calls_ok > 0 else last_err,
        }
        return out

    def _query_overpass(
        self,
        *,
        area: dict[str, Any],
        city: str,
        state: str,
        country: str,
        category: str,
        subcategory: str,
        spec: dict[str, Any],
        radius_km: float | None,
        limit: int,
    ) -> list[DiscoveredBusiness]:
        t0 = time.perf_counter()
        if radius_km and radius_km > 0:
            radius_m = int(min(25000, max(1000, radius_km * 1000)))
            area_filter = f"(around:{radius_m},{area['lat']},{area['lon']})"
        elif area.get("bbox"):
            s, w, n, e = area["bbox"]
            if abs(n - s) > 0.25 or abs(e - w) > 0.25:
                area_filter = f"(around:10000,{area['lat']},{area['lon']})"
            else:
                area_filter = f"({s},{w},{n},{e})"
        else:
            area_filter = f"(around:10000,{area['lat']},{area['lon']})"

        clauses: list[str] = []
        for k, v in spec.get("tags", [])[:4]:
            clauses.append(f'node["{k}"="{v}"]{area_filter};')
            clauses.append(f'way["{k}"="{v}"]{area_filter};')
        overpass_ql = f'[out:json][timeout:10];({"".join(clauses)});out center {min(80, limit * 2)};'

        elements: list[dict[str, Any]] = []
        last_err = ""
        used_ep = ""
        for endpoint in self.OVERPASS_URLS:
            resp = self._responsible_request("POST", endpoint, data={"data": overpass_ql}, timeout=11.0, max_retries=0)
            if not resp:
                last_err = self.last_error or last_err
                continue
            try:
                payload = resp.json()
                remark = str(payload.get("remark") or "").lower()
                if "runtime error" in remark or "timed out" in remark:
                    last_err = str(payload.get("remark") or "Overpass timeout")[:220]
                    continue
                cand = payload.get("elements")
                if isinstance(cand, list):
                    elements = cand
                    used_ep = endpoint
                    break
            except Exception:
                last_err = "Resposta inválida do espelho Overpass"
                continue

        out: list[DiscoveredBusiness] = []
        seen: set[str] = set()
        now = datetime.now(timezone.utc)
        for el in elements:
            if len(out) >= limit:
                break
            tags_map = el.get("tags") or {}
            name = (tags_map.get("name") or tags_map.get("brand") or "").strip()
            if not name:
                continue
            osm_key = f"{el.get('type', 'node')}/{el.get('id')}"
            if osm_key in seen:
                continue
            seen.add(osm_key)

            phone = (
                tags_map.get("contact:phone")
                or tags_map.get("phone")
                or tags_map.get("contact:mobile")
                or tags_map.get("contact:whatsapp")
                or ""
            ).strip()
            website = (tags_map.get("contact:website") or tags_map.get("website") or "").strip()
            if website and not website.startswith(("http://", "https://")):
                website = f"https://{website}"
            email = (tags_map.get("contact:email") or tags_map.get("email") or "").strip()
            addr_parts = [p for p in [f"{tags_map.get('addr:street') or ''} {tags_map.get('addr:housenumber') or ''}".strip(), tags_map.get("addr:suburb") or ""] if p]
            lat = el.get("lat") or (el.get("center") or {}).get("lat")
            lon = el.get("lon") or (el.get("center") or {}).get("lon")

            out.append(
                DiscoveredBusiness(
                    business_name=name[:220],
                    category=category,
                    subcategory=subcategory or (tags_map.get("craft") or tags_map.get("shop") or tags_map.get("amenity") or tags_map.get("office") or ""),
                    phone_original=phone[:80],
                    email=email[:255],
                    address=", ".join(addr_parts)[:350],
                    city=(tags_map.get("addr:city") or city).strip()[:120],
                    state=(tags_map.get("addr:state") or state).strip()[:40],
                    country=(tags_map.get("addr:country") or country or "Brasil").strip()[:80],
                    postal_code=(tags_map.get("addr:postcode") or "").strip()[:24],
                    website=website[:500],
                    external_source_id=osm_key,
                    latitude=float(lat) if lat is not None else None,
                    longitude=float(lon) if lon is not None else None,
                    source_url=f"https://www.openstreetmap.org/{osm_key}",
                    source_name=self.source_name,
                    discovered_at=now,
                    raw_extra={"osm_id": osm_key, "provider": "overpass_odbl", "sub_source": "OpenStreetMap (Overpass)"},
                )
            )

        self.sub_sources_report["overpass"] = {
            "status": "OK" if used_ep else "UNAVAILABLE",
            "endpoint": used_ep,
            "returned": len(out),
            "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
            "error": "" if used_ep else (last_err or "Espelhos Overpass indisponíveis"),
        }
        return out

    def _query_photon_bounded(
        self,
        *,
        area: dict[str, Any],
        city: str,
        state: str,
        country: str,
        category: str,
        subcategory: str,
        spec: dict[str, Any],
        radius_km: float | None,
        limit: int,
    ) -> list[DiscoveredBusiness]:
        t0 = time.perf_counter()
        bbox = area.get("bbox")
        if bbox and len(bbox) == 4:
            s, w, n, e = bbox
        else:
            d = max(0.08, min(0.25, (radius_km or 15.0) / 111.0))
            s, w, n, e = area["lat"] - d, area["lon"] - d, area["lat"] + d, area["lon"] + d
        bbox_str = f"{w},{s},{e},{n}"
        osm_tags_params = [("osm_tag", f"{k}:{v}") for k, v in spec.get("tags", [])[:4]]
        osm_type_map = {"N": "node", "W": "way", "R": "relation"}

        out: list[DiscoveredBusiness] = []
        seen: set[str] = set()
        now = datetime.now(timezone.utc)
        last_err = ""
        ok_calls = 0

        for term in ([city] if osm_tags_params else []) + spec.get("text_terms", [category])[:1]:
            if len(out) >= limit:
                break
            params: list[tuple[str, Any]] = [
                ("q", term),
                ("bbox", bbox_str),
                ("limit", min(30, limit * 2)),
            ]
            if term == city:
                params.extend(osm_tags_params)
            resp = self._responsible_request("GET", self.PHOTON_URL, params=params, timeout=9.0, max_retries=0)
            if not resp:
                last_err = self.last_error or last_err
                continue
            ok_calls += 1
            try:
                features = (resp.json() or {}).get("features", [])
            except Exception:
                continue
            for feat in features:
                if len(out) >= limit:
                    break
                props = feat.get("properties") or {}
                coords = (feat.get("geometry") or {}).get("coordinates") or []
                name = (props.get("name") or "").strip()
                if not name or _norm_cat_key(name) == _norm_cat_key(city):
                    continue
                if any(name.lower().startswith(p) for p in _STREET_PREFIXES):
                    continue
                ok_tag = str(props.get("osm_key") or "").lower()
                ov_tag = str(props.get("osm_value") or "").lower()
                if ok_tag in _NON_COMMERCIAL_OSM_CLASSES or (ov_tag in _NON_COMMERCIAL_OSM_TYPES and ok_tag not in ("shop", "office", "craft", "amenity", "healthcare")):
                    continue
                lat = float(coords[1]) if len(coords) >= 2 else None
                lon = float(coords[0]) if len(coords) >= 2 else None
                if not self._is_inside_target_area(lat, lon, area, radius_km):
                    continue

                osm_t = osm_type_map.get(str(props.get("osm_type") or "").upper(), "node")
                osm_id = props.get("osm_id")
                osm_key = f"{osm_t}/{osm_id}" if osm_id else f"photon/{_norm_cat_key(name)}"
                if osm_key in seen:
                    continue
                seen.add(osm_key)

                addr_parts = [p for p in [props.get("street") or "", props.get("housenumber") or "", props.get("district") or ""] if p]
                out.append(
                    DiscoveredBusiness(
                        business_name=name[:220],
                        category=category,
                        subcategory=subcategory or ov_tag[:120],
                        phone_original="",
                        address=", ".join(addr_parts)[:350],
                        city=str(props.get("city") or city)[:120],
                        state=str(props.get("state") or state)[:40],
                        country=str(props.get("country") or country or "Brasil")[:80],
                        postal_code=str(props.get("postcode") or "")[:24],
                        website="",
                        external_source_id=osm_key,
                        latitude=lat,
                        longitude=lon,
                        source_url=f"https://www.openstreetmap.org/{osm_key}" if osm_id else "https://www.openstreetmap.org",
                        source_name=self.source_name,
                        discovered_at=now,
                        raw_extra={"osm_id": osm_key, "provider": "photon_odbl", "sub_source": "OpenStreetMap (Photon)"},
                    )
                )

        if out:
            self._enrich_photon_contacts_from_osm_api(out)

        self.sub_sources_report["photon"] = {
            "status": "OK" if ok_calls > 0 else "UNAVAILABLE",
            "returned": len(out),
            "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
            "error": "" if ok_calls > 0 else last_err,
        }
        return out

    def discover(
        self,
        *,
        city: str,
        state: str,
        country: str = "Brasil",
        category: str,
        subcategory: str = "",
        radius_km: float | None = None,
        max_results: int = 20,
        seed_urls: list[str] | None = None,
    ) -> list[DiscoveredBusiness]:
        limit = max(1, min(100, int(max_results or 20)))
        cache_raw = f"v2|{city}|{state}|{country}|{category}|{subcategory}|{radius_km}|{limit}".lower()
        ck = f"osm:v2search:{hashlib.sha256(cache_raw.encode()).hexdigest()[:28]}"
        cached = self._cache_get(ck)
        if isinstance(cached, list) and cached:
            self.last_status = "READY"
            self.last_error = ""
            self.sub_sources_report = {"cache": {"status": "HIT", "returned": len(cached)}}
            return [
                DiscoveredBusiness(
                    **{**item, "discovered_at": datetime.fromisoformat(item["discovered_at"])}
                )
                for item in cached
            ]

        self.sub_sources_report = {}
        area = self._resolve_city_area(city, state, country)
        if not area:
            return []

        spec = match_category_osm_spec(category, subcategory)
        merged: list[DiscoveredBusiness] = []
        seen_osm: set[str] = set()

        def _append_unique(items: list[DiscoveredBusiness]) -> None:
            for it in items:
                if len(merged) >= limit:
                    break
                ext_id = it.external_source_id or _norm_cat_key(it.business_name)
                if ext_id in seen_osm:
                    continue
                seen_osm.add(ext_id)
                merged.append(it)

        # 1. Overpass (bom para grandes listas quando saudável; curto timeout evita travamento)
        overpass_items = self._query_overpass(
            area=area,
            city=city,
            state=state,
            country=country,
            category=category,
            subcategory=subcategory,
            spec=spec,
            radius_km=radius_km,
            limit=limit,
        )
        _append_unique(overpass_items)

        # 2. Nominatim estruturado bounded (rápido e resiliente com extratags) sempre complementa se ainda faltam itens
        if len(merged) < limit:
            nom_items = self._query_nominatim_structured(
                area=area,
                city=city,
                state=state,
                country=country,
                category=category,
                subcategory=subcategory,
                spec=spec,
                radius_km=radius_km,
                limit=limit - len(merged),
            )
            _append_unique(nom_items)

        # 3. Photon strict bbox + OSM API batch fallback se ainda < limit
        if len(merged) < limit:
            ph_items = self._query_photon_bounded(
                area=area,
                city=city,
                state=state,
                country=country,
                category=category,
                subcategory=subcategory,
                spec=spec,
                radius_km=radius_km,
                limit=limit - len(merged),
            )
            _append_unique(ph_items)

        sub_statuses = [v.get("status") for v in self.sub_sources_report.values()]
        sub_errors = [f"{k}: {v['error']}" for k, v in self.sub_sources_report.items() if v.get("error")]

        if merged:
            self.last_status = "READY"
            self.last_error = " | ".join(sub_errors[:2]) if sub_errors else ""
            serializable = [{**asdict(r), "discovered_at": r.discovered_at.isoformat()} for r in merged]
            self._cache_set(ck, serializable, ttl_hours=settings.LOCAL_LEADS_CACHE_TTL_HOURS)
        elif all(s == "UNAVAILABLE" for s in sub_statuses if s):
            self.last_status = "UNAVAILABLE"
            self.last_error = "; ".join(sub_errors) or "Fontes OpenStreetMap temporariamente indisponíveis."
        else:
            self.last_status = "ZERO_RESULTS"
            self.last_error = (
                f"Nenhum estabelecimento encontrado no OpenStreetMap para '{category}' em {city}. "
                + (f"Observação: {'; '.join(sub_errors)}" if sub_errors else "Tente ampliar o raio ou consultar outra fonte.")
            )

        return merged


class WebsiteConnector(BaseConnector):
    """
    Conector responsável para extração de dados de contato públicos em sites oficiais de empresas.
    Verifica SSRF em cada salto, `/robots.txt` via RobotFileParser e nunca contorna bloqueios/CAPTCHA.
    """

    source_name = "website"
    collection_method = "PUBLIC_SITE_ROBOTS_COMPLIANT"
    rate_limit_seconds = 0.6

    def _robots_allows(self, url: str) -> bool:
        parsed = urllib.parse.urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = urllib.robotparser.RobotFileParser()
        try:
            resp = self._responsible_request("GET", robots_url, timeout=6.0, max_retries=0, max_redirects=2)
            if resp and resp.text:
                rp.parse(resp.text.splitlines())
                return rp.can_fetch(settings.LOCAL_LEADS_USER_AGENT, url) and rp.can_fetch("*", url)
        except Exception:
            return True
        return True

    def _parse_html_contacts(self, html_text: str, page_url: str, default_category: str, default_city: str, default_state: str) -> dict[str, Any]:
        soup = BeautifulSoup(html_text, "html.parser")
        title = (soup.title.string if soup.title and soup.title.string else "").strip()
        h1 = soup.find("h1")
        h1_txt = h1.get_text(" ", strip=True) if h1 else ""
        biz_name = (h1_txt or title.split("|")[0].split("-")[0] or urllib.parse.urlparse(page_url).netloc).strip()

        phone_found = ""
        email_found = ""
        addr_found = ""
        postal_found = ""
        public_wa_link = False
        contact_subpage_url = ""

        # 1. JSON-LD Schema.org LocalBusiness
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "{}")
                objs = data if isinstance(data, list) else [data]
                for obj in objs:
                    if not isinstance(obj, dict):
                        continue
                    if not phone_found and obj.get("telephone"):
                        phone_found = str(obj["telephone"]).strip()
                    if not email_found and obj.get("email"):
                        cand_em = str(obj["email"]).replace("mailto:", "").strip().lower()
                        if "@" in cand_em and not any(j in cand_em for j in _EMAIL_JUNK_SUBSTRINGS):
                            email_found = cand_em
                    obj_type = str(obj.get("@type") or "").lower()
                    if obj.get("name") and obj_type not in ("breadcrumblist", "listitem", "webpage", "website"):
                        biz_name = str(obj["name"]).strip()
                    addr = obj.get("address")
                    if isinstance(addr, dict):
                        addr_found = addr.get("streetAddress") or addr_found
                        postal_found = addr.get("postalCode") or postal_found
                        default_city = addr.get("addressLocality") or default_city
                        default_state = addr.get("addressRegion") or default_state
            except Exception:
                continue

        # 2. Links explícitos tel:, mailto:, wa.me / api.whatsapp.com e página /contato
        base_host = urllib.parse.urlparse(page_url).netloc.lower()
        for a in soup.find_all("a", href=True):
            href = str(a["href"]).strip()
            hlow = href.lower()
            if not phone_found and hlow.startswith("tel:"):
                phone_found = urllib.parse.unquote(href[4:]).split("?")[0].strip()
            elif not email_found and hlow.startswith("mailto:"):
                cand_em = urllib.parse.unquote(href[7:]).split("?")[0].strip().lower()
                if "@" in cand_em and "." in cand_em.split("@")[-1] and not any(j in cand_em for j in _EMAIL_JUNK_SUBSTRINGS):
                    email_found = cand_em
            elif "wa.me/" in hlow or "api.whatsapp.com/send" in hlow:
                public_wa_link = True
                if not phone_found:
                    m_wa = re.search(r"(?:wa\.me/|phone=)(\d{10,15})", href)
                    if m_wa:
                        phone_found = f"+{m_wa.group(1)}"
            elif not contact_subpage_url and any(seg in hlow for seg in ("/contato", "/fale-conosco", "/contact")):
                full_sub = urllib.parse.urljoin(page_url, href)
                if urllib.parse.urlparse(full_sub).netloc.lower() == base_host:
                    contact_subpage_url = full_sub

        # 3. Texto visível brasileiro (DDD + número, CEP e e-mail público visível)
        text_blob = soup.get_text(" ", strip=True)
        if not phone_found:
            m = re.search(r"(?:\+55\s*)?\(?\d{2}\)?\s*9?\d{4}[-\s.]?\d{4}", text_blob)
            if m:
                phone_found = m.group(0).strip()
        if not email_found:
            for em_m in re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text_blob):
                em_low = em_m.lower()
                if not any(j in em_low for j in _EMAIL_JUNK_SUBSTRINGS):
                    email_found = em_low
                    break
        if not postal_found:
            cep_m = re.search(r"\b\d{5}-\d{3}\b", text_blob)
            if cep_m:
                postal_found = cep_m.group(0)

        return {
            "business_name": biz_name[:220],
            "category": default_category,
            "phone_original": phone_found[:80],
            "email": email_found[:255],
            "address": addr_found[:350],
            "city": default_city[:120],
            "state": default_state[:40],
            "postal_code": postal_found[:24],
            "public_whatsapp_link_found": public_wa_link,
            "contact_subpage_url": contact_subpage_url,
        }

    def extract_from_url(
        self,
        url: str,
        *,
        default_category: str = "Prestadores de manutenção",
        default_city: str = "",
        default_state: str = "",
    ) -> DiscoveredBusiness | None:
        try:
            safe_url = validate_public_http_url(url)
        except ValueError as ve:
            self.last_status = "BLOCKED_INVALID_OR_SSRF"
            self.last_error = str(ve)
            return None

        ck = f"web:extract2:{hashlib.sha256(safe_url.encode()).hexdigest()[:28]}"
        cached = self._cache_get(ck)
        if isinstance(cached, dict):
            self.last_status = "READY"
            return DiscoveredBusiness(**{**cached, "discovered_at": datetime.fromisoformat(cached["discovered_at"])})

        if not self._robots_allows(safe_url):
            self.last_status = "ROBOTS_DISALLOWED"
            self.last_error = f"robots.txt não autoriza coleta em {safe_url}"
            return None

        resp = self._responsible_request("GET", safe_url, timeout=10.0, max_retries=1, max_redirects=3)
        if not resp:
            return None

        final_url = str(resp.url) if getattr(resp, "url", None) else safe_url
        parsed_data = self._parse_html_contacts(resp.text, final_url, default_category, default_city, default_state)

        # Tentar 1 página /contato se faltou telefone ou e-mail e o robots.txt autorizar
        if (not parsed_data["phone_original"] or not parsed_data["email"]) and parsed_data.get("contact_subpage_url"):
            sub_u = parsed_data["contact_subpage_url"]
            if self._robots_allows(sub_u):
                sub_resp = self._responsible_request("GET", sub_u, timeout=8.0, max_retries=0, max_redirects=2)
                if sub_resp:
                    sub_data = self._parse_html_contacts(sub_resp.text, sub_u, default_category, default_city, default_state)
                    if not parsed_data["phone_original"] and sub_data["phone_original"]:
                        parsed_data["phone_original"] = sub_data["phone_original"]
                    if not parsed_data["email"] and sub_data["email"]:
                        parsed_data["email"] = sub_data["email"]
                    if not parsed_data["address"] and sub_data["address"]:
                        parsed_data["address"] = sub_data["address"]
                    if not parsed_data["postal_code"] and sub_data["postal_code"]:
                        parsed_data["postal_code"] = sub_data["postal_code"]
                    if sub_data["public_whatsapp_link_found"]:
                        parsed_data["public_whatsapp_link_found"] = True

        biz = DiscoveredBusiness(
            business_name=parsed_data["business_name"],
            category=parsed_data["category"],
            phone_original=parsed_data["phone_original"],
            email=parsed_data["email"],
            address=parsed_data["address"],
            city=parsed_data["city"],
            state=parsed_data["state"],
            postal_code=parsed_data["postal_code"],
            website=final_url[:500],
            external_source_id=urllib.parse.urlparse(final_url).netloc.lower(),
            public_whatsapp_link_found=bool(parsed_data["public_whatsapp_link_found"]),
            source_url=final_url[:600],
            source_name=self.source_name,
            discovered_at=datetime.now(timezone.utc),
            raw_extra={"sub_source": "Site Empresarial Público"},
        )
        self._cache_set(ck, {**asdict(biz), "discovered_at": biz.discovered_at.isoformat()})
        return biz

    def discover(
        self,
        *,
        city: str,
        state: str,
        category: str,
        subcategory: str = "",
        radius_km: float | None = None,
        max_results: int = 20,
        seed_urls: list[str] | None = None,
    ) -> list[DiscoveredBusiness]:
        urls = [u.strip() for u in (seed_urls or []) if u and u.strip()]
        if not urls:
            self.last_status = "READY_FOR_ENRICHMENT"
            self.last_error = ""
            return []
        out: list[DiscoveredBusiness] = []
        for u in urls[: max(1, min(20, max_results))]:
            try:
                item = self.extract_from_url(u, default_category=category, default_city=city, default_state=state)
                if item:
                    out.append(item)
            except ValueError as exc:
                self.last_status = "INVALID_OR_SSRF_URL"
                self.last_error = str(exc)
        return out


class DirectoryConnector(BaseConnector):
    """
    Conector para diretórios comerciais abertos com acesso autorizado / feeds JSON documentados.
    Não realiza scraping em Google Maps ou Google Busca.
    """

    source_name = "directory"
    collection_method = "AUTHORIZED_OPEN_DIRECTORY_API"
    rate_limit_seconds = 1.0

    def __init__(self, db: Session | None = None, directory_url: str | None = None):
        super().__init__(db)
        self.directory_url = (directory_url or settings.LOCAL_LEADS_DIRECTORY_URL or "").strip()
        if not self.directory_url:
            self.last_status = "UNCONFIGURED"
            self.last_error = "Nenhum catálogo/diretório externo autorizado configurado (opcional)."

    def discover(
        self,
        *,
        city: str,
        state: str,
        category: str,
        subcategory: str = "",
        radius_km: float | None = None,
        max_results: int = 20,
        seed_urls: list[str] | None = None,
    ) -> list[DiscoveredBusiness]:
        if not self.directory_url:
            self.last_status = "UNCONFIGURED"
            return []
        safe_url = validate_public_http_url(self.directory_url)
        ck = f"dir:{hashlib.sha256(f'{safe_url}|{city}|{state}|{category}'.lower().encode()).hexdigest()[:28]}"
        cached = self._cache_get(ck)
        if isinstance(cached, list):
            return [
                DiscoveredBusiness(**{**item, "discovered_at": datetime.fromisoformat(item["discovered_at"])})
                for item in cached
            ]

        resp = self._responsible_request(
            "GET",
            safe_url,
            params={"city": city, "state": state, "category": category, "limit": max_results},
        )
        if not resp:
            return []
        try:
            payload = resp.json()
        except Exception:
            self.last_status = "INVALID_RESPONSE"
            return []
        rows = payload.get("items") if isinstance(payload, dict) else (payload if isinstance(payload, list) else [])
        out: list[DiscoveredBusiness] = []
        now = datetime.now(timezone.utc)
        for row in rows[:max_results]:
            bname = (row.get("business_name") or row.get("name") or "").strip() if isinstance(row, dict) else ""
            if not bname:
                continue
            out.append(
                DiscoveredBusiness(
                    business_name=str(bname)[:220],
                    category=str(row.get("category") or category)[:120],
                    subcategory=str(row.get("subcategory") or subcategory)[:120],
                    phone_original=str(row.get("phone") or row.get("phone_original") or "")[:80],
                    email=str(row.get("email") or "")[:255],
                    address=str(row.get("address") or "")[:350],
                    city=str(row.get("city") or city)[:120],
                    state=str(row.get("state") or state)[:40],
                    postal_code=str(row.get("postal_code") or "")[:24],
                    website=str(row.get("website") or "")[:500],
                    external_source_id=str(row.get("id") or _norm_cat_key(bname))[:160],
                    source_url=str(row.get("source_url") or safe_url)[:600],
                    source_name=self.source_name,
                    discovered_at=now,
                    raw_extra={"sub_source": "Diretório Aberto Configurado"},
                )
            )
        self._cache_set(ck, [{**asdict(r), "discovered_at": r.discovered_at.isoformat()} for r in out])
        return out
