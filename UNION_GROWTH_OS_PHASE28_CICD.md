# UNION GROWTH OS — FASE 28: CI/CD, DEPLOY E ROLLBACK VERIFICÁVEL

## 1. Endurecimento do Pipeline GitHub Actions (`.github/workflows/ci-cd.yml`)
- **Build & Validate**: Compilação Next.js 15, Docker lint, **`55/55` pytest**, validação automática de **paridade SemVer** (`release_manifest.json` == `backend/app/core/config.py`) e auditoria expandida de vazamento de segredos (`ghp_`, `AIzaSy`, `gsk_`, `sk-`, `Bearer`).
- **Deploy & Rollback**: Suporte a `workflow_dispatch` com input `rollback_sha` chamando `scripts/ci_rollback_verify.py` antes do fluxo padrão, mais execução de `scripts/ci_deploy_and_verify.py --check-fallback-url`.
- **Script `scripts/ci_deploy_and_verify.py`**: Agora audita **ambas** URLs de produção (`/`, `/health`, `/ready`, `/api/v1/system/version`, `/api/v1/system/releases`, `/robots.txt`, `/sitemap.xml`), valida estado do PostgreSQL/APScheduler, paridade SemVer/commit e grava evidência JSON em `--json-out`.

## 2. Evidências Reais Executadas nesta Fase
- **GitHub Actions CI**: Run **`46663342827`** (`feae6723`) concluído com **`completed -> success`**.
- **Coolify Deploy**: Deployment UUID **`ldiju7njnvhbqjmzjodlxhvu`** finalizado (`finished`), compilando e promovendo commit `feae67232ede6318429810c8a62c6c2092b08443` (`v2.5.0`).
- **Pendência Externa de CI Autônomo via GitHub Push**: Os secrets `COOLIFY_API_TOKEN` e `COOLIFY_DEPLOY_WEBHOOK` continuam ausentes no painel Settings → Secrets do GitHub (`ci_deploy_and_verify.py` na VM do GitHub entra em modo verificação HTTP externa até serem cadastrados pelo proprietário).
