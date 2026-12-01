#!/usr/bin/env python3
"""UNION GROWTH OS — SAFE ROLLBACK VERIFICATION & COOLIFY RE-DEPLOY UTILITY (FASE 28)."""

from __future__ import annotations

import argparse
import os
import sys
import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify production state or trigger targeted rollback on Coolify")
    parser.add_argument("--target-sha", default=os.getenv("ROLLBACK_SHA", ""))
    parser.add_argument("--app-uuid", default=os.getenv("COOLIFY_APP_UUID", "swpy83sa5wshb558fadlrzwc"))
    parser.add_argument("--coolify-url", default=os.getenv("COOLIFY_BASE_URL", "http://72.62.13.62:8000"))
    parser.add_argument("--coolify-token", default=os.getenv("COOLIFY_API_TOKEN", ""))
    parser.add_argument("--prod-url", default="https://automacao.projetosunion.cloud")
    parser.add_argument("--dry-run", action="store_true", default=False)
    args = parser.parse_args()

    print("=== UNION GROWTH OS — ROLLBACK VERIFICATION GUARD ===")
    try:
        with httpx.Client(timeout=15.0) as client:
            h = client.get(f"{args.prod_url.rstrip('/')}/health")
            print(f"Live /health HTTP {h.status_code}: {h.json() if h.status_code == 200 else h.text[:160]}")
    except Exception as exc:
        print(f"[WARN] Erro consultando /health atual: {exc}")

    if not args.target_sha:
        print("Nenhum --target-sha informado. Procedimento padrão de rollback seguro:")
        print("  1. git checkout <tag_estavel_ou_sha> && git push -f ... (ou Coolify API /deploy?uuid=...&commit=<sha>)")
        print("  2. Validar /health, /ready e /api/v1/system/version após reimplantação.")
        return

    if args.dry_run or not args.coolify_token:
        print(f"[DRY-RUN / NO_TOKEN] Rollback preparado para SHA={args.target_sha} no app {args.app_uuid}.")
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
