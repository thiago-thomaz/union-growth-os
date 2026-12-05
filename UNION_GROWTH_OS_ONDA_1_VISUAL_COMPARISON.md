# UNION GROWTH OS — Comparação Visual & Telemetria (Antes `v2.5.3` vs. Depois `v2.6.0`)

**Evidências Pré-Onda 1 (`v2.5.3` / `cb0d635`):** `wave1_pre_shots/` & `wave1_pre_audit_report.json`  
**Evidências Pós-Onda 1 (`v2.6.0` / `16f2459`):** `wave1_post_shots/`, `wave0_cdp_report.json` & Fases 22–28  
**Ambiente Auditado:** `https://automacao.projetosunion.cloud` (Chrome Headless CDP `1920x1080`, `1440x900`, `1366x768`, `1280x800`, `768x1024`, `390x844`, `360x800`)

---

## 1. Evolução Quantitativa Observada em Produção (DOM Real)

| Indicador Auditado | Antes (`v2.5.3` Pré-Onda 1) | Depois (`v2.6.0` Pós-Onda 1) | Ganho Objetivo |
|---|---:|---:|---|
| **Microtipografia `< 12px` no DOM (`14` telas)** | `188` ocorrências (`CRM: 13`, `Pipeline: 4`, `Automações: 68`, `Auditoria: 29`, outros) | **`0`** em todas as `14` telas e `6` viewports | **100% eliminada** (`-188`) |
| **Microtextos no código-fonte (`text-[8..11px]`)** | `93` ocorrências em 11 arquivos | **`0`** em todos os `25` arquivos (`14.335` linhas) | **100% eliminado** (`-93`) |
| **Gráficos Executivos SVG (`largeSvgs` visíveis)** | `0` em todas as telas (`0` Home, `0` SEO, `0` Financeiro, `0` Auditoria) | **`Home (3)`, `SEO (5)`, `Financeiro (4)`, `Relatórios (2)`, `Auditoria (7)`** | Visualização real em todo cockpit |
| **Exposição de enums SEO crus (`LOW/MEDIUM/HIGH`)** | `45` ocorrências na tela de SEO | **`0`** (`Baixa / Média / Alta`) | **100% traduzido** |
| **Dump JSON `<pre>` visível em telas de negócio** | Presente em subfluxos e drawers | **`0`** em todas as `14` telas | Leitura executiva limpa |
| **Grade KPI na Home** | `5` cartões com célula órfã isolada em linha extra | **`4` cartões simétricos** (`Growth Score`, `R$ 48.500,00`, `Campanhas`, `Pendências`) | Equilíbrio visual e paridade real |
| **Largura do Pipeline Kanban (`1366px`)** | `6` colunas espremidas (~`170px`) | Trilha horizontal fluida **`264px+`** por etapa + Gráfico de Funil | Cartões legíveis sem quebra vertical |
| **Razão Financeiro por padrão** | Misturava lançamentos `"Teste QA"` no topo | Filtro padrão **`Somente Reais`** + toggle de auditoria + paginação | Pureza executiva preservada |
| **Overflow horizontal (`7` viewports + `14` telas)** | `0` (`scrollWidth <= innerWidth`) | **`0` px** em todas as `14` telas e `7` viewports | Zero regressão responsiva |
| **Erros de console JS & Exceptions** | `0` | **`0`** console errors / **`0`** uncaught exceptions | Estabilidade total |

---

## 2. Comparação Visual Direta por Tela Crítica

1. **Login Showcase Dark & Light (`login`):**
   - **Antes (`v2.5.3`):** cartão central simples sobre fundo escuro sem vitrine executiva nem seletor de tema pré-login.
   - **Depois (`v2.6.0`):** layout 2 colunas com vitrine de valor à esquerda, card de autenticação limpo à direita, botão alternador Dark/Light direto no login, zero campos pré-preenchidos (`email_prefilled: ""`, `pwd_prefilled_len: 0`) e contraste mínimo `6.29:1`.
2. **Home Executiva Dark & Light (`01_home_dark_1366.png` / `01b_home_light_1366.png`):**
   - **Antes:** `5` KPI cards em grid de 4 colunas gerando um 5º cartão solitário esticado; ausência de gráficos; header denso.
   - **Depois:** saudação limpa + data em PT-BR ortograficamente correta (*"Sexta-feira, 04 de dezembro"*); banner P0 não bloqueante discreto; Ask Union destacado; **4 KPIs simétricos** exibindo paridade real com o Financeiro (**`R$ 48.500,00`** sob origem *Importado*); *Prioridades de hoje* e *AI CEO Briefing* imediatamente visíveis acima da dobra (`priY < 850`); seguidos pelo cockpit SVG de *Funil Comercial* e *Receita, Custos & Lucro Real*.
3. **SEO Inteligente (`06_seo_dark_1366.png`):**
   - **Antes:** tabela sem gráficos e `45` tokens crus `LOW/MEDIUM/HIGH`.
   - **Depois:** painel **Saúde Técnica das URLs Auditadas** com gráfico de barras horizontais SVG compacto mostrando domínios inteiros (`uniongrowth.72.62.13.62.sslip.io` — `83/100`), zero siglas cruas nas recomendações para negócios.
4. **Pipeline Comercial (`04_pipeline_dark_1366.png`):**
   - **Antes:** 6 colunas espremidas em 1366px com texto apertado.
   - **Depois:** 4 métricas executivas no topo, gráfico *Distribuição por Etapa do Funil* e quadro Kanban horizontal em trilhas confortáveis (`min-w-[264px]`) com controles claros.
5. **Financeiro & ROI (`09_finance_dark_1366.png`):**
   - **Antes:** KPIs no topo + tabela mista exibindo linhas QA logo abaixo sem resumo gráfico.
   - **Depois:** `ExecutiveBarChart` (*Receita Real R$ 48.500,00 / Custos & Mídia R$ 7.300,00 / Lucro Líquido R$ 41.200,00*) em paralelo com `ExecutiveDonutChart` (**`85% Margem real`**), seguido por tabela filtrada por padrão em **Somente Reais**.
6. **Auditoria 31 Pilares (`12_audit_dark_1366.png`):**
   - **Antes:** `29` microtextos `<12px` nos cartões de pilares.
   - **Depois:** **`0` microtextos**, 4 cartões simétricos de maturidade (`89.5/100`), 7 barras/indicadores SVG limpos e abas sem ruído.
7. **Mobile Pequeno (`vp_home_360x800.png`):**
   - **Antes:** barra de botões quebrada em 3 linhas empurrando o Ask Union para fora da dobra inicial.
   - **Depois:** header limpo (`57px`), barra de ações horizontal deslizável (`ug-no-scrollbar`), `ASK UNION` + cartão `Growth Score 100/100` + `Receita & Funil Real R$ 48.500,00` visíveis na primeira dobra (`first_fold_clean: true`, `overflowPx: 0`).

---

## 3. Auditoria de Contraste WCAG 2.2 AA (`wave0_cdp_report.json`)

- **Modo Escuro (`13` telas + Login):** **`failContrast = 0`** em todas as `14` views inspecionadas (`minContrast` entre **`4.47:1`** e **`6.29:1`**).
- **Modo Claro (`13` telas + Login):** **`failContrast = 0`** em `13` das `14` views inspecionadas (`minContrast` entre **`5.15:1`** e **`6.29:1`**). Em `Configurações → Light`, foi identificado **`1`** único item residual (`ratio = 4.0`, abaixo de `4.5`): o monograma `"UN"` dentro do seletor customizável de cor primária da marca (`BrandAndOnboardingHub.tsx:403` sobre `#6366F1`), sem afetar legibilidade operacional dos fluxos e já mapeado para ajuste fino de contraste em swatch customizado na próxima iteração.
