# UNION LOCAL LEADS AI — Documentação Técnica, Operacional e LGPD (v2.8.3)

## 1. Arquitetura do Módulo

O **UNION LOCAL LEADS AI** integra-se nativamente ao **UNION GROWTH OS** sem criar sistemas paralelos, sem n8n e sem custos recorrentes extras:

- **Camada de Domínio & Conectores (`backend/app/services/local_leads/`)**:
  - `phone_and_scoring.py`: Normalização telefônica brasileira via `phonenumbers` (formato `E.164`, original, país, tipo de linha, validade estrutural) + `build_dedupe_fingerprint()` + `calculate_local_lead_quality_score()` (score objetivo `0–100` sem inferir presença no WhatsApp nem prever consentimento).
  - `connectors.py`: Conectores oficiais e éticos herdados de `BaseConnector` com proteção anti-SSRF (`validate_public_http_url`), rate limit por fonte, cache persistente (`local_discovery_cache`), recusa automática diante de bloqueios CAPTCHA/`403` e recusa explícita a scraping do Google Maps/Google Search ou enumeração de números no WhatsApp.
  - `whatsapp_provider.py`: Abstração `WhatsAppProvider` + `OfficialMetaWhatsAppProvider` (reutiliza credenciais criptografadas de `IntegrationConnection("whatsapp_business")` ou variáveis de ambiente). Quando não configurada, desativa envio automático (`PENDING_CONFIGURATION`) e disponibiliza links individuais `https://wa.me/...`.
  - `engine.py`: Orquestração de buscas, deduplicação por `(tenant_id, phone_e164)` e `dedupe_fingerprint`, governança de consentimento/revogação LGPD, supressão permanente (`opt-out`), fila de comunicação com janela comercial e limites por hora/dia, promoção para `CRMLead`, exportação CSV protegida contra injeção de fórmulas (`=`, `+`, `-`, `@`) e auditoria em `AuditLog`.
  - `scheduler_jobs.py`: 8 rotinas autônomas nativas registradas no único `APScheduler` do sistema (`automation_scheduler.py`).
- **Camada HTTP (`backend/app/api/routers/local_leads_routes.py`)**: Prefixo `/api/v1/local-leads` com autenticação JWT, escopo estrito `tenant_id`, controle RBAC (`owner`/`admin`/`manager` para mutações e exportação) e rate limit.
- **Interface Executiva (`frontend/src/components/LocalLeadsAIWorkspace.tsx`)**: Acessível em **Comercial → Prospecção Local IA** e pela busca global (`Ctrl+K`). Compatível com Dark/Light Mode (WCAG 2.2 AA) e viewports desktop e mobile.

## 2. Banco de Dados e Persistência

Foram adicionadas 10 entidades SQLAlchemy compatíveis com **SQLite** (testes locais) e **PostgreSQL 18 (`postgres:18-alpine`)** (produção):

- `local_leads`: Cadastro normalizado com `UniqueConstraint("tenant_id", "phone_e164")`, origem verificável, coordenadas, score `0–100`, base legal e retenção LGPD.
- `lead_consents`: Histórico completo de consentimentos (`GRANTED`, `REVOKED`, `PENDING`), fonte, evidência, finalidade, timestamp e operador responsável.
- `lead_interactions`: Registro auditável de contatos manuais, chamadas e envios oficiais.
- `lead_suppression`: Lista permanente de supressão por `(tenant_id, phone_e164)` protegendo contra contatos futuros ou reativação acidental.
- `local_prospecting_configs`: Preferências do tenant (horário comercial, fuso `America/Sao_Paulo`, limites diário/horário, pausa global e dias de retenção).
- `local_prospecting_searches`: Histórico e agendamento de pesquisas com controles de pausa/retomada e taxas de duplicidade.
- `local_message_templates`: Modelos comerciais versionados com variáveis restritas (`{{nome_empresa}}`, `{{categoria}}`, `{{cidade}}`, `{{nome_operador}}`), sem spintax, exigindo aprovação do operador.
- `local_communication_queue`: Fila idempotente de comunicação oficial controlada.
- `local_discovery_cache`: Cache com expiração para evitar requisições repetitivas em fontes públicas.
- `local_scheduler_runs`: Registro de duração, status, registros processados e retentativas das 8 rotinas nativas do APScheduler.

## 3. Conectores Públicos Éticos Suportados

1. **`OpenStreetMapConnector` (Licença ODbL)**: Consulta geocodificação no Nominatim e estabelecimentos públicos reais na Overpass API por tags comerciais/ofícios mapeadas (eletricistas, encanadores, pedreiros, pintores, técnicos de ar-condicionado, mecânicos, jardineiros, limpeza e manutenção).
2. **`WebsiteConnector`**: Valida URL pública contra SSRF, consulta `robots.txt` via `RobotFileParser`, respeita `Disallow`, detecta marcadores de CAPTCHA sem tentar contorná-los e extrai dados públicos de JSON-LD (`schema.org`), links `tel:` e CEP/telefones visíveis.
3. **`DirectoryConnector`**: Conector estruturado configurável via `LOCAL_LEADS_DIRECTORY_URL` para diretórios ou portais municipais/comerciais em JSON aberto com permissão explícita; permanece `UNCONFIGURED` quando não definido.

## 4. Endpoints da API (`/api/v1/local-leads`)

| Método & Rota | Descrição | Permissão |
|---|---|---|
| `GET /api/v1/local-leads` | Lista leads filtrados por cidade, UF, categoria, origem, status, WhatsApp e score mínimo | Autenticado (tenant) |
| `POST /api/v1/local-leads/search` | Executa descoberta local responsável, normaliza telefones e deduplica | `owner/admin/manager` + Rate Limit |
| `GET /api/v1/local-leads/searches` | Lista buscas executadas/agendadas do tenant | Autenticado (tenant) |
| `POST /api/v1/local-leads/searches/{id}/pause` | Pausa execução recorrente de uma pesquisa | `owner/admin/manager` |
| `POST /api/v1/local-leads/searches/{id}/resume` | Retoma pesquisa pausada | `owner/admin/manager` |
| `GET /api/v1/local-leads/metrics` | Retorna KPIs reais, status do WhatsApp, conectores e execuções do agendador | Autenticado (tenant) |
| `GET /api/v1/local-leads/connectors` | Descreve conectores, categorias suportadas e políticas anti-abuso | Autenticado (tenant) |
| `GET/PUT /api/v1/local-leads/config` | Consulta ou atualiza horário comercial, fuso, limites, retenção e pausa global | `PUT`: `owner/admin/manager` |
| `GET/POST/PUT /api/v1/local-leads/templates` | Lista, cria ou versiona modelos comerciais validando variáveis permitidas | Escrita: `owner/admin/manager` |
| `POST /api/v1/local-leads/templates/{id}/approve` | Registra aprovação nominal do operador liberando o modelo | `owner/admin/manager` |
| `POST /api/v1/local-leads/templates/{id}/preview` | Renderiza pré-visualização segura com dados de exemplo ou lead real | Autenticado (tenant) |
| `GET /api/v1/local-leads/queue` | Lista fila de comunicação do tenant | Autenticado (tenant) |
| `POST /api/v1/local-leads/queue/process` | Processa itens elegíveis respeitando consentimento, horário e limites | `owner/admin/manager` |
| `POST /api/v1/local-leads/queue/{id}/cancel` | Cancela item específico na fila | `owner/admin/manager` |
| `GET /api/v1/local-leads/suppression` | Lista números em supressão/opt-out no tenant | Autenticado (tenant) |
| `GET /api/v1/local-leads/routines` | Lista as 8 rotinas nativas APScheduler e última execução | Autenticado (tenant) |
| `POST /api/v1/local-leads/routines/{key}/run` | Executa rotina manualmente com rastreio e idempotência | `owner/admin/manager` |
| `GET /api/v1/local-leads/export` | Exporta CSV filtrado excluindo `OPT_OUT` por padrão, com proteção de fórmulas e log | `owner/admin/manager` + Rate Limit |
| `GET/PATCH/DELETE /api/v1/local-leads/{lead_id}` | Detalhe completo, atualização de estágio/notas e exclusão LGPD | Escrita: `owner/admin/manager` |
| `POST /api/v1/local-leads/{lead_id}/consent` | Registra `GRANTED`, `PENDING` ou `REVOKED` (cancelando fila ao revogar) | `owner/admin/manager` |
| `POST /api/v1/local-leads/{lead_id}/opt-out` | Aplica bloqueio imediato e definitivo na lista de supressão | `owner/admin/manager` |
| `POST /api/v1/local-leads/{lead_id}/interact` | Gera link `wa.me` manual, registra chamada ou enfileira envio oficial | `owner/admin/manager` + Rate Limit |
| `POST /api/v1/local-leads/{lead_id}/promote` | Integra o lead local ao `CRMLead` preservando status LGPD | `owner/admin/manager` |

## 5. Variáveis de Ambiente

Todas opcionais e já declaradas em `.env.example` (nunca armazene segredos em código ou Git):

- `LOCAL_LEADS_USER_AGENT`: Identificação institucional enviada às APIs públicas abertas (Nominatim/Overpass e crawlers que respeitam `robots.txt`).
- `LOCAL_LEADS_DIRECTORY_URL`: Endpoint HTTP(S) público opcional para diretório estruturado autorizado.
- `LOCAL_LEADS_CACHE_TTL_HOURS`: Tempo de vida do cache local em horas (padrão `24`).
- `WHATSAPP_BUSINESS_TOKEN` e `WHATSAPP_PHONE_NUMBER_ID`: Opcionais para uso global; o recomendado em multi-tenant é armazenar via **Integrações** no cofre criptografado Fernet (`provider_key="whatsapp_business"`).
- `BACKUP_RETENTION_DAYS`, `BACKUP_MIN_KEPT` e `BACKUP_AUTO_PURGE_ENABLED`: Política de retenção dos snapshots JSON em `/app/data/backups` (volume Docker persistente no Coolify; padrão `30` dias, mínimo `5` backups mantidos e expurgo seguro habilitado), além de verificação sob demanda em `GET /api/v1/system/backups/{backup_file}/verify`.
- `TRUST_PROXY_HEADERS` e `TRUSTED_PROXY_CIDRS`: Cadeia explícita de proxies confiáveis (Traefik/Coolify) para validação de `X-Forwarded-For` no login e rate limit (`LOGIN_MAX_FAILURES_PER_ACCOUNT`, `LOGIN_MAX_FAILURES_PER_IP`).
- Isolamento Multi-Tenant estrito: `GET /api/v1/local-leads/routines` e `GET /api/v1/local-leads/metrics` filtram `LocalSchedulerRun` por `tenant_id`.

## 6. Guia de Conformidade LGPD e WhatsApp Oficial

### Separação de Conceitos Obrigatória
- **Telefone estruturalmente válido (`phone_valid=True`, `phone_e164=+55...`)** significa apenas que o número segue o padrão telefônico nacional. **Nunca indica nem presume existência de conta WhatsApp**.
- **`whatsapp_status` inicial é sempre `UNVERIFIED`**. O módulo não realiza enumeração automática nem checagem silenciosa de números no WhatsApp.
- **`CONSENT_RECORDED`** somente é atingido após registro formal em `POST /api/v1/local-leads/{id}/consent` com origem, evidência e finalidade declaradas.
- **Revogação e Opt-out**: Ao revogar consentimento ou acionar `opt-out`, quaisquer itens pendentes na fila para o lead são cancelados imediatamente; o número `E.164` entra em `lead_suppression` e futuras buscas mantêm o registro suprimido.

### Configuração da API Oficial WhatsApp Business (Meta Cloud API)
1. Crie um aplicativo no **Meta for Developers** associado à sua **WhatsApp Business Account (WABA)** oficial.
2. Obtenha o **Phone Number ID**, **WABA ID** e **Token Permanente** do System User no Gerenciador de Negócios da Meta (sujeito às políticas comerciais e eventual tarifação de conversas da própria Meta).
3. Cadastre as credenciais na tela **Integrações** do UNION GROWTH OS (armazenamento criptografado com Fernet por tenant) ou via variáveis de ambiente.
4. Enquanto não configurado, o provedor permanece em **`PENDING_CONFIGURATION`**: nenhum disparo automático é feito e o operador continua operando normalmente com abertura assistida individual (`https://wa.me/...`) mediante consentimento registrado.
5. **Proibição expressa**: Não utilize Baileys, Evolution API, WhatsApp Web automatizado ou listas frias sem consentimento.

## 7. Relatório de Segurança e Custos

- **Custos recorrentes adicionais**: **R$ 0,00 / US$ 0,00**. Utiliza apenas infraestrutura existente na VPS (Coolify + PostgreSQL 18 `postgres:18-alpine` + volume persistente `/app/data/backups` + processo Python/APScheduler único) e fontes públicas gratuitas com cache.
- **Proteções implementadas**: Isolamento estrito multi-tenant em todas as consultas/chaves únicas, proteção SSRF nas coletas Web, sanitização XSS nos inputs e notas, neutralização de injeção de fórmulas em CSV, RBAC negando exportação e mutações a perfis somente-leitura, idempotência nas rotinas e fila, zero exposição de segredos em código ou respostas HTTP.
