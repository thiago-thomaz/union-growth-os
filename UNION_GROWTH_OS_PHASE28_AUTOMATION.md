# UNION GROWTH OS — FASE 28: AUTOMAÇÃO NATIVA & CICLO AUTÔNOMO DE MARKETING

## 1. Scheduler Nativo em Python (`APScheduler` — 0% n8n)
- Engine ativa continuamente em produção (`127` jobs `CRON` sincronizados em `America/Sao_Paulo`, heartbeat DB e `recover_missed_runs`).
- **Controle Real Pausar / Retomar**: Adicionado endpoint `PATCH /api/v1/automations/{rule_id}/toggle` (`toggle_automation_rule_service`) que alterna `AutomationRule.is_active`, atualiza `last_status` (`ACTIVE`/`PAUSED`), executa `sync_cron_jobs(db)` imediatamente no `APScheduler` para adicionar ou remover o job `rule-{id}`, grava trilha em `AuditLog` e reflete na UI em tempo real.
- Durante os testes globais às `11:00:00 BRT`, foi comprovada na prática a trava de concorrência `_running_rules_lock` quando um job `CRON` disparou no exato segundo do `verify_all_automations` (sem execução duplicada).

## 2. Ciclo Autônomo Completo de Marketing (10 Etapas R$ 0,00)
- `POST /api/v1/marketing/autonomous-cycle` e `GET /api/v1/marketing/autonomous-cycles` orquestram de forma idempotente (janela SHA-256 de 15 minutos, persistida em `marketing_autonomous_cycles`):
  1. Perfil & Posicionamento (`Tenant` + `MarketingPersona`)
  2. Auditoria SEO HTTP Real (`AGENT_03_SEO`)
  3. Pesquisa de Clusters Long-Tail (`AGENT_03_SEO`)
  4. Estratégia & Campanha Mensal (`AGENT_02_CMO` + narrativa Pollinations/hybrid)
  5. Copywriting A/B (`AGENT_06_COPYWRITER`)
  6. Renderização Visual PNG com Pillow (`AGENT_05_CREATIVE`)
  7. Agendamento no Calendário Editorial (`AGENT_04_SOCIAL`)
  8. Portão de Distribuição OAuth Honesto (`DISTRIBUICAO_ASSISTIDA_SEM_OAUTH` quando sem OAuth)
  9. Requalificação de Leads no CRM (`AGENT_08_SALES`)
  10. Consolidação de Growth Score & Métricas (`AGENT_12_DATA_ANALYST`)
- Validado ao vivo em produção (`06_phase28_automations_toggle_autonomous_cycle.png`, ciclo `mkt-cycle-4b6d0fe364`, 10/10 etapas, zero HTTP 500).
