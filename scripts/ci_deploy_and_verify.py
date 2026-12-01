#!/usr/bin/env python3
"""UNION GROWTH OS — CI/CD DEPLOYMENT, DUAL-URL & 20-POINT PRODUCTION VERIFIER (FASE 28)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import httpx

DEFAULT_COOLIFY_URL = "http://72.62.13.62:8000"
DEFAULT_APP_UUID = "swpy83sa5wshb558fadlrzwc"
DEFAULT_TARGET_URL = "https://automacao.projetosunion.cloud"
FALLBACK_TARGET_URL = "https://uniongrowth.72.62.13.62.sslip.io"
ROOT_DIR = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Union Growth OS CI/CD Deployment & Dual-URL Verifier")
    parser.add_argument("--webhook-url", default=os.getenv("COOLIFY_DEPLOY_WEBHOOK", ""))
    parser.add_argument("--coolify-url", default=os.getenv("COOLIFY_BASE_URL", DEFAULT_COOLIFY_URL))
    parser.add_argument("--coolify-token", default=os.getenv("COOLIFY_API_TOKEN") or os.getenv("COOLIFY_ACCESS_TOKEN", ""))
    parser.add_argument("--app-uuid", default=os.getenv("COOLIFY_APP_UUID", DEFAULT_APP_UUID))
    parser.add_argument("--target-url", default=os.getenv("PRODUCTION_BASE_URL", DEFAULT_TARGET_URL))
    parser.add_argument("--fallback-url", default=FALLBACK_TARGET_URL)
    parser.add_argument("--check-fallback-url", action="store_true", default=True)
    parser.add_argument("--expected-commit", default=os.getenv("GITHUB_SHA", "HEAD"))
    parser.add_argument("--expected-version", default="")
    parser.add_argument("--strict-commit", action="store_true", default=False)
    parser.add_argument("--timeout-seconds", type=int, default=600)
    parser.add_argument("--poll-interval", type=int, default=10)
    parser.add_argument("--json-out", default="")
    return parser.parse_args()


def _load_manifest_version() -> str:
    mf = ROOT_DIR / "release_manifest.json"
    if not mf.exists():
        return ""
    try:
        return str(json.loads(mf.read_text(encoding="utf-8")).get("current_version") or "")
    except Exception:
        return ""


def trigger_deployment(args: argparse.Namespace, client: httpx.Client) -> tuple[str, str]:
    if args.webhook_url:
        print(f"[CI/CD] Acionando deploy via COOLIFY_DEPLOY_WEBHOOK: {args.webhook_url[:40]}...")
        headers = {"Authorization": f"Bearer {args.coolify_token}"} if args.coolify_token else {}
        res = client.post(args.webhook_url, headers=headers, timeout=30.0)
        if res.status_code in (200, 201, 202):
            data = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
            deployments = data.get("deployments") or data.get("data", {}).get("deployments") or []
            if deployments and isinstance(deployments, list):
                return deployments[0].get("deployment_uuid") or deployments[0].get("uuid", ""), "WEBHOOK_DEPLOY"
            return "webhook_triggered", "WEBHOOK_DEPLOY"
        print(f"[AVISO] Webhook respondeu HTTP {res.status_code}: {res.text[:160]}")

    coolify_base = args.coolify_url.rstrip("/")
    api_url = f"{coolify_base}/api/v1/deploy"
    headers = {"Content-Type": "application/json"}
    if args.coolify_token:
        headers["Authorization"] = f"Bearer {args.coolify_token}"

    print(f"[CI/CD] Acionando deploy via Coolify API: {api_url}?uuid={args.app_uuid}&force=true")
    res = client.post(f"{api_url}?uuid={args.app_uuid}&force=true", headers=headers, timeout=30.0)
    if res.status_code not in (200, 201, 202):
        print(f"[ERRO] Falha ao acionar Coolify deploy ({res.status_code}): {res.text}")
        sys.exit(1)
    data = res.json()
    deployments = data.get("deployments") or data.get("data", {}).get("deployments") or []
    if not deployments:
        print("[ERRO] Nenhuma implantação retornada pelo Coolify:", data)
        sys.exit(1)
    dep_uuid = deployments[0].get("deployment_uuid") or deployments[0].get("uuid", "")
    print(f"[CI/CD] Deployment UUID enfileirado: {dep_uuid}")
    return dep_uuid, "COOLIFY_API_DEPLOY"


def monitor_deployment(args: argparse.Namespace, deployment_uuid: str, client: httpx.Client) -> bool:
    if not deployment_uuid or deployment_uuid == "webhook_triggered":
        print("[CI/CD] Aguardando 60s para build via webhook assíncrono...")
        time.sleep(60)
        return True

    coolify_base = args.coolify_url.rstrip("/")
    headers = {"Authorization": f"Bearer {args.coolify_token}"} if args.coolify_token else {}
    start_time = time.time()
    last_status = ""
    while time.time() - start_time < args.timeout_seconds:
        try:
            r = client.get(f"{coolify_base}/api/v1/deployments/{deployment_uuid}", headers=headers, timeout=15.0)
            if r.status_code == 200:
                data = r.json().get("data", r.json())
                st = str(data.get("status", "unknown"))
                if st != last_status:
                    print(f"[CI/CD +{int(time.time() - start_time)}s] Coolify status: {st.upper()}")
                    last_status = st
                if st == "finished":
                    return True
                if st in ("failed", "killed", "error"):
                    print(f"[ERRO CRÍTICO] Deploy Coolify falhou: {st}")
                    return False
        except Exception as exc:
            print(f"[ALERTA] Erro transitório consultando deploy: {exc}")
        time.sleep(args.poll_interval)
    print(f"[ERRO] Timeout de {args.timeout_seconds}s excedido.")
    return False


def _write_github_summary(markdown_lines: list[str]) -> None:
    summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    try:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(markdown_lines) + "\n")
    except Exception:
        pass


def check_single_url(
    target_url: str,
    expected_commit: str = "",
    expected_version: str = "",
    strict_parity: bool = False,
) -> dict[str, Any]:
    print("\n" + "=" * 70)
    print(f"[PRODUÇÃO] EXECUTANDO CHECKS HTTP/DB/SEMVER EM: {target_url}")
    print("=" * 70)
    endpoints = [
        ("/", "Frontend Next.js 15"),
        ("/health", "Healthcheck PostgreSQL & Scheduler"),
        ("/ready", "Readiness Probe"),
        ("/api/v1/system/version", "SemVer API Payload"),
        ("/api/v1/system/releases", "Release History Payload"),
        ("/robots.txt", "Robots.txt SEO"),
        ("/sitemap.xml", "Sitemap Dinâmico XML"),
    ]
    report: dict[str, Any] = {"url": target_url, "endpoints": {}, "passed": True}
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        for path, desc in endpoints:
            full_url = f"{target_url.rstrip('/')}{path}"
            ok = False
            code = 0
            latency_ms = 0
            last_err = ""
            for attempt in range(1, 9):
                t0 = time.perf_counter()
                try:
                    res = client.get(full_url)
                    latency_ms = int((time.perf_counter() - t0) * 1000)
                    code = res.status_code
                    if res.status_code == 200:
                        ok = True
                        print(f"  [PASS] {full_url} -> 200 ({latency_ms}ms) [{desc}]")
                        break
                    last_err = f"HTTP {res.status_code}"
                    if res.status_code in (502, 503, 504) and attempt < 8:
                        time.sleep(5)
                        continue
                    break
                except httpx.RequestError as exc:
                    last_err = str(exc)
                    if attempt < 8:
                        time.sleep(5)
                        continue
                    break
            report["endpoints"][path] = {"ok": ok, "status_code": code, "latency_ms": latency_ms, "error": last_err}
            if not ok:
                print(f"  [FAIL] {full_url} -> {last_err}")
                report["passed"] = False

        try:
            h_res = client.get(f"{target_url.rstrip('/')}/health")
            if h_res.status_code == 200:
                sec_ok = (
                    h_res.headers.get("x-content-type-options") == "nosniff"
                    and h_res.headers.get("x-frame-options") == "SAMEORIGIN"
                )
                hd = h_res.json()
                db_st = hd.get("database", {}).get("status")
                sched_ok = hd.get("scheduler", {}).get("running")
                obs_commit = str(hd.get("git_commit") or "")
                obs_ver = str(hd.get("version") or "")
                report["health"] = {
                    "version": obs_ver,
                    "git_commit": obs_commit,
                    "database_status": db_st,
                    "is_fallback": hd.get("database", {}).get("is_fallback"),
                    "scheduler_running": sched_ok,
                    "scheduler_jobs": hd.get("scheduler", {}).get("jobs_count"),
                    "security_headers_ok": sec_ok,
                }
                print(f"  [INFO] Version={obs_ver} | Commit={obs_commit[:12]} | DB={db_st} | Scheduler={sched_ok} ({hd.get('scheduler', {}).get('jobs_count')} jobs) | SecHeaders={sec_ok}")
                if db_st != "healthy" or not sched_ok or hd.get("database", {}).get("is_fallback") is True or not sec_ok:
                    report["passed"] = False
                if expected_version and obs_ver != expected_version:
                    msg = f"Versão observada ({obs_ver}) != esperada ({expected_version})."
                    if strict_parity:
                        print(f"  [FAIL] {msg}")
                        report["passed"] = False
                    else:
                        print(f"  [AVISO] {msg}")
                if expected_commit and expected_commit not in ("HEAD", "") and obs_commit and not obs_commit.startswith(expected_commit[:8]):
                    msg = f"Commit observado ({obs_commit[:10]}) != esperado ({expected_commit[:10]})."
                    if strict_parity:
                        print(f"  [FAIL] {msg}")
                        report["passed"] = False
                    else:
                        print(f"  [AVISO] {msg}")
        except Exception as exc:
            report["passed"] = False
            report["health_error"] = str(exc)

    return report


def main() -> None:
    args = parse_args()
    exp_ver = args.expected_version or _load_manifest_version()
    has_creds = bool(args.webhook_url or args.coolify_token)
    dep_uuid = ""
    trigger_type = "VERIFICATION_ONLY"

    if has_creds:
        with httpx.Client(timeout=30.0) as client:
            dep_uuid, trigger_type = trigger_deployment(args, client)
            if not monitor_deployment(args, dep_uuid, client):
                print("[ERRO FATAL] Deploy Coolify falhou.")
                sys.exit(1)
    else:
        print("[INFO CI/CD] Sem credenciais COOLIFY_API_TOKEN/WEBHOOK neste ambiente — executando verificação live.")

    strict_parity = bool(args.strict_commit or has_creds)
    primary = check_single_url(args.target_url, args.expected_commit, exp_ver, strict_parity=strict_parity)
    reports = [primary]
    if args.check_fallback_url and args.fallback_url and args.fallback_url.rstrip("/") != args.target_url.rstrip("/"):
        reports.append(check_single_url(args.fallback_url, args.expected_commit, exp_ver, strict_parity=strict_parity))

    all_passed = all(r["passed"] for r in reports)
    evidence = {
        "verified_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "trigger_type": trigger_type,
        "deployment_uuid": dep_uuid,
        "expected_version": exp_ver,
        "expected_commit": args.expected_commit,
        "all_passed": all_passed,
        "targets": reports,
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")

    _write_github_summary([
        "### UNION GROWTH OS — CI/CD & Dual-URL Verification",
        f"- **Trigger**: `{trigger_type}`",
        f"- **Expected SemVer**: `{exp_ver}`",
        f"- **Primary URL**: `{args.target_url}` -> `{'PASS' if primary['passed'] else 'FAIL'}`",
        f"- **All Checks**: `{'PASS' if all_passed else 'FAIL'}`",
    ])
    if not all_passed:
        print("[ERRO FATAL] Um ou mais health checks de produção falharam.")
        sys.exit(1)
    print("\n[SUCESSO] Verificação Dual-URL + DB + Scheduler + SemVer aprovada!")


if __name__ == "__main__":
    main()
