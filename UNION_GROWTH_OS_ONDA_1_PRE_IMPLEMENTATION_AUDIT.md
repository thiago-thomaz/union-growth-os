# UNION GROWTH OS — Auditoria Pré-Implementação da Onda 1

**Versão de Referência:** `v2.5.3` (`cb0d6355c96836f2b7d8360e91c0bd7011f9a389`)  
**Alvo da Onda 1:** `v2.6.0` (*Reconstrução Visual Completa, UX/UI Executiva e Experiência Premium*)  
**Produção Auditada:** `https://automacao.projetosunion.cloud` (alternativa: `https://uniongrowth.72.62.13.62.sslip.io`)  
**Baseline Infraestrutura & Backup:** Backup PostgreSQL pré-alteração `backup_tenant_1_20261205_000116_758229.json` (`1.449.416` bytes, `652` registros em `38` tabelas, SHA-256 `8504c759c5cac33566d349dd2fdfd0e1fe79f6bdfe2a94a18de68da23ce108e0`, HTTP `201`), Bundle inicial `page-6f4a6e75043d8e5c.js` (`130.892` bytes / `36.7 kB` rota / `142 kB` First Load JS).

---

## 1. Linha de Base de Infraestrutura (Coolify / VPS)

Estado real verificado via Coolify antes de qualquer modificação da Onda 1 (`1` servidor, `2` projetos, `11` aplicações, `1` banco PostgreSQL, `1` serviço):

- **UNION GROWTH OS** (`swpy83sa5wshb558fadlrzwc`): `running:healthy` • `v2.5.3` (`cb0d6355`).
- **PostgreSQL 16** (`thkpm0vkt5f4rj8znd3e2abi` — `union-growth-os-db`): `running:healthy` • APScheduler com `128` jobs ativos.
- **Arena Play** (`dinqcdvkvrasqwlj4sdu50i2` — `arena.projetosunion.cloud`) e demais `9` aplicações da VPS: preservadas integralmente sem qualquer leitura, escrita ou alteração de ambiente.

---

## 2. Diagnóstico Real da Interface Atual (`v2.5.3`) via Chrome CDP & Inventário de Código

A auditoria real executada em produção (`wave1_pre_shots/` + telemetria DOM nas resoluções `1920x1080`, `1366x768`, `1280x800`, `768x1024`, `390x844` e `360x800`, em Modo Escuro e Modo Claro) e a varredura dos **22 arquivos frontend (`13.131` linhas)** comprovaram:

### 2.1 Telemetria Quantitativa Observada em `v2.5.3` (`1366x768` + 6 Viewports)

| Tela / Viewport | `overflowX` | `h1Count` | `headingSkips` | `microTextCount (<12px)` | `smallTargets (<34px)` | `rawEnums` | `headerControls` | `largeSvgs (Gráficos)` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Login (`1366x768`)** | `false` | `1` | `0` | `0` | `0` | `0` | `0` | `0` |
| **Início Dark (`1366x768`)** | `false` | `1` | `0` | `1` | `15` | `0` | `7` | **`0`** |
| **Início Light (`1366x768`)** | `false` | `1` | `0` | `1` | `15` | `0` | `7` | **`0`** |
| **Meu Trabalho (`1366x768`)** | `false` | `1` | `0` | `1` | `8` | `0` | `11` | **`0`** |
| **CRM & Leads (`1366x768`)** | `false` | `1` | `0` | **`13`** | `16` | `0` | `13` | **`0`** |
| **Pipeline Kanban (`1366x768`)** | `false` | `1` | `0` | **`4`** | `8` | `0` | `13` | **`0`** |
| **Fábrica de Conteúdo (`1366x768`)** | `false` | `1` | `0` | `1` | **`65`** | `0` | `15` | **`0`** |
| **SEO (`1366x768`)** | `false` | `1` | `0` | `1` | `8` | **`45`** | `15` | **`0`** |
| **AI Engines Hub (`1366x768`)** | `false` | `1` | `0` | `1` | `10` | `0`* | `14` | **`0`** |
| **Automações 24/7 (`1366x768`)** | `false` | `1` | `0` | **`68`** | **`72`** | `0` | `14` | **`0`** |
| **Financeiro (`1366x768`)** | `false` | `1` | `0` | `1` | `8` | `0` | `13` | **`0`** |
| **Relatórios (`1366x768`)** | `false` | `1` | `0` | `1` | `8` | `0` | `13` | **`0`** |
| **Integrações (`1366x768`)** | `false` | `1` | `0` | `1` | **`44`** | `0` | `13` | **`0`** |
| **Auditoria 31 Pilares (`1366x768`)** | `false` | `1` | `0` | **`29`** | `8` | `0` | `13` | **`0`** |

*\*Em `AI Engines Hub` há exposição visual de `FREE_ONLY` e `PENDING_API_KEY` capturada nas inspeções visuais de tela.*

### 2.2 Problemas Visuais e de UX Diagnosticados nas Capturas Reais

1. **Grid de KPIs com célula órfã na Home (`01_home_dark_1366.png` / `01b_home_light_1366.png`):** `summaryMetrics` possui **5 cartões** numa grade de **4 colunas**, deixando o 5º item (*"Pendências"*) sozinho ocupando uma linha inteira larga e visualmente vazia.
2. **Ausência total de visualização de dados (gráficos executivos):** Em todas as `14` telas auditadas (`largeSvgs = 0`), não há nenhum gráfico SVG limpo de funil comercial, receita vs. despesas, saúde de pilares ou performance por canal. Toda decisão executiva fica restrita a texto e listas densas.
3. **Header congestionado e truncamento de título (`vp_home_768x1024.png`, `04_pipeline_dark_1366.png`):** O cabeçalho concentra múltiplos botões concorrentes e trunca nomes de tela já em `1366px` (`"Pipeline de Ven..."`, `"Serviços de..."`) e em `768px` (`"Início — Workspac..."`), somado à barra dupla com `"Como funciona esta área • 0 conectada(s)"` em todas as áreas com submenus.
4. **Kanban espremido (`04_pipeline_dark_1366.png`):** O grid fixo de 6 colunas comprime cada estágio do pipeline em ~`170px`, tornando leitura de valores, probabilidade e títulos verticalmente fragmentada.
5. **Financeiro misturando registros QA no extrato padrão (`09_finance_dark_1366.png`):** Embora os KPIs já filtrem `TEST` corretamente, o extrato *Razão de Lançamentos Financeiros* exibe registros `"Homologação Sandbox • Teste QA"` no topo sem filtro padrão *"Somente Reais"*.
6. **93 ocorrências de microtipografia (`text-[8..11px]`) no código:** Concentradas em `BrandAndOnboardingHub` (`22`), `AITeamAndGovernanceView` (`20`), `CommercialRevenueWorkspace` (`20`), `MarketingAndSEOWorkspace` (`10`), `AIAutonomyAndOpsWorkspace` (`5`), `AuditCenterWorkspace` (`5`), `GrowthExecutionCenter` (`5`), `AIEnginesHubWorkspace` (`2`), `GrowthCommandCenter` (`2`), `ConversationalAutomationAndAnalytics` (`1`) e `UnionGrowthOSPortal` (`1` no badge do sino).
7. **Riscos residuais de Light Mode (`white/[...]` e `text-*-300/400`):** Concentrados em `BrandAndOnboardingHub` (`10 white/[...]`, `8 text-*-400`), `AITeamAndGovernanceView` (`6 white/[...]`, `11 text-*-300/400`), `AuditCenterWorkspace` (`4 white/[...]`, `7 text-*-400`), `AIAutonomyAndOpsWorkspace` (`4 white/[...]`, `5 text-*-300/400`), `CommercialRevenueWorkspace` (`4 white/[...]`, `6 text-*-300/400`), `CommandCenter` (`7 text-*-400`), `GrowthExecutionCenter` e `GrowthCommandCenter`.
8. **Tokens técnicos crus em inglês expostos ao usuário de negócios:** `seo` (`45` ocorrências `LOW/MEDIUM/HIGH`), `FREE_ONLY`, `PENDING_API_KEY`, `PRODUCTION`, `STABLE`, `OPERATIONAL`, `HEALTHY`, `IN_PROGRESS`, `REVENUE/EXPENSE/AD_SPEND`, `STORYBOARD_ONLY/PROMPT_ONLY/SCRIPT_ONLY`, `STARTER/PRO/BUSINESS/ENTERPRISE`, além de badges de IA exibindo `"AGENT_01_CEO"` sem tradução contextual amigável fora da camada técnica auditada.
9. **Primitivas faltantes no `DesignSystem.tsx` e modais customizados fora do padrão:** Faltam `PageHeaderShell`, `SectionCard`, `ProgressBar`, `Modal` unificado, `PaginationControls`, e componentes reutilizáveis de gráficos (`ExecutiveBarChart`, `ExecutiveFunnelChart`, `ExecutiveDonutChart`, `MaturityScoreBars`). Os modais de alteração de senha e pacote assistido em `UnionGrowthOSPortal.tsx` e `CommandCenter.tsx` não compartilham uma base centralizada.
10. **Strings de versão hardcoded (`2.5.3` / `2.5.2`)**: Em `UnionGrowthOSPortal.tsx`, `ReleaseHistoryDrawer.tsx` e `AIAutonomyAndOpsWorkspace.tsx`.

---

## 3. Matriz de Decisão por Componente (Reutilizar, Evoluir ou Reconstruir)

| Arquivo | Ação Onda 1 | Estratégia |
|---|---|---|
| `frontend/src/app/globals.css` | **Reconstruir Tokens & Superfícies** | Elevar direção **`Executive Intelligence`** em Obsidian Graphite Dark e Crisp Alabaster Light, elevação sutil, sombras calibradas em Light, scrollbar discreto, tabelas e cards premium, WCAG 2.2 AA e `prefers-reduced-motion`. |
| `frontend/src/components/DesignSystem.tsx` | **Expandir e Padronizar** | Manter contratos (`OriginBadge`, `StatusPill`, `MetricStrip`, `FilterTabBar`, `Drawer`, `EmptyState`, `SkeletonCard`, `ToastBanner`) + corrigir `NAO_DISPONIVEL` no `OriginBadge` + adicionar `PageHeaderShell`, `SectionCard`, `ProgressBar`, `ModalShell`, `PaginationBar` + **suíte SVG de gráficos executivos leves** (`ExecutiveBarChart`, `ExecutiveFunnelChart`, `ExecutiveDonutChart`, `ScoreProgressList`). |
| `frontend/src/lib/plainLanguage.ts` | **Expandir Dicionário** | Completar `ENUM_LABELS_PT` com todos os enums operacionais/comerciais/financeiros/SEO mantendo compatibilidade com contratos técnicos auditados nas Fases 26 e 28. |
| `frontend/src/components/UnionGrowthOSPortal.tsx` | **Reconstruir Shell Global** | Sidebar racional com grupos claros, collapse suave no desktop, drawer fluido no mobile, header executivo limpo sem truncamento precoce nem acúmulo visual no tablet/mobile, modais sobre `ModalShell`, P0 banner não-bloqueante preservado com visual refinado, fallback `2.6.0`. |
| `frontend/src/components/HomeWorkspace.tsx` | **Reconstruir Dashboard Executivo** | Saudação contextual + data atual em PT-BR + status do workspace; `MetricStrip` equilibrada em **4 KPIs** (zero linha órfã!); **Cockpit Visual com Gráficos Reais** (Funil Comercial + Receita vs. Custos/ROI + Distribuição de Oportunidades/Pilares); Prioridades, Briefing CEO e Atividades com hierarquia de leitura limpa. |
| `frontend/src/components/CommercialRevenueWorkspace.tsx` | **Modernizar + Kanban Horizontal + Gráfico** | Kanban fluido com trilha horizontal (`min-w-[272px]`), gráfico de funil comercial real, zerar `text-[11px]`/`white/[...]`/`-300/400`, filtros e paginação amigável nas listas, mantendo IDs de formulário CRM/Pipeline/Propostas. |
| `frontend/src/components/MarketingAndSEOWorkspace.tsx` | **Modernizar + Gráficos Marketing/SEO** | Zerar `text-[11px]`, traduzir severidades SEO e canais nos cartões de negócio (preservando metadados SEO `Canonical:`/`OpenGraph:` e contratos `#ug-cf-replace-drafts`), paginação em Fábrica/Calendário/SEO, gráfico visual de saúde SEO & canais. |
| `frontend/src/components/ManagementAndIntegrationsWorkspace.tsx` | **Modernizar + Gráficos Financeiros + Filtro Reais/QA** | Gráfico Financeiro Real vs. Custos/Meta + Distribuição por Origem; filtro padrão *"Somente Reais"* no Razão Financeiro com toggle *"Incluir Testes QA"*; zerar JSON cru visível em telas de negócio preservando botão de download; refinar Configurações, Segurança P0 e Planos. |
| `frontend/src/components/MyWorkHub.tsx` | **Refinar Inbox Executiva** | Sumário visual de carga de trabalho por prioridade/status, formatação limpa no Drawer sem expor JSON bruto no Modo Simples, microcopy humana. |
| `frontend/src/components/AIAutonomyAndOpsWorkspace.tsx` | **Modernizar Automações, CEO & Ops 24/7** | Zerar `text-[10px/11px]` (`68` na view!) e alvos `< 34px`, substituir `white/[...]` e `-300/400`, traduzir status (`OPERATIONAL`, `HEALTHY`, `MONTHLY`...) mantendo textos contratuais de Retry/Cron/APScheduler/Zero n8n. |
| `frontend/src/components/AIEnginesHubWorkspace.tsx` & `AITeamAndGovernanceView.tsx` | **Modernizar Hub Multimotor & Equipe IA** | Hierarquia mais clara entre barra de contexto e abas internas, barras `ProgressBar` unificadas, zerar `22` microtextos e classes `white/[...]`, traduzir `FREE_ONLY` / `PENDING_API_KEY` nos cartões mantendo tokens de auditoria onde exigidos pelas Fases 26 e 28. |
| `frontend/src/components/AuditCenterWorkspace.tsx`, `GrowthExecutionCenter.tsx`, `GrowthCommandCenter.tsx`, `BrandAndOnboardingHub.tsx`, `ConversationalAutomationAndAnalytics.tsx`, `CommandCenter.tsx`, `ReleaseHistoryDrawer.tsx`, `ResourceCenterAndHelp.tsx` | **Modernizar e Harmonizar 100%** | Zerar todos `text-[10px/11px]`, `white/[...]` e `-300/400`; usar `ProgressBar`, `ModalShell`, `ExecutiveFunnelChart`/`ExecutiveBarChart`, tradução completa e paginação onde necessário. |

---

## 4. Direção Visual & Blueprint da Onda 1 (`Executive Intelligence`)

- **Identidade:** `UNION GROWTH OS` — precisão executiva inspirada nos padrões de clareza de Linear, Stripe, Notion, Vercel e HubSpot, mantendo autenticidade e língua `pt-BR`.
- **Tokens Obsidian Graphite Dark:** Fundo `#090a0f`, Sidebar `#0d0f17`, Cards `#12141e` com borda `1px solid rgba(255,255,255,0.09)` e destaque sutil interno, Superfície elevada `#191c28`, Texto `#f8fafc` / `#cbd5e1` / `#94a3b8` (`>= 5.3:1`), Acento Índigo Corporativo `#6366f1` / `#818cf8`.
- **Tokens Crisp Alabaster Light:** Fundo `#f6f8fb`, Sidebar `#ffffff` / `#f8fafc`, Cards `#ffffff` com sombra sutil `0 1px 2px rgba(15,23,42,0.05), 0 4px 16px -4px rgba(15,23,42,0.04)` e borda `#e2e8f0`, Texto `#0f172a` / `#334155` / `#475569` (`>= 7:1`), Acento Índigo `#4f46e5`, Verde Executivo `#047857`.
- **Piso Tipográfico e Tátil:** Zero textos visíveis `< 12px` (`text-xs`); botões primários e utilitários com altura mínima `>= 36px` (Desktop) e área clicável confortável em Mobile (`360px`/`390px`).
- **Pendências Humanas Preservadas com Integridade:** Aviso e fluxo de rotação da `ADMIN_INITIAL_PASSWORD` em `Configurações → Segurança` e aviso claro caso `SMTP_HOST` esteja ausente permanecem intactos, não bloqueantes e transparentes.

---

## 5. Riscos Regressivos Mapeados & Mitigação

- **Seletores E2E Fases 22–28:** Preservar 100% dos IDs (`#ug-tenant-select`, `#ug-ui-mode-toggle`, `#ug-version-badge-btn`, `#ug-ask-union-input`, `#ug-cf-replace-drafts`, `#ug-conv-auto-input`, `#ug-lead-*`, `#ug-deal-*`, `#ug-prop-*`, `#ug-modal-*`, `#ug-sec-*`, `#ug-reveal-advanced-subtabs`), landmarks ARIA e tokens contratuais específicos validados nas Fases 25–28 (ex.: `Canonical:`, `OpenGraph:`, `OAuth 2.0`, `SHA-256`, `DETERMINISTIC`, `HYBRID`, `VALIDADO`, `DEPENDENTE_DE_CREDENCIAL`, `pollinations_free`).
- **Bundle & Static Export:** Manter `next.config` com `output: "export"`, `images: { unoptimized: true }`, componentes carregados sob demanda com `next/dynamic`, e compilar `frontend/out` localmente antes de commitar para a VPS.

---

**Pronto para iniciar Etapa 1 (`DesignSystem.tsx` + `globals.css` + `plainLanguage.ts` + `navigation.ts`).**
