# UNION GROWTH OS — FASE 28: VALIDAÇÃO COMPLETA EM PRODUÇÃO

## 1. Saúde Dual-URL & Infraestrutura Coolify VPS
Validado ao vivo após o commit de código **`92e336eb92a00caefee5b645eb719f6d414a1e3f`** (deploy **`s9rhdqbjsnoqmjmdlwbwkive`** `finished`) via `scripts/ci_deploy_and_verify.py --json-out UNION_GROWTH_OS_PHASE28_EVIDENCE/ci_dual_url_report.json`:
- **URL Oficial (`https://automacao.projetosunion.cloud`)**: HTTP `200 OK` em todos os `7` endpoints (`/` `237ms`, `/health` `19ms`, `/ready`, `/api/v1/system/version`, `/api/v1/system/releases`, `/robots.txt`, `/sitemap.xml`).
- **URL Alternativa (`https://uniongrowth.72.62.13.62.sslip.io`)**: HTTP `200 OK` em todos os `7` endpoints (`/` `468ms`, `/health` `20ms`, `/ready`, `/api/v1/system/version`, `/api/v1/system/releases`, `/robots.txt`, `/sitemap.xml`).
- **Versão & Paridade SemVer**: `version: "2.5.0"`, `git_tag: "v2.5.0"`, `environment: "production"`, sincronizado via último deploy de paridade documental sobre a base validada `92e336eb`.
- **Banco & Scheduler**: PostgreSQL 16 `healthy` (`is_fallback: false`, pool SQLAlchemy), `APScheduler Native Python` ativo (`127` jobs).
- **Integridade da VPS (`get_infrastructure_overview`)**: `1` servidor, `2` projetos, **`11` aplicações**, `1` banco (`union-growth-os-db` `running:healthy`) e `1` serviço preservados; **`arena-play`** (`https://arena.projetosunion.cloud`) completamente isolado e intacto.

## 2. Schema Real `VARCHAR(120)` & Logs de Execução em Produção
- Migração idempotente e não-destrutiva validada diretamente no PostgreSQL 16 em produção (`ALTER TABLE agent_execution_logs ALTER COLUMN processing_type TYPE VARCHAR(120)`): registro real gravado ao vivo com `58` caracteres (`'REAL_LLM_ROUTER:pollinations_free:openai + TEMPLATE_ENGINE'` via `AGENT_02_CMO`).
- Integridade preservada nos **`5` tenants** existentes (ex.: Tenant 1 com score `89.6` e `8` cards intactos: `revenue: 48500.0`, `leads: 2`, `roi: 564.38`, `campaigns: 61`, `scheduled_posts: 84`, `contents_produced: 41`, `seo_evolution: 83.0`, `automations: 32`).
- Logs recentes do container (`coolify:application_logs` em `swpy83sa5wshb558fadlrzwc`): `200 OK` consistentes e zero erros `500` na aplicação.
