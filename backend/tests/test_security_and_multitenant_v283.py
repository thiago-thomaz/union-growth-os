"""Suíte dedicada de Segurança, Isolamento Multi-Tenant e Proteção Anti-Brute-Force (Fase 28.3 / v2.8.3)."""

from __future__ import annotations

import os
import tempfile
import time
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

_TMP_DB = Path(tempfile.mkdtemp(prefix="ugos_v283_sec_")) / "v283_sec.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TMP_DB.as_posix()}")
os.environ.setdefault("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "2000")

from app.core import security as sec_mod
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import (
    check_login_allowed,
    clear_login_failures,
    create_access_token,
    extract_client_ip,
    hash_password,
    register_login_failure,
)
from app.main import app
from app.models.entities import (
    AuditLog,
    AutomationRule,
    CRMLead,
    LocalLead,
    MonitoringIncidentRecord,
    Tenant,
    User,
)
from app.services.local_leads.scheduler_jobs import run_local_leads_routine

RUN_SUFFIX = uuid.uuid4().hex[:6]
ADMIN_EMAIL = "admin@projetosunion.cloud"
ADMIN_INITIAL = os.environ.get("ADMIN_INITIAL_PASSWORD", "Init#Admin2026Test!")
ADMIN_NEW = "Rotated#Admin2026Strong!"


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _admin_tok(client: TestClient) -> str:
    r = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_NEW})
    if r.status_code == 200:
        return r.json()["access_token"]
    r2 = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_INITIAL})
    assert r2.status_code == 200, r2.text
    tok = r2.json()["access_token"]
    r_ch = client.post(
        "/api/v1/auth/change-password",
        headers=_h(tok),
        json={"current_password": ADMIN_INITIAL, "new_password": ADMIN_NEW},
    )
    if r_ch.status_code == 200 and r_ch.json().get("new_access_token"):
        return r_ch.json()["new_access_token"]
    return tok


def _register_tenant(client: TestClient, tag: str) -> tuple[str, int, str]:
    email = f"sec283.{tag}.{RUN_SUFFIX}@empresa.test"
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": f"Strong#Sec283_{tag}!",
            "full_name": f"Owner {tag}",
            "company_name": f"Empresa Sec {tag} {RUN_SUFFIX}",
        },
    )
    assert r.status_code in (200, 201), r.text
    d = r.json()
    return d["access_token"], int(d["tenant"]["id"]), email


def _create_user_with_role(tenant_id: int, role: str, tag: str, must_change: bool = False) -> str:
    import json

    db = SessionLocal()
    try:
        prefs = json.dumps({"must_change_password": must_change, "password_rotated_after_v251": not must_change})
        u = User(
            tenant_id=tenant_id,
            email=f"{role}.{tag}.{RUN_SUFFIX}@empresa.test",
            full_name=f"{role} {tag}",
            hashed_password=hash_password("RoleUser#2026Strong!"),
            role=role,
            is_active=True,
            preferences_json=prefs,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        return create_access_token({"sub": str(u.id), "tenant_id": tenant_id, "role": role, "tv": 1})
    finally:
        db.close()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_01_backup_history_strict_tenant_isolation_and_rbac(client: TestClient, tmp_path: Path):
    """Correção 1: Tenant B nunca vê histórico ou caminhos internos de backups do Tenant A; RBAC exige permissão."""
    tok_a, tid_a, _ = _register_tenant(client, "bkp_a")
    tok_b, tid_b, _ = _register_tenant(client, "bkp_b")
    tok_b_viewer = _create_user_with_role(tid_b, "viewer", "bkp_v")
    tok_b_admin = _create_user_with_role(tid_b, "admin", "bkp_adm")

    bkp_dir = tmp_path / "bkp_iso_hist"
    bkp_dir.mkdir(parents=True, exist_ok=True)
    with patch.object(settings, "BACKUP_DIR", str(bkp_dir)):
        ra = client.post("/api/v1/system/backup", headers=_h(tok_a))
        rb = client.post("/api/v1/system/backup", headers=_h(tok_b))
        assert ra.status_code == 201 and rb.status_code == 201
        assert "path" not in ra.json()
        file_a = ra.json()["backup_file"]
        file_b = rb.json()["backup_file"]

        # Sem auth -> 401; viewer -> 403
        assert client.get("/api/v1/system/backups/history").status_code == 401
        assert client.get("/api/v1/system/backups/history", headers=_h(tok_b_viewer)).status_code == 403

        # Tenant B (owner & admin) vê apenas B; nunca vê A, nem caminhos internos
        for h_b in (_h(tok_b), _h(tok_b_admin)):
            res_b = client.get(f"/api/v1/system/backups/history?tenant_id={tid_a}", headers=h_b)
            assert res_b.status_code == 200
            jb = res_b.json()
            assert jb["scope"] == "TENANT_ISOLATED"
            assert jb["tenant_id"] == tid_b
            files_seen = {rec["backup_file"] for rec in jb["records"]}
            assert file_b in files_seen
            assert file_a not in files_seen
            assert "backup_dir" not in jb["summary"]
            assert "local_latest_path" not in jb["summary"]
            assert jb["summary"]["local_latest_file"] == file_b

        # X-Tenant-Id apontando para Tenant A bloqueado com 403
        assert client.get("/api/v1/system/backups/history", headers={**_h(tok_b), "X-Tenant-Id": str(tid_a)}).status_code == 403
        assert client.get("/api/v1/system/backups/history", headers={**_h(tok_b), "X-Tenant-Id": "999999"}).status_code == 403


def test_02_backup_verify_pre_read_auth_traversal_and_no_enumeration(client: TestClient, tmp_path: Path):
    """Correção 2: /verify autoriza ANTES de abrir arquivo; bloqueia traversal/abs path e não enumera backups alheios."""
    tok_a, tid_a, _ = _register_tenant(client, "ver_a")
    tok_b, tid_b, _ = _register_tenant(client, "ver_b")
    tok_b_viewer = _create_user_with_role(tid_b, "viewer", "ver_v")

    bkp_dir = tmp_path / "bkp_iso_ver"
    bkp_dir.mkdir(parents=True, exist_ok=True)
    with patch.object(settings, "BACKUP_DIR", str(bkp_dir)):
        ra = client.post("/api/v1/system/backup", headers=_h(tok_a))
        assert ra.status_code == 201
        file_a = ra.json()["backup_file"]

        # Tenant A verifica backup próprio sem expor "path" do servidor
        ok_a = client.get(f"/api/v1/system/backups/{file_a}/verify", headers=_h(tok_a))
        assert ok_a.status_code == 200
        assert ok_a.json()["valid"] is True and ok_a.json()["sha256_match"] is True
        assert "path" not in ok_a.json()

        # Tenant B tentando verificar arquivo de A recebe EXATAMENTE a mesma resposta 404 de inexistente, sem ler arquivo
        with patch("app.core.database.verify_backup_integrity") as spy_verify:
            r_cross = client.get(f"/api/v1/system/backups/{file_a}/verify", headers=_h(tok_b))
            r_missing = client.get(f"/api/v1/system/backups/backup_tenant_{tid_b}_20260101_000000_000000_aaaaaa.json/verify", headers=_h(tok_b))
            spy_verify.assert_not_called()
        assert r_cross.status_code == 404
        assert r_missing.status_code == 404
        assert r_cross.json() == r_missing.json()

        # Viewer -> 403; sem auth -> 401
        assert client.get(f"/api/v1/system/backups/{file_a}/verify", headers=_h(tok_b_viewer)).status_code == 403
        assert client.get(f"/api/v1/system/backups/{file_a}/verify").status_code == 401

        # Tentativas de path traversal e caminho absoluto bloqueadas sem expor diretórios
        for bad_name in ("..secret.json", "..%2Fsecret.json", "%2Fetc%2Fpasswd", "C:%5CWindows%5Cwin.ini", "backup_other.txt"):
            rb_bad = client.get(f"/api/v1/system/backups/{bad_name}/verify", headers=_h(tok_a))
            assert rb_bad.status_code in (400, 404), bad_name
            assert str(bkp_dir) not in rb_bad.text


def test_03_monitoring_isolation_and_platform_separation(client: TestClient, tmp_path: Path):
    """Correção 3: /system/monitoring isola backups, incidentes e regras por tenant; visão global restrita ao platform owner."""
    adm_tok = _admin_tok(client)
    tok_a, tid_a, _ = _register_tenant(client, "mon_a")
    tok_b, tid_b, _ = _register_tenant(client, "mon_b")
    tok_b_admin = _create_user_with_role(tid_b, "admin", "mon_adm")
    tok_b_viewer = _create_user_with_role(tid_b, "viewer", "mon_v")

    bkp_dir = tmp_path / "bkp_mon"
    bkp_dir.mkdir(parents=True, exist_ok=True)
    with patch.object(settings, "BACKUP_DIR", str(bkp_dir)):
        file_a = client.post("/api/v1/system/backup", headers=_h(tok_a)).json()["backup_file"]

        db = SessionLocal()
        try:
            inc_a_key = f"inc_a_only_{RUN_SUFFIX}"
            inc_plat_key = f"inc_plat_{RUN_SUFFIX}"
            db.add(MonitoringIncidentRecord(tenant_id=tid_a, incident_key=inc_a_key, service_name="crm", severity="WARNING", status="OPEN", title="Incidente Privado A"))
            db.add(MonitoringIncidentRecord(tenant_id=None, incident_key=inc_plat_key, service_name="infra", severity="WARNING", status="OPEN", title="Incidente Global Plataforma"))
            db.commit()
        finally:
            db.close()

        try:
            # Viewer -> 403; Tenant B -> 403 em POST /monitoring/run
            assert client.get("/api/v1/system/monitoring", headers=_h(tok_b_viewer)).status_code == 403
            assert client.post("/api/v1/system/monitoring/run", headers=_h(tok_b), json={}).status_code == 403

            # Tenant B (owner & admin) não vê backup de A, incidente de A, nem incidente global
            for hb in (_h(tok_b), _h(tok_b_admin)):
                mon_b = client.get(f"/api/v1/system/monitoring?tenant_id={tid_a}", headers=hb)
                assert mon_b.status_code == 200
                jb = mon_b.json()
                assert jb["scope"] == "TENANT_ISOLATED" and jb["tenant_id"] == tid_b
                assert all(r["backup_file"] != file_a for r in jb["backups"]["recent_audits"])
                assert all(i["incident_key"] not in (inc_a_key, inc_plat_key) for i in jb["incidents"])
                assert "backup_dir" not in jb["backups"] and "local_latest_path" not in jb["backups"]

            # Tenant A vê apenas incidente de A (não o global de plataforma)
            mon_a = client.get("/api/v1/system/monitoring", headers=_h(tok_a)).json()
            assert any(i["incident_key"] == inc_a_key for i in mon_a["incidents"])
            assert all(i["incident_key"] != inc_plat_key for i in mon_a["incidents"])

            # Platform owner vê incidente global sem vazar incidente privado de A
            mon_plat = client.get("/api/v1/system/monitoring", headers=_h(adm_tok)).json()
            assert mon_plat["scope"] == "PLATFORM_GLOBAL"
            assert any(i["incident_key"] == inc_plat_key for i in mon_plat["incidents"])
            assert all(i["incident_key"] != inc_a_key for i in mon_plat["incidents"])
        finally:
            db = SessionLocal()
            try:
                db.query(MonitoringIncidentRecord).filter(
                    MonitoringIncidentRecord.incident_key.in_([inc_a_key, inc_plat_key])
                ).delete(synchronize_session=False)
                db.commit()
            finally:
                db.close()


def test_04_security_audit_isolation_and_zero_secrets(client: TestClient):
    """Correção 4: /security/audit filtra estritamente usuários do tenant autenticado e não expõe dados sensíveis."""
    adm_tok = _admin_tok(client)
    tok_a, tid_a, email_a = _register_tenant(client, "sec_a")
    tok_b, tid_b, email_b = _register_tenant(client, "sec_b")
    _ = _create_user_with_role(tid_a, "analyst", "sec_unrot", must_change=True)
    tok_b_admin = _create_user_with_role(tid_b, "admin", "sec_badm", must_change=False)
    tok_b_viewer = _create_user_with_role(tid_b, "viewer", "sec_bv")

    assert client.get("/api/v1/security/audit", headers=_h(tok_b_viewer)).status_code == 403

    sa_b = client.get("/api/v1/security/audit", headers=_h(tok_b)).json()
    sa_b_adm = client.get("/api/v1/security/audit", headers=_h(tok_b_admin)).json()
    sa_a = client.get("/api/v1/security/audit", headers=_h(tok_a)).json()
    sa_plat = client.get("/api/v1/security/audit", headers=_h(adm_tok)).json()

    assert sa_b["scope"] == "TENANT_ISOLATED" and sa_b["tenant_id"] == tid_b
    assert sa_b["tenant_users_audited"] == 3 and sa_b_adm["tenant_users_audited"] == 3
    assert sa_b["users_requiring_password_change"] == 0
    assert sa_a["tenant_users_audited"] == 2 and sa_a["users_requiring_password_change"] == 1
    assert sa_plat["scope"] == "PLATFORM_GLOBAL" and sa_plat["tenant_id"] == 1
    for body_text in (str(sa_b), str(sa_a), str(sa_plat)):
        assert email_a not in body_text and email_b not in body_text
        assert "hashed_password" not in body_text


def test_05_local_leads_routines_and_metrics_isolation(client: TestClient):
    """Correção 5: /local-leads/routines e /metrics isolam execuções por tenant sem contaminar outros clientes."""
    tok_a, tid_a, _ = _register_tenant(client, "ll_a")
    tok_b, tid_b, _ = _register_tenant(client, "ll_b")

    r_run_a = client.post("/api/v1/local-leads/routines/local_leads_prospecting_report/run", headers=_h(tok_a))
    assert r_run_a.status_code == 200

    rout_b = client.get("/api/v1/local-leads/routines", headers=_h(tok_b)).json()
    met_b = client.get("/api/v1/local-leads/metrics", headers=_h(tok_b)).json()
    rep_b = next(x for x in rout_b["items"] if x["key"] == "local_leads_prospecting_report")
    assert rep_b["latest_run"] is None
    assert len(met_b["recent_scheduler_runs"]) == 0

    # APScheduler global sem tenant_id grava execuções isoladas por tenant
    db = SessionLocal()
    try:
        res_global = run_local_leads_routine(
            db,
            "local_leads_consistency_check",
            tenant_id=None,
            idempotency_key=f"iso-tick-{RUN_SUFFIX}",
        )
        assert res_global["status"] == "COMPLETED"
    finally:
        db.close()

    rout_a2 = client.get("/api/v1/local-leads/routines", headers=_h(tok_a)).json()
    rout_b2 = client.get("/api/v1/local-leads/routines", headers=_h(tok_b)).json()
    cons_a = next(x for x in rout_a2["items"] if x["key"] == "local_leads_consistency_check")
    cons_b = next(x for x in rout_b2["items"] if x["key"] == "local_leads_consistency_check")
    assert cons_a["latest_run"] is not None and cons_b["latest_run"] is not None
    assert cons_a["latest_run"]["id"] != cons_b["latest_run"]["id"]


def test_06_full_cross_tenant_regression_matrix(client: TestClient):
    """Regressão abrangente de isolamento (IDOR, alertas, automações, dashboard, CRM, Local Leads e exports)."""
    tok_a, tid_a, _ = _register_tenant(client, "mtx_a")
    tok_b, tid_b, _ = _register_tenant(client, "mtx_b")
    tok_b_admin = _create_user_with_role(tid_b, "admin", "mtx_badm")
    tok_b_common = _create_user_with_role(tid_b, "analyst", "mtx_bana")

    # Popula registros exclusivos no Tenant A
    r_crm = client.post(
        "/api/v1/crm/leads",
        headers=_h(tok_a),
        json={"full_name": "Sigilo Empresa A", "email": f"sigilo_{RUN_SUFFIX}@a.test", "phone": "+5511991112233", "consent_lgpd": True, "consent_source": "web"},
    )
    assert r_crm.status_code == 201
    db = SessionLocal()
    try:
        lead_a = LocalLead(
            tenant_id=tid_a,
            business_name="Prestador Exclusivo A",
            category="Eletricistas",
            city="Campinas",
            state="SP",
            phone_e164="+5519988887777",
            phone_valid=True,
            whatsapp_status="UNVERIFIED",
            source_name="openstreetmap",
        )
        db.add(lead_a)
        db.commit()
        db.refresh(lead_a)
        lead_a_id = lead_a.id
        rule_a = db.query(AutomationRule).filter(AutomationRule.tenant_id == tid_a).first()
        rule_a_id = rule_a.id
        alert_a = client.get("/api/v1/system/alerts", headers=_h(tok_a)).json()[0]
        alert_a_id = alert_a["id"]
        inc_a = MonitoringIncidentRecord(tenant_id=tid_a, incident_key=f"mtx_inc_{RUN_SUFFIX}", service_name="crm", severity="WARNING", status="OPEN", title="Incidente A Matrix")
        db.add(inc_a)
        db.commit()
        db.refresh(inc_a)
        inc_alert_id = 900000 + inc_a.id
    finally:
        db.close()

    try:
        for tok in (tok_b, tok_b_admin, tok_b_common):
            h = _h(tok)
            assert client.get(f"/api/v1/local-leads/{lead_a_id}", headers=h).status_code == 404
            assert "Sigilo Empresa A" not in client.get("/api/v1/crm/overview", headers=h).text
            assert "Sigilo Empresa A" not in client.get("/api/v1/reports/executive", headers=h).text
            assert "Prestador Exclusivo A" not in client.get("/api/v1/local-leads", headers=h).text
            assert "Incidente A Matrix" not in client.get("/api/v1/system/alerts", headers=h).text if tok != tok_b_common else True

        # Bloqueio RBAC de leitura administrativa para usuário comum (analyst)
        assert client.get("/api/v1/system/operational-dashboard", headers=_h(tok_b_common)).status_code == 403
        assert client.get("/api/v1/system/alerts", headers=_h(tok_b_common)).status_code == 403
        assert client.get("/api/v1/system/resource-costs", headers=_h(tok_b_common)).status_code == 403

        # Tentativas IDOR de mutação / deleção / exportação cruzada por Tenant B
        hb = _h(tok_b)
        assert client.patch(f"/api/v1/local-leads/{lead_a_id}", headers=hb, json={"notes": "hack"}).status_code == 404
        assert client.delete(f"/api/v1/local-leads/{lead_a_id}", headers=hb).status_code == 404
        assert client.post(f"/api/v1/local-leads/{lead_a_id}/promote", headers=hb).status_code == 404
        assert client.patch(f"/api/v1/automations/{rule_a_id}/toggle", headers=hb, json={"is_active": False}).status_code == 404
        assert client.post(f"/api/v1/system/alerts/{alert_a_id}/resolve", headers=hb).status_code == 404
        assert client.post(f"/api/v1/system/alerts/{inc_alert_id}/resolve", headers=hb).status_code == 404
        assert "Prestador Exclusivo A" not in client.get("/api/v1/local-leads/export", headers=hb).text

        # Contadores de operational-dashboard e resource-costs não incluem registros de A
        op_b = client.get("/api/v1/system/operational-dashboard", headers=hb).json()
        op_a = client.get("/api/v1/system/operational-dashboard", headers=_h(tok_a)).json()
        assert op_b["database_status"]["total_records_monitored"] < op_a["database_status"]["total_records_monitored"]
    finally:
        db = SessionLocal()
        try:
            db.query(MonitoringIncidentRecord).filter(MonitoringIncidentRecord.incident_key == f"mtx_inc_{RUN_SUFFIX}").delete()
            db.commit()
        finally:
            db.close()


def _make_req(client_ip: str, xff_list: list[str] | None = None) -> Request:
    headers = []
    for val in xff_list or []:
        headers.append((b"x-forwarded-for", val.encode("utf-8")))
    return Request({"type": "http", "method": "POST", "path": "/api/v1/auth/login", "headers": headers, "client": (client_ip, 44444)})


def test_07_bruteforce_trusted_proxy_xff_and_account_lock_scenarios(client: TestClient):
    """Seção 10.3: Valida todos os 10 cenários de identificação confiável de IP e bloqueio progressivo por conta/IP."""
    # Limpa eventuais locks apenas dos identificadores sintéticos ao final
    tok_a, _, valid_email = _register_tenant(client, "bf_target")
    _ = tok_a

    # 3 & 6 & 7 & 8: Trusted Proxy Chain, múltiplos cabeçalhos XFF, IPv6 e malformados
    assert extract_client_ip(_make_req("10.0.1.11", ["198.51.100.99"])) == "198.51.100.99"
    assert extract_client_ip(_make_req("10.0.1.11", ["1.1.1.1, 203.0.113.55"])) == "203.0.113.55"
    assert extract_client_ip(_make_req("10.0.1.11", ["9.9.9.9", "203.0.113.77"])) == "203.0.113.77"
    assert extract_client_ip(_make_req("10.0.1.11", ["[2001:db8::42]:5555"])) == "2001:db8::42"
    assert extract_client_ip(_make_req("10.0.1.11", ["unknown, ;;;, invalid-ip"])) == "10.0.1.11"
    # Proxy NÃO confiável: ignora X-Forwarded-For forjado
    assert extract_client_ip(_make_req("198.51.100.200", ["8.8.8.8"])) == "198.51.100.200"

    max_acct = settings.LOGIN_MAX_FAILURES_PER_ACCOUNT
    max_ip = settings.LOGIN_MAX_FAILURES_PER_IP

    # Cenário 1: 10 tentativas com mesmo IP confiável contra contas inexistentes
    ip_same = "203.0.113.10"
    req_same = _make_req("10.0.1.11", [ip_same])
    for idx in range(max_ip):
        check_login_allowed(req_same, f"none{idx}_{RUN_SUFFIX}@x.test")
        register_login_failure(req_same, f"none{idx}_{RUN_SUFFIX}@x.test")
    with pytest.raises(HTTPException) as exc1:
        check_login_allowed(req_same, f"none99_{RUN_SUFFIX}@x.test")
    assert exc1.value.status_code == 429

    # Cenário 2 & 4 & 5 & 9: Rotacionando X-Forwarded-For (IPv4 + IPv6 + caixa/espaços diferentes) na MESMA conta
    variants = [
        ("203.0.113.101", f"  {valid_email.upper()}  "),
        ("203.0.113.102", valid_email),
        ("2001:db8::10", f" {valid_email}"),
        ("198.51.100.104", valid_email.capitalize()),
        ("198.51.100.105", f"{valid_email}  "),
        ("2001:db8::11", valid_email),
    ]
    for i in range(max_acct):
        ip_v, id_v = variants[i % len(variants)]
        r = client.post("/api/v1/auth/login", headers={"X-Forwarded-For": ip_v}, json={"email": id_v, "password": "WrongPassword#1"})
        assert r.status_code == 401

    # Tentativa seguinte com novo XFF deve bater 429; conta inexistente sofre o mesmo fluxo (sem enumeração)
    r_blk = client.post("/api/v1/auth/login", headers={"X-Forwarded-For": "203.0.113.222"}, json={"email": valid_email, "password": "WrongPassword#1"})
    assert r_blk.status_code == 429

    ghost_email = f"ghost_{RUN_SUFFIX}@x.test"
    for i in range(max_acct):
        rg = client.post("/api/v1/auth/login", headers={"X-Forwarded-For": f"198.51.100.{50+i}"}, json={"email": ghost_email, "password": "WrongPassword#1"})
        assert rg.status_code == 401 and rg.json()["detail"] == "Credenciais inválidas."
    rg_blk = client.post("/api/v1/auth/login", headers={"X-Forwarded-For": "198.51.100.99"}, json={"email": ghost_email, "password": "WrongPassword#1"})
    assert rg_blk.status_code == 429 and rg_blk.json()["detail"] == r_blk.json()["detail"]

    # Contas legítimas NÃO ficam permanentemente bloqueadas após expiração do lockout temporário
    with sec_mod._RATE_LOCK:
        acct_k = f"acct:{valid_email.lower()}"
        sec_mod._login_lock_until[acct_k] = time.time() - 1.0
        sec_mod._login_failures.pop(acct_k, None)
    r_ok = client.post("/api/v1/auth/login", headers={"X-Forwarded-For": "203.0.113.249"}, json={"email": valid_email, "password": "Strong#Sec283_bf_target!"})
    assert r_ok.status_code == 200

    # Higiene dos buckets sintéticos usados no cenário de brute-force
    with sec_mod._RATE_LOCK:
        for d in (sec_mod._login_failures, sec_mod._login_lock_until, sec_mod._login_lock_streaks):
            for k in [k for k in list(d.keys()) if RUN_SUFFIX in k or "203.0.113." in k or "198.51.100." in k or "2001:db8::" in k]:
                d.pop(k, None)
