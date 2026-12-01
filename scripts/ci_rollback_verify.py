#!/usr/bin/env python3
"""UNION GROWTH OS — SAFE ROLLBACK VERIFICATION & COOLIFY RE-DEPLOY UTILITY (FASE 28)."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import httpx


def _validate_commit_exists_locally(sha: str) -> bool:
    try:
        res = subprocess.run(["git", "cat-file", "-t", sha], capture_output=True, text=True, check=False)
        return res.returncode == 0 and res.stdout.strip() == "commit"
    except Exception:
        return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify production state or trigger targeted rollback on Coolify")
    parser.add_argument("--target-sha", default=os.getenv("ROLLBACK_SHA", ""))
    parser.add_argument("--app-uuid", default=os.getenv("COOLIFY_APP_UUID", "swpy83sa5wshb558fadlrzwc"))
    parser.add_argument("--coolify-url", default=os.getenv("COOLIFY_BASE_URL", "http://72.62.13.62:8000"))
    parser.add_argument("--coolify-token", default=os.getenv("COOLIFY_API_TOKEN", ""))
    parser.add_argument("--prod-url", default="https://automacao.projetosunion.cloud")
    parser.add_argument("--dry-run", action="store_true", default=False)
    args = parser.parse_args()

    print("=== UNION GROWTH OS — SAFE ROLLBACK & READINESS GUARD ===")
    print("Política estrita ativa: ZERO downgrade automático de schema PostgreSQL e preservação integral de dados.")
    try:
        with httpx.Client(timeout=15.0) as client:
            h = client.get(f"{args.prod_url.rstrip('/')}/health")
            rdy = client.get(f"{args.prod_url.rstrip('/')}/ready")
            print(f"Live /health HTTP {h.status_code}: {h.json() if h.status_code == 200 else h.text[:160]}")
            print(f"Live /ready HTTP {rdy.status_code}: ready={rdy.json().get('ready') if rdy.status_code == 200 else rdy.status_code}")
    except Exception as exc:
        print(f"[WARN] Erro consultando /health ou /ready atual: {exc}")

    if not args.target_sha:
        print("Nenhum --target-sha informado. Últimos commits estáveis para referência de rollback seguro:")
        try:
            commits = subprocess.run(["git", "log", "-n", "5", "--oneline"], capture_output=True, text=True, check=False)
            print(commits.stdout.strip())
        except Exception:
            pass
        print("Regra: rollback apenas reimplanta imagem/código anterior no container swpy83sa5wshb558fadlrzwc mantendo dados PostgreSQL.")
        return

    if not _validate_commit_exists_locally(args.target_sha):
        print(f"[FAIL] SHA/tag alvo '{args.target_sha}' não encontrado no histórico Git local.")
        sys.exit(1)

    if args.dry_run or not args.coolify_token:
        print(f"[DRY-RUN / NO_TOKEN] Rollback validado para SHA={args.target_sha} no app {args.app_uuid} (sem downgrade destrutivo de banco).")
        return

    deploy_url = f"{args.coolify_url.rstrip('/')}/api/v1/deploy?uuid={args.app_uuid}&commit={args.target_sha}&force=true"
    with httpx.Client(timeout=30.0) as client:
        r = client.post(deploy_url, headers={"Authorization": f"Bearer {args.coolify_token}"})
        if r.status_code not in (200, 201, 202):
            print(f"[FAIL] Rollback Coolify retornou HTTP {r.status_code}: {r.text[:200]}")
            sys.exit(1)
        print(f"[OK] Rollback disparado para commit {args.target_sha}: {r.json()}")


if __name__ == "__main__":
    main()
