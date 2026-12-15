# Changelog — UNION GROWTH OS

## [2.14.0 — REAL END-TO-END QA, EASY SETTINGS & BACKEND FILTERS] — 2026-12-15

### Etapa 1 — Funcionamento Real & Correções de QA
- **Toggle Real `Modo Produção` vs. `Modo Simulação` (`UnionGrowthOSPortal.tsx`, `routes.py`, `orchestrator.py`)**: O indicador no cabeçalho agora alterna de verdade o modo de consulta (`?data_mode=PRODUCTION|SIMULATION`), filtrando leads, negociações, receitas e logs de auditoria diretamente no backend multi-tenant.
- **Recálculo Real de KPIs por Período (`phase26_routes.py`, `routes.py`, `orchestrator.py`, `HomeWorkspace.tsx`)**: Os botões `7 dias`, `30 dias` e `Acumulado` disparam recálculo real no backend (`calculate_tenant_financial_kpis` e `calculate_crm_commercial_summary`), atualizando Receita e Pipeline comercial com exatidão.
- **Deep-Link Direto de Credenciais Pendentes (`HomeWorkspace.tsx`, `integrations_and_social_engine.py`, `phase23_growth_platform.py`)**: O botão `Verificar ->` no item `Credenciais Oficiais de Redes Sociais Pendentes` abre diretamente a aba `Conexões & Redes Sociais` pronta para colar token ou ativar Modo Assistido em 1 clique, resolvendo o alerta e elevando o `Growth Score` para `100/100 Saudável` após resolução da pendência P0.
- **Correção de Bug Oculto 404 (`AIAutonomyAndOpsWorkspace.tsx`)**: Corrigida chamada de ativação dos templates de automação de `/api/v1/growth-os/conversational-automation` (inexistente) para `POST /api/v1/automations/conversational-build`.

### Etapa 2 — Refatoração para `"Configuração Fácil"` (`/configuracoes`)
- **Barra de Progresso `Setup Rápido do Workspace` (`UnifiedSettingsWorkspace.tsx`)**: Exibe `X de 4 passos concluídos` em tempo real com botões diretos em 1 clique para resolver cada etapa pendente.
- **4 Abas Zero-Atrito**:
  - *Aba 1 (`Empresa & Marca`)*: Nome, site, segmento e seletor simples de `Tom de Voz da Marca` (`Executivo`, `Consultivo`, `Dinâmico`) integrado ao agente `audit_brand_consistency_service`.
  - *Aba 2 (`Conexões & Redes Sociais`)*: Cards uniformes com instrução de 1 linha, campo mascarado, botão `Testar e Salvar` e badge `Conectado` para Google Search Console, Instagram Business, LinkedIn, WhatsApp/Webhook CRM, Gemini, Groq e OpenAI.
  - *Aba 3 (`Inteligência Artificial & Custos`)*: 3 perfis prontos + switch `Exigir minha aprovação antes de enviar propostas ou publicar conteúdos` + acordeão recolhido `Modo Avançado` com os 12 agentes e parâmetros técnicos.
  - *Aba 4 (`Equipe & Segurança`)*: Troca rápida de senha, convite com 3 papéis simples (`Proprietário`, `Operador`, `Visualizador` via `contracts.py`) e auditoria CSV isolada por tenant.

## [2.13.0 — QA REFINEMENT, UNIFIED HOME & 3 SQUADS] — 2026-12-15

### Correções de QA & Consistência UX
- **Avatar & Iniciais (`UnionGrowthOSPortal.tsx`)**: Remoção de sufixo de cargo antes de extrair primeiro nome e último sobrenome (`"Thiago Thomaz"` → `"TT"` em vez de `"TE"`).
- **Lógica Realista do Growth Score (`phase23_growth_platform.py`, `HomeWorkspace.tsx`, `GrowthCommandCenter.tsx`)**: Desconto proporcional quando há Pendência de Segurança P0 ativa (`-10 pts`) ou credenciais oficiais pendentes (`-5 pts`), exibindo estado `• Atenção` em âmbar com tooltip detalhando o que falta para atingir `100/100`.
- **Navegação Unificada (`navigation.ts`, `UnionGrowthOSPortal.tsx`, `app/visao-geral`, `app/dashboard-executivo`, `app/dashboard`)**: Unificação de `Visão geral` e `Dashboard Executivo` sob `Início → Visão geral` (`/visao-geral`), mantendo `/dashboard` e `/dashboard-executivo` compatíveis com redirecionamento transparente sem quebra de links.
- **Menu de Usuário & Sidebar Limpa (`UnionGrowthOSPortal.tsx`)**: Alternador de tema e botão `Sair da Conta` concentrados no dropdown superior direito (`TT Thiago`); rodapé da sidebar enxuto com card clicável do perfil (`Thiago Thomaz • Proprietário • v2.13.0`) apontando para `/configuracoes`, além de badge dinâmico de agentes ativos ao lado de `Inteligência Artificial`.
- **Painel Compacto dos 3 Squads na Visão geral (`AgentSquadsSection.tsx`, `HomeWorkspace.tsx`, `routes.py`)**: Bloco horizontal `Operação Autônoma (12 Agentes)` logo abaixo de `Prioridades` com bolinhas de status (`ativo`, `aguardando aprovação`, `pausado`), contagem real `executions_today` e Drawer lateral rápido para pausar/ativar, executar agora e ver logs.
- **Interatividade P0 & Prioridades (`UnionGrowthOSPortal.tsx`, `HomeWorkspace.tsx`)**: Banner P0 abre Modal rápido de atualização de senha na própria tela (removendo banner + toast após salvar) e botões `Executar` em `Prioridades` abrem Modal de execução em tempo real exibindo progresso e resultado auditável antes de fechar.

## [2.12.0 — EXECUTIVE DASHBOARD & 3 SQUADS WORKSPACE] — 2026-12-15

### Novo Dashboard Executivo Principal (`/dashboard`)
- **Header Executivo & Controles Globais (`ExecutiveDashboardWorkspace.tsx`, `app/dashboard/page.tsx`)**: Barra superior fixa com seletor de workspace multi-tenant, badge `Modo Produção` / `Modo Simulação` sincronizado ao razão financeiro, filtro temporal único (`Hoje`, `7d`, `30d`, `90d`), atalho para `/configuracoes` e alternador de tema.
- **4 Hero KPI Cards (Visão 5s)**: `Receita Confirmada (R$)`, `Pipeline Ativo (R$)`, `Tráfego Orgânico` (honesto via status GA4/Search Console) e `Pulso da IA` com sparklines SVG minimalistas e sem dados fictícios.
- **Motor de Receita & Atenção Executiva**: Gráfico `Receita Realizada vs. Meta/Projeção`, mini-funil `Lead → Qualificado → Proposta PDF → Fechado` com taxas de conversão entre etapas, e fila prioritária `Human-in-the-Loop` (máx. 4 pendências com `"Aprovar"`/`"Revisar"` ou estado positivo `"Operação autônoma em dia. Nenhuma aprovação pendente."`).
- **Tração Orgânica & 3 Squads dos 12 Agentes**: Top 3 clusters SEO, próximas 2 entregas do calendário editorial e os 12 especialistas organizados em `Squad Receita`, `Squad Crescimento` e `Squad Operações` com Drawer lateral (`Ativo/Pausado`, `Executar Agora` e `Últimos logs`).

## [2.11.0 — UX REFACTOR, ONBOARDING & SETTINGS] — 2026-12-15

### Refatoração Completa de UX, Onboarding 3 Passos, `/configuracoes` Unificado & QA de Estados
- **Login & Cadastro Multi-Tenant (`UnionGrowthOSPortal.tsx`, `layout.tsx`)**:
  - Script síncrono pré-hidratação em `layout.tsx` eliminando FOUC na alternância Dark/Light.
  - Remoção de repetições do título na viewport e jargões internos; coluna institucional enxuta com 3 cards executivos.
  - Botão de visualizar/ocultar senha, estado de loading, mensagens amigáveis, modal `"Esqueci minha senha"` (`POST /api/v1/auth/forgot-password`), indicador de força de senha no cadastro, aceite obrigatório LGPD e microcopy `"Ambiente multi-tenant isolado com criptografia ponta a ponta."`.
- **Wizard Guiado de Primeiro Acesso (`QuickOnboardingWizard.tsx`, `HomeWorkspace.tsx`)**:
  - Fluxo em 3 passos (Perfil do Negócio, Motor de IA & Custos com presets + validação de chave, Ativação de Módulos) com barra de progresso e opção `"Pular e configurar depois"`.
- **Área Consolidada `/configuracoes` (`UnifiedSettingsWorkspace.tsx`, `app/configuracoes/page.tsx`)**:
  - Organizada em 4 abas: `Workspace & Empresa`, `Motores de IA & Integrações`, `Agentes & Automações` e `Equipe & Segurança`, ocultando ajustes técnicos granulares sob acordeões/modais com Progressive Disclosure.
- **Padronização QA & Isolamento Multi-Tenant (`DesignSystem.tsx`, `routes.py`, `ai_engines_hub.py`)**:
  - `SkeletonMetrics` / `SkeletonTable`, `EmptyState`s padronizados em CRM, SEO e Auditoria, `ToastBanner` semântico (`success`/`warning`/`error`/`info`) e badge fixo no topo (`Modo Produção` vs `Modo Simulação`).
  - Novas rotas seguras `/api/v1/team/users`, `/api/v1/team/invite`, `/api/v1/agents/{agent_id}/config` e `/api/v1/audit-logs/export` mantendo 100% de compatibilidade e fallbacks para tenants já cadastrados.

## [2.10.1 — EVOLUTION QR CODE UX & AUTOFILL FIX] — 2026-12-15

### Correção Definitiva de Geração & Exibição do QR Code (Evolution API v2)
- **Bloqueio de Autopreenchimento de Senha/E-mail (`WhatsAppCentralWorkspace.tsx`)**: Inputs opcionais de servidor externo não ficam mais montados dentro do formulário padrão de 1 clique (só aparecem quando o operador ativa explicitamente o modo avançado externo, com proteção anti-autofill), impedindo Chrome/Edge de injetar e-mail de login na URL da Evolution API.
- **Estado Inicial Honesto & Persistência de QR (`whatsapp_provider.py`, `WhatsAppCentralWorkspace.tsx`)**: Status `PENDING_CREDENTIALS` criado pela semeadura do catálogo agora exibe `Pronto para gerar QR Code` (`DESCONECTADO`) em vez de `AGUARDANDO_QR` falso; o QR Code gerado passa a persistir com renovação automática durante a espera (`QRCODE_UPDATED` + polling), sobrevivendo a recarregamentos.
- **Compatibilidade Banco & Evolution v2.3.7 (`whatsapp_provider.py`)**: Corrigidas colunas válidas ao criar `IntegrationConnection` (`category`, `scopes_json`, `masked_credentials_preview`) e envelope `{"webhook": {...}}` no `/webhook/set/{inst}`.

## [2.10.0 — EVOLUTION API V2 QR CODE & WHATSAPP] — 2026-12-10

### WhatsApp Gratuito via QR Code (Evolution API v2.3.7 Isolada + Pareamento 1 Clique)
- **Infraestrutura Evolution API v2 Isolada no Coolify (`union-growth-os-evolution`)**:
  - Serviço dedicado `evoapicloud/evolution-api:v2.3.7` + PostgreSQL 16 + Redis 8 no projeto `union-growth-os` com banco/volumes próprios e zero interferência em Arena Play ou demais apps da VPS.
  - Credenciais `EVOLUTION_API_URL` e `EVOLUTION_API_KEY` configuradas via variáveis runtime criptografadas no Coolify; instância isolada por `tenant_id` (`ugos-t{tenant_id}`).
- **Provedor Backend & Webhook (`whatsapp_provider.py`, `engine.py`, `local_leads_routes.py`, `integrations_and_social_engine.py`)**:
  - Novo `EvolutionWhatsAppProvider(WhatsAppProvider)` com criação/conexão automática de instância (`/instance/create`, `/instance/connect`), retorno de QR Code PNG Base64 e Pairing Code, monitoramento `/instance/connectionState`, desconexão/logout e envio real (`/message/sendText`).
  - Canal `WHATSAPP_EVOLUTION` e endpoints `/api/v1/local-leads/whatsapp/evolution/{status,connect,disconnect,test-send}` protegidos por RBAC, ciência explícita de risco, proteção SSRF para servidores customizados e trava autoritativa LGPD + Opt-out/Supressão + limites por hora/dia + idempotência.
  - Webhook `/api/v1/webhooks/evolution/{tenant_id}` com validação por token secreto em `hmac.compare_digest`, atualização de status (`DELIVERED`/`READ`), captura de respostas recebidas e opt-out automático por palavra-chave (`SAIR`/`PARAR`/`STOP`).
- **Central de WhatsApp Simplificada (`WhatsAppCentralWorkspace.tsx`)**:
  - Nova aba **Conectar QR Code (Grátis)** com botão único **Gerar QR Code para Conectar**, atualização automática a cada 3,5s, instruções passo a passo para WhatsApp Business no celular e seleção automática na aba **Enviar WhatsApp** preservando integralmente o Modo Assistido (`wa.me`) e a API Oficial da Meta.
- **Testes (`backend/tests/test_evolution_whatsapp_v2100.py`)**: Cobertura completa de pareamento QR Code, envio, erros HTTP, webhooks assinados por token, ciência de risco, LGPD/opt-out e isolamento multi-tenant.

## [2.9.1 — WHATSAPP FUNCTIONAL RECOVERY] — 2026-12-10

### Correção Emergencial do Fluxo WhatsApp (Modo Assistido, API Oficial Meta, Contatos Unificados & Histórico)
- **Validação de Link `wa.me` & Modo Assistido Real (`whatsapp_provider.py`, `engine.py`, `local_leads_routes.py`)**:
  - `WhatsAppProvider.build_validated_link_payload()` valida números com `phonenumbers` (`default_region="BR"`), gera exclusivamente dígitos em `https://wa.me/{digits}?text={utf8}`, codifica em UTF-8 (`safe=""`) preservando acentos, emojis e textos longos, bloqueia números inválidos e links sem mensagem.
  - Fluxo assistido distingue estritamente **`PREPARED`** (*Mensagem preparada*) → **`WHATSAPP_OPENED`** (*WhatsApp aberto*, via `POST /interactions/{id}/mark-opened` após clique explícito) → **`MANUAL_CONFIRMED_SENT`** (*Envio manual confirmado pelo usuário*, somente via `POST /interactions/{id}/confirm-manual-sent`).
  - Removido truncamento artificial de 500 caracteres em `LocalLeadInteraction.message_preview`.
- **API Oficial Meta & Integrações (`whatsapp_provider.py`, `engine.py`, `integrations_and_social_engine.py`, `ManagementAndIntegrationsWorkspace.tsx`)**:
  - Envio direto `OFFICIAL_WABA_SEND` (`send_now=true`) chama imediatamente `POST /{phone_number_id}/messages`, grava `external_message_id` real (`ACCEPTED_BY_PROVIDER`) ou registra falha real (`FAILED` + HTTP `502`), sem falsa indicação de sucesso nem fila silenciosa.
  - Corrigida precedência de status quando `waba_id` está vazio após validação aprovada, checagem `/me/permissions`, preservação de `app_secret`/`verify_token` ao salvar via **Integrações**, além de teste autorizado `POST /whatsapp/test-send`.
- **UI Limpa e Contatos Unificados (`WhatsAppCentralWorkspace.tsx`, `CommercialRevenueWorkspace.tsx`, `plainLanguage.ts`)**:
  - Aba inicial **Enviar WhatsApp** consolidada nos 5 passos práticos com lista unificada `LocalLead` + `CRMLead` (`/whatsapp/contacts`, `/whatsapp/crm/{id}/prepare`), cadastro rápido de contato/teste autorizado (`/whatsapp/contacts/manual`), atalho **WhatsApp** direto em **Leads & CRM** e em **Integrações**, tratamento completo de carregamento/erro inline em todos os botões e exclusão de controles decorativos.
- **Testes (`backend/tests/test_whatsapp_recovery_v291.py`)**: 18 cenários obrigatórios automatizados no CI + E2E real no Chrome (Desktop & Mobile).

## [2.9.0 — WHATSAPP EXPERIENCE 2.0 + LEAD DISCOVERY 2.0] — 2026-12-06

### Reconstrução Completa da Central de WhatsApp e Busca Inteligente de Contatos
- **Prospecção Inteligente (`backend/app/services/local_leads/connectors.py`, `google_places.py`, `phone_and_scoring.py`, `engine.py`, `LocalLeadsAIWorkspace.tsx`)**:
  - Parser de busca natural (`Oficinas mecânicas em Bauru - SP`, etc.) com 22+ categorias brasileiras mapeadas para tags OSM estruturadas.
  - Descoberta gratuita com `Overpass` resiliente (espelhos saudáveis + backoff), `Nominatim` com `viewbox`/`bounded=1`/`countrycodes=br`/`extratags=1`, `Photon` com `bbox` estrito, `OSM API v0.6` e enriquecimento ético sob demanda em sites oficiais (`robots.txt` + extração de e-mail, telefone, CEP e `wa.me` com proteção SSRF).
  - Conector oficial **Google Places API (New)** (`places:searchText` e Place Details com `X-Goog-FieldMask` controlado e paginação `nextPageToken`) protegido por tranca financeira obrigatória (`GOOGLE_PLACES_BILLING_AUTHORIZED=False`, 7 estados explícitos, cota diária e aviso prévio de SKU), retenção máxima de 30 dias para coordenadas protegidas e bloqueio de redistribuição em massa no CSV.
  - Deduplicação inteligente multi-critério (Place ID, ID de fonte, domínio excluindo hosts sociais, telefone E.164 e nome+endereço marcando `POSSIBLE_DUPLICATE` com revisão explícita) e promoção em lote para o CRM sem marcar consentimento WhatsApp automaticamente.
- **Central de WhatsApp 2.0 (`whatsapp_provider.py`, `local_leads_routes.py`, `WhatsAppCentralWorkspace.tsx`)**:
  - Nova página dedicada (**Comercial → Central de WhatsApp**) com 7 abas: `Visão geral`, `Conversas`, assistente `Nova mensagem` em 8 passos com modal obrigatório `CONFIRMAR ENVIO`, `Modelos`, `Fila`, `Histórico` e `Configurações` guiadas passo a passo (`envio automático` desativado por padrão).
  - Suporte completo ao **Modo Manual Assistido** (`https://wa.me/...` + confirmação auditável explícita `Confirmar envio manual`) e **API Oficial Meta Cloud** com validação real (`/{phone_number_id}` e `/{waba_id}/message_templates`).
  - Endpoint oficial de webhook `GET/POST /api/v1/webhooks/whatsapp` com verificação HMAC-SHA256 (`X-Hub-Signature-256`), atualização real de entrega/leitura (`ACCEPTED_BY_PROVIDER` → `DELIVERED` → `READ`), `WHATSAPP_CONFIRMED`, registro de respostas e opt-out automático ao receber `SAIR`.
- **Suíte & Qualidade**: Nova suíte `backend/tests/test_whatsapp_and_discovery_v290.py` integrada ao `pytest backend/tests/ -v`.

## [2.8.3 — SECURITY & TENANT ISOLATION HARDENING] — 2026-12-05

### Correções Críticas de Isolamento Multi-Tenant, Autorização & Proteção Anti-Brute-Force
- **Isolamento Multi-Tenant em Backups, Monitoramento & Segurança (`phase28_routes.py`, `monitoring_service.py`, `routes.py`, `database.py`, `phase14_automation_factory.py`)**:
  - `GET /api/v1/system/backups/history` e `GET /api/v1/system/backups/{backup_file}/verify` agora validam estritamente `tenant_id == tid` ANTES de ler disco, retornando HTTP `404` uniforme sem vazar existência, `table_counts`, hashes ou caminhos internos do servidor.
  - `GET /api/v1/system/monitoring`, `POST /api/v1/system/monitoring/run`, `GET /api/v1/system/operational-dashboard`, `GET /api/v1/system/alerts`, `POST /api/v1/system/alerts/{id}/resolve` e `GET /api/v1/system/resource-costs` passaram a filtrar registros e contadores estritamente pelo `tenant_id`, separando saúde global não confidencial do painel exclusivo do owner de plataforma (`is_platform_owner`).
  - `GET /api/v1/security/audit` deixou de consultar `User.all()`, restringindo auditoria de usuários ao `tenant_id` ativo.
  - `LocalSchedulerRun` e `MonitoringIncidentRecord` receberam coluna `tenant_id` via migração idempotente, isolando `GET /api/v1/local-leads/routines` e `GET /api/v1/local-leads/metrics`.
- **Anti-Brute-Force & Trusted Proxy (`config.py`, `security.py`)**:
  - `extract_client_ip()` valida cadeia `TRUSTED_PROXY_CIDRS` (Traefik/Coolify) percorrendo `X-Forwarded-For` da direita para a esquerda e ignorando cabeçalhos de origens não confiáveis, aceitando IPv4/IPv6 válidos.
  - `/auth/login` aplica proteção dupla por IP confiável e identificador de conta normalizado com backoff progressivo temporário e resposta `429` uniforme sem enumeração de contas.
- **Testes de Regressão (`backend/tests/test_security_and_multitenant_v283.py`)**: Nova suíte dedicada com Tenant A/B, owner/admin/viewer e 10 cenários de brute-force.

## [2.8.1 — CONFIABILIDADE BACKUPS, CI/CD & DOCUMENTAÇÃO] — 2026-12-05

### Hardening de Backups Persistentes, Suíte Completa no CI/CD & Documentação PostgreSQL 18
- **Persistência & Integridade de Backups (`config.py`, `database.py`, `monitoring_service.py`, `phase28_routes.py`, `.env.example`)**:
  - Volume Docker persistente dedicado montado em `/app/data/backups` na aplicação `union-growth-os`, somado ao agendamento nativo diário de `pg_dump` já ativo em `union-growth-os-db` (`PostgreSQL 18`).
  - Nomes únicos não sobrescritíveis com sufixo UUID, exclusão automática de colunas sensíveis de credenciais/tokens nos snapshots JSON, verificação SHA-256 imediata pós-gravação e novo endpoint `GET /api/v1/system/backups/{backup_file}/verify`.
  - Suporte integral às 9 entidades do módulo `UNION LOCAL LEADS AI` em `restore_database_from_backup()`, detecção real via `/proc/mounts` em `get_latest_backup_audit_summary()`, retenção parametrizável (`BACKUP_RETENTION_DAYS`, `BACKUP_MIN_KEPT`, `BACKUP_AUTO_PURGE_ENABLED`) e registro automático de incidentes `CRITICAL`/`ERROR` em caso de falha ou divergência de checksum.
- **CI/CD Completo (`.github/workflows/ci-cd.yml`)**: Atualizado passo de testes backend para `pytest backend/tests/ -v`, executando `test_union_growth_os.py` e `test_local_leads_ai.py` como portão obrigatório antes do deploy.
- **Documentação Alinhada (`README.md`, `docs/LOCAL_LEADS_AI_DOCUMENTATION.md`)**: Atualizada referência de banco para `PostgreSQL 18 (postgres:18-alpine)` refletindo a imagem real de produção sem custos adicionais nem alterações nos demais projetos.

## [2.8.0 — UNION LOCAL LEADS AI] — 2026-12-05

### Módulo Completo de Prospecção Local, Inteligência Comercial & WhatsApp com Consentimento LGPD
- **Descoberta Responsável Multi-Fonte (`backend/app/services/local_leads/connectors.py`)**: Conectores oficiais/éticos para **OpenStreetMap/Nominatim/Overpass (ODbL)**, **sites públicos institucionais** (com checagem prévia de `robots.txt` + extração JSON-LD/schema.org/`tel:`) e **diretório público aberto configurável**, protegidos por bloqueio anti-SSRF, cache persistente no banco (`LocalDiscoveryCache`), rate limit por fonte e recusa explícita a Google Maps/bypass de CAPTCHA.
- **Normalização Telefônica E.164 & Qualificação Objetiva (`phone_and_scoring.py`, `engine.py`)**: Validação estrutural de telefones brasileiros via `phonenumbers==8.13.52` sem inferir existência de WhatsApp, deduplicação multi-tenant `(tenant_id, phone_e164)` e `dedupe_fingerprint`, e score verificável `0–100` auditável.
- **Governança LGPD, Consentimento, Opt-out & Modelos Comerciais (`engine.py`, `local_leads_routes.py`)**: Registro e revogação auditável de consentimentos (`lead_consents`) com cancelamento automático da fila, lista permanente de supressão (`lead_suppression`), exclusão LGPD, exportação CSV com proteção contra formula injection e 5 modelos comerciais com controle de variáveis permitidas e aprovação do operador.
- **Comunicação WhatsApp & Automações Nativas APScheduler (`whatsapp_provider.py`, `scheduler_jobs.py`)**: Camada `OfficialMetaWhatsAppProvider` desacoplada sem APIs não oficiais (`PENDING_CONFIGURATION` quando ausentes credenciais, oferecendo link individual `wa.me` + cópia manual), 8 rotinas nativas no único APScheduler (zero n8n) e workspace executivo responsivo em Dark/Light (`LocalLeadsAIWorkspace.tsx`).

## [2.7.2 — ONDA 3 — PREMIUM POLISH] — 2026-12-05

### Refinamento Visual Final da Experiência Executiva
- **Banner de Segurança Discreto & Persistente (`UnionGrowthOSPortal.tsx`)**: Reduzido em altura e peso visual para tira sutil de linha única, mantendo acesso à troca de senha e impedindo descarte permanente sem resolução da pendência.
- **Cabeçalho & Sidebar (`UnionGrowthOSPortal.tsx`)**: Removida redundância entre nome do produto e título da página, alinhados controles do topo em altura uniforme sem bordas redundantes, eliminada pré-população duplicada de favoritos na Sidebar e limpo o nome do operador no rodapé.
- **KPIs & Prioridades (`HomeWorkspace.tsx`)**: Refinadas proporções e tipografia dando protagonismo ao valor numérico, removidas cápsulas decorativas redundantes mantendo indicador claro `Importado` / `Dado real`, destacada visualmente a Prioridade #1 com botões padronizados e moderação cromática no Ask Union.
- **Versionamento & Qualidade**: SemVer avançado para `v2.7.2` preservando `v2.7.0` e `v2.7.1`, acompanhado da suíte E2E dedicada `scripts/onda3_home_polish_cdp_e2e.py`.

## [2.7.1 — HOME CLEAN REBUILD] — 2026-12-05

### Experiência Executiva Minimalista (Home, Sidebar & Header)
- **Home Limpa (`HomeWorkspace.tsx`)**:
  - Topo minimalista com `Visão geral`, data, saudação discreta e seletor de período (`7 dias`, `30 dias`, `Acumulado`), ocultando o bloco de onboarding quando já concluído (`6/6`).
  - Faixa compacta de até **3 KPIs principais** selecionados dinamicamente conforme os dados reais (mantendo identificação explícita de `Receita importada` vs `Dado Real`, variação real quando disponível e zero jargão técnico).
  - Seção central **Prioridades** com no máximo **3** recomendações objetivas (*O que precisa de atenção*, *Por que importa* e **1 botão de ação direto**) e **ASK UNION** reduzido a uma barra discreta com resposta detalhada em Drawer sob demanda.
  - Exibição de apenas **1 gráfico principal** relevante para o período selecionado.
- **Header & Sidebar (`UnionGrowthOSPortal.tsx`, `navigation.ts`)**:
  - Top Header enxuto com apenas **Busca global (`Ctrl+K`)**, **Notificações** e **Perfil / Configurações**.
  - Tema Claro/Escuro, alternância **Modo Executivo / Avançado**, Favoritos, Ajuda, Atualização de dados e indicador discreto de versão consolidados no menu de Perfil e rodapé da Sidebar.
  - Sidebar agrupada (`Início`, `Trabalho`, `Comercial`, `Marketing`, `Inteligência Artificial`, `Gestão`) exibindo subitens apenas quando expandida, favoritos discretos e zero links duplicados.
- **Versionamento**: SemVer avançado para `v2.7.1` preservando tags anteriores intactas.

## [2.7.0 — ONDA 2] — 2026-12-05

### UX de Excelência, Fluxos 1-Clique, Atalhos Executivos & Zero Pendências WCAG 2.2 AA
- **Design System 2.0, Acessibilidade & Navegação (`globals.css`, `plainLanguage.ts`, `DesignSystem.tsx`, `CommandCenter.tsx`, `ResourceCenterAndHelp.tsx`, `UnionGrowthOSPortal.tsx`)**:
  - Resolvido o override de `.text-white` no tema claro via `.ug-contrast-lock` e função `getContrastBadgeColors()`, garantindo contraste >= `4.5:1` nos badges `"UG"` da Sidebar/Login e no monograma customizável em `BrandAndOnboardingHub.tsx`.
  - Eliminado o truncamento do título no Header em notebooks (`1366x768`), adicionado botão **Fixar Favorito (`★`)** diretamente no Header e implementados atalhos produtivos (`Ctrl+K` / `/`, `?` para ajuda de atalhos, `g + i/t/l/p/m/s/a/f` e `Esc`).
  - Busca Global (`CommandCenter`) ampliada para indexar **Pipeline & Negociações**, **Plano Diário** e **Alertas Operacionais**, além de atalhos diretos para Financeiro e Automações.
  - Adicionados indicadores de variação (`delta`) e explicação acessível da metodologia de cálculo (`Info` icon + `aria-label`) no `MetricStrip`.
- **Experiência Executiva & Otimização de Módulos (`HomeWorkspace.tsx`, `CommercialRevenueWorkspace.tsx`, `MarketingAndSEOWorkspace.tsx`, `ManagementAndIntegrationsWorkspace.tsx`, `ConversationalAutomationAndAnalytics.tsx`, `AITeamAndGovernanceView.tsx`, `MyWorkHub.tsx`)**:
  - **Início (Dashboard Executivo)**: faixa ao vivo de pulso operacional (automações ativas, integrações conectadas, motores prontos), comparações reais nos KPIs e barra rápida de Favoritos personalizável.
  - **CRM & Pipeline Comercial**: filtros por estágio na base de leads, conversão direta em 1 clique (**"Criar Negociação →"**), cards Kanban com destaque de próxima ação e botão **1-clique "Avançar Etapa →"**, além de proteção anti-duplo clique.
  - **Marketing, SEO & Calendário Social**: módulo SEO organizado em abas de trabalho (*Diagnóstico & Prioridades*, *Palavras-chave & Clusters*, *Artigos SEO*) com recomendações prioritárias em destaque; Calendário Social reduzido de 101 cards simultâneos para `12/página` com abas de status e alternância **Cards / Lista Tabela**; paginação em Criativos e Growth Lab.
  - **Financeiro, Relatórios & Integrações**: filtro de período no Financeiro (`Todo período`, `Mês atual`, `Últimos 30 dias`), `nesting = 0` no `AnalyticsAttributionPanel`, rótulo acessível no download JSON em Relatórios, agrupamento funcional de integrações em 4 categorias e eliminação de termos técnicos crus (`FREE_ONLY`, `HYBRID`, `GEMINI`) no Modo Simples da Equipe de IA.
- **Versionamento**: SemVer avançado para `v2.7.0` preservando intactas as tags `v2.5.2`, `v2.5.3` e `v2.6.0`.

## [2.6.0 — ONDA 1] — 2026-12-04

### Reconstrução Visual Completa (Executive Intelligence), Cockpit Gráfico SVG & UX/UI Classe Mundial
- **Design System Centralizado (`globals.css`, `DesignSystem.tsx`, `Charts.tsx`, `plainLanguage.ts`)**:
  - Elevada a identidade visual para **Executive Intelligence** nos modos Obsidian Graphite Dark e Crisp Alabaster Light (WCAG 2.2 AA), adicionando `PageHeaderShell`, `SectionCard`, `ModalShell`, `ProgressBar`, `PaginationBar` e gráficos SVG leves nativos (`ExecutiveBarChart`, `ExecutiveFunnelChart`, `ExecutiveDonutChart`).
  - Eliminadas integralmente todas as **93** ocorrências de microtipografia (`< 12px`), todas as classes `white/[...]` e `text-*-300/400` de risco em Modo Claro, mantendo zero dependências externas pesadas de gráficos.
  - Ampliado `ENUM_LABELS_PT` + `translateAgentLabel` em `plainLanguage.ts` traduzindo enums técnicos (`FREE_ONLY`, `OPERATIONAL`, `HEALTHY`, `PRODUCTION`, `STABLE`, `IN_PROGRESS`, `MONTHLY`/`QUARTERLY`/`ANNUAL`, `REVENUE`/`EXPENSE`/`AD_SPEND`, `LOW`/`MEDIUM`/`HIGH` em SEO e nomes amigáveis dos 12 agentes), além de corrigir `OriginBadge` (`NAO_DISPONIVEL`).
- **Shell Global, Dashboard Executivo & Todos os Workspaces (`UnionGrowthOSPortal.tsx`, `HomeWorkspace.tsx`, `CommercialRevenueWorkspace.tsx`, `MarketingAndSEOWorkspace.tsx`, `ManagementAndIntegrationsWorkspace.tsx`, `MyWorkHub.tsx`, `AIAutonomyAndOpsWorkspace.tsx`, `AIEnginesHubWorkspace.tsx`, `AITeamAndGovernanceView.tsx`, `AuditCenterWorkspace.tsx`, `BrandAndOnboardingHub.tsx`, `CommandCenter.tsx`, `ReleaseHistoryDrawer.tsx`)**:
  - Tela pública de login renovada em grid executivo com showcase e seletor Claro/Escuro sem expor nenhuma credencial; Top Header e Sidebar refinados com utilitários móveis dentro da gaveta lateral sem comprimir títulos no Tablet (`768px`) e Mobile (`360px`/`390px`).
  - Dashboard Executivo (`Início`) reconstruído com data contextual `pt-BR`, grade KPI simétrica de **4 indicadores** (eliminando linha órfã), gráficos reais de Funil Comercial e Receita vs. Custos/Pilares, e formatação monetária unificada (`formatBRL`).
  - Pipeline Kanban convertido para trilha horizontal fluida (`264px` por estágio), Razão Financeiro com filtro padrão *"Somente Reais"* + paginação + gráfico comparativo, Planos PLG com seletor `BRL / USD`, Fábrica de Conteúdo com paginação (`15/página`), Drawer de Meu Trabalho com resumo legível de aprovações e modais padronizados em `ModalShell`.
- **Versionamento**: SemVer avançado para `v2.6.0` preservando as tags históricas `v2.5.2` e `v2.5.3` intactas.

## [2.5.3 — FECHAMENTO ONDA 0] — 2026-12-04

### Validação Final, Alinhamento de Suítes E2E CDP (Fases 22–28) & Liberação Onda 1
- Alinhadas as assertions das suítes `phase22_cdp_ux_e2e.py`, `phase24_cdp_e2e.py`, `phase25_cdp_e2e.py`, `phase27_cdp_e2e.py` e `phase28_cdp_e2e.py` ao contrato atual em `pt-BR`, hierarquia WCAG `h1 -> h2`, carregamento assíncrono `next/dynamic` e presença do banner de rotação P0 sem redução de critérios nem exclusão de verificações.
- Adicionado exit code estrito em `phase22_cdp_ux_e2e.py`.
- Versão incrementada de `v2.5.2` para `v2.5.3` preservando a tag histórica `v2.5.2` intacta.

## [2.5.2 — ONDA 0] — 2026-12-04

### Segurança P0, Confiabilidade Single Source of Truth de KPIs, Acessibilidade WCAG 2.2 AA & Fundação UX/UI
- **Segurança P0 de Autenticação & Revogação de Sessões (`UnionGrowthOSPortal.tsx`, `config.py`, `security.py`, `routes.py`, `seed_service.py`)**:
  - Removidos integralmente e-mail/senha padrão hardcoded, bloco `"Credenciais Executivas Padrão"` e botão `"Preencher automaticamente"` do frontend público e o default `ADMIN_INITIAL_PASSWORD` em `config.py`.
  - Substituída verificação plaintext por digests SHA-256 em `security.py` (`_INVALIDATED_PASSWORD_SHA256`), adicionada revogação imediata de sessões via `token_version` (`tv` claim no JWT) em `POST /api/v1/auth/change-password` e novo endpoint `POST /api/v1/auth/logout-all`, além de painel **Segurança da Conta** em Configurações e modal de atualização de senha.
  - Hardening de sanitização XSS (`sanitize_text` sem double-encoding `&amp;amp;`) e função `decode_legacy_html_entities` / `decodeLegacyHtml`.
- **Fonte Única da Verdade para KPIs & Integrações (`orchestrator.py`, `phase14_automation_factory.py`, `phase17_commercial_engine.py`, `phase23_growth_platform.py`, `phase25_product_engine.py`, `integrations_and_social_engine.py`, `plans_and_audit.py`)**:
  - Alinhados receita, custos reais (`real_total_costs`), ROI, win rate, leads reais, negociações abertas, `seo_audits_total`, `users_count` ativo por workspace (`plans/overview`), progresso unificado Onboarding/Ativação e plano diário dinâmico do AI CEO excluindo `TEST`/`SIMULATION`/`DEMO`.
  - Estado canônico único de integrações (`resolve_canonical_connector_state`: `CONNECTED`, `AUTHENTICATED`, `PARTIAL`, `ERROR`, `RATE_LIMITED`, `UNCONFIGURED`) separando conectores públicos sem chave (ex.: PageSpeed) das integrações autenticadas via OAuth/Token.
  - Eliminado vazamento de estado de formulários/dados ao trocar entre empresas (`T1 -> T5` via `clearTenantScopedState` + guarda `activeTenantId`).
- **Acessibilidade WCAG 2.2 AA, Responsividade & Performance Segura (`globals.css`, `DesignSystem.tsx`, `formatters.ts`, 19 componentes `.tsx`)**:
  - Tokens Light & Dark calibrados (`--ug-text-muted` >= `5.4:1` Dark / `7.7:1` Light, `--ug-skeleton`, `--ug-success-fg`, botões `emerald-700`, `:focus-visible`), hierarquia semântica `h1 -> h2 -> h3` sem saltos, `label/for` completos, formatação `pt-BR` (`formatters.ts`) e tradução de enums técnicos (`translateEnumLabel`).
  - Correção de sobreposição em `Fábrica de Conteúdo`, `MetricStrip` adaptativo máx. 4 colunas, Kanban responsivo sem quebra de valor, remoção de `<pre>{JSON.stringify}</pre>` brutos em telas executivas, paginação em `Meu Trabalho` (`25` itens iniciais), coordenação de overlays (`Ctrl+K` / `ug:close-overlays`) e `next/dynamic` code-splitting reduzindo bundle inicial de `/` de `~378 kB` (`page-*.js`) para `127.8 kB` (`142 kB` First Load JS).
- **Qualidade Verificada (`v2.5.2`)**: `npx tsc --noEmit` (`EXIT=0`), `npm run build` (`EXIT=0`), **`57/57` pytest** (`EXIT=0`), zero leaks de credenciais nem source maps em `frontend/out/`.

## [2.5.0 — FASE 28] — 2026-12-01

### Autonomia Operacional, Scorecard 31 Pilares (A..AE), Central de Pendências, IA Multi-Motor com Fallback Público e Conectores Gratuitos Reais
- **Scorecard 31 Pilares (`A..AE`), 7 Dimensões & Central Acionável de Pendências (`phase28_maturity_and_ops_engine.py`, `phase28_routes.py`, `AuditCenterWorkspace.tsx`, `PendencyResolutionRecord`)**:
  - `GET /api/v1/system/maturity` e `POST /api/v1/system/maturity/run` avaliando 31 pilares (`A. Maturidade técnica` .. `AE. Experiência de execução`) e 7 sub-scores separados sem inflar bloqueios externos para `100/100`; retrocompatibilidade integral das 25 categorias históricas preservada em `POST /api/v1/system/audit/run`.
  - `GET /api/v1/system/pendencies`, `POST /api/v1/system/pendencies/{key}/execute` e `POST /api/v1/system/pendencies/auto-resolve` com classificação estrita (`AUTOEXECUTAVEL`, `VALIDADO`, `DEPENDENTE_DE_CREDENCIAL`, `DEPENDENTE_DE_SERVICO_EXTERNO`, `DEPENDENTE_DE_DECISAO_DO_PROPRIETARIO`, `DEPENDENTE_DE_CUSTO`) e execução em 1 clique no painel.
- **Evolução Multi-Motor de IA & 12 Agentes (`ai_engines_hub.py`, `orchestrator.py`, `AIEnginesHubWorkspace.tsx`)**:
  - Adicionado `PollinationsPublicProvider` (`pollinations_free`, faixa `COMMUNITY_FREE_BEST_EFFORT`, `R$ 0,00`, timeout estrito, retry único, circuit breaker e guardrails anti-XSS `sanitize_llm_output`).
  - Ponte direta de `MultiProviderAIAdapter` no orquestrador para o `AIRouter` persistido com credenciais Fernet + telemetria em `GET /api/v1/ai/engines-telemetry`.
- **5 Conectores Gratuitos Reais, PageSpeed 429 Resiliente & Matriz Granular (`integrations_and_social_engine.py`, `IntegrationAuditEvent`, `ManagementAndIntegrationsWorkspace.tsx`)**:
  - Implementados `public_seo_crawler` (HTTP+SSL+robots+sitemap+OG+JSON-LD anti-SSRF), `rss_atom_feeds` (parser XML anti-XXE), `wordpress_rest` (`/wp-json/wp/v2/posts`), `custom_webhooks` (HMAC-SHA256) e `google_pagespeed_insights` (contingência automática transparente em `HTTP 429`).
  - Preservado contrato de 18 conectores em `GET /api/v1/integrations` e expostos `/integrations/free-connectors`, `/integrations/free-connectors/test`, `/integrations/matrix` (22 conectores únicos) e `/integrations/audit-logs`.
- **Automações Python Pausar/Retomar & Ciclo Autônomo 10 Etapas (`AIAutonomyAndOpsWorkspace.tsx`, `MarketingAutonomousCycleRecord`)**:
  - `PATCH /api/v1/automations/{rule_id}/toggle` sincronizado com `APScheduler` e `POST /api/v1/marketing/autonomous-cycle` orquestrando 10 etapas idempotentes com trilha auditável e modo `DISTRIBUICAO_ASSISTIDA_SEM_OAUTH`.
- **Correção S08 (PDF Latência Zero) & Hardening CI/CD (`CommercialRevenueWorkspace.tsx`, `scripts/ci_deploy_and_verify.py`, `scripts/ci_rollback_verify.py`, `.github/workflows/ci-cd.yml`)**:
  - Cache em memória / prefetch assíncrono do HTML de propostas permitindo abertura síncrona `<5ms` via `Blob` no clique de `PDF`.
  - CI/CD endurecido com paridade SemVer automática, dual-URL check e suporte a rollback manual (`workflow_dispatch`).
- **Migração PostgreSQL & Validação Final (`92e336eb`)**:
  - Coluna `agent_execution_logs.processing_type` ampliada permanentemente no PostgreSQL para `VARCHAR(120)` de forma idempotente e não-destrutiva (comprovada com payload de `58` chars e preservação integral dos dados nos `5` tenants).
  - **Qualidade Verificada (`v2.5.0`)**: `npx tsc --noEmit` (`EXIT=0`), `npm run build` (`EXIT=0`, `86.5 kB` `/` | First Load `192 kB`), **`55/55` pytest** (`EXIT=0`, `156.48s`), `phase28_cdp_e2e.py` (`EXIT=0`, `11/11` checks), mais regressões `phase22` (`13/13`), `phase23` (`20/20`), `phase24` (`3/3`), `phase25` (`8/8`) e `phase26` (`11/11`) com `EXIT=0`, e `phase27` (`10/12`, `EXIT=1` apenas pelas 2 asserções legadas `v2.4.0` e aba inicial antiga).

## [2.4.0 — FASE 27] — 2026-11-27

### Versionamento SemVer Oficial, Auditoria 25 Categorias, Centro de Crescimento Persistente & Entitlement Enforcement Real
- **Sistema Oficial de Versionamento SemVer (`release_manifest.json`, `versioning_engine.py`, Git tag `v2.4.0`)**:
  - Remoção da versão estática `1.0.0` em `config.py`; exposição dinâmica de `version: 2.4.0`, `semver`, `git_tag: v2.4.0`, `environment: production`, `release_channel: STABLE`, `git_commit` (`SOURCE_COMMIT`), saúde PostgreSQL e jobs APScheduler em `/health`, `/ready`, `GET /api/v1/system/version` e `GET /api/v1/system/releases`, sincronizado em `release_records` no PostgreSQL.
  - Badge discreta e clicável `#ug-version-badge-btn` (`v2.4.0 • PRODUCTION | STABLE • f4b24d4a`) no header desktop/tablet (`sm:inline-flex`) e no rodapé da barra lateral mobile, abrindo o **`ReleaseHistoryDrawer.tsx`** com timeline completa `v1.0.0` → `v2.4.0`.
- **Central Persistente de Auditoria Completa (`phase27_routes.py`, `phase27_audit_and_growth_engine.py`, `AuditCenterWorkspace.tsx`)**:
  - `POST /api/v1/system/audit/run` e `GET /api/v1/system/audit/history` persistindo snapshots históricos em `system_audit_snapshots`.
  - Avaliação ponderada honesta das **25 categorias obrigatórias** (score observado em produção: **`86.9/100` — `PRODUCTION_READY`**, com **`19`** bloqueios/pendências externas listados sem inflar artificialmente para `100/100`) + **Matriz de Rastreabilidade** (`REAL`, `REAL_PARTIAL`, `SANDBOX`, `BLOCKED`).
  - Exposição na interface do botão **"Testar Restauração Isolada"** (`POST /api/v1/system/backup/test-restore`) em `AuditCenterWorkspace.tsx` e `ManagementAndIntegrationsWorkspace.tsx` validando integridade SHA-256 + `sqlite:///:memory:` (`145` registros em `31` tabelas verificados em produção) sem tocar nos dados ativos.
- **Growth Execution Center Persistido no PostgreSQL (`growth_plans`, `growth_plan_steps`, `GrowthExecutionCenter.tsx`)**:
  - `GET /api/v1/growth-os/growth-plan/current` e `PATCH /api/v1/growth-os/growth-plan/steps/{step_id}` com comandos `EXECUTE`, `COMPLETE`, `CANCEL` e `REPLAN`, exibindo `priority_score`, `owner_label`, `due_date`, `dependencies`, `success_metric`, `evidence` e `next_action`.
- **Entitlements Reais no Backend, Tier Switching, AI Benchmark & Presets Python (`plans_and_audit.py`, `routes.py`, `AIEnginesHubWorkspace.tsx`, `AIAutonomyAndOpsWorkspace.tsx`)**:
  - `enforce_tenant_entitlement` aplicado diretamente em `POST /api/v1/tenants` e `POST /api/v1/crm/leads` (HTTP `402` quando quota excedida no plano ativo) + `POST /api/v1/plans/change-tier` (`charge_enabled: false`).
  - `GET /api/v1/ai/benchmark` medindo latência, modo real (`4/12 HYBRID`, `8/12 DETERMINISTIC`, `0 SIMULATED`) e conformidade `FREE_ONLY` (`R$ 0,00`), mais 3 **Templates Visuais em 1 Clique** com fluxo linear na área de Automações 24/7 (`0% n8n`).
  - `DesignSystem.tsx` DS 5.0 enriquecido com metadados `updatedAt`, `statusLabel` e tooltip `calculationMethod` no `MetricStrip`, além de `busy_timeout=30000` + WAL no SQLite de fallback/testes e filtro temporal seguro em `recover_missed_runs`.
- **Qualidade, CI/CD & Cloud**: `54/54` pytest (`72.93s`), `npx tsc --noEmit` + `next build` (`83.7 kB` `/` | First Load `189 kB`), GitHub Actions CI `46068240519` (`success`), deploy Coolify `wvpqqwdpdftf2ar2tiwwctlw` (`finished`), ambas URLs HTTP `200`, `phase27_cdp_e2e.py` .. `phase23_cdp_e2e.py` `100%` aprovadas e `phase22_cdp_ux_e2e.py` com `12/13` cenários aprovados (`S08` timeout de captura).

## [2.3.0 — FASE 26] — 2026-11-27

### Transformação Modular, Centro de Crescimento (0–90d), Matriz de IA, Revenue Engine & DS 4.0
- **Decomposição do Monólito Frontend (`UnionGrowthOSPortal.tsx` `4.039` → `1.741` linhas, `-56.9%`)**: extração completa das visões legadas para `GrowthExecutionCenter.tsx`, `AIAutonomyAndOpsWorkspace.tsx`, `MarketingAndSEOWorkspace.tsx`, `ManagementAndIntegrationsWorkspace.tsx` e `CustomerSuccessWorkspace`, com Login e Modal Assistido migrados para tokens Light/Dark DS 4.0.
- **Bootstrap Executivo & Centro de Crescimento (`phase26_routes.py`, `phase26_growth_os_engine.py`)**:
  - `GET /api/v1/growth-os/bootstrap`: consolida Onda 1 da Home de 5 requests para 1 chamada.
  - `POST /api/v1/growth-os/growth-plan` + `/execute-step`: organiza objetivos do negócio em ações `TODAY`, `NEXT_7_DAYS`, `NEXT_30_DAYS` e `NEXT_90_DAYS` com `ESTIMATED` explícito e trava honesta para `CONNECT_OAUTH`.
- **Matriz Transparente de IA & Uso Persistido (`orchestrator.py`, `GET /api/v1/agents/matrix`)**: `AIUsageTracker` agora consulta `AgentExecutionLog` e `AIEngineExecutionRecord` no PostgreSQL; interface exibe badges reais `HYBRID` (`4/12`) e `DETERMINISTIC` (`8/12`) com `0` agentes simulados.
- **Revenue Engine, SEO Priorizado & Billing Readiness (`CommercialRevenueWorkspace.tsx`, `seo_and_market_engine.py`, `AIEnginesHubWorkspace.tsx`)**:
  - `POST /api/v1/crm/deals/{deal_id}/move-stage` (`ESTIMATED`) e `/crm/leads/{lead_id}/smart-followup` (trava LGPD `opt_out` + modo manual seguro de cópia).
  - Sinais SEO enriquecidos (`h1_count`, `internal_links_count`, `external_links_count`, `images_missing_alt_count`) + `prioritized_recommendations`.
  - `GET /api/v1/plans/entitlements` com `billing_readiness.charge_enabled = false` e botões `OAuth 2.0` / `Desconectar` em Integrações.
- **Qualidade, CI/CD & Cloud**: `scripts/ci_deploy_and_verify.py` endurecido com 8 tentativas durante swap no Traefik/Coolify, GitHub Actions run `46054595810` `success`, `53/53` pytest (`84.06s`) e `5/5` suítes Chrome CDP (`phase26`..`phase22`) aprovadas em produção sem erros de console/rede e `0px` overflow em `8` viewports.

## [2.2.0 — FASE 25] — 2026-11-27

### Auditoria Global, Inteligência Competitiva (32 Plataformas), PLG, Revenue Intelligence & Resiliência Cloud
- **Estrutura PLG & Medidores de Consumo Reais (`plans_and_audit.py`, `GET /api/v1/plans/overview`)**: Inclusão do tier **`FREE` (Ativação PLG)** ao lado de `STARTER`, `PRO`, `BUSINESS` e `ENTERPRISE` com preços referenciais auditados e medidores em tempo real por tenant (`empresas`, `usuários`, `leads`, `automações`, `ações IA`), mantendo **`billing_status: PLG_STRUCTURE_SIMULATION_ONLY_NO_LIVE_BILLING`** e zero cobrança automática ativa.
- **CRM Revenue Intelligence & Ativação TTFV (`phase25_product_engine.py`)**:
  - `GET /api/v1/growth-os/revenue-intelligence` & `POST /api/v1/crm/leads/{lead_id}/quick-followup`: detecção de leads quentes sem contato (`score >= 65`), negociações estagnadas (`>= 5 dias` ou sem atividade CRM) e agendamento de follow-up em 1 clique com bloqueio LGPD (`opt_out`).
  - `GET /api/v1/growth-os/activation-retention`: checklist de 6 marcos reais de Time-to-First-Value + `daily_return_triggers` exibido discretamente em `HomeWorkspace.tsx` até `first_value_achieved`.
- **SEO Técnico Ao Vivo (`seo_and_market_engine.py`)**: Extração HTTP pública real de `canonical_url`, `has_viewport`, tags OpenGraph (`og_title`/`og_description`/`og_image`) e `body_word_count` sem custo adicional, além de disclaimer transparente de Google Search Console.
- **Decomposição Modular & DS 3.0 (`CommercialRevenueWorkspace.tsx`, `AIEnginesHubWorkspace.tsx`, `UnionGrowthOSPortal.tsx`, `AITeamAndGovernanceView.tsx`)**: Extração de ~1.500 linhas do monólito principal para módulos DS 3.0 Obsidian/Alabaster (Leads & CRM, Pipeline Kanban, Multinegócio com funil de 17 etapas colapsável, Concorrentes, AI Engine Hub sem abas numeradas e painel `PlansAndUsagePanel`), correção do aviso enganoso de chave IA ausente e hidratação **Wave 1 + Wave 2** com trava `loadSeqRef`.
- **Infraestrutura, CI/CD & Validação E2E Total**: Adicionado `--timeout-keep-alive 75 --proxy-headers` no `Dockerfile` (zerando `502` no swap Traefik/Uvicorn), correção de scanner regex no `.github/workflows/ci-cd.yml`, tolerância a swap no `scripts/ci_deploy_and_verify.py` (GitHub Actions run `46043812259` `success`), **`52/52` testes `pytest`** aprovados e **4 suítes Chrome CDP ao vivo** (`phase25_cdp_e2e.py`, `phase24_cdp_e2e.py`, `phase23_cdp_e2e.py`, `phase22_cdp_ux_e2e.py`) 100% verdes em produção, com 21 relatórios independentes e Scorecard.

## [2.1.0 — FASE 24] — 2026-11-27

### Reconstrução Radical de UX/UI & Design System 3.0
- **Design System 3.0 (`globals.css`, `DesignSystem.tsx`)**: Nova identidade visual Obsidian Dark (`#09090b`, `#0c0c0f`, `#111115`) & Crisp Alabaster Light (`#fafafa`, `#ffffff`, `#f4f4f5`) com contornos hairline (`divide-y` / `divide-x`), `.tabular-nums`, `MetricStrip`, `FilterTabBar` underline, `OriginBadge` sem quebra (`whitespace-nowrap shrink-0`) e `Drawer` acessível (`Escape`, `aria-modal`).
- **Workspace Executivo Único (`HomeWorkspace.tsx`, `GrowthCommandCenter.tsx`)**: Eliminação do duplo dashboard empilhado na rota `overview`, unificando saudação, checklist discreto de 6 etapas, **ASK UNION Spotlight Strip**, faixa de métricas reais, `Prioridades de hoje`, `AI CEO Briefing`, `Oportunidades` e `BusinessHealthAndScoreDrawer` sob demanda (`12` dimensões + fórmula auditável do Growth Score).
- **Fim da Muralha de Instruções (`AreaContextGuide.tsx`) & Navegação Minimalista (`page.tsx`, `ResourceCenterAndHelp.tsx`)**: Remoção das 5 caixas permanentes do topo de todas as telas (agora acessíveis sob demanda via `Como funciona esta área`), Sidebar enxuta com Favoritos/Recentes discretos, **Meu Trabalho (`MyWorkHub.tsx`)** em lista de triagem estilo Linear e diretório **Todos os recursos** agrupado por categoria sem grade de 27 caixas.
- **Modo Simples em Linguagem Natural (`plainLanguage.ts`)**: Tradução automática de termos técnicos (*Webhook*, *Rate limit*, *Provider*, *Trigger*, *Dry-Run*) no **Modo Simples**, preservando controles técnicos no **Modo Avançado**.
- **Performance, Telemetria & Qualidade Validada em Produção**: Bundle reduzido na rota `/` de `74.2 kB` (First Load `180 kB`) para **`71.3 kB` (First Load `177 kB`)**, exposição de `aria-busy`/`data-loading` no botão `Atualizar Dados`, **`51/51` testes `pytest`**, suíte Chrome CDP **Fase 24 (`3` perfis + `7` viewports `0px` overflow + `61` botões sem falhas)**, **Fase 23 (`20/20` jornadas)** e **Fase 22 (`S01..S15` incluindo `S08`)** todas 100% aprovadas em produção.

## [2.0.0 — FASE 23] — 2026-11-26

### Adicionado & Evoluído
- **FASE 23 (World-Class AI Growth Platform, UX Revolution 2.0 & Competitive Intelligence)**:
  - **Inteligência Competitiva (15 Plataformas)**: Análise comparativa documentada de HubSpot, GoHighLevel, Jasper, Salesforce Agentforce, Adobe GenStudio, Semrush, Mailchimp, Canva, Notion, Intercom, Metricool, Stripe, Amplitude, Linear e Make.
  - **AI Growth Command Center (`GrowthCommandCenter.tsx`)**: Painel executivo consolidando **Business Health em 12 dimensões** (`REAL`/`ESTIMATIVA`/`NAO_DISPONIVEL`), **Growth Score Documentado (0–100)** com metodologia auditável, **AI CEO Briefing (Hoje & Semana)**, **Opportunity Radar** e **Executive Action Center**.
  - **ASK UNION (Copiloto Contextual)**: Interpretação de objetivos em português natural conectados ao estado real do tenant para montar planos estruturados e ações rastreáveis (`AskUnionActionLog`).
  - **Modo Simples vs. Modo Avançado Persistente e Real**: Seletor `#ug-ui-mode-toggle` persistido em banco (`tenants.ui_mode`) e `localStorage`, ocultando realmente sub-abas técnicas (`advancedOnly`) no Modo Simples com atalho `+ N Avançado` (`#ug-reveal-advanced-subtabs`), além de simplificação visual em Automações 24/7 e layout responsivo validado de `1920x1080` a `360x800`.
  - **Onboarding Inteligente Progressivo (6 Etapas)**: Fluxo recuperável e reiniciável em banco (`onboarding_step`, `onboarding_state_json`).
  - **Brand Intelligence Center**: Central visual/verbal única (`brand_voice`, `brand_fonts`, `brand_differentials`, `brand_allowed_terms`, `brand_forbidden_terms`, `brand_examples`), versionamento (`brand_versions`) e detector automático de inconsistências.
  - **12 Especialistas de IA (`AGENT_12_DATA_ANALYST`) & Resiliência**: Adição oficial do `AI Data Analyst`, cache TTL (`180s`) + circuit breaker (`90s`, resetável ao salvar credencial e avaliado após validações estáticas) no `AIRouter` preservando `FREE_ONLY`, cache de status Ollama e alargamento PostgreSQL de `AgentExecutionLog.provider_used` para `VARCHAR(180)`.
  - **Automation Builder Conversacional Nativo Python**: Construção e simulação dry-run em linguagem natural convertendo pedidos em `AutomationRule` Python/`APScheduler` (0% dependência de `n8n`).
  - **Analytics & Attribution Hub**: Funil de 6 etapas e atribuição First-Touch real em CRM/Financeiro, com estado transparente `NAO_DISPONIVEL` para analytics externos sem OAuth.
  - **Hardening SSRF, RBAC, CI/CD v7 & Qualidade**: Proteção anti-SSRF (`validate_public_http_url` / `safe_public_http_get`), alinhamento RBAC (`manager` em mutações Fase 23), pipeline `actions/checkout@v7` + `setup-python@v7` + `setup-node@v7` (Node 22), **`51/51` testes `pytest`** (`test_01..test_50`), e suíte E2E Chrome CDP em produção (**`20/20` jornadas** + regressão `S01..S15` + `6` viewports sem overflow).

## [1.0.0] — 2026-11-10

### Adicionado
- **FASE 1 (Auditoria)**: Mapeamento completo do ambiente local e infraestrutura Cloud Coolify/Traefik.
- **FASE 2 & 3 (Arquitetura & Fundação)**: Backend FastAPI + SQLAlchemy (PostgreSQL + fallback SQLite), autenticação JWT + bcrypt, RBAC, isolamento Multi-Tenant e planos SaaS (`STARTER`, `PRO`, `BUSINESS`, `ENTERPRISE`).
- **FASE 4 (11 Agentes & Orquestrador)**: Implementação dos 11 agentes (`AI CEO`, `AI CMO`, `AI SEO Director`, `AI Social Media Director`, `AI Creative Studio`, `AI Copywriter`, `AI Growth Hacker`, `AI Sales Director`, `AI Competitive Intelligence`, `AI Finance & Performance`, `AI Customer Success`) e `CentralOrchestrator` com contratos tipados e prevenção de ciclos.
- **FASE 5 (Conteúdo & Criativos)**: Geração real de imagens PNG com `Pillow`, carrosséis, roteiros de vídeo, e-books, copies A/B e `SEO Content Factory`.
- **FASE 6 (Comercial & CRM)**: CRM completo com Leads, Empresas, Negociações, Atividades, Lead Scoring automático (0–100), validação LGPD e previsão comercial ponderada.
- **FASE 7 (Automações Nativas)**: `APScheduler` 100% em Python com as 12 regras de automação predefinidas, controle de concorrência, idempotência e retry com backoff exponencial.
- **FASE 8 (Integrações Oficiais)**: Catálogo de 16 integrações com guia de ativação, criptografia Fernet e testadores reais de conexão (SMTP, Meta Graph API, Mercado Pago, etc.).
- **FASE 9 (Segurança & Governança)**: Rate limiting, headers de segurança, sanitização anti-XSS, trava de alto impacto e backup completo JSON/SQLite.
- **FASE 10, 11 & 12 (Produção Cloud, Validação & Otimização)**: Painel Executivo Next.js 15 TypeScript Tailwind CSS com 20 seções, suíte `pytest` aprovada e deploy automatizado em nuvem com HTTPS no Coolify.
- **FASE 13 (Auditoria Real, Autonomia & Ativação Comercial)**:
  - Invalidação da senha inicial fraca padrão e rotação forçada (`must_change_password`).
  - Proteção contra força bruta em logins (8 falhas / 5 min) e CORS restrito a origens permitidas.
  - Sistema de IA Híbrido Real com motor Python determinístico, rastreamento honesto de origem (`response_origin`) e controle diário de tokens (`AIUsageTracker`).
  - Auditoria completa dos 11 agentes e matriz de capacidades (sem fingir LLM onde opera template ou regra determinística).
  - Pipeline de Operação de Marketing em 10 etapas integradas ponta a ponta (`POST /api/v1/marketing/full-operation-pipeline`).
  - Auditoria individual e categorização das 6 redes sociais (`GET /api/v1/social/platforms-audit`) e rotas OAuth 2.0 oficiais.
  - Auditoria técnica de SEO real integrada à API pública Google PageSpeed Insights v5, sitemap.xml e robots.txt dinâmicos.
  - Scheduler APScheduler 100% nativo em Python sincronizado no PostgreSQL (`scheduler_heartbeats`), idempotência comprovada e recuperação após reinício (`BOOT`/`CATCHUP`).
  - Assistente de Onboarding da Primeira Empresa (`POST /api/v1/onboarding/company`) sem inventar dados, gerando planos e diagnósticos a partir de informações informadas.
  - Painel de Autonomia por Agente e limites operacionais estritos (`PUT /api/v1/autonomy/limits`), garantindo aprovação humana obrigatória para ações financeiras.
  - Suíte de testes automatizados expandida para 25 testes aprovados (`25 passed`).

