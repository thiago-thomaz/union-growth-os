# UNION GROWTH OS — FASE 28: SEGURANÇA, PRIVACIDADE & BLINDAGEM

## 1. Controles Existentes e Novos Endurecimentos
- **Proteção Anti-SSRF (`validate_public_http_url`, `safe_public_http_get`)**: Aplicada integralmente no novo `public_seo_crawler`, `rss_atom_feeds`, `wordpress_rest` e validação de destino em `custom_webhooks` (bloqueando IPs privados, loopback e metadata cloud).
- **Proteção Anti-XXE em Feeds XML (`fetch_rss_atom_feed`)**: Remoção estrita de declarações `<!DOCTYPE>` e `<!ENTITY>` antes do parse em `ElementTree`.
- **Webhooks Criptografados (`HMAC-SHA256`)**: Assinatura `X-Union-Signature` verificada via `hmac.compare_digest` com tempo constante.
- **Guardrails de Saída LLM (`sanitize_llm_output`)**: Sanitiza tags `<script>`, atributos `on*=`, URIs `javascript:` e caracteres nulos oriundos de gateways públicos.
- **Zero Vazamento de Tokens em URL**: Mantida rejeição `HTTP 401` para `?access_token=` em PDFs; pré-carregamento utiliza header `Authorization` + `X-Tenant-Id` e `Blob URL` local.
- **PostgreSQL & Intrusão**: Proteção contra `StringDataRightTruncation` no logger de agentes (`processing_type[:48]`, `ai_provider_used[:78]`), rate-limit `RateLimiter`, RBAC `403` por tenant/papel e credenciais Fernet AES-128.
- **CI Secret Scanner**: Expandido em `.github/workflows/ci-cd.yml` com detecção de tokens `ghp_`, `AIzaSy`, `gsk_`, `sk-` e `Bearer`.

## 2. Isolamento de Projetos & Regra Zero n8n
- Nenhuma dependência externa do n8n em fluxos ou webhooks (`0% n8n`).
- Nenhuma modificação ou leitura nos arquivos/containers de outros projetos (o container `arena-play` no Coolify foi preservado intacto em `running:unknown` dentre as `11` apps).
