# UNION GROWTH OS — Relatório Completo de Testes & Regressão (`v2.6.0` / `16f2459`)

**Commit Validado em Produção:** `16f2459a70fb240c284f6ddfb6fb1bed13a6b428` (`16f2459`)  
**URL Principal:** `https://automacao.projetosunion.cloud`  
**URL Alternativa:** `https://uniongrowth.72.62.13.62.sslip.io`  
**Data da Bateria Final Pós-Deploy (`nnzhidny5jqznrcykoyqopko`):** `2026-12-04/05`

---

## 1. Resumo Executivo dos Portões de Qualidade

| Camada / Suíte | Comando / Alvo | Resultado Final Observado | Código de Saída |
|---|---|---|---:|
| **TypeScript (`tsc --noEmit`)** | `frontend/` | Zero erros de tipagem estática | **`0`** |
| **Build Estático Next.js 15 (`npm run build`)** | `frontend/out` | `Route /: 42.3 kB`, `First Load JS: 148 kB`, `0` `.map`, `0` vazamentos | **`0`** |
| **Backend Pytest (`tests/test_union_growth_os.py`)** | `58` testes integrados | **`58 passed`**, `0 failed`, `0 skipped` (`132.46s`) | **`0`** |
| **API & Segurança em Produção (`verify_prod_api.py`)** | Ambas as URLs HTTPS | `v2.6.0`, `128` scheduler jobs, `0` `.map` (`404`), paridade T1/T5 OK | **`0`** |
| **Auditoria Visual Onda 1 (`wave1_post_audit.py`)** | `14` telas + `6` viewports | `total_micro_text: 0`, `overflow: 0`, `rawEnums: 0`, `0` erros | **`0`** |
| **Auditoria WCAG & Multi-Tenant (`wave0_cdp_audit.py`)** | `13` telas Dark & Light + `7` viewports | `EXIT=0`, `0` sobreposições, `0` vazamento SEO cross-tenant | **`0`** |
| **Fase 22 CDP UX/UI (`phase22_cdp_ux_e2e.py`)** | `12` cenários + `16` capturas + `4` viewports | **`all_phase22_e2e_passed: true`**, `0` erros/exceções | **`0`** |
| **Fase 23 CDP E2E (`phase23_cdp_e2e.py`)** | `20` jornadas + `12` capturas + `6` viewports | **`all_phase23_e2e_passed: true`**, `20/20` jornadas aprovadas | **`0`** |
| **Fase 24 CDP E2E (`phase24_cdp_e2e.py`)** | `3` perfis + `7` viewports (`360x800`..`1920`) | **`all_phase24_e2e_passed: true`**, `prioritiesAboveFold: true`, `first_fold_clean: true` | **`0`** |
| **Fase 25 CDP E2E (`phase25_cdp_e2e.py`)** | `8` checks + `9` capturas + `7` viewports | **`all_phase25_e2e_passed: true`**, `0` erros/exceções | **`0`** |
| **Fase 26 CDP E2E (`phase26_cdp_e2e.py`)** | `9` checks + `10` capturas + `8` viewports | **`all_phase26_e2e_passed: true`**, `0` erros/exceções | **`0`** |
| **Fase 27 CDP E2E (`phase27_cdp_e2e.py`)** | SemVer, `11` releases, `25` cat., SHA-256, `11` capturas | **`all_phase27_e2e_passed: true`**, `0` erros/exceções | **`0`** |
| **Fase 28 CDP E2E (`phase28_cdp_e2e.py`)** | `31` pilares, pendências, conectores free, `6` capturas | **`PHASE 28 CHROME CDP E2E — 100% PASS!`** | **`0`** |

---

## 2. Paridade de Negócio & Segurança Validada em Produção (`verify_prod_api.py`)

- **Endpoints Públicos e Bundles (`automacao.projetosunion.cloud` & `uniongrowth.72.62.13.62.sslip.io`):**
  - `GET /`: `HTTP 200` (`11.512` bytes HTML, `7` chunks servidos com `HTTP 200`, chunk principal `page-d1285dd8cb573741.js` = `151.843` bytes).
  - Probes `.js.map`: todos os `7` arquivos retornam **`HTTP 404`** em ambos os domínios; `credential_leaks_count = 0`.
  - `GET /robots.txt`: `200`, `GET /sitemap.xml`: `200`, `GET /api/v1/security/audit` sem token: `401`, `GET /api/v1/dashboard/overview` sem token: `401`.
  - Contrato `/api/v1/system/version`: `"version": "2.6.0"`, `"git_tag": "v2.6.0"`, `"git_commit": "16f2459a70fb240c284f6ddfb6fb1bed13a6b428"`, `"releases_count": 11`, `"scheduler_jobs": 128`.
- **Autenticação & Isolamento Multi-Tenant:**
  - Login inválido retorna `401`; login válido retorna `200` com `must_change_password: true` não bloqueante.
  - `logout-all` incrementa `token_version` (`7`) e invalida imediatamente tokens antigos (`401`).
  - Acesso cruzado com `X-Tenant-Id` inválido é bloqueado com `HTTP 403`.
- **Paridade Tenant 1 (`Union Growth Holding Ltda`) vs. Tenant 5 (`QA_AUTOMATED_TENANT`):**
  - **Tenant 1:** `real_revenue: R$ 48.500,00` | `real_total_costs: R$ 7.300,00` | `real_profit: R$ 41.200,00` | `roi_pct: 564.38%` | `leads_real: 2` (`excluded_test_leads: 3`) | `open_deals: 1` | `won_deals: 1` | `win_rate_pct: 100.0%` | `growth_score: 100` | `onboarding: 6/6 (100%)`.
  - **Tenant 5 (`QA_AUTOMATED_TENANT`):** `real_revenue: 0` | `leads_real: 5` | `excluded_test_leads: 3` | `test_won_revenue_isolated: 22470.0`.
  - Dados de QA (`UNION_GROWTH_OS_PHASE2*`) mantidos isolados exclusivamente em `QA_AUTOMATED_TENANT`.

---

## 3. Regressões Descobertas Durante a Execução e Corrigidas Antes do Fechamento

1. **`HomeWorkspace.tsx` (`R$ 0,00` na Home vs. `R$ 48.500,00` no Financeiro):** Home lia `real_revenue_brl` inexistente ao invés de `financeData.kpis.real_revenue`. Corrigido no commit `0db4fe7`, exibindo **`R$ 48.500,00`** (`Importado`) com paridade exata.
2. **`Charts.tsx` (Microtextos `11px` em SVG e distorção de barra em SEO):** `<svg viewBox="0 0 360 H">` escalava verticalmente demais em containers amplos e possuía `<text fontSize="11">`. Reescrito em `0db4fe7` com tracks SVG compactos (`preserveAspectRatio="none"`) + tipografia HTML `>= 12px`, zerando `total_micro_text` (`62` → **`0`**).
3. **`HomeWorkspace.tsx` (`prioritiesAboveFold` e `360x800` `first_fold_clean` na Fase 24):** Cockpit visual inicial deslocou *Prioridades de hoje* para `y = 1018px`, e botões empilhados em `360x800` empurraram `#ug-ask-union-input`. Corrigido em `0db4fe7` + `16f2459` (reordenação de dobra desktop + barra horizontal compacta em `<640px`), passando 100% dos viewports na Fase 24.
4. **`UnionGrowthOSPortal.tsx` (`#ug-version-badge-btn` na Fase 27 e Fase 28 + chunks rápidos):** Restaurada exibição exata de `versionInfo.environment_label` (`PRODUCTION`) exigida pelo contrato automatizado das Fases 27 e 28 em `0db4fe7` e adicionado pré-aquecimento dos chunks após login em `16f2459`.
