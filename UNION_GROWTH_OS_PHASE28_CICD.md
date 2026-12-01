# UNION GROWTH OS — FASE 28: CI/CD, DEPLOY E ROLLBACK VERIFICÁVEL

## 1. Endurecimento do Pipeline GitHub Actions (`.github/workflows/ci-cd.yml`)
- **Build & Validate**: Compilação Next.js 15, Docker lint, **`55/55` pytest**, validação automática de **paridade SemVer** (`release_manifest.json` == `backend/app/core/config.py`) e auditoria expandida de vazamento de segredos (`ghp_`, `AIzaSy`, `gsk_`, `sk-`, `Bearer`).
- **Deploy & Rollback**: Suporte a `workflow_dispatch` com input `rollback_sha` chamando `scripts/ci_rollback_verify.py` antes do fluxo padrão, mais execução de `scripts/ci_deploy_and_verify.py --check-fallback-url`.
- **Script `scripts/ci_deploy_and_verify.py`**: Agora audita **ambas** URLs de produção (`/`, `/health`, `/ready`, `/api/v1/system/version`, `/api/v1/system/releases`, `/robots.txt`, `/sitemap.xml`), valida estado do PostgreSQL/APScheduler, paridade SemVer/commit e grava evidência JSON em `--json-out`.

## 2. Evidências Reais Executadas nesta Fase
- **GitHub Actions CI**:
  - Run **`46663342827`** (`feae6723`): `completed -> success`
  - Run **`46666771723`** (`8e09016b`): `completed -> success`
  - Run **`46672961919`** (`92e336eb`, migração definitiva PostgreSQL `VARCHAR(120)`): **`completed -> success`**
- **Coolify Deploys**:
  - `ldiju7njnvhbqjmzjodlxhvu` (`feae6723`): `finished`
  - `eay0jdyc1azu4a3h5dbejmha` (`8e09016b`): `finished` (`2026-12-01T14:24:17Z -> 14:24:56Z`)
  - **`s9rhdqbjsnoqmjmdlwbwkive`** (`92e336eb`): **`finished`** (`2026-12-01T14:56:22Z -> 14:57:02Z`), healthcheck Docker verde e paridade validada nas duas URLs de produção, seguido do deploy de sincronização documental mantendo `Git HEAD == Tag v2.5.0 == Coolify == /health.git_commit`.
- **Pendência Externa de CI Autônomo via GitHub Push**: Os secrets `COOLIFY_API_TOKEN` e `COOLIFY_DEPLOY_WEBHOOK` continuam ausentes no painel Settings → Secrets do GitHub (`ci_deploy_and_verify.py` na VM do GitHub entra em modo verificação HTTP externa até serem cadastrados pelo proprietário).
