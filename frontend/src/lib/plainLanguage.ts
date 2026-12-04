export type UIMode = "SIMPLE" | "ADVANCED";

/**
 * Seleciona linguagem acessível para empreendedores (Modo Simples) ou técnica detalhada (Modo Avançado).
 */
export function uiCopy(mode: UIMode, simpleText: string, advancedText: string): string {
  return mode === "SIMPLE" ? simpleText : advancedText;
}

const SIMPLE_TERM_REPLACEMENTS: [RegExp, string][] = [
  [/\bWebhook\b/gi, "Conectar ferramenta externa"],
  [/\bWebhooks\b/gi, "Conexões externas"],
  [/\bRate limit\b/gi, "Limite de solicitações"],
  [/\bProvider\b/gi, "Serviço de IA"],
  [/\bProviders\b/gi, "Serviços de IA"],
  [/\bTrigger\b/gi, "Quando essa automação deve começar"],
  [/\bDry-Run\b/gi, "Simular antes de ativar"],
  [/\bPayload\b/gi, "Dados enviados"],
];

/**
 * Traduz termos técnicos pontuais em textos informativos quando em Modo Simples,
 * mantendo exatamente o significado real sem simplificação enganosa.
 */
export function simplifyTechnicalText(text: string, mode: UIMode): string {
  if (!text || mode === "ADVANCED") return text;
  let out = text;
  for (const [pattern, replacement] of SIMPLE_TERM_REPLACEMENTS) {
    out = out.replace(pattern, replacement);
  }
  return out;
}

const ENUM_LABELS_PT: Record<string, string> = {
  // Status operacionais & aprovações
  PENDING: "Pendente",
  PENDING_REVIEW: "Aguardando revisão",
  PENDING_CREDENTIALS: "Pendente de credenciais",
  PENDING_HIGH_IMPACT_APPROVAL: "Aprovação crítica pendente",
  QUEUED: "Na fila",
  ACTIVE: "Ativa",
  PAUSED: "Pausada",
  SCHEDULED: "Agendada",
  EXECUTED: "Executada",
  COMPLETED: "Concluída",
  DONE: "Concluída",
  FAILED: "Falhou",
  BLOCKED: "Bloqueada",
  REJECTED: "Recusada",
  CANCELLED: "Cancelada",
  REPLANNED: "Replanejada",
  PLANNED: "Planejada",
  RESOLVED: "Resolvido",
  OPEN: "Aberto",
  WARNING: "Atenção",
  CRITICAL: "Crítica",
  HIGH: "Alta",
  MEDIUM: "Média",
  LOW: "Baixa",
  URGENT: "Urgente",
  // Origem & modos de IA
  HYBRID: "Híbrido (IA + Regras)",
  DETERMINISTIC: "Determinístico (Python)",
  SIMULATED: "Simulado",
  LLM: "LLM",
  // CRM & Marketing
  NEW_LEAD: "Novo lead",
  QUALIFICATION: "Qualificação",
  PROPOSAL: "Proposta enviada",
  NEGOTIATION: "Em negociação",
  CLOSED_WON: "Venda ganha",
  CLOSED_LOST: "Perdida",
  QUALIFIED: "Qualificado",
  INFORMATIONAL: "Informacional",
  TRANSACTIONAL: "Transacional",
  COMMERCIAL: "Comercial",
  NAVIGATIONAL: "Navegacional",
  CAROUSEL: "Carrossel",
  POST: "Post único",
  REELS_SHORT: "Reels / Short",
  VIDEO: "Vídeo",
  INSTAGRAM: "Instagram",
  FACEBOOK: "Facebook",
  LINKEDIN: "LinkedIn",
  TIKTOK: "TikTok",
  YOUTUBE: "YouTube",
  PINTEREST: "Pinterest",
  BLOG_SEO: "Blog / SEO",
  EMAIL_MARKETING: "E-mail marketing",
  SCHEDULER: "Agendador",
  UNCONFIGURED: "Não configurada",
  AUTHENTICATED: "Autenticada",
  CONNECTED: "Conectada e funcional",
  PARTIAL: "Parcial (cota pública)",
  ERROR: "Erro",
  DISCONNECTED: "Desativada",
  OPERACIONAL: "Operacional",
  CONECTADA: "Conectada",
  PARCIAL: "Parcial",
  PENDENTE_OAUTH: "Pendente OAuth",
  PENDENTE_API_KEY: "Pendente chave API",
  BLOQUEADA: "Bloqueada",
};

export function translateEnumLabel(raw: string | null | undefined, fallback?: string): string {
  if (!raw) return fallback ?? "—";
  const key = String(raw).trim().toUpperCase();
  return ENUM_LABELS_PT[key] || fallback || String(raw);
}
