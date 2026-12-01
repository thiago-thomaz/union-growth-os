# UNION GROWTH OS — FASE 28: ARQUITETURA DO SISTEMA

## 1. Visão Modular End-to-End
- **Camada de Roteamento Modular (`backend/app/api/routers/`)**:
  - `phase26_routes.py`, `phase27_routes.py` e **`phase28_routes.py`** isolam novas capacidades sem inchar `routes.py`.
  - `_phase28_router` foi posicionado explicitamente em `routes.py` antes das rotas dinâmicas `/integrations/{provider_key}/test` garantindo precedência determinística de roteamento no FastAPI.
- **Camada de Domínio & Serviços (`backend/app/services/`)**:
  - `phase28_maturity_and_ops_engine.py`: Orquestração do scorecard `31` pilares / `7` dimensões, ciclo autônomo de 10 etapas, resolução de pendências e controle síncrono de crons no `APScheduler`.
  - `ai_engines_hub.py`: Abstração `BaseAIProvider` → `PollinationsPublicProvider` + `AIRouter` multi-motor com circuit breaker/cache em memória e registro PostgreSQL.
  - `integrations_and_social_engine.py`: Catálogo OAuth (18) + bloco gratuito (`FREE_PUBLIC_CONNECTORS` 5 slots) + persistência de eventos em `IntegrationAuditEvent`.
- **Persistência PostgreSQL 16 (`SQLAlchemy`)**:
  - Pool configurado (`10+20`), chaves estrangeiras `tenant_id` em todas as novas entidades (`pendency_resolution_records`, `integration_audit_events`, `marketing_autonomous_cycles`), e criação idempotente via `Base.metadata.create_all`.
- **Dívida Técnica Resíduo Reconhecida**:
  - `backend/app/api/routes.py` legado ainda possui **`4.152` linhas** e segue como item rastreado no pilar `D. Maturidade de arquitetura` (`88/100`) para refatoração gradual futura sem regressão.
