# UNION GROWTH OS — Etapa Zero: Auditoria Real & Matriz de Problemas da v2.6.0 (Pré-Onda 2)

**Versão Auditada:** `v2.6.0` (`df7aca2`) em produção real (`https://automacao.projetosunion.cloud`)  
**Backup PostgreSQL Pré-Onda 2:** `backup_tenant_1_20261205_151131_655889.json` (`1.484.666` bytes, `670` registros em `38` tabelas, SHA-256 `1fc892ff782ae8f162510005ae2128487b10abd629dec32986580c03335d6867`, `HTTP 201`)  
**Infraestrutura Coolify (11 Apps):** `union-growth-os` (`swpy83sa5wshb558fadlrzwc` — `running:healthy`) e `union-growth-os-db` (`running:healthy`); `arena-play` (`dinqcdvkvrasqwlj4sdu50i2`) e demais 9 aplicações preservadas integralmente.  
**Escopo da Auditoria Chrome CDP (`wave2_pre_audit.py`):** `31` capturas de estado/tela + `8` viewports (`360x800` a `1920x1080`) em Dark & Light Mode + telemetria de performance e DOM.

---

## 1. Métricas de Baseline (`v2.6.0` Antes da Onda 2)

- **Performance Pública (`/`):** `FCP = 724 ms`, `DOMContentLoaded = 680 ms`, `Load = 843 ms`, `6` scripts JS (`166 KB` transferidos), login até Home interativa = `2,72 s`.
- **Estabilidade:** `0` console errors, `0` uncaught exceptions, `0` network 4xx/5xx em todas as `31` visualizações.
- **Responsividade (8 Viewports `360x800`, `390x844`, `430x932`, `768x1024`, `1024x768`, `1366x768`, `1440x900`, `1920x1080`):** `0 px` de overflow horizontal.

### 1.1 Inventário por Tela (Principais Indicadores de Auditoria)

| Tela | Título H1 / Propósito | `cards` | `nest` | `btns` | `unlblB` | `trunc` (`1366px`) | `rawTokens` | Observação Principal |
|---|---|---:|---:|---:|---:|---|---:|---|
| `00_login` | `UNION GROWTH OS` | `0` | `0` | `4` | `0` | `False` | `0` | Fluxo limpo e direto Dark/Light |
| `01_home_dark` / `01b_home_light` | Saudação + Cockpit | `7` | `0` | `69` | `0` | `False` | `0` | Logo `"UG"` em Light cai para contraste `2,84:1`; Home sem período/explicação/comparativo claro em KPIs |
| `02_meu_trabalho` | `Meu Trabalho` | `1` | `0` | `118` | `0` | `False` | `0` | Expõe `AGENT_01_CEO` nos metadados da fila |
| `03_aprovacoes` | `Central de Aprovações` | `2` | `0` | `35` | `0` | `False` | `0` | Estrutura limpa |
| `04_plano_diario` | `Plano Diário` | `9` | `0` | `44` | `0` | `False` | `1` | Token técnico residual |
| `05_crm_leads` | `CRM, Leads & Atendimento` | `5` | `0` | `50` | `0` | `False` | `0` | Sem filtros por estágio/prioridade nem botão direto p/ criar Deal do Lead; sem `busy` em registro |
| `06_pipeline` | `Pipeline Comercial` | `9` | `0` | `41` | `0` | `False` | `0` | Kanban apenas via `<select>`, sem botão rápido `"Avançar Etapa →"` nem destaque explícito de próxima ação |
| `07_propostas_3u` | `Propostas & 3 Unidades` | `5` | `1` | `51` | `0` | **`True`** | `0` | Título trunca no header em `1366px`; 1 card aninhado |
| `10_campanhas` | `Campanhas & Personas` | `2` | `0` | `46` | `0` | `False` | `0` | Separação Planejamento/Execução/Resultados implícita |
| `11_content_factory` | `Fábrica de Conteúdo` | `17` | `1` | `86` | `0` | **`True`** | `0` | Título longo no header em `1366px`; 1 card aninhado |
| `12_calendario_redes` | `Calendário Editorial` | **`101`** | `0` | **`146`** | `0` | **`True`** | `0` | **Explosão visual:** `101` cartões repetidos sem abas de status (`Rascunhos/Pendentes/Agendados/Publicados`), tabela nem paginação |
| `13_seo_artigos` | `Auditoria & SEO` | `5` | `0` | `46` | `0` | `False` | `0` | 3 ações + listas longas juntas sem abas Planejar/Diagnosticar/Executar; falta estado `busy` na auditoria |
| `14_criativos` | `Estúdio Criativo` | **`32`** | `0` | `74` | `0` | `False` | `0` | Lista longa sem filtro por formato/status ou paginação |
| `16_growth` | `Growth & Testes` | **`24`** | `0` | `70` | `0` | **`True`** | `0` | 24 cartões sem filtro/paginação; header truncado |
| `17_ai_team` | `Equipe Digital de Agentes` | `4` | `0` | `73` | `0` | **`True`** | **`14`** | Expõe `FREE_ONLY`, `GEMINI`, `HYBRID` na tela de negócios; header truncado |
| `18_ai_engines` | `UNION AI Engine Hub` | `3` | `0` | `53` | `0` | **`True`** | `0` | Header truncado |
| `19_ai_ceo` | `AI CEO & Estratégia` | `3` | `0` | `43` | `0` | **`True`** | `0` | Header truncado |
| `20_automacoes` | `Central de Automações` | `3` | `0` | **`146`** | `0` | `False` | `0` | Muitos botões empilhados sem paginação/filtro |
| `21_ops247` | `Monitoramento 24/7` | `6` | `0` | `44` | `0` | **`True`** | `0` | Header truncado |
| `23_financeiro` | `Financeiro, ROI & Razão` | `5` | `0` | `42` | `0` | `False` | `0` | Falta filtro de período (`30d`, `Mês`, `Tudo`), explicação de métricas e trava `busy` no formulário |
| `24_relatorios` | `Relatórios Executivos` | `6` | **`4`** | `42` | **`1`** | `False` | `0` | **`4` cards aninhados**, **1 botão sem label**, gráfico de funil redundante abaixo do Strip |
| `25_integracoes` | `Integrações Oficiais` | `20` | `0` | **`94`** | `0` | `False` | `0` | 18 integrações sem agrupamento por finalidade; matriz exibe chaves snake_case (`conectada_e_funcional`) |
| `26b_config_planos_light` | `Configurações (Light)` | `6` | `0` | `55` | `0` | `False` | `1` | **WCAG Light:** `"UG"` **`2,84:1`** e monograma **`"UN"` `4,0:1`** sobre `#6366F1` |
| `27_auditoria` | `Auditoria 31 Pilares` | `14` | `0` | `48` | `0` | `False` | `0` | Cartões bem estruturados |
| `28_todos_recursos` | `Todos os Recursos` | `5` | `0` | `93` | `0` | `False` | `0` | Lista limpa, útil manter alinhado à busca |

---

## 2. Matriz Priorizada de Problemas (P0 / P1 / P2 / P3)

| ID | Severidade | Evidência Real (`v2.6.0`) | Impacto no Usuário | Solução Definida na Onda 2 |
|---|---|---|---|---|
| **W2-01** | **P0 (WCAG / Visual)** | `globals.css:362` força `html.light aside .text-white` → `#0f172a`, reduzindo logo `"UG"` para **`2,84:1`**; `BrandAndOnboardingHub.tsx:402` usa `#6366F1` dando **`4,0:1`** no monograma `"UN"` (`26b_config_planos_light.png`). | Contraste ilegal WCAG 2.2 AA (`< 4,5:1`) em emblema principal da sidebar e na tela de marca em Modo Claro. | Remover regra global frágil de `.text-white`, proteger `.ug-brand-badge` e criar `getContrastBadgeProps(hex)` com ajuste automático de luminância garantindo **>= 4,5:1** em Dark e Light para qualquer cor customizada. |
| **W2-02** | **P1 (Acessibilidade)** | `24_relatorios` apresenta `unlblB = 1` (botão sem texto/aria-label acessível no painel de Relatórios/Analytics). | Leitores de tela não identificam a ação do botão. | Auditar e garantir `aria-label` e `title` claros em `100%` dos botões/links (`unlblB = 0` em todas as `31` telas). |
| **W2-03** | **P1 (Densidade / Fadiga Cognitiva)** | `12_calendario_redes` renderiza **`101` cartões** e **`146` botões** simultaneamente; `14_criativos` (`32`), `16_growth` (`24`). | Rolagem infinita, fadiga visual e impossibilidade de distinguir rapidamente rascunhos, pendências, agendados e publicados. | Abas de status + alternância **Tabela Executiva / Grid** + `PaginationBar` (`12/pág.`), reduzindo `101` cartões para visão focada e acionável. |
| **W2-04** | **P1 (Arquitetura / Header)** | **8 telas truncam** o título no header em `1366x768` (`Calendário Editorial & Re...`, `Equipe de Agente...`) e rodapé da sidebar trunca nome do diretor; submenus duplicam texto da sidebar. | Sensação de painel apertado; perda de contexto rápido da tela aberta. | Títulos curtos e objetivos no header sem truncamento em `1366px`, ações rápidas no topo/Busca Global e painel de Atalhos (`?`, `g + ...`). |
| **W2-05** | **P1 (Fluxos & Cliques)** | Lead → Pipeline exige trocar aba e redigitar; Pipeline exige `<select>`; Financeiro não filtra por período; SEO mistura fluxo e não destaca topo de correções; Integrações joga 18 cards sem grupos nem resumo claro de credenciais faltantes; Busca Global (`CommandCenter`) não indexa Negociações (`deals`) nem tarefas do Plano Diário. | Mais cliques e hesitação para concluir tarefas diárias reais. | Botão 1-clique **Lead → Negociação**, **Avançar Etapa →** no Kanban + próxima ação visível, abas claras no SEO (*Diagnóstico / Planejamento / Conteúdo*), filtro de período no Financeiro + explicação de métricas, Integrações agrupadas por finalidade, Busca Global ampliada e Hub de Ações Rápidas / Atividades Recentes. |
| **W2-06** | **P1 (Linguagem Humana IA)** | `17_ai_team.png` exibe `14` tokens crus (`FREE_ONLY`, `HYBRID`, `GEMINI`) e `02_meu_trabalho.png` exibe `AGENT_01_CEO`. | Linguagem de engenharia vaza para o usuário gestor em Modo Simples. | Substituir todos os códigos em telas de negócios por rótulos claros, explicitar "O que a IA pode fazer" e separar **Recomendações/Rascunhos** de **Ações Executadas**. |
| **W2-07** | **P2 (Cartões Aninhados & Botões sem Trava)** | `24_relatorios` (`nest = 4`), `07_propostas_3u` (`nest = 1`), `11_content_factory` (`nest = 1`); botões de criação em CRM, Pipeline, SEO, Calendário e Financeiro sem estado `busy/disabled` duplo-envio. | Poluição de bordas (`card-in-card`) e risco de envio duplicado em conexões lentas. | Substituir containers aninhados por divisões limpas (`divide-y`, painéis planos ou `.ug-table`) e adicionar trava de submissão dupla com feedback imediato em todos os formulários principais. |
| **W2-08** | **P2/P3 (Dashboard Executivo & Personalização)** | Home exibe 4 KPIs sem tooltip/explicação inline fácil nem contexto de período/comparação visível e sem widget personalizável de atalhos rápidos. | Menor clareza executiva imediata na 1ª dobra. | Evoluir Home 2.0 com barra de **Situação Geral da Operação**, KPIs com explicação acessível, período e comparativo real, mais barra de **Meus Atalhos / Personalização**. |

---

## 3. Baseline de Cliques por Jornada Principal (Pré-Onda 2)

| Jornada Real | Passos Atuais (`v2.6.0`) | Gargalo Identificado | Meta Onda 2 (`v2.7.0`) |
|---|---:|---|---|
| **1. Converter Lead qualificado em Negociação** | `4–5` cliques + redigitação | Trocar CRM → Pipeline e re-preencher título/valor manualmente | **`1` clique** direto da lista de Leads (`Criar Negociação →`) |
| **2. Avançar Negociação no Funil** | `3` cliques | Abrir `<select>`, localizar próximo estágio e clicar | **`1` clique** (`Avançar Etapa →`) no cartão Kanban |
| **3. Localizar e abrir registro específico (Lead/Deal/Campanha/Integr.)** | `2–4` cliques | `CommandCenter` não indexa `deals` nem Plano Diário | **`Ctrl+K` + busca direta instantânea** |
| **4. Consultar resultado financeiro por período** | `2` cliques (sem filtro) | Extrato exibe todo histórico misturado sem recorte temporal | Filtro rápido **`Mês Atual` / `30 dias` / `Tudo`** + tooltips |
| **5. Diagnosticar & corrigir gargalo de SEO** | `3+` rolagens | Cards misturam formulário, artigos e recomendações | Abas **`Diagnóstico & Prioridades` \| `Palavras-chave` \| `Artigos`** |
| **6. Entender quais integrações faltam para Redes/Ads** | `3` rolagens | `18` cards misturados em lista única com matriz snake_case | Grupos por finalidade + contador limpo de credenciais pendentes |
