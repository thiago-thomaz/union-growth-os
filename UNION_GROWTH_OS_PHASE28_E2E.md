# UNION GROWTH OS — FASE 28: E2E EM CHROME REAL CONTRA PRODUÇÃO

Todas as suítes Chrome DevTools (CDP) rodaram ao vivo contra `https://automacao.projetosunion.cloud` com isolamento estrito em `QA_AUTOMATED_TENANT`.

## 1. Suíte Nova — Fase 28 (`scripts/phase28_cdp_e2e.py`) — `EXIT=0` (`11/11` checks, `73.17s`)
- **Checks `11/11` aprovados em `92e336eb`**:
  - `login_ok: true`, `switched_qa: true`, `dashboard_ok: true`
  - `header_v25_ok: true` (Badge `v2.5.0 • PRODUCTION` + commit ativo) & `release_history_ok: true` (Drawer de Releases com 7 entradas)
  - `pillars_31_ok: true` (Scorecard `31` pilares `A..AE` e `7` dimensões)
  - `pendencies_ok: true` (Execução 1-clique mantendo `7` validadas (`VALIDADO`) e `5` bloqueios externos preservados (`DEPENDENTE_DE_CREDENCIAL`))
  - `free_connectors_ok: true` (`5/5` conectores gratuitos testados ao vivo: `4 OPERACIONAL`, `1 PARCIAL` + Matriz `22` únicos + `IntegrationAuditEvent`)
  - `agents_ok: true` (`Visão & Agentes`) & `ai_telemetry_ok: true` (`Telemetria Multimotor` + `pollinations_free` `2/2 ok • 6259ms • R$ 0`)
  - `cycle_and_toggle_ok: true` (Ciclo autônomo `10` etapas + `Pausar`/`Retomar` sincronizado com `APScheduler`)
- **Telemetria**: `0` erros de console, `0` exceções JS, `0` erros HTTP API `>=400`, `0` vazamentos de token, `0px` de overflow em Mobile (`390x844`), Tablet (`768x1024`) e Desktop (`1440x900`).
- **Screenshots capturados em `UNION_GROWTH_OS_PHASE28_EVIDENCE/`**: `01_phase28_header_v250_drawer.png` .. `06_phase28_automations_toggle_autonomous_cycle.png`.

## 2. Suítes Regressivas Legadas (`phase22`..`phase27`) — Resultados Literais na `v2.5.0`
- `phase22_cdp_ux_e2e.py`: **`PASS` (`EXIT=0`, `13/13` cenários)** — inclui `S08_comercial_crm_e_blob_pdf: true`, `0` erros console/rede, `0px` overflow em 4 viewports.
- `phase23_cdp_e2e.py`: **`PASS` (`EXIT=0`, `20/20` jornadas aprovadas)** — `0` erros console/rede, `0px` overflow em 6 viewports.
- `phase24_cdp_e2e.py`: **`PASS` (`EXIT=0`, `3/3` perfis `P1/P2/P3` aprovados em execução isolada, `77.62s`)** — `0` erros console/rede, `0px` overflow em 7 viewports.
- `phase25_cdp_e2e.py`: **`PASS` (`EXIT=0`, `8/8` checks, `31.89s`)** — `0` erros console/rede, `0px` overflow em 7 viewports.
- `phase26_cdp_e2e.py`: **`PASS` (`EXIT=0`, `11/11` checks, `65.48s`)** — `0` erros console/rede, `0px` overflow em 8 viewports.
- `phase27_cdp_e2e.py`: **`10/12` checks aprovados (`EXIT=1`, `116.01s`, `0` erros HTTP/console, `0px` overflow em 8 viewports)** — falharam apenas as 2 asserções hardcoded da Fase 27 (`header_semver_ok` que esperava `v2.4.0` e `audit_25_categories_ok` pela mudança da aba inicial de Auditoria para `31 Pilares & 7 Dimensões`).
