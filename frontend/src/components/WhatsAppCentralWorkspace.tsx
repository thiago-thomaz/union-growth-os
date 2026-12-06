"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCopy,
  Clock,
  ExternalLink,
  FileCheck2,
  HelpCircle,
  History,
  ListChecks,
  MessageSquare,
  Phone,
  Play,
  Plus,
  RefreshCw,
  Search,
  Send,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Unplug,
} from "lucide-react";
import {
  EmptyState,
  FilterTabBar,
  MetricStrip,
  ModalShell,
  PageHeaderShell,
  SectionCard,
  StatusPill,
} from "@/components/DesignSystem";
import { formatDateBR } from "@/lib/formatters";
import { translateEnumLabel } from "@/lib/plainLanguage";

type WaTabId =
  | "overview"
  | "conversations"
  | "compose"
  | "templates"
  | "queue"
  | "history"
  | "settings";

export function WhatsAppCentralWorkspace({
  apiFetch,
  activeTenantId,
  meData,
  showNotice,
  onNavigate,
  preselectedLeadId,
  onClearPreselectedLead,
}: {
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  activeTenantId: number | null;
  meData: any;
  showNotice: (msg: string) => void;
  onNavigate: (view: any) => void;
  preselectedLeadId?: number | null;
  onClearPreselectedLead?: () => void;
}) {
  const [activeTab, setActiveTab] = useState<WaTabId>(preselectedLeadId ? "compose" : "overview");
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string>("");
  const [helpOpen, setHelpOpen] = useState(false);

  const [hubData, setHubData] = useState<any>(null);
  const [leads, setLeads] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [queueItems, setQueueItems] = useState<any[]>([]);
  const [suppressionItems, setSuppressionItems] = useState<any[]>([]);
  const [routines, setRoutines] = useState<any[]>([]);
  const [config, setConfig] = useState<any>(null);
  const [cfgDraft, setCfgDraft] = useState<any>(null);

  // Conversas
  const [selectedConvLeadId, setSelectedConvLeadId] = useState<number | null>(null);

  // Fluxo Nova Mensagem (8 Etapas)
  const [composeLeadSearch, setComposeLeadSearch] = useState("");
  const [composeLeadId, setComposeLeadId] = useState<number | null>(preselectedLeadId || null);
  const [composeLeadDetail, setComposeLeadDetail] = useState<any>(null);
  const [composeTplId, setComposeTplId] = useState<string>("");
  const [composeCustomMsg, setComposeCustomMsg] = useState("");
  const [composePreviewText, setComposePreviewText] = useState("");
  const [composeChannelChoice, setComposeChannelChoice] = useState<"AUTO" | "MANUAL">("AUTO");
  const [composeConfirmedCheck, setComposeConfirmedCheck] = useState(false);
  const [composeResult, setComposeResult] = useState<any>(null);

  // Registro rápido de consentimento LGPD na Etapa 3
  const [consentSource, setConsentSource] = useState("Autorização recebida do responsável");
  const [consentEvidence, setConsentEvidence] = useState("Aceite comercial registrado no atendimento");
  const [consentPurpose, setConsentPurpose] = useState("Envio de proposta e atendimento comercial autorizado via WhatsApp");

  // Histórico filtro
  const [historyFilter, setHistoryFilter] = useState<string>("ALL");

  // Modelos
  const [tplModalOpen, setTplModalOpen] = useState(false);
  const [editingTpl, setEditingTpl] = useState<any>(null);
  const [tplName, setTplName] = useState("");
  const [tplObjective, setTplObjective] = useState("");
  const [tplCategoryKey, setTplCategoryKey] = useState("PRESENTATION");
  const [tplBody, setTplBody] = useState(
    "Olá {{nome_empresa}}, sou {{nome_operador}} ({{cidade}}). Sobre serviços de {{categoria}}, posso ajudar? Responda SAIR para cancelar."
  );
  const [previewTextByTpl, setPreviewTextByTpl] = useState<Record<number, string>>({});

  // Assistente Configuração Meta API
  const [waPnId, setWaPnId] = useState("");
  const [waWabaId, setWaWabaId] = useState("");
  const [waToken, setWaToken] = useState("");
  const [waAppSecret, setWaAppSecret] = useState("");
  const [waVerifyToken, setWaVerifyToken] = useState("");

  const loadWhatsAppData = useCallback(async () => {
    setLoading(true);
    try {
      const [hRes, lRes, tRes, qRes, sRes, rRes, cRes] = await Promise.all([
        apiFetch("/api/v1/local-leads/whatsapp/status"),
        apiFetch("/api/v1/local-leads?limit=250"),
        apiFetch("/api/v1/local-leads/templates"),
        apiFetch("/api/v1/local-leads/queue"),
        apiFetch("/api/v1/local-leads/suppression"),
        apiFetch("/api/v1/local-leads/routines"),
        apiFetch("/api/v1/local-leads/config"),
      ]);
      setHubData(hRes);
      setLeads(lRes?.items || []);
      setTemplates(tRes?.items || []);
      setQueueItems(qRes?.items || []);
      setSuppressionItems(sRes?.items || []);
      setRoutines(rRes?.items || []);
      setConfig(cRes);
      setCfgDraft((prev: any) =>
        prev || {
          ...cRes,
          operator_phone: cRes?.operator_phone_e164 || "",
        }
      );
      if (hRes?.conversations?.length > 0 && !selectedConvLeadId) {
        setSelectedConvLeadId(hRes.conversations[0].lead_id);
      }
    } catch (err: any) {
      showNotice(err?.message || "Erro ao carregar Central de WhatsApp.");
    } finally {
      setLoading(false);
    }
  }, [apiFetch, selectedConvLeadId, showNotice]);

  useEffect(() => {
    loadWhatsAppData();
  }, [loadWhatsAppData, activeTenantId]);

  useEffect(() => {
    if (preselectedLeadId) {
      setComposeLeadId(preselectedLeadId);
      setActiveTab("compose");
      setComposeResult(null);
      setComposeConfirmedCheck(false);
      onClearPreselectedLead?.();
    }
  }, [preselectedLeadId, onClearPreselectedLead]);

  const loadComposeLeadDetail = useCallback(
    async (leadId: number | null) => {
      if (!leadId) {
        setComposeLeadDetail(null);
        return;
      }
      try {
        const d = await apiFetch(`/api/v1/local-leads/${leadId}`);
        setComposeLeadDetail(d);
      } catch {
        setComposeLeadDetail(null);
      }
    },
    [apiFetch]
  );

  useEffect(() => {
    loadComposeLeadDetail(composeLeadId);
  }, [composeLeadId, loadComposeLeadDetail]);

  const waStatus = hubData?.whatsapp_status || {};
  const waMetrics = hubData?.metrics || {};
  const isOfficialConnected = waStatus?.status === "CONNECTED";

  const approvedTemplates = useMemo(
    () => templates.filter((t) => t.approved_by_operator && t.is_active),
    [templates]
  );

  // Atualiza prévia na Etapa 5
  useEffect(() => {
    const opName = meData?.user?.full_name || meData?.user?.email?.split("@")[0] || "Equipe Comercial";
    if (composeCustomMsg.trim()) {
      setComposePreviewText(composeCustomMsg.trim());
      return;
    }
    if (composeTplId && composeLeadDetail) {
      const tpl = templates.find((t) => String(t.id) === composeTplId);
      if (tpl) {
        const rendered = String(tpl.body_text || "")
          .replace(/\{\{\s*nome_empresa\s*\}\}/g, composeLeadDetail.business_name || "")
          .replace(/\{\{\s*categoria\s*\}\}/g, composeLeadDetail.category || "")
          .replace(/\{\{\s*cidade\s*\}\}/g, composeLeadDetail.city || "")
          .replace(/\{\{\s*nome_operador\s*\}\}/g, opName);
        setComposePreviewText(rendered);
        return;
      }
    }
    if (composeLeadDetail) {
      setComposePreviewText(
        `Olá ${composeLeadDetail.business_name}, contato autorizado de ${opName} (${composeLeadDetail.city}). Caso não deseje receber mensagens, responda SAIR.`
      );
    } else {
      setComposePreviewText("");
    }
  }, [composeCustomMsg, composeTplId, composeLeadDetail, templates, meData]);

  const filteredComposeLeads = useMemo(() => {
    const term = composeLeadSearch.trim().toLowerCase();
    return leads.filter((l) => {
      if (!term) return true;
      return (
        String(l.business_name || "").toLowerCase().includes(term) ||
        String(l.phone_e164 || l.phone_original || "").toLowerCase().includes(term) ||
        String(l.city || "").toLowerCase().includes(term)
      );
    });
  }, [leads, composeLeadSearch]);

  const selectedConversation = useMemo(() => {
    const list = hubData?.conversations || [];
    return list.find((c: any) => c.lead_id === selectedConvLeadId) || list[0] || null;
  }, [hubData?.conversations, selectedConvLeadId]);

  const filteredHistory = useMemo(() => {
    const list = hubData?.history || [];
    if (historyFilter === "ALL") return list;
    if (historyFilter === "INBOUND") return list.filter((h: any) => h.direction === "INBOUND");
    return list.filter((h: any) => h.delivery_status === historyFilter || h.status === historyFilter);
  }, [hubData?.history, historyFilter]);

  const copyText = async (txt: string, label = "Texto copiado!") => {
    try {
      await navigator.clipboard.writeText(txt);
      showNotice(label);
    } catch {
      showNotice("Copie manualmente o conteúdo exibido.");
    }
  };

  const handleSaveWhatsAppConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!waPnId.trim()) {
      showNotice("Informe o ID do número comercial (Phone Number ID).");
      return;
    }
    setBusyAction("save_wa");
    try {
      const res = await apiFetch("/api/v1/local-leads/whatsapp/configure", {
        method: "POST",
        body: JSON.stringify({
          phone_number_id: waPnId.trim(),
          waba_id: waWabaId.trim(),
          access_token: waToken.trim(),
          app_secret: waAppSecret.trim(),
          verify_token: waVerifyToken.trim(),
        }),
      });
      setWaToken("");
      setWaAppSecret("");
      showNotice(res?.message || "Configuração WhatsApp salva e validada.");
      await loadWhatsAppData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao configurar WhatsApp Cloud API.");
    } finally {
      setBusyAction("");
    }
  };

  const handleTestWhatsApp = async () => {
    setBusyAction("test_wa");
    try {
      const res = await apiFetch("/api/v1/local-leads/whatsapp/test", { method: "POST" });
      showNotice(res?.message || "Teste de conexão executado.");
      await loadWhatsAppData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao testar conexão WhatsApp.");
    } finally {
      setBusyAction("");
    }
  };

  const handleDisconnectWhatsApp = async () => {
    setBusyAction("disc_wa");
    try {
      await apiFetch("/api/v1/local-leads/whatsapp/disconnect", { method: "POST" });
      showNotice("WhatsApp desconectado. Operação alterada para Modo Assistido.");
      await loadWhatsAppData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao desconectar WhatsApp.");
    } finally {
      setBusyAction("");
    }
  };

  const handleQuickGrantConsent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!composeLeadDetail) return;
    setBusyAction("grant_consent");
    try {
      await apiFetch(`/api/v1/local-leads/${composeLeadDetail.id}/consent`, {
        method: "POST",
        body: JSON.stringify({
          consent_status: "GRANTED",
          consent_source: consentSource,
          consent_evidence: consentEvidence,
          purpose: consentPurpose,
        }),
      });
      showNotice("Consentimento LGPD registrado com trilha auditável.");
      await loadComposeLeadDetail(composeLeadDetail.id);
      await loadWhatsAppData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao registrar consentimento.");
    } finally {
      setBusyAction("");
    }
  };

  const handleConfirmSendStep8 = async () => {
    if (!composeLeadDetail) {
      showNotice("Etapa 1: selecione uma empresa ou contato.");
      return;
    }
    if (!composeLeadDetail.phone_e164) {
      showNotice("Etapa 2: contato sem telefone válido para WhatsApp.");
      return;
    }
    if (composeLeadDetail.whatsapp_status !== "CONSENT_RECORDED" || composeLeadDetail.status === "OPT_OUT") {
      showNotice("Etapa 3: é necessário consentimento LGPD ativo antes do envio.");
      return;
    }
    if (!composePreviewText.trim()) {
      showNotice("Etapa 4: selecione um modelo ou escreva uma mensagem.");
      return;
    }
    if (!composeConfirmedCheck) {
      showNotice("Etapa 7: marque a caixa de revisão do destinatário para liberar CONFIRMAR ENVIO.");
      return;
    }

    const useOfficial = isOfficialConnected && composeChannelChoice === "AUTO";
    const channel = useOfficial ? "WHATSAPP_OFFICIAL" : "WHATSAPP_MANUAL_LINK";

    setBusyAction("send_step8");
    try {
      const res = await apiFetch(`/api/v1/local-leads/${composeLeadDetail.id}/interact`, {
        method: "POST",
        body: JSON.stringify({
          channel,
          interaction_type: useOfficial ? "OFFICIAL_WABA_SEND" : "ASSISTED_MANUAL_PREPARE",
          template_id: composeTplId && !composeCustomMsg.trim() ? Number(composeTplId) : null,
          custom_message: composePreviewText,
          operator_name: meData?.user?.full_name || meData?.user?.email?.split("@")[0] || "Equipe",
          confirm_send: true,
        }),
      });
      setComposeResult(res);
      showNotice(
        res?.message ||
          (useOfficial
            ? "Mensagem aceita na fila da API oficial Meta."
            : "Mensagem preparada no Modo Assistido (abra o WhatsApp e confirme após enviar).")
      );
      await loadComposeLeadDetail(composeLeadDetail.id);
      await loadWhatsAppData();
    } catch (err: any) {
      showNotice(err?.message || "Bloqueio de conformidade ao confirmar envio.");
    } finally {
      setBusyAction("");
    }
  };

  const handleConfirmManualSent = async (interactionId: number) => {
    setBusyAction(`manual_ok_${interactionId}`);
    try {
      const res = await apiFetch(`/api/v1/local-leads/interactions/${interactionId}/confirm-manual-sent`, {
        method: "POST",
        body: JSON.stringify({ note: "Confirmado pelo operador na Central de WhatsApp" }),
      });
      showNotice(res?.message || "Envio manual confirmado no histórico.");
      if (composeResult?.interaction_id === interactionId) {
        setComposeResult({ ...composeResult, status: "SENT", delivery_status: "MANUAL_CONFIRMED_SENT" });
      }
      await loadComposeLeadDetail(composeLeadId);
      await loadWhatsAppData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao confirmar envio manual.");
    } finally {
      setBusyAction("");
    }
  };

  const handleSaveTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusyAction("save_tpl");
    try {
      if (editingTpl) {
        await apiFetch(`/api/v1/local-leads/templates/${editingTpl.id}`, {
          method: "PUT",
          body: JSON.stringify({ name: tplName, objective: tplObjective, body_text: tplBody }),
        });
        showNotice("Modelo atualizado. Aprove a nova versão antes de enviar.");
      } else {
        await apiFetch("/api/v1/local-leads/templates", {
          method: "POST",
          body: JSON.stringify({
            name: tplName,
            objective: tplObjective,
            category_key: tplCategoryKey,
            body_text: tplBody,
          }),
        });
        showNotice("Modelo criado. Aprove para liberar nas mensagens.");
      }
      setTplModalOpen(false);
      setEditingTpl(null);
      await loadWhatsAppData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar modelo.");
    } finally {
      setBusyAction("");
    }
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cfgDraft) return;
    setBusyAction("save_cfg");
    try {
      const saved = await apiFetch("/api/v1/local-leads/config", {
        method: "PUT",
        body: JSON.stringify({
          default_city: cfgDraft.default_city || "São Paulo",
          default_state: cfgDraft.default_state || "SP",
          default_country: cfgDraft.default_country || "Brasil",
          default_radius_km: Number(cfgDraft.default_radius_km) || 15,
          operator_phone: cfgDraft.operator_phone || "",
          business_hours_start: cfgDraft.business_hours_start || "08:00",
          business_hours_end: cfgDraft.business_hours_end || "18:00",
          business_days: cfgDraft.business_days || [0, 1, 2, 3, 4],
          timezone_name: cfgDraft.timezone_name || "America/Sao_Paulo",
          daily_message_limit: Number(cfgDraft.daily_message_limit) || 30,
          hourly_message_limit: Number(cfgDraft.hourly_message_limit) || 10,
          global_messaging_paused: Boolean(cfgDraft.global_messaging_paused),
          auto_send_enabled: Boolean(cfgDraft.auto_send_enabled),
          auto_followup_enabled: Boolean(cfgDraft.auto_followup_enabled),
          auto_followup_daily_limit: Number(cfgDraft.auto_followup_daily_limit) || 10,
          auto_followup_delay_hours: Number(cfgDraft.auto_followup_delay_hours) || 24,
          retention_days: Number(cfgDraft.retention_days) || 180,
        }),
      });
      setConfig(saved);
      setCfgDraft({ ...saved, operator_phone: saved.operator_phone_e164 || "" });
      showNotice("Regras operacionais, automações e limites LGPD salvos.");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar regras.");
    } finally {
      setBusyAction("");
    }
  };

  const statusBadgeClass = (st: string) => {
    const s = String(st || "").toUpperCase();
    if (s === "OPT_OUT" || s === "BLOCKED" || s === "FAILED" || s === "ERRO_AUTENTICACAO") {
      return "bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)]";
    }
    if (
      s === "DELIVERED" ||
      s === "READ" ||
      s === "MANUAL_CONFIRMED_SENT" ||
      s === "CONSENT_RECORDED" ||
      s === "INTEGRACAO_OPERACIONAL" ||
      s === "API_OFICIAL_CONECTADA" ||
      s === "CONNECTED" ||
      s === "COMPLETED"
    ) {
      return "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]";
    }
    if (s === "ACCEPTED_BY_PROVIDER" || s === "SENT" || s === "RECEIVED_INBOUND") {
      return "bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)]";
    }
    if (
      s === "MANUAL_OPENED" ||
      s === "PREPARED_MANUAL" ||
      s === "PENDING_CONFIGURATION" ||
      s === "QUEUED" ||
      s === "CONFIGURACAO_INCOMPLETA" ||
      s === "NUMERO_EMPRESARIAL_PENDENTE" ||
      s === "TEMPLATE_PENDENTE"
    ) {
      return "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]";
    }
    return "bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)]";
  };

  const canStep2 = Boolean(composeLeadDetail?.phone_e164);
  const canStep3 = Boolean(
    composeLeadDetail?.whatsapp_status === "CONSENT_RECORDED" && composeLeadDetail?.status !== "OPT_OUT"
  );
  const canStep8 = Boolean(composeLeadDetail && canStep2 && canStep3 && composePreviewText.trim() && composeConfirmedCheck);

  return (
    <div className="space-y-6">
      <PageHeaderShell
        kicker="Comercial • Comunicação Oficial & LGPD"
        title="Central de WhatsApp"
        subtitle="Gerencie conversas, prepare mensagens passo a passo com consentimento LGPD, acompanhe entregas reais ou utilize o Modo Assistido sem custos."
        badges={
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill
              status={isOfficialConnected ? "EXECUTED" : waStatus?.connection_state === "ERRO_AUTENTICACAO" ? "FAILED" : "NEEDS_CREDENTIALS"}
              label={waStatus?.connection_state_label || (isOfficialConnected ? "API oficial conectada" : "Modo assistido")}
            />
            <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)]">
              {waStatus?.auto_send_enabled ? "API Oficial Operacional" : "Modo Assistido (wa.me manual)"}
            </span>
          </div>
        }
        actions={
          <>
            <button
              type="button"
              onClick={() => onNavigate("local_leads")}
              className="px-3.5 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
            >
              <Search className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Buscar Empresas</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("settings")}
              className="px-3.5 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
            >
              <Settings className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Configuração</span>
            </button>
            <button
              type="button"
              onClick={() => setHelpOpen(true)}
              className="px-3 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)] inline-flex items-center gap-1"
              aria-label="Ajuda contextual Central de WhatsApp"
            >
              <HelpCircle className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Ajuda</span>
            </button>
            <button
              type="button"
              onClick={loadWhatsAppData}
              className="px-3 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
              aria-label="Atualizar dados do WhatsApp"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            </button>
          </>
        }
      />

      {/* Indicadores somente com métricas comprovadas */}
      <MetricStrip
        items={[
          {
            key: "accepted",
            label: "Aceitas pelo Provedor",
            value: waMetrics.accepted_by_provider ?? 0,
            subtext: `${waMetrics.manual_confirmed_sent ?? 0} manuais confirmadas`,
            origin: "REAL",
            source: "Meta Cloud API / Operador",
            icon: <Send className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "delivered",
            label: "Entregues (Comprovadas)",
            value: waMetrics.delivered ?? 0,
            subtext: `${waMetrics.read ?? 0} mensagens lidas`,
            origin: "REAL",
            source: "Webhook Meta",
            icon: <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "pending",
            label: "Pendentes na Fila",
            value: waMetrics.pending ?? 0,
            subtext: `${waMetrics.manual_prepared ?? 0} links aguardando confirmação`,
            origin: "REAL",
            source: "Fila Comercial",
            icon: <Clock className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "failed",
            label: "Com Falha",
            value: waMetrics.failed ?? 0,
            subtext: `${waMetrics.inbound_replies ?? 0} respostas recebidas`,
            origin: "REAL",
            source: "Trilha Auditável",
            icon: <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />,
          },
        ]}
      />

      {/* 7 Abas Obrigatórias */}
      <FilterTabBar
        ariaLabel="Abas da Central de WhatsApp"
        activeId={activeTab}
        onChange={(id) => setActiveTab(id as WaTabId)}
        tabs={[
          { id: "overview", label: "Visão geral", icon: <Sparkles className="w-3.5 h-3.5" /> },
          { id: "conversations", label: "Conversas", count: (hubData?.conversations || []).length, icon: <MessageSquare className="w-3.5 h-3.5" /> },
          { id: "compose", label: "Nova mensagem", icon: <Send className="w-3.5 h-3.5" /> },
          { id: "templates", label: "Modelos", count: templates.length, icon: <FileCheck2 className="w-3.5 h-3.5" /> },
          { id: "queue", label: "Fila", count: queueItems.length, icon: <ListChecks className="w-3.5 h-3.5" /> },
          { id: "history", label: "Histórico", count: (hubData?.history || []).length, icon: <History className="w-3.5 h-3.5" /> },
          { id: "settings", label: "Configurações", icon: <Settings className="w-3.5 h-3.5" /> },
        ]}
      />

      {/* ABA 1: VISÃO GERAL */}
      {activeTab === "overview" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 text-xs">
          <div className="lg:col-span-7 space-y-4">
            <SectionCard
              title="Diagnóstico Atual da Integração"
              subtitle="Status transparente da API Oficial Meta versus operação imediata em Modo Assistido."
              action={
                <button
                  type="button"
                  onClick={() => setActiveTab("compose")}
                  className="px-3.5 py-2 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold inline-flex items-center gap-1.5"
                >
                  <Send className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Preparar Nova Mensagem</span>
                </button>
              }
            >
              <div className="space-y-4">
                <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="text-sm font-semibold text-[var(--ug-text-primary)]">
                      {waStatus?.connection_state_label || "Modo Assistido"}
                    </div>
                    <p className="text-[var(--ug-text-secondary)]">{waStatus?.notice}</p>
                    {waStatus?.last_error && (
                      <p className="text-[var(--ug-danger-fg)] font-medium">Último diagnóstico: {waStatus.last_error}</p>
                    )}
                  </div>
                  <span className={`px-2.5 py-1 rounded-full font-semibold ${statusBadgeClass(waStatus?.connection_state || "MODO_ASSISTIDO")}`}>
                    {translateEnumLabel(waStatus?.connection_state || "MODO_ASSISTIDO")}
                  </span>
                </div>

                <div className="space-y-2.5">
                  <div className="font-semibold text-[var(--ug-text-primary)]">Checklist de Funcionamento</div>
                  {(waStatus?.setup_steps || []).map((st: any) => (
                    <div key={st.key} className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex items-start justify-between gap-3">
                      <div className="space-y-0.5">
                        <div className="font-semibold text-[var(--ug-text-primary)]">
                          {st.step}. {st.title}
                        </div>
                        <div className="text-[var(--ug-text-muted)]">{st.description}</div>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded-full font-medium shrink-0 ${
                          st.done ? "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]" : "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]"
                        }`}
                      >
                        {st.done ? "Pronto" : "Pendente"}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </SectionCard>
          </div>

          <div className="lg:col-span-5 space-y-4">
            <SectionCard title="Como enviar hoje sem complicação" subtitle="Dois modos 100% conformes com a Meta e a LGPD.">
              <div className="space-y-3">
                <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] space-y-1">
                  <div className="font-semibold text-[var(--ug-text-primary)]">1. Modo Assistido (Gratuito e Imediato)</div>
                  <p className="text-[var(--ug-text-muted)] leading-relaxed">
                    Mesmo sem credenciais da Meta API, você escolhe a empresa, confirma o consentimento LGPD, gera a mensagem personalizada e abre o WhatsApp com um clique. Nada é marcado como enviado sem sua confirmação.
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] space-y-1">
                  <div className="font-semibold text-[var(--ug-text-primary)]">2. API Oficial Meta Cloud API</div>
                  <p className="text-[var(--ug-text-muted)] leading-relaxed">
                    Com Token Permanente e Phone Number ID configurados na aba Configurações, o envio é processado com idempotência, controle de horário comercial e confirmação real de entregue e lido via webhook.
                  </p>
                </div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setActiveTab("settings")}
                    className="px-3.5 py-2 min-h-[36px] rounded-lg bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)] font-semibold"
                  >
                    Abrir Assistente de Configuração
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate("local_leads")}
                    className="px-3.5 py-2 min-h-[36px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                  >
                    Ir para Prospecção Inteligente
                  </button>
                </div>
              </div>
            </SectionCard>
          </div>
        </div>
      )}

      {/* ABA 2: CONVERSAS */}
      {activeTab === "conversations" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 text-xs">
          <div className="lg:col-span-5">
            <SectionCard title="Conversas com Empresas" subtitle="Selecione uma empresa para ver interações reais.">
              {(hubData?.conversations || []).length === 0 ? (
                <EmptyState
                  icon={<MessageSquare className="w-5 h-5" />}
                  title="Nenhuma conversa iniciada ainda"
                  description="Use a aba 'Nova mensagem' para preparar seu primeiro contato com consentimento registrado."
                  actionLabel="Iniciar Nova Mensagem"
                  onAction={() => setActiveTab("compose")}
                />
              ) : (
                <div className="space-y-2 max-h-[540px] overflow-y-auto">
                  {(hubData?.conversations || []).map((c: any) => (
                    <button
                      key={c.lead_id}
                      type="button"
                      onClick={() => setSelectedConvLeadId(c.lead_id)}
                      className={`w-full text-left p-3 rounded-xl border transition space-y-1 ${
                        selectedConversation?.lead_id === c.lead_id
                          ? "bg-[var(--ug-accent-soft)] border-[var(--ug-accent-border)]"
                          : "bg-[var(--ug-surface-2)] border-transparent hover:bg-[var(--ug-surface-hover)]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--ug-text-primary)] truncate">{c.business_name}</span>
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium shrink-0 ${statusBadgeClass(c.last_delivery_status)}`}>
                          {translateEnumLabel(c.last_delivery_status)}
                        </span>
                      </div>
                      <div className="font-mono text-[var(--ug-text-muted)]">{c.phone_e164 || "Sem telefone"}</div>
                      <div className="text-[var(--ug-text-secondary)] truncate">{c.last_message_preview}</div>
                    </button>
                  ))}
                </div>
              )}
            </SectionCard>
          </div>

          <div className="lg:col-span-7">
            <SectionCard
              title={selectedConversation ? selectedConversation.business_name : "Linha do Tempo da Conversa"}
              subtitle={
                selectedConversation
                  ? `${selectedConversation.phone_e164 || "Sem telefone"} • ${translateEnumLabel(selectedConversation.phone_verification_status)}`
                  : "Selecione uma conversa ao lado."
              }
              action={
                selectedConversation && (
                  <button
                    type="button"
                    onClick={() => {
                      setComposeLeadId(selectedConversation.lead_id);
                      setActiveTab("compose");
                    }}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                  >
                    Nova Mensagem
                  </button>
                )
              }
            >
              {!selectedConversation ? (
                <p className="text-[var(--ug-text-muted)]">Nenhuma conversa selecionada.</p>
              ) : (
                <div className="space-y-3 max-h-[500px] overflow-y-auto">
                  {(selectedConversation.messages || []).map((m: any) => (
                    <div
                      key={m.id}
                      className={`p-3.5 rounded-xl border space-y-1.5 ${
                        m.direction === "INBOUND"
                          ? "bg-[var(--ug-bg)] border-[var(--ug-border)]"
                          : "bg-[var(--ug-surface-2)] border-[var(--ug-border-subtle)]"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--ug-text-primary)]">
                          {m.direction === "INBOUND" ? "Resposta do Cliente" : `Enviada (${m.channel === "WHATSAPP_MANUAL_LINK" ? "Modo Assistido" : "API Oficial"})`}
                        </span>
                        <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(m.delivery_status)}`}>
                          {translateEnumLabel(m.delivery_status)}
                        </span>
                      </div>
                      <p className="text-[var(--ug-text-secondary)] whitespace-pre-wrap">{m.message_preview}</p>
                      {m.error_detail && <p className="text-[var(--ug-danger-fg)]">{m.error_detail}</p>}
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[var(--ug-text-muted)]">
                        <span>{formatDateBR(m.created_at, true)}</span>
                        {m.channel === "WHATSAPP_MANUAL_LINK" && !m.confirmed_by_operator && m.delivery_status === "MANUAL_OPENED" && (
                          <button
                            type="button"
                            disabled={busyAction === `manual_ok_${m.id}`}
                            onClick={() => handleConfirmManualSent(m.id)}
                            className="px-2.5 py-1 min-h-[32px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                          >
                            Confirmar que enviei manualmente
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </SectionCard>
          </div>
        </div>
      )}

      {/* ABA 3: NOVA MENSAGEM (8 ETAPAS OBRIGATÓRIAS) */}
      {activeTab === "compose" && (
        <div className="space-y-4 text-xs">
          <SectionCard
            title="Enviar Mensagem Guiada em 8 Etapas"
            subtitle="Fluxo protegido por verificação de telefone, consentimento LGPD e confirmação explícita antes de qualquer envio."
          >
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              {/* Coluna esquerda: Etapas 1 a 4 */}
              <div className="lg:col-span-7 space-y-4">
                {/* ETAPA 1 */}
                <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-2.5">
                  <div className="font-semibold text-sm text-[var(--ug-text-primary)]">ETAPA 1 — Selecionar contato</div>
                  <input
                    type="text"
                    aria-label="Pesquisar empresa ou telefone para mensagem"
                    value={composeLeadSearch}
                    onChange={(e) => setComposeLeadSearch(e.target.value)}
                    placeholder="Filtrar empresa por nome, cidade ou telefone..."
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                  <select
                    aria-label="Selecionar contato"
                    value={composeLeadId ? String(composeLeadId) : ""}
                    onChange={(e) => {
                      setComposeLeadId(e.target.value ? Number(e.target.value) : null);
                      setComposeResult(null);
                      setComposeConfirmedCheck(false);
                    }}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  >
                    <option value="">Escolha uma empresa descoberta...</option>
                    {filteredComposeLeads.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.business_name} • {l.city} {l.phone_e164 ? `(${l.phone_e164})` : "(Sem telefone)"}
                      </option>
                    ))}
                  </select>
                </div>

                {/* ETAPA 2 */}
                <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-2">
                  <div className="font-semibold text-sm text-[var(--ug-text-primary)]">ETAPA 2 — Verificar telefone</div>
                  {!composeLeadDetail ? (
                    <p className="text-[var(--ug-text-muted)]">Selecione uma empresa na Etapa 1 para inspecionar o telefone.</p>
                  ) : (
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-1.5">
                          <Phone className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                          <span>{composeLeadDetail.phone_e164 || composeLeadDetail.phone_original || "Nenhum telefone informado"}</span>
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full font-medium ${
                            composeLeadDetail.whatsapp_confirmed
                              ? "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]"
                              : canStep2
                                ? "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]"
                                : "bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)]"
                          }`}
                        >
                          {translateEnumLabel(composeLeadDetail.phone_verification_status)}
                        </span>
                      </div>
                      <p className="text-[var(--ug-text-muted)]">
                        {canStep2
                          ? composeLeadDetail.whatsapp_confirmed
                            ? "Número confirmado com entrega/resposta real anterior pelo WhatsApp."
                            : "Telefone sintaticamente válido no padrão internacional; a existência de conta WhatsApp será confirmada apenas na interação oficial."
                          : "Este contato não possui telefone válido. Adicione ou enriqueça o telefone do site oficial em Prospecção Inteligente."}
                      </p>
                    </div>
                  )}
                </div>

                {/* ETAPA 3 */}
                <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm text-[var(--ug-text-primary)]">ETAPA 3 — Verificar consentimento (LGPD)</span>
                    {composeLeadDetail && (
                      <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(composeLeadDetail.whatsapp_status)}`}>
                        {translateEnumLabel(composeLeadDetail.whatsapp_status)}
                      </span>
                    )}
                  </div>
                  {!composeLeadDetail ? (
                    <p className="text-[var(--ug-text-muted)]">Aguardando seleção do contato.</p>
                  ) : composeLeadDetail.status === "OPT_OUT" || composeLeadDetail.whatsapp_status === "OPT_OUT" ? (
                    <div className="p-3 rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium">
                      Contato em lista de bloqueio (Opt-out). Comunicação proibida conforme LGPD.
                    </div>
                  ) : canStep3 ? (
                    <div className="p-3 rounded-lg bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)] font-medium flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 shrink-0" aria-hidden="true" />
                      <span>Consentimento verificável ativo registrado. Envio autorizado dentro dos limites.</span>
                    </div>
                  ) : (
                    <form onSubmit={handleQuickGrantConsent} className="space-y-2 p-3 rounded-lg ug-card">
                      <div className="text-[var(--ug-warning-fg)] font-medium">
                        Contato ainda sem consentimento registrado. Se o responsável já autorizou o contato, registre a evidência abaixo:
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <input
                          type="text"
                          value={consentSource}
                          onChange={(e) => setConsentSource(e.target.value)}
                          placeholder="Origem da autorização"
                          required
                          className="min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                        />
                        <input
                          type="text"
                          value={consentEvidence}
                          onChange={(e) => setConsentEvidence(e.target.value)}
                          placeholder="Evidência (ex: Formulário #123)"
                          required
                          className="min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                        />
                      </div>
                      <button
                        type="submit"
                        disabled={busyAction === "grant_consent"}
                        className="px-3 py-1.5 min-h-[34px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                      >
                        {busyAction === "grant_consent" ? "Registrando..." : "Registrar Autorização LGPD"}
                      </button>
                    </form>
                  )}
                </div>

                {/* ETAPA 4 */}
                <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-2.5">
                  <div className="font-semibold text-sm text-[var(--ug-text-primary)]">ETAPA 4 — Selecionar ou escrever mensagem</div>
                  <select
                    aria-label="Escolher modelo aprovado"
                    value={composeTplId}
                    onChange={(e) => {
                      setComposeTplId(e.target.value);
                      if (e.target.value) setComposeCustomMsg("");
                    }}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  >
                    <option value="">Usar texto livre ou escolher um modelo aprovado ({approvedTemplates.length})</option>
                    {approvedTemplates.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.name} (v{t.version})
                      </option>
                    ))}
                  </select>
                  <textarea
                    rows={4}
                    aria-label="Mensagem personalizada WhatsApp"
                    value={composeCustomMsg}
                    onChange={(e) => setComposeCustomMsg(e.target.value)}
                    placeholder="Escreva ou ajuste o texto final (se deixar vazio com modelo selecionado, usamos o modelo preenchido)..."
                    className="w-full p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
              </div>

              {/* Coluna direita: Etapas 5 a 8 */}
              <div className="lg:col-span-5 space-y-4">
                {/* ETAPA 5 */}
                <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-2">
                  <div className="font-semibold text-sm text-[var(--ug-text-primary)]">ETAPA 5 — Visualizar mensagem final</div>
                  <div className="p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] whitespace-pre-wrap min-h-[92px]">
                    {composePreviewText || "A prévia exata da mensagem aparecerá aqui."}
                  </div>
                </div>

                {/* ETAPA 6 */}
                <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-2">
                  <div className="font-semibold text-sm text-[var(--ug-text-primary)]">ETAPA 6 — Revisar destinatário e canal</div>
                  {composeLeadDetail ? (
                    <div className="space-y-1 text-[var(--ug-text-secondary)]">
                      <div>
                        <strong>Empresa:</strong> {composeLeadDetail.business_name}
                      </div>
                      <div>
                        <strong>Telefone:</strong> {composeLeadDetail.phone_e164 || "Não informado"}
                      </div>
                      <div className="pt-1 flex flex-wrap gap-2">
                        <label className="inline-flex items-center gap-1.5 cursor-pointer">
                          <input
                            type="radio"
                            name="wa-chan"
                            checked={composeChannelChoice === "AUTO"}
                            onChange={() => setComposeChannelChoice("AUTO")}
                          />
                          <span>{isOfficialConnected ? "API Oficial Meta Cloud" : "Modo Assistido Automático (wa.me)"}</span>
                        </label>
                        {isOfficialConnected && (
                          <label className="inline-flex items-center gap-1.5 cursor-pointer">
                            <input
                              type="radio"
                              name="wa-chan"
                              checked={composeChannelChoice === "MANUAL"}
                              onChange={() => setComposeChannelChoice("MANUAL")}
                            />
                            <span>Usar Link Manual (wa.me)</span>
                          </label>
                        )}
                      </div>
                    </div>
                  ) : (
                    <p className="text-[var(--ug-text-muted)]">Selecione um contato para revisar.</p>
                  )}
                </div>

                {/* ETAPA 7 */}
                <div className="p-4 rounded-xl ug-card border border-[var(--ug-border)] space-y-3">
                  <div className="font-semibold text-sm text-[var(--ug-text-primary)]">ETAPA 7 — Confirmar</div>
                  <label className="flex items-start gap-2 cursor-pointer text-[var(--ug-text-secondary)]">
                    <input
                      type="checkbox"
                      checked={composeConfirmedCheck}
                      onChange={(e) => setComposeConfirmedCheck(e.target.checked)}
                      className="mt-0.5 rounded border-[var(--ug-border)]"
                    />
                    <span>Revisei o destinatário, o consentimento LGPD e o conteúdo final da mensagem.</span>
                  </label>
                  <button
                    type="button"
                    disabled={!canStep8 || busyAction === "send_step8"}
                    onClick={handleConfirmSendStep8}
                    className="w-full py-2.5 px-4 min-h-[40px] rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold"
                  >
                    {busyAction === "send_step8" ? "Processando..." : "CONFIRMAR ENVIO"}
                  </button>
                </div>

                {/* ETAPA 8 */}
                {composeResult && (
                  <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border)] space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm text-[var(--ug-text-primary)]">ETAPA 8 — Resultado real</span>
                      <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(composeResult.delivery_status || composeResult.status)}`}>
                        {translateEnumLabel(composeResult.delivery_status || composeResult.status)}
                      </span>
                    </div>
                    <p className="text-[var(--ug-text-secondary)]">{composeResult.message || "Operação registrada."}</p>
                    <div className="flex flex-wrap gap-2">
                      {composeResult.manual_whatsapp_link && (
                        <a
                          href={composeResult.manual_whatsapp_link}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="px-3 py-1.5 min-h-[34px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold inline-flex items-center gap-1.5"
                        >
                          <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Abrir no WhatsApp (Manual)</span>
                        </a>
                      )}
                      {composeResult.status === "PREPARED_MANUAL" && composeResult.interaction_id && (
                        <button
                          type="button"
                          onClick={() => handleConfirmManualSent(composeResult.interaction_id)}
                          className="px-3 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                        >
                          Confirmar que enviei pelo WhatsApp
                        </button>
                      )}
                      {composeResult.rendered_message && (
                        <button
                          type="button"
                          onClick={() => copyText(composeResult.rendered_message)}
                          className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card text-[var(--ug-text-primary)] inline-flex items-center gap-1"
                        >
                          <ClipboardCopy className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Copiar</span>
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </SectionCard>
        </div>
      )}

      {/* ABA 4: MODELOS */}
      {activeTab === "templates" && (
        <SectionCard
          title="Modelos de Mensagem"
          subtitle="Aprove os modelos antes do envio. Variáveis permitidas: {{nome_empresa}}, {{categoria}}, {{cidade}}, {{nome_operador}}."
          action={
            <button
              type="button"
              onClick={() => {
                setEditingTpl(null);
                setTplName("");
                setTplObjective("");
                setTplModalOpen(true);
              }}
              className="px-3.5 py-2 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold inline-flex items-center gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Novo Modelo</span>
            </button>
          }
        >
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
            {templates.map((tpl) => (
              <div key={tpl.id} className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-3 flex flex-col justify-between">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-sm text-[var(--ug-text-primary)]">
                      {tpl.name} <span className="text-xs font-normal text-[var(--ug-text-muted)]">v{tpl.version}</span>
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full font-medium ${
                        tpl.approved_by_operator
                          ? "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]"
                          : "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]"
                      }`}
                    >
                      {tpl.approved_by_operator ? "Aprovado para envio" : "Aguardando aprovação"}
                    </span>
                  </div>
                  <p className="text-[var(--ug-text-muted)]">{tpl.objective}</p>
                  <pre className="whitespace-pre-wrap font-sans p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] text-[var(--ug-text-secondary)]">
                    {tpl.body_text}
                  </pre>
                  {previewTextByTpl[tpl.id] && (
                    <div className="p-3 rounded-lg bg-[var(--ug-accent-soft)] text-[var(--ug-text-primary)]">
                      <strong>Prévia:</strong> {previewTextByTpl[tpl.id]}
                    </div>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      const res = await apiFetch(`/api/v1/local-leads/templates/${tpl.id}/preview`, {
                        method: "POST",
                        body: JSON.stringify({
                          lead_id: leads[0]?.id || null,
                          nome_operador: meData?.user?.full_name || "Equipe",
                        }),
                      });
                      setPreviewTextByTpl((p) => ({ ...p, [tpl.id]: res.rendered_text || "" }));
                    }}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                  >
                    Pré-visualizar
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingTpl(tpl);
                      setTplName(tpl.name);
                      setTplObjective(tpl.objective);
                      setTplCategoryKey(tpl.category_key);
                      setTplBody(tpl.body_text);
                      setTplModalOpen(true);
                    }}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                  >
                    Editar
                  </button>
                  {!tpl.approved_by_operator && (
                    <button
                      type="button"
                      onClick={async () => {
                        await apiFetch(`/api/v1/local-leads/templates/${tpl.id}/approve`, { method: "POST" });
                        showNotice("Modelo aprovado.");
                        await loadWhatsAppData();
                      }}
                      className="px-3 py-1.5 min-h-[34px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                    >
                      Aprovar Modelo
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* ABA 5: FILA & SUPRESSÃO */}
      {activeTab === "queue" && (
        <div className="space-y-5 text-xs">
          <SectionCard
            title="Fila de Envios WhatsApp"
            subtitle="Envios respeitam horário comercial, limite diário/horário e cancelam automaticamente em caso de opt-out."
            action={
              <button
                type="button"
                disabled={busyAction === "process_queue"}
                onClick={async () => {
                  setBusyAction("process_queue");
                  try {
                    const res = await apiFetch("/api/v1/local-leads/queue/process", { method: "POST" });
                    showNotice(
                      res?.skipped_reason
                        ? `Fila pausada: ${translateEnumLabel(res.skipped_reason)}`
                        : `Fila processada: ${res?.processed ?? 0} verificados, ${res?.sent ?? 0} aceitos, ${res?.failed ?? 0} falhas.`
                    );
                    await loadWhatsAppData();
                  } catch (err: any) {
                    showNotice(err?.message || "Erro ao processar fila.");
                  } finally {
                    setBusyAction("");
                  }
                }}
                className="px-3.5 py-2 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold inline-flex items-center gap-1.5"
              >
                <Play className="w-3.5 h-3.5" aria-hidden="true" />
                <span>{busyAction === "process_queue" ? "Processando..." : "Processar Fila"}</span>
              </button>
            }
          >
            {queueItems.length === 0 ? (
              <EmptyState
                icon={<ListChecks className="w-5 h-5" />}
                title="Fila de envio vazia"
                description="Mensagens enfileiradas via API Oficial aparecerão aqui."
              />
            ) : (
              <div className="space-y-2">
                {queueItems.map((q) => (
                  <div key={q.id} className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap items-center justify-between gap-3">
                    <div className="space-y-0.5 min-w-0 flex-1">
                      <div className="font-semibold text-[var(--ug-text-primary)]">{q.business_name}</div>
                      <div className="text-[var(--ug-text-secondary)] truncate">{q.rendered_message}</div>
                      {q.last_error && <div className="text-[var(--ug-danger-fg)]">{q.last_error}</div>}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(q.status)}`}>
                        {translateEnumLabel(q.status)}
                      </span>
                      {q.status === "QUEUED" && (
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              await apiFetch(`/api/v1/local-leads/queue/${q.id}/cancel`, { method: "POST" });
                              showNotice("Envio cancelado na fila.");
                              await loadWhatsAppData();
                            } catch (err: any) {
                              showNotice(err?.message || "Erro ao cancelar item.");
                            }
                          }}
                          className="px-2.5 py-1.5 min-h-[34px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium"
                        >
                          Cancelar
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SectionCard>

          <SectionCard title="Lista de Bloqueio (Opt-out LGPD)" subtitle="Contatos que solicitaram parada de comunicações jamais recebem novos envios.">
            {suppressionItems.length === 0 ? (
              <p className="text-[var(--ug-text-muted)]">Nenhum número bloqueado no momento.</p>
            ) : (
              <div className="space-y-2">
                {suppressionItems.map((s) => (
                  <div key={s.id} className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap justify-between gap-2">
                    <span className="font-mono font-semibold text-[var(--ug-text-primary)]">{s.phone_e164}</span>
                    <span className="text-[var(--ug-text-secondary)]">{s.reason}</span>
                    <span className="text-[var(--ug-text-muted)]">{formatDateBR(s.created_at)}</span>
                  </div>
                ))}
              </div>
            )}
          </SectionCard>
        </div>
      )}

      {/* ABA 6: HISTÓRICO */}
      {activeTab === "history" && (
        <SectionCard
          title="Histórico Auditável de Mensagens"
          subtitle="Rastreabilidade real diferenciando rascunho manual, confirmação manual, aceitação na Meta, entrega, leitura e falhas."
          action={
            <select
              aria-label="Filtrar histórico WhatsApp"
              value={historyFilter}
              onChange={(e) => setHistoryFilter(e.target.value)}
              className="min-h-[34px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
            >
              <option value="ALL">Todos os registros</option>
              <option value="MANUAL_OPENED">Link manual preparado</option>
              <option value="MANUAL_CONFIRMED_SENT">Manual confirmado</option>
              <option value="ACCEPTED_BY_PROVIDER">Aceita pelo provedor</option>
              <option value="DELIVERED">Entregue</option>
              <option value="READ">Lida</option>
              <option value="INBOUND">Respostas recebidas</option>
              <option value="FAILED">Com falha</option>
            </select>
          }
        >
          {filteredHistory.length === 0 ? (
            <EmptyState
              icon={<History className="w-5 h-5" />}
              title="Nenhum histórico neste filtro"
              description="As interações preparadas, enviadas ou recebidas via WhatsApp serão listadas aqui."
            />
          ) : (
            <div className="overflow-x-auto text-xs">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[var(--ug-border)] text-[var(--ug-text-muted)]">
                    <th className="py-2.5 pr-3 font-medium">Data</th>
                    <th className="py-2.5 px-3 font-medium">Empresa</th>
                    <th className="py-2.5 px-3 font-medium">Canal</th>
                    <th className="py-2.5 px-3 font-medium">Status Real</th>
                    <th className="py-2.5 px-3 font-medium">Mensagem / Detalhe</th>
                    <th className="py-2.5 pl-3 text-right font-medium">Ação</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--ug-border-subtle)]">
                  {filteredHistory.map((h: any) => (
                    <tr key={h.id} className="hover:bg-[var(--ug-surface-2)]/60">
                      <td className="py-2.5 pr-3 whitespace-nowrap text-[var(--ug-text-muted)]">{formatDateBR(h.created_at, true)}</td>
                      <td className="py-2.5 px-3">
                        <div className="font-semibold text-[var(--ug-text-primary)]">{h.business_name}</div>
                        <div className="font-mono text-[var(--ug-text-muted)]">{h.phone_e164}</div>
                      </td>
                      <td className="py-2.5 px-3 text-[var(--ug-text-secondary)]">
                        {h.direction === "INBOUND" ? "Recebida" : h.channel === "WHATSAPP_MANUAL_LINK" ? "Modo Assistido" : "API Oficial Meta"}
                      </td>
                      <td className="py-2.5 px-3">
                        <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(h.delivery_status)}`}>
                          {translateEnumLabel(h.delivery_status)}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 max-w-xs truncate text-[var(--ug-text-secondary)]">
                        {h.error_detail || h.message_preview || "—"}
                      </td>
                      <td className="py-2.5 pl-3 text-right">
                        {h.channel === "WHATSAPP_MANUAL_LINK" && !h.confirmed_by_operator && h.delivery_status === "MANUAL_OPENED" && (
                          <button
                            type="button"
                            onClick={() => handleConfirmManualSent(h.id)}
                            className="px-2.5 py-1 min-h-[30px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-medium"
                          >
                            Confirmar Envio
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      )}

      {/* ABA 7: CONFIGURAÇÕES GUIADAS */}
      {activeTab === "settings" && (
        <div className="space-y-6 text-xs">
          <SectionCard
            title="Assistente de Conexão Oficial (Meta WhatsApp Cloud API)"
            subtitle="Credenciais são armazenadas com criptografia no servidor e nunca são exibidas após salvas. Sem credenciais, o Modo Assistido funciona normalmente."
            action={
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyAction === "test_wa"}
                  onClick={handleTestWhatsApp}
                  className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                >
                  {busyAction === "test_wa" ? "Testando..." : "Testar Conexão"}
                </button>
                {waStatus?.has_token && (
                  <button
                    type="button"
                    disabled={busyAction === "disc_wa"}
                    onClick={handleDisconnectWhatsApp}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium inline-flex items-center gap-1"
                  >
                    <Unplug className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Desconectar</span>
                  </button>
                )}
              </div>
            }
          >
            <form onSubmit={handleSaveWhatsAppConfig} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                <div className="space-y-1">
                  <label htmlFor="wa-pn-id" className="block font-medium text-[var(--ug-text-secondary)]">
                    ID do Número Comercial (Phone Number ID) *
                  </label>
                  <input
                    id="wa-pn-id"
                    type="text"
                    value={waPnId}
                    onChange={(e) => setWaPnId(e.target.value)}
                    placeholder={waStatus?.phone_number_id_masked || "Ex: 109876543210987"}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="wa-waba-id" className="block font-medium text-[var(--ug-text-secondary)]">
                    ID da Conta WhatsApp Business (WABA ID)
                  </label>
                  <input
                    id="wa-waba-id"
                    type="text"
                    value={waWabaId}
                    onChange={(e) => setWaWabaId(e.target.value)}
                    placeholder={waStatus?.waba_id_masked || "Opcional para sincronizar templates Meta"}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="wa-token" className="block font-medium text-[var(--ug-text-secondary)]">
                    Token Permanente da Meta API
                  </label>
                  <input
                    id="wa-token"
                    type="password"
                    value={waToken}
                    onChange={(e) => setWaToken(e.target.value)}
                    placeholder={waStatus?.masked_token || "Cole o token do Usuário do Sistema Meta"}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="wa-secret" className="block font-medium text-[var(--ug-text-secondary)]">
                    Chave Secreta do App Meta (Webhook HMAC)
                  </label>
                  <input
                    id="wa-secret"
                    type="password"
                    value={waAppSecret}
                    onChange={(e) => setWaAppSecret(e.target.value)}
                    placeholder={waStatus?.app_secret_configured ? "Configurado (oculto por segurança)" : "Para validar webhooks de entrega/lida"}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="wa-vtok" className="block font-medium text-[var(--ug-text-secondary)]">
                    Token de Verificação Webhook (Verify Token)
                  </label>
                  <input
                    id="wa-vtok"
                    type="text"
                    value={waVerifyToken}
                    onChange={(e) => setWaVerifyToken(e.target.value)}
                    placeholder={waStatus?.verify_token_configured ? "Configurado" : "Palavra-chave escolhida por você"}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
                <div className="space-y-1">
                  <span className="block font-medium text-[var(--ug-text-secondary)]">URL Oficial do Webhook</span>
                  <div className="flex gap-1.5">
                    <input
                      type="text"
                      readOnly
                      value={waStatus?.webhook_url || "/api/v1/webhooks/whatsapp"}
                      className="flex-1 min-h-[38px] px-3 rounded-lg bg-[var(--ug-surface-2)] border border-[var(--ug-border)] text-[var(--ug-text-muted)] font-mono"
                    />
                    <button
                      type="button"
                      onClick={() => copyText(waStatus?.webhook_url || "", "URL do Webhook copiada!")}
                      className="px-3 min-h-[38px] rounded-lg ug-card text-[var(--ug-text-primary)]"
                      aria-label="Copiar URL do Webhook"
                    >
                      <ClipboardCopy className="w-3.5 h-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              </div>
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={busyAction === "save_wa"}
                  className="px-4 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                >
                  {busyAction === "save_wa" ? "Validando na Meta..." : "Salvar e Validar WhatsApp Oficial"}
                </button>
              </div>
            </form>
          </SectionCard>

          {cfgDraft && (
            <SectionCard
              title="Automações Comerciais Controladas, Horários & LGPD"
              subtitle="Envio automático permanece desabilitado por padrão até ativação consciente e limites configurados."
            >
              <form onSubmit={handleSaveConfig} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  <div className="space-y-1">
                    <label htmlFor="wa-cfg-start" className="block font-medium text-[var(--ug-text-secondary)]">
                      Início horário comercial
                    </label>
                    <input
                      id="wa-cfg-start"
                      type="text"
                      value={cfgDraft.business_hours_start || "08:00"}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, business_hours_start: e.target.value })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="wa-cfg-end" className="block font-medium text-[var(--ug-text-secondary)]">
                      Fim horário comercial
                    </label>
                    <input
                      id="wa-cfg-end"
                      type="text"
                      value={cfgDraft.business_hours_end || "18:00"}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, business_hours_end: e.target.value })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="wa-cfg-daily" className="block font-medium text-[var(--ug-text-secondary)]">
                      Limite diário de mensagens
                    </label>
                    <input
                      id="wa-cfg-daily"
                      type="number"
                      min={1}
                      max={500}
                      value={cfgDraft.daily_message_limit ?? 30}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, daily_message_limit: Number(e.target.value) })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="wa-cfg-hourly" className="block font-medium text-[var(--ug-text-secondary)]">
                      Limite por hora
                    </label>
                    <input
                      id="wa-cfg-hourly"
                      type="number"
                      min={1}
                      max={100}
                      value={cfgDraft.hourly_message_limit ?? 10}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, hourly_message_limit: Number(e.target.value) })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
                  <label className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex items-start gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={Boolean(cfgDraft.auto_send_enabled)}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, auto_send_enabled: e.target.checked })}
                      className="mt-0.5"
                    />
                    <span>
                      <strong className="block text-[var(--ug-text-primary)]">Habilitar processamento automático de fila</strong>
                      <span className="text-[var(--ug-text-muted)]">Desativado por padrão (exige consentimento LGPD ativo).</span>
                    </span>
                  </label>
                  <label className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex items-start gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={Boolean(cfgDraft.auto_followup_enabled)}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, auto_followup_enabled: e.target.checked })}
                      className="mt-0.5"
                    />
                    <span>
                      <strong className="block text-[var(--ug-text-primary)]">Sugestões de retorno assistido</strong>
                      <span className="text-[var(--ug-text-muted)]">Apenas prepara acompanhamento com limites e consentimento.</span>
                    </span>
                  </label>
                  <label className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex items-start gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={Boolean(cfgDraft.global_messaging_paused)}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, global_messaging_paused: e.target.checked })}
                      className="mt-0.5"
                    />
                    <span>
                      <strong className="block text-[var(--ug-text-primary)]">Pausar todos os envios</strong>
                      <span className="text-[var(--ug-text-muted)]">Interrompe imediatamente qualquer envio pela API.</span>
                    </span>
                  </label>
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={busyAction === "save_cfg"}
                    className="px-4 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                  >
                    {busyAction === "save_cfg" ? "Salvando..." : "Salvar Automações & Regras"}
                  </button>
                </div>
              </form>
            </SectionCard>
          )}
        </div>
      )}

      {/* Modal Modelo de Mensagem */}
      <ModalShell
        open={tplModalOpen}
        onClose={() => setTplModalOpen(false)}
        title={editingTpl ? `Editar Modelo v${editingTpl.version}` : "Novo Modelo Comercial"}
        subtitle="Variáveis permitidas: {{nome_empresa}}, {{categoria}}, {{cidade}}, {{nome_operador}}."
      >
        <form onSubmit={handleSaveTemplate} className="space-y-4 text-xs">
          <div className="space-y-1">
            <label htmlFor="wa-tpl-name" className="block font-medium text-[var(--ug-text-secondary)]">
              Nome do modelo *
            </label>
            <input
              id="wa-tpl-name"
              type="text"
              value={tplName}
              onChange={(e) => setTplName(e.target.value)}
              required
              className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="wa-tpl-obj" className="block font-medium text-[var(--ug-text-secondary)]">
              Objetivo comercial *
            </label>
            <input
              id="wa-tpl-obj"
              type="text"
              value={tplObjective}
              onChange={(e) => setTplObjective(e.target.value)}
              required
              className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="wa-tpl-body" className="block font-medium text-[var(--ug-text-secondary)]">
              Texto do modelo *
            </label>
            <textarea
              id="wa-tpl-body"
              rows={5}
              value={tplBody}
              onChange={(e) => setTplBody(e.target.value)}
              required
              className="w-full p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setTplModalOpen(false)} className="px-3.5 py-2 min-h-[38px] rounded-lg ug-card text-[var(--ug-text-secondary)]">
              Cancelar
            </button>
            <button type="submit" disabled={busyAction === "save_tpl"} className="px-4 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">
              {busyAction === "save_tpl" ? "Salvando..." : "Salvar Modelo"}
            </button>
          </div>
        </form>
      </ModalShell>

      {/* Modal Ajuda Contextual */}
      <ModalShell open={helpOpen} onClose={() => setHelpOpen(false)} title="Como funciona a Central de WhatsApp" subtitle="Guia rápido sem termos técnicos.">
        <div className="space-y-3 text-xs text-[var(--ug-text-secondary)] leading-relaxed">
          <p>
            <strong className="text-[var(--ug-text-primary)]">1. Encontre empresas:</strong> Em <em>Prospecção Inteligente</em>, pesquise por ramo e cidade (ex.: Oficinas mecânicas em Bauru - SP).
          </p>
          <p>
            <strong className="text-[var(--ug-text-primary)]">2. Valide telefone e consentimento:</strong> Ter um telefone válido não comprova WhatsApp ativo nem autorização de contato. Registre sempre a evidência de consentimento LGPD antes de enviar mensagens.
          </p>
          <p>
            <strong className="text-[var(--ug-text-primary)]">3. Modo Assistido ou API Oficial:</strong> Sem credenciais da Meta, você gera o texto pronto e abre sua conversa individual no WhatsApp manualmente. Com API Oficial Meta configurada, o sistema valida entrega e leitura por webhook.
          </p>
          <p>
            <strong className="text-[var(--ug-text-primary)]">4. Respeito a Opt-out:</strong> Se um contato responder SAIR/PARAR ou você clicar em Opt-out, ele entra automaticamente na lista de bloqueio permanente.
          </p>
        </div>
      </ModalShell>
    </div>
  );
}
