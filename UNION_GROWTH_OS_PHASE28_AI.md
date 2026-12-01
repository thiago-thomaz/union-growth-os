# UNION GROWTH OS — FASE 28: INTELIGÊNCIA ARTIFICIAL & MULTI-MOTOR (ZERO CUSTO)

## 1. Arquitetura Multi-Motor e Pollinations Public Free Gateway
- Adicionado o provedor **`pollinations_free`** (`PollinationsPublicProvider`, classe registrada em `PROVIDER_CLASSES`, endpoint `https://text.pollinations.ai/openai`) ao catálogo multimotor (agora **7 provedores** e **17 modelos**).
- **Classificação honesta**: Rotulado explicitamente como `VERIFIED_FREE` / **`COMMUNITY_FREE_BEST_EFFORT`** (`R$ 0,00`, sem chave obrigatória).
- **Resiliência e Contenção**: Timeout estrito (`6s` geração / `8s` teste), `1` retry controlado para `429/5xx`, circuit breaker de `90s` em `AIRouter` e cache de `180s`.
- **Guardrails de Integridade**: Função determinística `sanitize_llm_output()` remove `<script>`, handlers `on*=`, esquemas `javascript:`, bytes nulos e exige utilidade mínima antes de aceitar resposta pública.
- **Preservação de Política `FREE_ONLY`**: `route-execute` mantém prioridade aos provedores BYO gratuitos (`gemini`, `groq`, `openrouter`), bloqueia motores pagos (`openai`, `anthropic`, `openai_compatible` sem aprovação) e só usa fallback público quando solicitado ou via `allow_public_fallback=True`.

## 2. Orquestrador e Evidência Real em Produção
- `MultiProviderAIAdapter.generate_hybrid_insight()` passa a consultar o `AIRouter` persistido (`db=db`) usando credenciais criptografadas em Fernet e recorrendo ao `pollinations_free` quando habilitado (`ENABLE_FREE_PUBLIC_LLM=True`).
- Todos os 12 agentes continuam rastreáveis em `GET /api/v1/ai/benchmark` (`4 HYBRID`, `8 DETERMINISTIC`, `0 SIMULATED`, `R$ 0,00`), enriquecidos com `agent_insights_v2`.
- **Telemetria observada ao vivo (`GET /api/v1/ai/engines-telemetry`)**: No Tenant 1 após execução, `pollinations_free` registrou status `CONNECTED`, `3/3 ok`, latência média **`498.8ms`**, **`693` tokens**, custo **`R$ 0,0`**, circuit breaker fechado. Chave Gemini BYO segue aguardando substituição para eliminar `HTTP 402`.
