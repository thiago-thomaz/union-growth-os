# UNION GROWTH OS — Relatório de Deploy, Infraestrutura & Versionamento (`v2.6.0`)

**Aplicação Coolify:** `union-growth-os` (`swpy83sa5wshb558fadlrzwc`)  
**Banco PostgreSQL 16:** `union-growth-os-db` (`thkpm0vkt5f4rj8znd3e2abi`) — `running:healthy`  
**Domínios em Produção:**  
- Principal: `https://automacao.projetosunion.cloud`  
- Alternativo: `https://uniongrowth.72.62.13.62.sslip.io`

---

## 1. Backup Obrigatório Pré-Alteração (PostgreSQL Real em `v2.5.3`)

Executado antes de qualquer modificação da Onda 1 via API oficial autenticado na VPS (`POST /api/v1/system/backup`):

- **Arquivo gerado no servidor:** `backup_tenant_1_20261205_000116_758229.json`
- **Status HTTP:** `201 Created`
- **Volumetria preservada:** `1.449.416` bytes (`652` registros íntegros em `38` tabelas PostgreSQL)
- **Hash SHA-256 verificado:** `8504c759c5cac33566d349dd2fdfd0e1fe79f6bdfe2a94a18de68da23ce108e0`

---

## 2. Histórico Real de Deploys & CI/CD da Onda 1

| Etapa | Commit Git (`main`) | Deploy Coolify UUID | Status / Duração | GitHub Actions Run |
|---|---|---|---|---|
| Baseline Pré-Onda 1 (`v2.5.3`) | `cb0d635` | Existente saudável | `running:healthy` | `47448032333` (`success`) |
| Pacote Completo Onda 1 (`v2.6.0`) | `2493ffd` | `zvmkrgef2x139vjwjwi0o6o6` | `finished` • Healthcheck Tentativa `1/3` OK | `47454936746` (`success`) |
| Polimento Financeiro/SVG/SemVer | `0db4fe7` | `ybztmdtfqf08cptm5egmxvsu` | `finished` (`42s`) • `running:healthy` | `47457686696` (`success`) |
| Otimização `360x800` & Preload Chunks | **`16f2459`** | **`nnzhidny5jqznrcykoyqopko`** | **`finished` (`61s`) • `running:healthy`** | **`47459896310` (`success`)** |

*Após publicação dos relatórios finais e tag `v2.6.0` no repositório, realiza-se sincronização final via `coolify:deploy` para manter `/api/v1/system/version` (`git_commit`) alinhado 1:1 ao `HEAD` da tag `v2.6.0`.*

---

## 3. Verificação de Isolamento Estrito da VPS (`11` Aplicações Coolify)

Consulta direta `coolify:get_infrastructure_overview` confirmou integridade integral da VPS (`1` servidor, `2` projetos, `11` aplicações, `1` banco de dados, `1` serviço), sem nenhuma interferência em projetos externos:

- **`union-growth-os` (`swpy83sa5wshb558fadlrzwc`):** `running:healthy` • `https://automacao.projetosunion.cloud,https://uniongrowth.72.62.13.62.sslip.io`
- **`arena-play` (`dinqcdvkvrasqwlj4sdu50i2`):** **`running:unknown`** • `https://arena.projetosunion.cloud` — **100% intocado, zero leituras/alterações/deploys**
- Demais 9 aplicações da VPS (`barberflow`, `cidade-ativa-prefeitura`, `proativos`, `radar-hub12verticaisdeoportunidades`, `union-money-ai`, `autopilot`, `bot-meu-autonomo`, `docker-image-kfqib7`, `fire-crawl-novo`) e serviço `metatrader5-xp`: **100% preservadas no estado original**, zero custos adicionais criados.

---

## 4. Integridade do Versionamento SemVer (`v2.6.0`)

- `release_manifest.json`: versão `2.6.0` adicionada como release #11 preservando todas as versões históricas (`v2.5.3`, `v2.5.2`, `v2.5.0`, etc.).
- `backend/app/core/config.py`: `APP_VERSION` e `CURRENT_RELEASE_TAG` atualizados para `2.6.0` / `v2.6.0`.
- `CHANGELOG.md`: seção `[2.6.0] — Onda 1` registrada no topo.
- Tags históricas preservadas: `v2.4.0`, `v2.5.0`, `v2.5.2`, `v2.5.3` mantidas intocadas; tag `v2.6.0` publicada sobre o commit final da Onda 1.
- Logs do container pós-deploy (`coolify:diagnose_app`): requisições `GET /health`, `/ready`, `/api/v1/system/version`, `/api/v1/system/releases`, `/api/v1/reports/executive`, `/api/v1/system/maturity` retornando `HTTP 200 OK`, zero erros críticos, APScheduler operando normalmente com `128` jobs nativos (zero dependência do n8n).
