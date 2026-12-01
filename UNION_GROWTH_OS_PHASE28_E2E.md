# UNION GROWTH OS — FASE 28: E2E EM CHROME REAL CONTRA PRODUÇÃO

Todas as suítes Chrome DevTools (CDP) rodaram ao vivo contra `https://automacao.projetosunion.cloud` com isolamento estrito em `QA_AUTOMATED_TENANT`.

## 1. Suíte Nova — Fase 28 (`scripts/phase28_cdp_e2e.py`) — `100% PASS` (`70.09s`)
- **Checks `8/8` aprovados**:
  - `login_ok: true`, `switched_qa: true`
  - `header_v25_ok: true` (Badge `v2.5.0 • PRODUCTION` + Drawer de Releases)
  - `pillars_31_ok: true` (Scorecard `31` pilares `A..AE` e `7` dimensões)
  - `pendencies_ok: true` (Execução 1-clique com transição `AUTOEXECUTAVEL` → `VALIDADO` e manutenção honesta de `DEPENDENTE_DE_CREDENCIAL`)
  - `free_connectors_ok: true` (`5/5` conectores gratuitos testados ao vivo + Matriz + `IntegrationAuditEvent`)
  - `ai_telemetry_ok: true` (`Telemetria Multimotor` + `pollinations_free` com execução `1/1 ok`)
  - `cycle_and_toggle_ok: true` (Ciclo autônomo `10` etapas + `Pausar`/`Retomar`)
- **Telemetria**: `0` erros de console, `0` exceções JS, `0` erros HTTP API `>=400`, `0` vazamentos de token, `0px` de overflow em Mobile (`390x844`), Tablet (`768x1024`) e Desktop (`1440x900`).
- **Screenshots capturados em `UNION_GROWTH_OS_PHASE28_EVIDENCE/`**: `01_phase28_header_v250_drawer.png` .. `06_phase28_automations_toggle_autonomous_cycle.png`.

## 2. Suítes Regressivas Legadas (`phase22`..`phase27`) — Resultados Literais
- `phase22_cdp_ux_e2e.py`: **`PASS` (`EXIT=0`, `13/13` cenários)** — **S08 (`S08_comercial_crm_e_blob_pdf`) definitivamente corrigido e aprovado!** (`0` erros de console/rede).
- `phase24_cdp_e2e.py`: **`PASS` (`EXIT=0`, `11/11` checks)**.
- `phase25_cdp_e2e.py`: **`PASS` (`EXIT=0`, `8/8` checks)**.
- `phase26_cdp_e2e.py`: **`PASS` (`EXIT=0`, `10/10` checks)**.
- `phase23_cdp_e2e.py`: `18/20` jornadas aprovadas (`EXIT=1`, `0` erros HTTP/console; seletores legados `J01`/`J03` alterados no redesign UX desde Fase 24).
- `phase27_cdp_e2e.py`: `10/12` checks aprovados (`EXIT=1`, `0` erros HTTP/console; falharam apenas `header_semver_ok` que esperava string literal `v2.4.0` e `audit_25_categories_ok` porque a aba inicial passou a ser `31 Pilares & 7 Dimensões`).
