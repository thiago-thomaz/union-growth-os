from __future__ import annotations

import hashlib
import json
import logging
import re
import time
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

# Mapeamento de categorias em português para tags oficiais OpenStreetMap
CATEGORY_TO_OSM_SPEC: dict[str, dict[str, Any]] = {
    "eletricistas": {
        "tags": [("craft", "electrician"), ("shop", "electrical")],
        "regex": "el[eé]tric|eletricista|instala[cç][aã]o el[eé]trica",
    },
    "encanadores": {
        "tags": [("craft", "plumber"), ("shop", "bathroom_furnishing")],
        "regex": "encanador|hidr[aá]ulic|desentup|ca[cç]a.?vazamento",
    },
    "pedreiros": {
        "tags": [("craft", "mason"), ("craft", "builder"), ("craft", "bricklayer")],
        "regex": "pedreiro|reforma|constru[cç][aã]o|alvenaria|empreiteira",
    },
    "pintores": {
        "tags": [("craft", "painter"), ("shop", "paint")],
        "regex": "pintor|pintura|tinta",
    },
    "tecnicos de ar-condicionado": {
        "tags": [("craft", "hvac"), ("craft", "air_conditioning")],
        "regex": "ar[- ]?condicionado|climatiza|refrigera",
    },
    "mecanicos": {
        "tags": [("shop", "car_repair"), ("craft", "car_repair"), ("shop", "motorcycle_repair")],
        "regex": "mec[aâ]nic|auto.?center|oficina",
    },
    "jardineiros": {
        "tags": [("craft", "gardener"), ("shop", "garden_centre")],
        "regex": "jardineiro|jardinagem|paisagismo",
    },
    "encanadores industriais": {
        "tags": [("craft", "plumber"), ("office", "engineering")],
        "regex": "hidr[aá]ulic.*industrial|tubula[cç][aã]o|encanador",
    },
    "empresas de limpeza": {
        "tags": [("craft", "cleaning"), ("shop", "laundry"), ("office", "cleaning")],
        "regex": "limpeza|conserva[cç][aã]o|higieniza",
    },
    "prestadores de manutencao": {
        "tags": [("craft", "handyman"), ("craft", "locksmith"), ("craft", "carpenter"), ("craft", "welder")],
        "regex": "manuten[cç][aã]o|reparo|serralheria|marido de aluguel",
    },
}


def _norm_cat_key(cat: str) -> str:
    import unicodedata

    t = unicodedata.normalize("NFKD", (cat or "").strip().lower())
    return "".join(c for c in t if not unicodedata.combining(c))


@dataclass
class DiscoveredBusiness:
    business_name: str
    category: str
    subcategory: str = ""
    phone_original: str = ""
    address: str = ""
    city: str = ""
    state: str = ""
    postal_code: str = ""
    website: str = ""
    latitude: float | None = None
    longitude: float | None = None
    source_url: str = ""
    source_name: str = ""
    discovered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw_extra: dict[str, Any] = field(default_factory=dict)


class BaseConnector(ABC):
    source_name: str = "base"
    collection_method: str = "PUBLIC_API"
    rate_limit_seconds: float = 1.1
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
            time.sleep(min(2.0, self.rate_limit_seconds - delta))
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
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        timeout: float = 18.0,
        max_retries: int = 2,
    ) -> httpx.Response | None:
        """
        Requisição HTTP responsável: valida SSRF, respeita rate limit e tenta apenas erros transitórios (429/503/timeout).
        Nunca tenta contornar bloqueios 403, anti-bot ou CAPTCHA.
        """
        try:
            safe_url = validate_public_http_url(url)
        except ValueError as ve:
            self.last_status = "BLOCKED_INVALID_OR_SSRF"
            self.last_error = str(ve)
            return None
        headers = {"User-Agent": settings.LOCAL_LEADS_USER_AGENT, "Accept": "application/json,text/html"}
        for attempt in range(max_retries + 1):
            self._respect_rate_limit()
            try:
                with httpx.Client(timeout=timeout, follow_redirects=False) as client:
                    if method.upper() == "POST":
                        resp = client.post(safe_url, data=data, headers=headers)
                    else:
                        resp = client.get(safe_url, params=params, headers=headers)
                if resp.status_code in (401, 403, 451):
                    self.last_status = "BLOCKED_OR_UNAUTHORIZED"
                    self.last_error = f"Fonte recusou coleta (HTTP {resp.status_code}). Sem evasão."
                    return None
                if resp.status_code in (429, 502, 503, 504):
                    self.last_status = "RATE_LIMITED" if resp.status_code == 429 else "UNAVAILABLE"
                    self.last_error = f"Erro transitório HTTP {resp.status_code}"
                    if attempt < max_retries:
                        time.sleep(min(3.0, 0.8 * (attempt + 1)))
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
            except httpx.HTTPError as exc:
                self.last_status = "UNAVAILABLE"
                self.last_error = str(exc)[:220]
                if attempt < max_retries:
                    time.sleep(min(2.5, 0.6 * (attempt + 1)))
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
    Conector real oficial para OpenStreetMap (Nominatim + Overpass API, licença ODbL).
    Respeita política de User-Agent identificável, cache em banco e limites de consulta.
    """

    source_name = "openstreetmap"
    collection_method = "OSM_NOMINATIM_OVERPASS_ODBL"
    rate_limit_seconds = 1.2
    NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
    PHOTON_URL = "https://photon.komoot.io/api/"
    OVERPASS_URLS = (
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    )

    def _resolve_city_area(self, city: str, state: str) -> dict[str, Any] | None:
        ck = f"osm:city:{hashlib.sha256(f'{city}|{state}'.lower().encode()).hexdigest()[:24]}"
        cached = self._cache_get(ck)
        if cached:
            return cached
        q = f"{city}, {state}, Brasil" if state else f"{city}, Brasil"
        resp = self._responsible_request(
            "GET",
            self.NOMINATIM_URL,
            params={"q": q, "format": "jsonv2", "limit": 1, "addressdetails": 1},
            timeout=15.0,
        )
        if not resp:
            return None
        try:
            items = resp.json()
        except Exception:
            return None
        if not isinstance(items, list) or not items:
            self.last_status = "CITY_NOT_FOUND"
            self.last_error = f"Cidade '{q}' não localizada no Nominatim OpenStreetMap."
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

    def _fallback_photon_and_nominatim(
        self,
        *,
        area: dict[str, Any],
        city: str,
        state: str,
        category: str,
        subcategory: str,
        limit: int,
    ) -> list[DiscoveredBusiness]:
        """Fallback oficial OpenStreetMap (Photon ODbL + Nominatim extratags) caso espelhos Overpass estejam congestionados."""
        results: list[DiscoveredBusiness] = []
        seen_ids: set[str] = set()
        now = datetime.now(timezone.utc)
        osm_type_map = {"N": "node", "W": "way", "R": "relation"}

        # 1. Photon Komoot (OpenStreetMap ODbL)
        p_resp = self._responsible_request(
            "GET",
            self.PHOTON_URL,
            params={
                "q": f"{category} {city}".strip(),
                "lat": area["lat"],
                "lon": area["lon"],
                "limit": min(25, limit * 2),
            },
            timeout=12.0,
            max_retries=1,
        )
        if p_resp:
            try:
                features = (p_resp.json() or {}).get("features", [])
                for feat in features:
                    if len(results) >= limit:
                        break
                    props = feat.get("properties") or {}
                    coords = (feat.get("geometry") or {}).get("coordinates") or []
                    name = (props.get("name") or "").strip()
                    osm_key_tag = str(props.get("osm_key") or "").lower()
                    if not name or osm_key_tag in ("highway", "boundary", "place", "landuse", "natural", "waterway", "railway"):
                        continue
                    if name.lower().startswith(("rua ", "avenida ", "av. ", "estrada ", "rodovia ", "praça ", "travessa ")):
                        continue
                    osm_t = osm_type_map.get(str(props.get("osm_type") or "").upper(), "node")
                    osm_id = props.get("osm_id")
                    osm_key = f"{osm_t}/{osm_id}" if osm_id else f"photon/{name.lower()}"
                    if osm_key in seen_ids:
                        continue
                    seen_ids.add(osm_key)
                    addr_parts = [p for p in [props.get("street") or "", props.get("housenumber") or "", props.get("district") or ""] if p]
                    results.append(
                        DiscoveredBusiness(
                            business_name=name[:220],
                            category=category,
                            subcategory=subcategory or str(props.get("osm_value") or ""),
                            phone_original="",
                            address=", ".join(addr_parts)[:350],
                            city=str(props.get("city") or city)[:120],
                            state=str(props.get("state") or state)[:40],
                            postal_code=str(props.get("postcode") or "")[:24],
                            website="",
                            latitude=float(coords[1]) if len(coords) >= 2 else None,
                            longitude=float(coords[0]) if len(coords) >= 2 else None,
                            source_url=f"https://www.openstreetmap.org/{osm_key}" if osm_id else "https://www.openstreetmap.org",
                            source_name=self.source_name,
                            discovered_at=now,
                            raw_extra={"osm_id": osm_key, "provider": "photon_odbl"},
                        )
                    )
            except Exception:
                pass

        # 2. Nominatim POI Search com extratags (telefone/site quando disponíveis no OSM)
        if len(results) < limit:
            n_resp = self._responsible_request(
                "GET",
                self.NOMINATIM_URL,
                params={
                    "q": f"{category} {city} {state} Brasil".strip(),
                    "format": "jsonv2",
                    "extratags": 1,
                    "addressdetails": 1,
                    "limit": min(20, limit),
                },
                timeout=12.0,
                max_retries=0,
            )
            if n_resp:
                try:
                    for item in n_resp.json() or []:
                        if len(results) >= limit:
                            break
                        ext = item.get("extratags") or {}
                        addr = item.get("address") or {}
                        cat_cls = str(item.get("class") or item.get("category") or "").lower()
                        name = (item.get("name") or (item.get("display_name") or "").split(",")[0]).strip()
                        if not name or name.lower() == city.lower():
                            continue
                        if cat_cls in ("highway", "boundary", "place", "landuse", "natural", "waterway", "railway"):
                            continue
                        if name.lower().startswith(("rua ", "avenida ", "av. ", "estrada ", "rodovia ", "praça ", "travessa ")):
                            continue
                        osm_t = str(item.get("osm_type") or "node")
                        osm_id = item.get("osm_id")
                        osm_key = f"{osm_t}/{osm_id}" if osm_id else f"nom/{name.lower()}"
                        if osm_key in seen_ids:
                            continue
                        seen_ids.add(osm_key)
                        phone = (ext.get("contact:phone") or ext.get("phone") or ext.get("contact:mobile") or "").strip()
                        website = (ext.get("contact:website") or ext.get("website") or "").strip()
                        results.append(
                            DiscoveredBusiness(
                                business_name=name[:220],
                                category=category,
                                subcategory=subcategory or str(item.get("type") or ""),
                                phone_original=phone[:80],
                                address=", ".join(p for p in [addr.get("road") or "", addr.get("house_number") or "", addr.get("suburb") or ""] if p)[:350],
                                city=str(addr.get("city") or addr.get("town") or addr.get("municipality") or city)[:120],
                                state=str(addr.get("state") or state)[:40],
                                postal_code=str(addr.get("postcode") or "")[:24],
                                website=website[:500],
                                latitude=float(item["lat"]) if item.get("lat") else None,
                                longitude=float(item["lon"]) if item.get("lon") else None,
                                source_url=f"https://www.openstreetmap.org/{osm_key}" if osm_id else "https://www.openstreetmap.org",
                                source_name=self.source_name,
                                discovered_at=now,
                                raw_extra={"osm_id": osm_key, "provider": "nominatim_extratags"},
                            )
                        )
                except Exception:
                    pass
        return results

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
        limit = max(1, min(100, int(max_results or 20)))
        cache_raw = f"{city}|{state}|{category}|{subcategory}|{radius_km}|{limit}".lower()
        ck = f"osm:search:{hashlib.sha256(cache_raw.encode()).hexdigest()[:28]}"
        cached = self._cache_get(ck)
        if isinstance(cached, list) and cached:
            return [
                DiscoveredBusiness(
                    **{**item, "discovered_at": datetime.fromisoformat(item["discovered_at"])}
                )
                for item in cached
            ]

        area = self._resolve_city_area(city, state)
        if not area:
            return []

        cat_key = _norm_cat_key(category)
        spec = CATEGORY_TO_OSM_SPEC.get(cat_key)
        tags = spec["tags"] if spec else [("craft", cat_key.replace(" ", "_"))]
        rx = spec["regex"] if spec else re.escape((subcategory or category).strip())

        if radius_km and radius_km > 0:
            radius_m = int(min(25000, max(1000, radius_km * 1000)))
            area_filter = f"(around:{radius_m},{area['lat']},{area['lon']})"
        elif area.get("bbox"):
            s, w, n, e = area["bbox"]
            if abs(n - s) > 0.25 or abs(e - w) > 0.25:
                area_filter = f"(around:6000,{area['lat']},{area['lon']})"
            else:
                area_filter = f"({s},{w},{n},{e})"
        else:
            area_filter = f"(around:6000,{area['lat']},{area['lon']})"

        # Priorizar tags indexadas (node/way) evitando regex cara em áreas populosas que causam timeout no Overpass público
        clauses: list[str] = []
        for k, v in tags:
            clauses.append(f'node["{k}"="{v}"]{area_filter};')
            clauses.append(f'way["{k}"="{v}"]{area_filter};')
        if not spec:
            clauses.append(f'node["name"~"{rx}",i]["craft"]{area_filter};')
            clauses.append(f'node["name"~"{rx}",i]["shop"]{area_filter};')
        overpass_ql = f'[out:json][timeout:18];({"".join(clauses)});out center {limit};'

        elements: list[dict[str, Any]] = []
        for endpoint in self.OVERPASS_URLS:
            resp = self._responsible_request("POST", endpoint, data={"data": overpass_ql}, timeout=22.0, max_retries=0)
            if not resp:
                continue
            try:
                payload = resp.json()
                remark = str(payload.get("remark") or "").lower()
                if "runtime error" in remark or "timed out" in remark:
                    self.last_status = "OVERPASS_TIMEOUT"
                    self.last_error = str(payload.get("remark") or "")[:220]
                    continue
                cand = payload.get("elements")
                if isinstance(cand, list):
                    elements = cand
                    self.last_status = "READY"
                    self.last_error = ""
                    break
            except Exception:
                self.last_status = "INVALID_RESPONSE"
                continue

        if not elements:
            fallback_items = self._fallback_photon_and_nominatim(
                area=area,
                city=city,
                state=state,
                category=category,
                subcategory=subcategory,
                limit=limit,
            )
            if fallback_items:
                serializable = [{**asdict(r), "discovered_at": r.discovered_at.isoformat()} for r in fallback_items]
                self._cache_set(ck, serializable, ttl_hours=settings.LOCAL_LEADS_CACHE_TTL_HOURS)
            return fallback_items

        results: list[DiscoveredBusiness] = []
        seen_osm_ids: set[str] = set()
        now = datetime.now(timezone.utc)
        for el in elements:
            if len(results) >= limit:
                break
            tags_map = el.get("tags") or {}
            name = (tags_map.get("name") or tags_map.get("brand") or "").strip()
            if not name:
                continue
            osm_key = f"{el.get('type', 'node')}/{el.get('id')}"
            if osm_key in seen_osm_ids:
                continue
            seen_osm_ids.add(osm_key)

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
            street = tags_map.get("addr:street") or ""
            housenumber = tags_map.get("addr:housenumber") or ""
            suburb = tags_map.get("addr:suburb") or ""
            addr_parts = [p for p in [f"{street} {housenumber}".strip(), suburb] if p]
            address = ", ".join(addr_parts)
            el_city = (tags_map.get("addr:city") or city).strip()
            el_state = (tags_map.get("addr:state") or state).strip()
            postal = (tags_map.get("addr:postcode") or "").strip()
            lat = el.get("lat") or (el.get("center") or {}).get("lat")
            lon = el.get("lon") or (el.get("center") or {}).get("lon")

            biz = DiscoveredBusiness(
                business_name=name[:220],
                category=category,
                subcategory=subcategory or (tags_map.get("craft") or tags_map.get("shop") or ""),
                phone_original=phone[:80],
                address=address[:350],
                city=el_city[:120],
                state=el_state[:40],
                postal_code=postal[:24],
                website=website[:500],
                latitude=float(lat) if lat is not None else None,
                longitude=float(lon) if lon is not None else None,
                source_url=f"https://www.openstreetmap.org/{osm_key}",
                source_name=self.source_name,
                discovered_at=now,
                raw_extra={"osm_id": osm_key, "craft": tags_map.get("craft"), "shop": tags_map.get("shop")},
            )
            results.append(biz)

        serializable = [{**asdict(r), "discovered_at": r.discovered_at.isoformat()} for r in results]
        self._cache_set(ck, serializable, ttl_hours=settings.LOCAL_LEADS_CACHE_TTL_HOURS)
        return results


class WebsiteConnector(BaseConnector):
    """
    Conector responsável para extração de dados de contato públicos em sites oficiais de empresas.
    Verifica SSRF e `/robots.txt` via RobotFileParser antes de ler qualquer página.
    """

    source_name = "website"
    collection_method = "PUBLIC_SITE_ROBOTS_COMPLIANT"
    rate_limit_seconds = 1.0

    def _robots_allows(self, url: str) -> bool:
        parsed = urllib.parse.urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = urllib.robotparser.RobotFileParser()
        try:
            resp = self._responsible_request("GET", robots_url, timeout=8.0, max_retries=0)
            if resp and resp.text:
                rp.parse(resp.text.splitlines())
                return rp.can_fetch(settings.LOCAL_LEADS_USER_AGENT, url) and rp.can_fetch("*", url)
        except Exception:
            return True
        return True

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
        ck = f"web:extract:{hashlib.sha256(safe_url.encode()).hexdigest()[:28]}"
        cached = self._cache_get(ck)
        if isinstance(cached, dict):
            return DiscoveredBusiness(**{**cached, "discovered_at": datetime.fromisoformat(cached["discovered_at"])})

        if not self._robots_allows(safe_url):
            self.last_status = "ROBOTS_DISALLOWED"
            self.last_error = f"robots.txt não autoriza coleta em {safe_url}"
            return None

        resp = self._responsible_request("GET", safe_url, timeout=14.0, max_retries=1)
        if not resp:
            return None

        soup = BeautifulSoup(resp.text, "html.parser")
        title = (soup.title.string if soup.title and soup.title.string else "").strip()
        h1 = soup.find("h1")
        h1_txt = h1.get_text(" ", strip=True) if h1 else ""
        biz_name = (h1_txt or title.split("|")[0].split("-")[0] or urllib.parse.urlparse(safe_url).netloc).strip()

        phone_found = ""
        addr_found = ""
        postal_found = ""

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

        # 2. Links tel: explícitos
        if not phone_found:
            for a in soup.find_all("a", href=True):
                href = str(a["href"]).strip()
                if href.lower().startswith("tel:"):
                    phone_found = href[4:].strip()
                    break

        # 3. Texto visível brasileiro (DDD + número)
        if not phone_found:
            text_blob = soup.get_text(" ", strip=True)
            m = re.search(r"(?:\+55\s*)?\(?\d{2}\)?\s*9?\d{4}[-\s.]?\d{4}", text_blob)
            if m:
                phone_found = m.group(0).strip()
            if not postal_found:
                cep_m = re.search(r"\b\d{5}-\d{3}\b", text_blob)
                if cep_m:
                    postal_found = cep_m.group(0)

        biz = DiscoveredBusiness(
            business_name=biz_name[:220],
            category=default_category,
            phone_original=phone_found[:80],
            address=addr_found[:350],
            city=default_city[:120],
            state=default_state[:40],
            postal_code=postal_found[:24],
            website=safe_url[:500],
            source_url=safe_url[:600],
            source_name=self.source_name,
            discovered_at=datetime.now(timezone.utc),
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
    Conector para diretórios comerciais com acesso autorizado / feeds JSON documentados
    e APIs públicas abertas (ex.: LOCAL_LEADS_DIRECTORY_URL compatível).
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
                    address=str(row.get("address") or "")[:350],
                    city=str(row.get("city") or city)[:120],
                    state=str(row.get("state") or state)[:40],
                    postal_code=str(row.get("postal_code") or "")[:24],
                    website=str(row.get("website") or "")[:500],
                    source_url=str(row.get("source_url") or safe_url)[:600],
                    source_name=self.source_name,
                    discovered_at=now,
                )
            )
        self._cache_set(ck, [{**asdict(r), "discovered_at": r.discovered_at.isoformat()} for r in out])
        return out
