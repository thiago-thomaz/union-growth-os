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
  ACTIVE: "Ativa",
  PAUSED: "Pausada",
  SCHEDULED: "Agendada",
  EXECUTED: "Executada",
  COMPLETED: "Concluída",
  DONE: "Concluída",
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
  // Infraestrutura, Auditoria & Modelos de IA (Onda 1)
  PRODUCTION: "Produção",
  STABLE: "Estável",
  OPERATIONAL: "Operacional",
  DEGRADED: "Degradado",
  ATTENTION: "Atenção",
  HEALTHY: "Saudável",
  UNHEALTHY: "Instável",
  IN_PROGRESS: "Em andamento",
  REAL_PARTIAL: "Parcialmente real",
  AUTOEXECUTAVEL: "Autoexecutável",
  VALIDADO: "Validado",
  APPROVED: "Aprovado",
  ACCEPTED: "Aceito",
  PREVIEW_READY: "Pré-visualização pronta",
  ACTIVATED: "Ativada",
  READY: "Pronta",
  SUCCESS: "Concluído",
  ACQUISITION: "Aquisição",
  LAUNCH: "Lançamento",
  SEASONAL: "Sazonal",
  RETENTION: "Retenção",
  BRAND: "Marca",
  PERFORMANCE: "Performance",
  LANDING_PAGE: "Página de captura",
  SALES_PAGE: "Página de vendas",
  AD_COPY: "Texto de anúncio",
  EMAIL_SEQUENCE: "Sequência de e-mails",
  WHATSAPP_MESSAGE: "Mensagem WhatsApp",
  FREE_ONLY: "Somente Gratuito (Zero Custo)",
  OWNER_APPROVED: "Sob Aprovação do Dono",
  PENDING_API_KEY: "Aguardando chave API",
  VERIFIED_FREE: "Gratuito Verificado",
  STARTER: "Starter",
  PRO: "Pro",
  BUSINESS: "Business",
  ENTERPRISE: "Enterprise",
  REVENUE: "Receita",
  EXPENSE: "Despesa",
  AD_SPEND: "Investimento em Anúncios",
  STORYBOARD_ONLY: "Roteiro Visual",
  SCRIPT_ONLY: "Roteiro de Texto",
  PROMPT_ONLY: "Briefing Gerado",
  MONTHLY: "Mensal",
  QUARTERLY: "Trimestral",
  ANNUAL: "Anual",
  TECNICA: "Técnica",
  FUNCIONAL: "Funcional",
  IA: "Inteligência Artificial",
  INTEGRACOES: "Integrações",
  COMERCIAL: "Comercial",
  MARKETING: "Marketing",
  WHATSAPP: "WhatsApp",
  WEB: "Site / Web",
  GOOGLE: "Google",
  PAID_ADS: "Mídia Paga",
  ORGANIC: "Orgânico",
  REFERRAL: "Indicação",
  DIRECT: "Direto",
  NAO_DISPONIVEL: "Não disponível",
  // Union Local Leads AI
  NEW: "Novo",
  INCOMPLETE: "Incompleto",
  AWAITING_CONSENT: "Aguardando consentimento",
  AUTHORIZED: "Autorizado",
  CONTACTED: "Contatado",
  NEGOTIATING: "Em negociação",
  CONVERTED: "Convertido",
  NOT_INTERESTED: "Sem interesse",
  OPT_OUT: "Opt-out (bloqueado)",
  UNVERIFIED: "WhatsApp não verificado",
  SELF_REPORTED: "Informado pelo lead",
  CONSENT_RECORDED: "Consentimento registrado",
  GRANTED: "Autorizado",
  REVOKED: "Revogado",
  PENDING_CONFIGURATION: "Pendente de configuração oficial",
  PREPARED_MANUAL: "Link manual preparado",
  SENT: "Enviada",
  PROCESSING: "Processando",
  SKIPPED: "Ignorada (idempotente)",
  MOBILE: "Celular",
  FIXED_LINE: "Telefone fixo",
  FIXED_LINE_OR_MOBILE: "Fixo ou celular",
  TOLL_FREE: "0800 / Gratuito",
  VOIP: "VoIP",
  UNKNOWN: "Não identificado",
  INVALID: "Inválido",
  OPENSTREETMAP: "OpenStreetMap (Gratuito)",
  WEBSITE: "Site público (Gratuito)",
  DIRECTORY: "Diretório aberto",
  GOOGLE_PLACES: "Google Places Oficial",
  PHONE_MISSING: "Sem telefone",
  PHONE_FOUND: "Telefone encontrado (validar)",
  PHONE_SYNTACTICALLY_VALID: "Telefone válido (WhatsApp não verificado)",
  WHATSAPP_UNVERIFIED: "Telefone válido • WhatsApp não verificado",
  WHATSAPP_CONFIRMED: "WhatsApp confirmado",
  UNIQUE: "Único",
  POSSIBLE_DUPLICATE: "Possível duplicado",
  MERGED: "Unificado",
  QUEUED: "Na fila (horário comercial)",
  ACCEPTED_BY_PROVIDER: "Envio aceito pela API",
  DELIVERED: "Mensagem entregue",
  READ: "Mensagem lida",
  PREPARED: "Mensagem preparada",
  WHATSAPP_OPENED: "WhatsApp aberto",
  MANUAL_OPENED: "WhatsApp aberto",
  MANUAL_CONFIRMED_SENT: "Envio manual confirmado pelo usuário",
  FAILED: "Falha",
  RECEIVED_INBOUND: "Resposta recebida",
  RECORDED: "Registrado",
  NAO_CONFIGURADO: "Não configurado",
  AGUARDANDO_CREDENCIAIS: "Aguardando credenciais",
  AGUARDANDO_AUTORIZACAO_COBRANCA: "Aguardando autorização de cobrança",
  CONFIGURADO: "Configurado",
  TESTE_CONEXAO_APROVADO: "Teste de conexão aprovado",
  ERRO_CONFIGURACAO: "Erro de configuração",
  DESATIVADO: "Desativado",
  INTEGRACAO_OPERACIONAL: "Integração operacional",
  API_OFICIAL_CONECTADA: "API oficial conectada",
  CREDENCIAIS_AUSENTES: "Credenciais ausentes",
  CONFIGURACAO_INCOMPLETA: "Configuração incompleta",
  ERRO_AUTENTICACAO: "Erro de autenticação",
  NUMERO_EMPRESARIAL_PENDENTE: "Número empresarial pendente",
  TEMPLATE_PENDENTE: "Template pendente",
  MODO_ASSISTIDO: "Modo assistido",
  CONECTADO: "WhatsApp conectado",
  AGUARDANDO_QR: "Aguardando leitura do QR Code",
  ERRO_CONEXAO: "Erro de conexão",
  AUTHENTICATING: "Aguardando QR Code",
  WHATSAPP_EVOLUTION: "WhatsApp Conectado (Evolution)",
  CONSISTENCY_SCORE: "Consistência da Marca",
  CHECKED_ITEMS: "Itens Verificados",
  LEADS_SCORED: "Leads Pontuados",
  OVERALL_SCORE: "Nota SEO",
  TARGET_URL: "URL Auditada",
  TOTAL_GENERATED: "Peças Geradas",
  TOTAL_TASKS: "Tarefas Geradas",
  AUDIT_ID: "Auditoria",
  BATCH_ID: "Lote",
};

const AGENT_FRIENDLY_NAMES: Record<string, string> = {
  AGENT_01_CEO: "AI CEO (Estratégia)",
  AGENT_02_CMO: "AI CMO (Marketing)",
  AGENT_03_SEO: "Especialista SEO",
  AGENT_04_SOCIAL: "Social Media",
  AGENT_05_CREATIVE: "Diretor Criativo",
  AGENT_06_COPYWRITER: "Copywriter",
  AGENT_07_GROWTH: "Growth & CRO",
  AGENT_08_SALES: "Vendas & CRM",
  AGENT_09_COMPETITIVE: "Inteligência Competitiva",
  AGENT_10_FINANCE: "Financeiro & Performance",
  AGENT_10_CS: "Relacionamento & CS",
  AGENT_11_CS: "Customer Success",
  AGENT_11_CFO: "AI CFO (Financeiro)",
  AGENT_12_DATA_ANALYST: "Analista de Dados & Governança",
  AGENT_12_AUDIT: "Auditoria & Governança",
};

export function translateAgentLabel(agentId: string | null | undefined): string {
  if (!agentId) return "Sistema";
  const key = String(agentId).trim().toUpperCase();
  return AGENT_FRIENDLY_NAMES[key] || agentId;
}

export function translateEnumLabel(raw: string | null | undefined, fallback?: string): string {
  if (!raw) return fallback ?? "—";
  const key = String(raw).trim().toUpperCase();
  return ENUM_LABELS_PT[key] || fallback || String(raw);
}

/**
 * Calcula cores com contraste WCAG 2.2 AA (>= 4.5:1) para emblemas e monogramas com cor de marca customizável.
 */
export function getContrastBadgeColors(hexColor?: string | null): {
  backgroundColor: string;
  color: string;
  borderColor: string;
} {
  const clean = String(hexColor || "#6366F1").trim();
  const hexMatch = /^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/.exec(clean);
  let r = 99;
  let g = 102;
  let b = 241;
  if (hexMatch) {
    let h = hexMatch[1];
    if (h.length === 3) h = h.split("").map((c) => c + c).join("");
    r = parseInt(h.slice(0, 2), 16);
    g = parseInt(h.slice(2, 4), 16);
    b = parseInt(h.slice(4, 6), 16);
  }
  const lum = (rv: number, gv: number, bv: number) => {
    const ch = [rv, gv, bv].map((v) => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  };
  const ratio = (l1: number, l2: number) => (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);

  const lBg = lum(r, g, b);
  const ratioWhite = ratio(lBg, 1.0);
  const lDarkText = lum(15, 23, 42); // #0f172a
  const ratioDark = ratio(lBg, lDarkText);
  const originalHex = `#${r.toString(16).padStart(2, "0")}${g.toString(16).padStart(2, "0")}${b.toString(16).padStart(2, "0")}`;

  if (ratioWhite >= 4.6) {
    return { backgroundColor: originalHex, color: "#ffffff", borderColor: originalHex };
  }
  if (ratioDark >= 4.6) {
    return { backgroundColor: originalHex, color: "#0f172a", borderColor: originalHex };
  }
  // Faixa intermediária (ex.: #6366F1): escurece suavemente o fundo até atingir >= 5.1:1 com texto branco
  let factor = 0.85;
  let ar = r;
  let ag = g;
  let ab = b;
  for (let i = 0; i < 6; i++) {
    ar = Math.max(0, Math.round(r * factor));
    ag = Math.max(0, Math.round(g * factor));
    ab = Math.max(0, Math.round(b * factor));
    if (ratio(lum(ar, ag, ab), 1.0) >= 5.1) break;
    factor -= 0.1;
  }
  const safeBg = `#${ar.toString(16).padStart(2, "0")}${ag.toString(16).padStart(2, "0")}${ab.toString(16).padStart(2, "0")}`;
  return { backgroundColor: safeBg, color: "#ffffff", borderColor: originalHex };
}
