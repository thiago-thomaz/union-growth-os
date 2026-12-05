# UNION GROWTH OS — Onda 2 (`v2.7.0`): Comparativo Visual, Contraste WCAG e Performance (`v2.6.0` vs. `v2.7.0`)

**Medições executadas em Chrome Headless real via CDP contra produção:**
- **Baseline Pré-Onda 2 (`v2.6.0`, commit `df7aca2`)**: `wave2_pre_audit.py` (`31` visualizações + `8` viewports).
- **Pós-Onda 2 (`v2.7.0`, commit `8f5c7c0`)**: `wave2_post_audit.py` (`31` visualizações + `8` viewports), `wave0_cdp_audit.py` (`13` telas Dark & Light + Login) e `scripts/wave2_cdp_e2e.py`.

---

## 1. Performance e Responsividade

| Indicador Real em Produção | `v2.6.0` (Pré-Onda 2) | `v2.7.0` (Pós-Onda 2) | Variação |
|---|---:|---:|---|
| **Login até Home Interativa (Desktop)** | `2,72 s` | **`2,36 s`** (`2,97 s` no `wave2_cdp_e2e`) | Estável / mais rápido em `wave2_post_audit` (`-13%`) |
| **Scripts JS iniciais na rota `/`** | `6` scripts (`166 KB`) | `6` scripts (`168 KB`) | `+2 KB` (`~1,2%`) com busca/atalhos/filtros |
| **Overflow horizontal (`360x800` .. `1920x1080`)** | `0 px` (`8/8` viewports) | **`0 px` (`8/8` viewports)** | `100%` livre de corte horizontal |
| **Erros de Console / Exceções JS / HTTP >= 400** | `0 / 0 / 0` | **`0 / 0 / 0`** | Estabilidade integral em `31` telas |

---

## 2. Contraste WCAG 2.2 AA (Dark & Light Mode)

- **Auditoria `wave0_cdp_audit.py` (13 telas Dark & Light + Login — composição RGBA exata)**:
  - **`0` falhas de contraste** em Dark Mode (razão mínima observada: **`5,48:1`**).
  - **`0` falhas de contraste** em Light Mode (razão mínima observada: **`5,15:1`**, vs. `2,84:1` anteriores).
- **Auditoria `scripts/wave2_cdp_e2e.py` (Light Mode — Configurações & Sidebar)**:
  - Logo `"UG"` na Sidebar: **`2,84:1` -> `6,29:1`**.
  - Monograma customizado `"UN"` sobre `#6366F1`: **`4,0:1` -> `5,8:1`**.
  - `failCount` em Settings Light: **`2` -> `0`**.

---

## 3. Comparativo Tela a Tela (`wave2_pre_audit_report.json` vs. `wave2_post_audit_report.json`)

| Tela Auditada | Cartões (`cards`) | Cartões Aninhados (`nest`) | Botões (`btns`) | Botões s/ Rótulo (`unlblB`) | Header Truncado (`trunc`) | Observação Real Pós-Onda 2 |
|---|---:|---:|---:|---:|---|---|
| `01b_home_light` | `7 -> 7` | `0 -> 0` | `69 -> 74` | `0 -> 0` | `False -> False` | Contraste Light `fc`: `1 -> 0` |
| `11_content_factory` | `17 -> 17` | `1 -> 1` | `86 -> 87` | `0 -> 0` | `True -> False` | Título no header corrigido |
| `12_calendario_redes` | **`101 -> 13`** | `0 -> 0` | **`146 -> 68`** | `0 -> 0` | **`True -> False`** | Redução de **`-87,1%`** nos cards via abas + tabela + paginação |
| `13_seo_artigos` | `5 -> 4` | `0 -> 0` | `46 -> 50` | `0 -> 0` | `False -> False` | Fluxo separado em 3 abas + recomendações destacadas |
| `14_criativos` | **`32 -> 14`** | `0 -> 0` | **`74 -> 59`** | `0 -> 0` | `False -> False` | Paginação `12/pág.` ativa |
| `16_growth` | **`24 -> 13`** | `0 -> 0` | **`70 -> 62`** | `0 -> 0` | **`True -> False`** | Paginação `10/pág.` ativa e título corrigido |
| `17_ai_team` | `4 -> 6` | `0 -> 0` | `73 -> 74` | `0 -> 0` | `True -> True` | 2 novos cards de clareza (*Recomendações vs Ações*); `0` `FREE_ONLY` fora do avançado |
| `24_relatorios` | **`6 -> 2`** | **`4 -> 0`** | `42 -> 43` | **`1 -> 0`** | `False -> False` | `0` aninhamento em `AnalyticsAttributionPanel` e `0` botões sem label |
| `25_integracoes` | `20 -> 20` | `0 -> 0` | `94 -> 100` | `0 -> 0` | `False -> False` | 18 integrações filtráveis por 4 categorias + matriz legível |
| `26_config_planos` / `26b_light` | `6 -> 6` | `0 -> 0` | `55 -> 56` | `0 -> 0` | `False -> False` | Contraste Light `fc`: `2 -> 0` (`"UG" 6,29:1`, `"UN" 5,8:1`) |

*Nota sobre leituras residuais*: O script `wave2_post_audit.py` mantém a heurística original de contagem bruta de badges semitransparentes (`fc` em fundos escuros e truncamento visual de título longo em telas `subtab` como `17_ai_team`, `18_ai_engines`, `19_ai_ceo`, `21_ops247` que não tiveram alteração de texto de navegação); em contraste WCAG compositor RGBA real (`wave0_cdp_audit.py` e `wave2_cdp_e2e.py`), todas as telas validadas atingiram `failContrast = 0`.
