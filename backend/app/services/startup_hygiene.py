"""UNION GROWTH OS — Startup Data Hygiene, Cross-Tenant Quarantine & Idempotent Deduplication.

Runs safely at startup (and via unit tests) to eliminate:
- BUG-01: Any cross-tenant brand leakage stored in ContentFactoryItem / EditorialCalendarItem / CopyItem.
- BUG-02: Duplicate automated 'Plano Estratégico Mensal YYYY-MM' MarketingCampaign rows.
- BUG-11 / BUG-25: Exact duplicate CopyItem rows and the historical typo 'Eletrecista' -> 'Eletricista'.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import (
    AuditLog,
    ContentFactoryItem,
    CopyItem,
    CreativeAsset,
    EditorialCalendarItem,
    MarketingCampaign,
    MarketingPersona,
    Tenant,
)

logger = logging.getLogger("union_growth_os.hygiene")


def _norm_text(v: str | None) -> str:
    return re.sub(r"\s+", " ", (v or "").strip()).lower()


def _fix_ptbr_typos_in_str(text: str | None) -> tuple[str | None, bool]:
    if not text:
        return text, False
    updated = re.sub(r"\bEletrecista(s?)\b", r"Eletricista\1", text)
    updated = re.sub(r"\beletrecista(s?)\b", r"eletricista\1", updated)
    return updated, updated != text


def _build_foreign_markers(tenants: list[Tenant], own_tenant: Tenant) -> list[str]:
    """Builds exact foreign tenant brand/company markers that must NEVER appear inside own_tenant."""
    own_markers = {
        _norm_text(own_tenant.brand_name),
        _norm_text(own_tenant.name),
    }
    markers: list[str] = []
    for other in tenants:
        if other.id == own_tenant.id:
            continue
        for candidate in (other.brand_name, other.name):
            norm = _norm_text(candidate)
            if len(norm) < 5 or norm in own_markers:
                continue
            if norm.startswith("qa_automated") or norm.startswith("test"):
                continue
            # Also skip if it's a substring of own brand name
            if any(norm in om for om in own_markers if om):
                continue
            markers.append(norm)
    # Remove duplicate shorter substrings when longer form exists
    return sorted(set(markers), key=len, reverse=True)


def run_startup_hygiene_and_deduplication(db: Session) -> dict[str, Any]:
    """Executa limpeza segura e idempotente na inicialização sem alterar dados válidos."""
    summary: dict[str, Any] = {
        "cross_tenant_items_removed": 0,
        "duplicate_campaigns_removed": 0,
        "duplicate_copies_removed": 0,
        "typos_fixed": 0,
    }
    tenants = db.query(Tenant).order_by(Tenant.id.asc()).all()
    if not tenants:
        return summary

    # 1. Corrigir erro de grafia "Eletrecista" -> "Eletricista" em textos históricos
    for model_cls, fields in (
        (CopyItem, ("title", "variant_a", "variant_b", "target_audience", "ab_test_hypothesis")),
        (ContentFactoryItem, ("title", "body_text", "cta", "target_audience")),
        (EditorialCalendarItem, ("title", "caption")),
        (MarketingPersona, ("name", "role_segment", "value_proposition")),
        (MarketingCampaign, ("name", "objective")),
    ):
        for row in db.query(model_cls).all():
            changed = False
            for fname in fields:
                val = getattr(row, fname, None)
                fixed, did_fix = _fix_ptbr_typos_in_str(val)
                if did_fix:
                    setattr(row, fname, fixed)
                    changed = True
            if changed:
                summary["typos_fixed"] += 1

    # 2. BUG-01: Quarentena/remoção de vazamento de marca de outro tenant em conteúdos
    for tenant in tenants:
        foreign_markers = _build_foreign_markers(tenants, tenant)
        if not foreign_markers:
            continue

        own_cf = db.query(ContentFactoryItem).filter(ContentFactoryItem.tenant_id == tenant.id).all()
        removed_here = 0
        for item in own_cf:
            blob = _norm_text(f"{item.title} {item.body_text} {item.cta} {item.utm_campaign}")
            matched_marker = next((m for m in foreign_markers if m in blob), None)
            # Detect explicit historical cross-tenant bleed pattern
            if not matched_marker and "versão aprofundada para tecnoagro" in blob and "tecnoagro" not in _norm_text(tenant.brand_name):
                matched_marker = "tecnoagro"
            if matched_marker:
                db.delete(item)
                removed_here += 1

        own_cal = db.query(EditorialCalendarItem).filter(EditorialCalendarItem.tenant_id == tenant.id).all()
        for cal in own_cal:
            blob = _norm_text(f"{cal.title} {cal.caption}")
            if any(m in blob for m in foreign_markers):
                db.delete(cal)
                removed_here += 1

        own_copy = db.query(CopyItem).filter(CopyItem.tenant_id == tenant.id).all()
        for cp in own_copy:
            blob = _norm_text(f"{cp.title} {cp.variant_a} {cp.variant_b}")
            if any(m in blob for m in foreign_markers):
                db.delete(cp)
                removed_here += 1

        if removed_here > 0:
            summary["cross_tenant_items_removed"] += removed_here
            db.add(
                AuditLog(
                    tenant_id=tenant.id,
                    actor="system_hygiene",
                    action="CROSS_TENANT_CONTAMINATION_CLEANED",
                    resource_type="content_isolation",
                    resource_id=str(tenant.id),
                    details_json=f'{{"removed_items": {removed_here}}}',
                )
            )

    # 3. BUG-02: Deduplicação idempotente de campanhas duplicadas ("Plano Estratégico Mensal YYYY-MM")
    for tenant in tenants:
        camps = (
            db.query(MarketingCampaign)
            .filter(MarketingCampaign.tenant_id == tenant.id)
            .order_by(MarketingCampaign.id.asc())
            .all()
        )
        groups: dict[str, list[MarketingCampaign]] = {}
        for c in camps:
            cname = _norm_text(c.name)
            m = re.match(r"^plano estratégico mensal\s+(\d{4}-\d{2})", cname)
            if m:
                key = f"monthly_plan:{m.group(1)}:{(c.campaign_type or 'ACQUISITION').upper()}"
            else:
                key = f"exact:{cname}:{(c.campaign_type or '').upper()}:{(c.start_date or '')[:7]}"
            groups.setdefault(key, []).append(c)

        camp_removed = 0
        for gkey, rows in groups.items():
            if len(rows) <= 1:
                continue
            # Only deduplicate automated monthly plans OR identical exact-text duplicate names
            if not gkey.startswith("monthly_plan:") and not all(
                _norm_text(r.objective) == _norm_text(rows[0].objective) for r in rows
            ):
                continue
            # Keep row with highest metrics or earliest canonical record
            rows_sorted = sorted(
                rows,
                key=lambda r: (
                    -(float(r.spend_real or 0.0) + float(r.revenue_attributed or 0.0) + float(r.leads_generated or 0.0)),
                    -(len(r.monthly_plan_json or "") > 10),
                    r.id,
                ),
            )
            keeper = rows_sorted[0]
            dup_ids = [r.id for r in rows_sorted[1:]]
            if dup_ids:
                db.query(CreativeAsset).filter(
                    CreativeAsset.tenant_id == tenant.id,
                    CreativeAsset.campaign_id.in_(dup_ids),
                ).update({"campaign_id": keeper.id}, synchronize_session=False)
                for dup in rows_sorted[1:]:
                    db.delete(dup)
                    camp_removed += 1
        if camp_removed > 0:
            summary["duplicate_campaigns_removed"] += camp_removed
            db.add(
                AuditLog(
                    tenant_id=tenant.id,
                    actor="system_hygiene",
                    action="DUPLICATE_CAMPAIGNS_CONSOLIDATED",
                    resource_type="marketing_campaigns",
                    resource_id=str(tenant.id),
                    details_json=f'{{"removed_duplicates": {camp_removed}}}',
                )
            )

    # 4. BUG-11: Consolidar cópias idênticas exatas para não poluir lista com "21 variações idênticas"
    for tenant in tenants:
        copies = (
            db.query(CopyItem)
            .filter(CopyItem.tenant_id == tenant.id)
            .order_by(CopyItem.id.desc())
            .all()
        )
        seen_sig: set[tuple[str, str, str, str, str]] = set()
        copy_removed = 0
        for cp in copies:
            h_a = hashlib.sha256(_norm_text(cp.variant_a).encode("utf-8")).hexdigest()[:16]
            h_b = hashlib.sha256(_norm_text(cp.variant_b).encode("utf-8")).hexdigest()[:16]
            sig = (_norm_text(cp.title), (cp.copy_type or "").upper(), (cp.framework or "").upper(), h_a, h_b)
            if sig in seen_sig:
                db.delete(cp)
                copy_removed += 1
            else:
                seen_sig.add(sig)
        summary["duplicate_copies_removed"] += copy_removed

    try:
        db.commit()
    except Exception as exc:
        logger.warning("Startup hygiene commit rollback: %s", exc)
        db.rollback()
    return summary
