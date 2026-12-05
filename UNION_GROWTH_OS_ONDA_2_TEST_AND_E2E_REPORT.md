# UNION GROWTH OS — Onda 2 (`v2.7.0`): Relatório Integral de Testes e E2E

**Commit validado em produção e localmente:** `8f5c7c0e0f8197b22d89973941652bce349676ee`  
**Critério de aprovação:** Nenhuma asserção removida ou afrouxada nas suítes existentes; todos os testes executados após o último commit de código (`8f5c7c0`).

---

## 1. Matriz Completa de Execuções

| Suíte / Comando | Escopo | Resultado / Evidência | Código de Saída |
|---|---|---|---:|
| **`npx tsc --noEmit`** (`frontend/`) | Checagem estrita de tipos TypeScript | Sem erros | **`0`** |
| **`npm run build`** (`frontend/`) | Build estático Next.js 15.1.3 (`frontend/out`) + verificação `MAPS=0`, `LEAKS=0` | `First Load JS: 150 kB`, `/` `43.8 kB`, `0` `.map`, `0` vazamentos | **`0`** |
| **`pytest backend/tests/test_union_growth_os.py -v`** | `58` testes integrados de API, segurança, multi-tenant, CRM, SEO, IA e billing | **`58 passed, 0 failed, 0 skipped`** (`2m56s`) | **`0`** |
| **`verify_prod_api.py`** (produção HTTPS) | `/`, `/health`, `/ready`, `/api/v1/system/version`, `/robots.txt`, `/sitemap.xml`, `logout-all`, paridade T1/T5 e `security/audit` nas 2 URLs | **`VERIFY_PROD_API_ALL_ASSERTIONS_PASSED`** (`v2.7.0`, `12` releases, `128` jobs) | **`0`** |
| **`scripts/wave2_cdp_e2e.py`** (produção Chrome CDP) | Jornadas Onda 2 (Home `1366x768`, Pin Favorito, atalhos `?`/`/`/`Esc`/`g+*`, busca `"Negociação"`, CRM abas, Pipeline, SEO abas, Calendário tabela/cards, Financeiro período, Relatórios `unlabeled=0`/`maxNest=0`, Integrações agrupadas, IA clareza, contraste Light `"UG"`/`"UN"`, `8` viewports) | **`passed: true`**, `ugBadgeRatio: 6,29`, `unSwatchRatio: 5,8`, `failCount: 0`, `0` erros runtime | **`0`** |
| **`scripts/phase22_cdp_ux_e2e.py`** (produção) | Cenários `S01`–`S15`, acessibilidade e 4 viewports (`16` capturas) | **`all_phase22_e2e_passed: true`**, `0` botões/inputs sem rótulo | **`0`** |
| **`scripts/phase23_cdp_e2e.py`** (produção) | Jornadas `J01`–`J20` (`20/20` jornadas reais + `6` viewports) | **`all_phase23_e2e_passed: true`** (`PHASE23_EXIT=0`) | **`0`** |
| **`scripts/phase24_cdp_e2e.py`** (produção) | Perfis Iniciante/Operacional/Avançado + `7` viewports incluindo `360x800 first_fold_clean` | **`all_phase24_e2e_passed: true`** (`PHASE24_EXIT=0`) | **`0`** |
| **`scripts/phase25_cdp_e2e.py`** (produção) | PLG Planos, Revenue Intel, Pipeline DS 3.0, SEO sinais técnicos, AI Hub + `7` viewports | **`all_phase25_e2e_passed: true`** | **`0`** |
| **`scripts/phase26_cdp_e2e.py`** (produção) | Centro de Crescimento `0-90d`, Matriz de Agentes honesta (`HYBRID`/`DETERMINISTIC`), Follow-up IA, Pipeline move-stage, SEO, OAuth + `8` viewports | **`all_phase26_e2e_passed: true`** | **`0`** |
| **`scripts/phase27_cdp_e2e.py`** (produção) | SemVer `v2.7.0`, Drawer de releases (`12`), Auditoria 25 categorias, Matriz 31 pilares/7 dimensões, Backup/Restore + `8` viewports | **`all_phase27_e2e_passed: true`** | **`0`** |
| **`scripts/phase28_cdp_e2e.py`** (produção) | Maturidade 31 pilares, Pendências 1-clique, 5 Conectores Gratuitos, Telemetria IA Pollinations + ciclo autônomo | **`PHASE 28 CHROME CDP E2E — 100% PASS!`** | **`0`** |
| **`wave0_cdp_audit.py`** (produção) | Segurança tela pública + Contraste Dark/Light em 13 telas + `Ctrl+K` exclusão mútua + isolamento SEO cross-tenant + `7` viewports | **`0` falhas de contraste** em todas as 13 telas Dark/Light + Login | **`0`** |
| **`wave2_post_audit.py`** (produção) | Varredura de métricas DOM, performance e viewport em `31` capturas (`0` console/net errors) | **`views_audited: 31`**, `0` erros | **`0`** |

*Observação metodológica transparente*: Em execução em rajada única consecutiva (`task-9849`), a proteção de rate-limit/brute-force em `/api/v1/auth/login` (`8` falhas / `5 min` por IP+e-mail) disparou bloqueio temporário durante `phase23` e `phase24`; reexecutadas logo em seguida fora da janela de rate limit (`task-9875`), **ambas (`phase23` e `phase24`) aprovaram integralmente com `EXIT=0` contra o mesmo build `8f5c7c0`**.
