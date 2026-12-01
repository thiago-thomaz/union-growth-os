# UNION GROWTH OS — FASE 28: GAP ANALYSIS E CLASSIFICAÇÃO DE PENDÊNCIAS

## 1. Taxonomia Rigorosa das Pendências
Cada pendência do ecossistema foi modelada no PostgreSQL (`pendency_resolution_records`) e classificada honestamente sem falsos positivos:

| Pendência (`pendency_key`) | Classificação | Dimensão | Status Pós-Fase 28 (`QA_AUTOMATED_TENANT`) |
| :--- | :--- | :--- | :--- |
| `verify_backup_restore_sha256` | `AUTOEXECUTAVEL` → `VALIDADO` | TÉCNICA | Backup JSON + SHA-256 + restore `sqlite:///:memory:` validado |
| `verify_free_public_connectors` | `AUTOEXECUTAVEL` → `VALIDADO` | INTEGRAÇÕES | 5/5 conectores públicos testados ao vivo |
| `verify_ai_engines_and_benchmark` | `AUTOEXECUTAVEL` → `VALIDADO` | IA | 12 agentes auditados a R$ 0,00 + Pollinations testado |
| `verify_scheduler_and_automations` | `AUTOEXECUTAVEL` → `VALIDADO` | OPERACIONAL | Regras verificadas e `APScheduler` sincronizado (`127` jobs) |
| `recalc_crm_scores_and_funnel` | `AUTOEXECUTAVEL` → `VALIDADO` | FUNCIONAL | Leads re-pontuados deterministicamente (`0–100`) |
| `verify_security_and_manifest_parity` | `AUTOEXECUTAVEL` → `VALIDADO` | TÉCNICA | Secrets válidos, zero senhas fracas, `v2.5.0` == `release_manifest.json` |
| `verify_autonomous_marketing_cycle` | `AUTOEXECUTAVEL` → `VALIDADO` | FUNCIONAL | Ciclo completo 10 etapas executado e persistido |
| `connect_official_social_analytics_oauth` | `DEPENDENTE_DE_CREDENCIAL` | INTEGRAÇÕES | Aguarda tokens OAuth oficiais (Meta, GA4, GSC, LinkedIn, TikTok) |
| `configure_gemini_free_tier_or_groq_key` | `DEPENDENTE_DE_CREDENCIAL` | IA | Chave Gemini Tenant 1 em HTTP 402; aguarda nova chave Free Tier/Groq |
| `configure_github_coolify_ci_secrets` | `DEPENDENTE_DE_SERVICO_EXTERNO` | OPERACIONAL | Aguarda `COOLIFY_API_TOKEN` e `COOLIFY_DEPLOY_WEBHOOK` no GitHub UI |
| `enable_live_billing_production` | `DEPENDENTE_DE_DECISAO_DO_PROPRIETARIO` | COMERCIAL | Modo Sandbox mantido por segurança (`charge_enabled=false`) |
| `scale_horizontal_redis_workers` | `DEPENDENTE_DE_CUSTO` | TÉCNICA | Exige investimento pago em Redis Cluster / réplicas horizontais |

## 2. Política Zero Simulação
Ao tentar executar uma pendência externa via `POST /api/v1/system/pendencies/{key}/execute`, o backend recusa a simulação (`ok: false, executed: false`) e retorna explicitamente `required_for_owner` e `blocker_reason`.
