# UNION GROWTH OS — Onda 2 (`v2.7.0`): Arquitetura UX, Navegação e Fluxos de Excelência

**Produto:** UNION GROWTH OS (`v2.7.0`)  
**Commit de referência:** `8f5c7c0e0f8197b22d89973941652bce349676ee`  
**Ambiente de produção:** [automacao.projetosunion.cloud](https://automacao.projetosunion.cloud) e [uniongrowth.72.62.13.62.sslip.io](https://uniongrowth.72.62.13.62.sslip.io)

---

## 1. Design System 2.0 & Conformidade WCAG 2.2 AA (`globals.css`, `plainLanguage.ts`, `DesignSystem.tsx`)

- **Especificidade segura no Modo Claro (`globals.css`)**:
  - Substituído o seletor amplo `html.light main .text-white` por `:where(main, header, aside, [role="dialog"]) .text-white:where(:not(.ug-contrast-lock):not([class*="bg-indigo-"]):not([class*="bg-emerald-"]):not([class*="bg-purple-"]):not([class*="bg-sky-"]):not([class*="bg-amber-7"]):not([class*="bg-red-"]))`, reduzindo especificidade para `(0, 2, 1)` e preservando texto `#ffffff` nos botões sólidos (`bg-indigo-600`, `bg-emerald-700`, etc.) e emblemas protegidos.
  - Adicionados utilitários estruturais `.ug-panel`, `.ug-panel-subtle` e `.ug-kbd` (teclas de atalho).
- **Contraste automático para emblemas de marca (`plainLanguage.ts` / `BrandAndOnboardingHub.tsx`)**:
  - Criada função `getContrastBadgeColors(hexColor)` com cálculo sRGB de luminância relativa e escurecimento progressivo quando necessário para garantir razão mínima >= `4,6:1` sobre cores customizadas do cliente (ex.: monograma `"UN"` sobre `#6366F1`: de `4,0:1` para **`5,8:1`** no audit real).
  - Aplicada `.ug-contrast-lock` nos logotipos `"UG"` de Login e Sidebar (`UnionGrowthOSPortal.tsx`), elevando o contraste no Tema Claro de `2,84:1` para **`6,29:1`**.
- **KPIs explicáveis e comparáveis (`DesignSystem.tsx`)**:
  - Adicionados `delta`, `deltaTone` (`"positive" | "negative" | "neutral"`) e ícone acessível `Info` (`title` + `aria-label` com metodologia de cálculo) ao `MetricStrip`.

---

## 2. Produtividade Executiva, Atalhos e Busca Global (`UnionGrowthOSPortal.tsx`, `CommandCenter.tsx`, `ResourceCenterAndHelp.tsx`)

- **Atalhos inspirados em Linear**:
  - `Ctrl+K` / `Cmd+K` ou `/` (fora de inputs): abre o `CommandCenter`.
  - `?`: abre a Central de Ajuda (`HelpCenterDrawer`) diretamente na aba **Atalhos**.
  - Sequência `g + tecla` (`1000 ms`): `g+i` (Início), `g+t` (Meu Trabalho), `g+l` (Leads & CRM), `g+p` (Pipeline Comercial), `g+m` (Campanhas), `g+s` (SEO & Artigos), `g+a` (Visão & Agentes de IA), `g+f` (Financeiro).
  - `Esc`: fecha painéis e caixas de diálogo.
- **Header executivo sem truncamento & Favorito em 1 clique**:
  - Título `#ug-header-view-title` exibe o nome conciso da sub-aba ativa, eliminando truncamento em notebooks `1366x768`.
  - Botão `#ug-header-pin-btn` (`★`) no topo permite fixar/desfixar a tela atual em **Favoritos** diretamente de qualquer módulo.
- **Busca Global ampliada (`CommandCenter.tsx`)**:
  - Indexa **Pipeline & Negociações (`deals`)**, **Plano Diário (`ceoDailyPlan.tasks`)** e **Alertas Operacionais (`systemAlerts`)**, com atalhos diretos para Financeiro e Automações.
  - Normalização de acentuação (`normalize("NFD")`) para buscas como `"Negociação"` retornarem correspondências com ou sem diacríticos.

---

## 3. Otimização de Fluxos e Cliques por Módulo

| Módulo / Arquivo | Melhoria Executiva Implementada | Redução de Cliques / Densidade |
|---|---|---|
| **Início (`HomeWorkspace.tsx`)** | Faixa de pulso operacional (`sm+`: Automações ativas, Integrações conectadas, IA pronta), deltas nos 4 KPIs, explicação de cálculo (`Info`) e barra rápida **Favoritos + Personalizar →**. Layout responsivo preservado no mobile `360x800` para manter `#ug-ask-union-input` na primeira dobra (`phase24`). | Visão completa de saúde e atalhos na 1ª tela em `0` cliques adicionais. |
| **CRM & Pipeline (`CommercialRevenueWorkspace.tsx`)** | Abas de filtro por estágio no CRM (`Todos`, `Novos`, `Qualificação`, `Negociação`, `Prioritários`), botão **1-clique `"Criar Negociação →"`** na linha do lead, cards Kanban com indicação explícita de próxima ação + botão **1-clique `"Avançar: ... →"`** (mantendo `<select>` para saltos arbitrários) e trava `busy` anti-duplo envio. | Lead → Negociação: `4–5` passos -> **`1` clique**. Avanço Kanban: `3` cliques -> **`1` clique**. |
| **SEO & Social (`MarketingAndSEOWorkspace.tsx`)** | SEO organizado em 3 abas (*Diagnóstico & Prioridades*, *Palavras-chave & Clusters*, *Artigos SEO*), destaque das recomendações prioritárias da última auditoria e paginação (`10/pág.`). Calendário Social com abas de status (*Todas*, *Rascunhos*, *Aguardando Aprovação*, *Agendadas*, *Publicadas*), alternância **Cards / Lista Tabela** e paginação (`12/pág.`). Criativos (`12/pág.`) e Growth Lab (`10/pág.`) paginados com travas `busy`. | Calendário reduzido de `101` cartões simultâneos para `13` (`12` da página + barra superior). |
| **Financeiro, Relatórios & Integrações (`ManagementAndIntegrationsWorkspace.tsx`, `ConversationalAutomationAndAnalytics.tsx`)** | Financeiro ganhou filtro de período (*Todo período*, *Mês atual*, *Últimos 30 dias*), explicação de fórmulas ROI/ROAS/CAC e trava `finBusy`. `AnalyticsAttributionPanel` migrado para contêineres planos (`maxNest: 0`). Botão de exportação JSON em Relatórios recebeu `aria-label` completo (`unlabeled: 0`). Integrações agrupadas em 4 categorias funcionais (*Redes Sociais & Conteúdo*, *Anúncios & Performance*, *Analytics & SEO*, *CRM, Cobrança & Webhooks*) com contagem por grupo e tradução na Matriz Real. | Eliminação de `4` cartões aninhados e `1` botão sem rótulo em Relatórios; triagem visual imediata de 18 conectores. |
| **IA & Meu Trabalho (`AITeamAndGovernanceView.tsx`, `MyWorkHub.tsx`)** | Painel introdutório explícito comparando **Recomendações & Rascunhos (sem efeito externo automático)** vs **Ações Executadas (Nível de Autonomia)**; emblemas individuais dos 12 agentes traduzidos no Modo Simples (`IA + Regras`, `Automático (Regras)`) com rótulo auditado na barra de classificação; `MyWorkHub` traduz identificadores de agentes via `translateAgentLabel()`. | Zero vazamento de `FREE_ONLY` ou jargão cru nos cards de agentes no Modo Simples. |
