# UNION GROWTH OS — FASE 28: INTEGRAÇÕES GRATUITAS REAIS & MATRIZ GRANULAR

## 1. Preservação do Catálogo OAuth (18) + 5 Conectores Gratuitos Reais
- O endpoint legado `GET /api/v1/integrations` preserva exatamente os **18 conectores oficiais do catálogo** (mantendo compatibilidade com contratos legados).
- O sistema adiciona **`FREE_PUBLIC_CONNECTORS` (5 slots zero-key, R$ 0,00)** operacionais imediatamente sem OAuth proprietário:
  1. `public_seo_crawler`: Auditoria HTML real, `<title>`, `H1`, canonical, `robots.txt`, `sitemap.xml`, OpenGraph, JSON-LD e validade do certificado **SSL/TLS** (`run_public_seo_ssl_check`).
  2. `rss_atom_feeds`: Ingestão real de feeds **RSS 2.0 / Atom / Google News RSS** com sanitização XML anti-XXE (`fetch_rss_atom_feed`).
  3. `wordpress_rest`: Sonda pública WordPress `/wp-json/wp/v2/posts` (`fetch_wordpress_public_posts`), distinguindo API WP ativa de outros sites.
  4. `custom_webhooks`: Webhooks nativos com assinatura **HMAC-SHA256** e verificação timing-safe (`sign_and_verify_webhook_payload`) sem depender do n8n.
  5. `google_pagespeed_insights`: Consultor PageSpeed v5 resiliente a `HTTP 429` na cota pública anônima via contingência transparente por latência HTTP direta.

## 2. Matriz Granular (22 Conectores Únicos) & Audit Trail
- Endpoint `GET /api/v1/integrations/matrix` consolida os 18 conectores de catálogo + 4 novos conectores gratuitos públicos (evitando dupla contagem do PageSpeed).
- Distribuição real observada em produção (`Tenant 1` / `QA`): `OPERACIONAL: 4`, `PARCIAL: 1` (WordPress REST público em modo leitura), `PENDENTE_OAUTH: 15`, `PENDENTE_API_KEY: 2`, `BLOQUEADA: 0`.
- Toda sondagem grava registro persistente em `integration_audit_events` (`GET /api/v1/integrations/audit-logs`), comprovado em produção com tempos reais (`1ms` webhooks, `304ms` PageSpeed 429 fallback, `494ms` WP REST, `969ms` RSS feeds).
