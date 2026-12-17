"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCopy,
  Clock,
  ExternalLink,
  FileCheck2,
  History,
  ListChecks,
  MessageSquare,
  Phone,
  Play,
  Plus,
  QrCode,
  RefreshCw,
  Send,
  Settings,
  ShieldCheck,
  Smartphone,
  Unplug,
  UserPlus,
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

type WaTabId = "compose" | "qrcode" | "history" | "conversations" | "templates" | "queue" | "settings";

function statusBadgeClass(st: string): string {
  const s = (st || "").toUpperCase();
  if (
    [
      "CONNECTED",
      "CONECTADO",
      "INTEGRACAO_OPERACIONAL",
      "API_OFICIAL_CONECTADA",
      "READ",
      "DELIVERED",
      "ACCEPTED_BY_PROVIDER",
      "MANUAL_CONFIRMED_SENT",
      "SENT",
      "CONSENT_RECORDED",
      "WHATSAPP_CONFIRMED",
      "GRANTED",
    ].includes(s)
  ) {
    return "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]";
  }
  if (["OPT_OUT", "BLOCKED", "FAILED", "ERRO_AUTENTICACAO", "REVOKED"].includes(s)) {
    return "bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)]";
  }
  if (
    [
      "WHATSAPP_OPENED",
      "MANUAL_OPENED",
      "PREPARED",
      "PREPARED_MANUAL",
      "QUEUED",
      "WHATSAPP_UNVERIFIED",
      "CONFIGURACAO_INCOMPLETA",
      "NUMERO_EMPRESARIAL_PENDENTE",
      "TEMPLATE_PENDENTE",
      "AGUARDANDO_QR",
    ].includes(s)
  ) {
    return "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]";
  }
  return "bg-[var(--ug-info-bg)] text-[var(--ug-info-fg)]";
}

function makeUuidLikeKey(): string {
  return `wa-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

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
  onNavigate?: (view: any) => void;
  preselectedLeadId?: number | null;
  onClearPreselectedLead?: () => void;
}) {
  const [activeTab, setActiveTab] = useState<WaTabId>("compose");
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string>("");
  const [inlineAlert, setInlineAlert] = useState<{ type: "error" | "success" | "info"; text: string } | null>(null);

  const [hubData, setHubData] = useState<any>(null);
  const [contacts, setContacts] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [queueItems, setQueueItems] = useState<any[]>([]);
  const [suppressionItems, setSuppressionItems] = useState<any[]>([]);
  const [config, setConfig] = useState<any>(null);
  const [cfgDraft, setCfgDraft] = useState<any>(null);

  // Passo 1..5 — Fluxo Direto WhatsApp
  const [contactSearch, setContactSearch] = useState("");
  const [selectedLeadId, setSelectedLeadId] = useState<number | null>(preselectedLeadId || null);
  const [leadDetail, setLeadDetail] = useState<any>(null);
  const [selectedTplId, setSelectedTplId] = useState<string>("");
  const [messageText, setMessageText] = useState("");
  const [sendMode, setSendMode] = useState<"MANUAL" | "EVOLUTION" | "OFFICIAL">("MANUAL");
  const [activeIdempotencyKey, setActiveIdempotencyKey] = useState<string>(() => makeUuidLikeKey());
  const [openedResult, setOpenedResult] = useState<any>(null);
  const [popupBlockedHint, setPopupBlockedHint] = useState(false);

  // Evolution API v2 (QR Code)
  const [evoRiskAck, setEvoRiskAck] = useState(false);
  const [evoQrBase64, setEvoQrBase64] = useState("");
  const [evoPairingCode, setEvoPairingCode] = useState("");
  const [showCustomEvo, setShowCustomEvo] = useState(false);
  const [evoInstanceName, setEvoInstanceName] = useState("");
  const [evoCustomUrl, setEvoCustomUrl] = useState("");
  const [evoCustomKey, setEvoCustomKey] = useState("");
  const [evoInlineFeedback, setEvoInlineFeedback] = useState<{ type: "error" | "info" | "success"; text: string } | null>(null);
  const [evoRiskHighlight, setEvoRiskHighlight] = useState(false);
  const [evoTestPhone, setEvoTestPhone] = useState("");
  const [evoTestMsg, setEvoTestMsg] = useState("Olá! Mensagem de teste via UNION GROWTH OS + Evolution API.");
  const [evoTestAuth, setEvoTestAuth] = useState(false);

  // Cadastro rápido de contato / teste autorizado
  const [newContactOpen, setNewContactOpen] = useState(false);
  const [ncName, setNcName] = useState("");
  const [ncPhone, setNcPhone] = useState("");
  const [ncCountry, setNcCountry] = useState("Brasil");
  const [ncCity, setNcCity] = useState("");
  const [ncGrantConsent, setNcGrantConsent] = useState(false);
  const [ncConsentSource, setNcConsentSource] = useState("");
  const [ncConsentEvidence, setNcConsentEvidence] = useState("");

  // Registro LGPD inline quando contato ainda não tem consentimento
  const [consentSource, setConsentSource] = useState("");
  const [consentEvidence, setConsentEvidence] = useState("");
  const [consentPurpose, setConsentPurpose] = useState("Atendimento comercial autorizado via WhatsApp");

  // Conversas & Histórico
  const [selectedConvLeadId, setSelectedConvLeadId] = useState<number | null>(null);
  const [historyFilter, setHistoryFilter] = useState<string>("ALL");

  // Modelos
  const [tplModalOpen, setTplModalOpen] = useState(false);
  const [editingTpl, setEditingTpl] = useState<any>(null);
  const [tplName, setTplName] = useState("");
  const [tplObjective, setTplObjective] = useState("");
  const [tplCategoryKey, setTplCategoryKey] = useState("PRESENTATION");
  const [tplBody, setTplBody] = useState(
    "Olá {{nome_empresa}}, sou {{nome_operador}} ({{cidade}}). Sobre {{categoria}}, posso ajudar? Responda SAIR para cancelar."
  );
  const [previewTextByTpl, setPreviewTextByTpl] = useState<Record<number, string>>({});

  // API Oficial Meta
  const [waPnId, setWaPnId] = useState("");
  const [waWabaId, setWaWabaId] = useState("");
  const [waToken, setWaToken] = useState("");
  const [waAppSecret, setWaAppSecret] = useState("");
  const [waVerifyToken, setWaVerifyToken] = useState("");

  // Teste oficial autorizado (somente quando API conectada)
  const [testToPhone, setTestToPhone] = useState("");
  const [testMsg, setTestMsg] = useState("Teste oficial de integração UNION GROWTH OS.");
  const [testAuthorized, setTestAuthorized] = useState(false);

  const notifyFeedback = useCallback(
    (type: "error" | "success" | "info", text: string) => {
      setInlineAlert({ type, text });
      if (type !== "error") {
        showNotice(text);
      }
    },
    [showNotice]
  );

  const loadWhatsAppData = useCallback(async () => {
    setLoading(true);
    try {
      const [hRes, cResList, tRes, qRes, sRes, cfgRes] = await Promise.all([
        apiFetch("/api/v1/local-leads/whatsapp/status"),
        apiFetch("/api/v1/local-leads/whatsapp/contacts"),
        apiFetch("/api/v1/local-leads/templates"),
        apiFetch("/api/v1/local-leads/queue"),
        apiFetch("/api/v1/local-leads/suppression"),
        apiFetch("/api/v1/local-leads/config"),
      ]);
      setHubData(hRes);
      setContacts(cResList?.items || []);
      setTemplates(tRes?.items || []);
      setQueueItems(qRes?.items || []);
      setSuppressionItems(sRes?.items || []);
      setConfig(cfgRes);
      setCfgDraft((prev: any) =>
        prev || {
          ...cfgRes,
          operator_phone: cfgRes?.operator_phone_e164 || "",
        }
      );
      if (hRes?.conversations?.length > 0 && !selectedConvLeadId) {
        setSelectedConvLeadId(hRes.conversations[0].lead_id);
      }
      if (hRes?.evolution_status?.connected) {
        setSendMode("EVOLUTION");
        setEvoQrBase64("");
        setEvoPairingCode("");
      } else {
        if (hRes?.evolution_status?.connection_state === "AGUARDANDO_QR" && hRes?.evolution_status?.qrcode_base64) {
          setEvoQrBase64(String(hRes.evolution_status.qrcode_base64));
          setEvoPairingCode(String(hRes.evolution_status.pairing_code || ""));
        }
        if (hRes?.whatsapp_status?.status === "CONNECTED") {
          setSendMode((prev) => (prev === "MANUAL" ? "OFFICIAL" : prev));
        }
      }
      if (hRes?.evolution_status?.risk_acknowledged) {
        setEvoRiskAck(true);
      }
    } catch (err: any) {
      setInlineAlert({ type: "error", text: err?.message || "Erro ao carregar a Central de WhatsApp." });
    } finally {
      setLoading(false);
    }
  }, [apiFetch, selectedConvLeadId]);

  useEffect(() => {
    loadWhatsAppData();
  }, [loadWhatsAppData, activeTenantId]);

  const loadLeadDetail = useCallback(
    async (leadId: number | null) => {
      if (!leadId) {
        setLeadDetail(null);
        return;
      }
      try {
        const d = await apiFetch(`/api/v1/local-leads/${leadId}`);
        setLeadDetail(d);
      } catch (err: any) {
        setLeadDetail(null);
        setInlineAlert({ type: "error", text: err?.message || "Não foi possível carregar os detalhes do contato." });
      }
    },
    [apiFetch]
  );

  useEffect(() => {
    loadLeadDetail(selectedLeadId);
  }, [selectedLeadId, loadLeadDetail]);

  useEffect(() => {
    if (preselectedLeadId) {
      setSelectedLeadId(preselectedLeadId);
      setActiveTab("compose");
      setOpenedResult(null);
      setPopupBlockedHint(false);
      setActiveIdempotencyKey(makeUuidLikeKey());
      onClearPreselectedLead?.();
    }
  }, [preselectedLeadId, onClearPreselectedLead]);

  const waStatus = hubData?.whatsapp_status || {};
  const evoStatus = hubData?.evolution_status || {};
  const waMetrics = hubData?.metrics || {};
  const isOfficialConnected = waStatus?.status === "CONNECTED";
  const isEvoConnected = Boolean(evoStatus?.connected);

  useEffect(() => {
    const awaiting = Boolean(evoQrBase64) || evoStatus?.connection_state === "AGUARDANDO_QR";
    if (!awaiting || isEvoConnected) return;
    let active = true;
    const poll = async () => {
      try {
        const res = await apiFetch("/api/v1/local-leads/whatsapp/evolution/status");
        if (!active) return;
        if (res?.connected) {
          setEvoQrBase64("");
          setEvoPairingCode("");
          setEvoInlineFeedback({ type: "success", text: "WhatsApp conectado via QR Code! Já está pronto para enviar mensagens." });
          setSendMode("EVOLUTION");
          await loadWhatsAppData();
          notifyFeedback("success", "WhatsApp conectado via QR Code! Já está pronto para enviar mensagens.");
        } else if (res?.qrcode_base64) {
          setEvoQrBase64(String(res.qrcode_base64));
          if (res?.pairing_code) setEvoPairingCode(String(res.pairing_code));
        }
      } catch {
        // Ignora erro transitório de polling enquanto usuário escaneia o QR Code
      }
    };
    if (!evoQrBase64 && evoStatus?.connection_state === "AGUARDANDO_QR") {
      void poll();
    }
    const timer = window.setInterval(() => {
      void poll();
    }, 3500);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [evoQrBase64, evoStatus?.connection_state, isEvoConnected, apiFetch, loadWhatsAppData, notifyFeedback]);

  const approvedTemplates = useMemo(
    () => templates.filter((t) => t.approved_by_operator && t.is_active),
    [templates]
  );

  const [onlyValidPhoneContacts, setOnlyValidPhoneContacts] = useState(true);

  const filteredContacts = useMemo(() => {
    const term = contactSearch.trim().toLowerCase();
    return contacts.filter((c) => {
      const hasValid = c.has_valid_phone !== undefined ? Boolean(c.has_valid_phone) : Boolean(c.phone_e164 || c.phone_valid);
      if (onlyValidPhoneContacts && !hasValid) return false;
      if (!term) return true;
      return (
        String(c.business_name || "").toLowerCase().includes(term) ||
        String(c.phone_e164 || c.phone_original || "").toLowerCase().includes(term) ||
        String(c.city || "").toLowerCase().includes(term)
      );
    });
  }, [contacts, contactSearch, onlyValidPhoneContacts]);

  const { eligibleContacts, pendingConsentContacts, blockedContacts } = useMemo(() => {
    const eligible: any[] = [];
    const pending: any[] = [];
    const blocked: any[] = [];
    for (const c of filteredContacts) {
      const hasPhone = c.has_valid_phone !== undefined ? Boolean(c.has_valid_phone) : Boolean(c.phone_e164 || c.phone_valid);
      const optOut = c.whatsapp_status === "OPT_OUT" || c.status === "OPT_OUT";
      if (!hasPhone || optOut) {
        blocked.push(c);
      } else if (c.eligible_for_whatsapp || c.whatsapp_status === "CONSENT_RECORDED") {
        eligible.push(c);
      } else {
        pending.push(c);
      }
    }
    return { eligibleContacts: eligible, pendingConsentContacts: pending, blockedContacts: blocked };
  }, [filteredContacts]);

  const selectedSelectValue = useMemo(() => {
    if (!selectedLeadId) return "";
    return `local:${selectedLeadId}`;
  }, [selectedLeadId]);

  const handleSelectContact = async (contactKey: string) => {
    setOpenedResult(null);
    setPopupBlockedHint(false);
    setActiveIdempotencyKey(makeUuidLikeKey());
    if (!contactKey) {
      setSelectedLeadId(null);
      return;
    }
    if (contactKey.startsWith("local:")) {
      const id = Number(contactKey.replace("local:", ""));
      setSelectedLeadId(Number.isFinite(id) ? id : null);
      return;
    }
    if (contactKey.startsWith("crm:")) {
      const crmId = Number(contactKey.replace("crm:", ""));
      setBusyAction("sync_crm");
      try {
        const res = await apiFetch(`/api/v1/local-leads/whatsapp/crm/${crmId}/prepare`, { method: "POST" });
        const lid = res?.lead?.id;
        if (lid) {
          setSelectedLeadId(lid);
          await loadWhatsAppData();
        }
      } catch (err: any) {
        notifyFeedback("error", err?.message || "Erro ao preparar contato do CRM.");
      } finally {
        setBusyAction("");
      }
    }
  };

  const handleApplyTemplate = (tplIdStr: string) => {
    setSelectedTplId(tplIdStr);
    setOpenedResult(null);
    setPopupBlockedHint(false);
    setActiveIdempotencyKey(makeUuidLikeKey());
    if (!tplIdStr) return;
    const tpl = templates.find((t) => String(t.id) === tplIdStr);
    if (!tpl) return;
    const opName = meData?.user?.full_name || meData?.user?.email?.split("@")[0] || "Equipe Comercial";
    const rendered = String(tpl.body_text || "")
      .replace(/\{\{\s*nome_empresa\s*\}\}/g, leadDetail?.business_name || "Cliente")
      .replace(/\{\{\s*categoria\s*\}\}/g, leadDetail?.category || "Serviços")
      .replace(/\{\{\s*cidade\s*\}\}/g, leadDetail?.city || "sua cidade")
      .replace(/\{\{\s*nome_operador\s*\}\}/g, opName);
    setMessageText(rendered);
  };

  const handleCreateManualContact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ncName.trim() || !ncPhone.trim()) {
      notifyFeedback("error", "Informe o nome do contato/empresa e o telefone com DDD.");
      return;
    }
    if (ncGrantConsent && (!ncConsentSource.trim() || !ncConsentEvidence.trim())) {
      notifyFeedback("error", "Para registrar consentimento no cadastro, informe origem e evidência reais.");
      return;
    }
    setBusyAction("new_contact");
    try {
      const res = await apiFetch("/api/v1/local-leads/whatsapp/contacts/manual", {
        method: "POST",
        body: JSON.stringify({
          business_name: ncName.trim(),
          phone: ncPhone.trim(),
          country: ncCountry.trim() || "Brasil",
          city: ncCity.trim(),
          grant_consent: ncGrantConsent,
          consent_source: ncConsentSource.trim(),
          consent_evidence: ncConsentEvidence.trim(),
        }),
      });
      const createdLead = res?.lead;
      setNewContactOpen(false);
      setNcName("");
      setNcPhone("");
      setNcCity("");
      setNcGrantConsent(false);
      setNcConsentSource("");
      setNcConsentEvidence("");
      await loadWhatsAppData();
      if (createdLead?.id) {
        setSelectedLeadId(createdLead.id);
        setOpenedResult(null);
        setActiveIdempotencyKey(makeUuidLikeKey());
      }
      notifyFeedback("success", `Contato ${createdLead?.business_name || ""} validado (${createdLead?.phone_e164 || ""}).`);
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao cadastrar contato.");
    } finally {
      setBusyAction("");
    }
  };

  const handleQuickGrantConsent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!leadDetail) return;
    if (!consentSource.trim() || !consentEvidence.trim()) {
      notifyFeedback("error", "Informe a origem e a evidência da autorização do titular.");
      return;
    }
    setBusyAction("grant_consent");
    try {
      await apiFetch(`/api/v1/local-leads/${leadDetail.id}/consent`, {
        method: "POST",
        body: JSON.stringify({
          consent_status: "GRANTED",
          consent_source: consentSource.trim(),
          consent_evidence: consentEvidence.trim(),
          purpose: consentPurpose.trim() || "Atendimento comercial autorizado via WhatsApp",
        }),
      });
      setConsentSource("");
      setConsentEvidence("");
      notifyFeedback("success", "Consentimento LGPD registrado no histórico do contato.");
      await loadLeadDetail(leadDetail.id);
      await loadWhatsAppData();
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Não foi possível registrar o consentimento.");
    } finally {
      setBusyAction("");
    }
  };

  const phoneIsValid = Boolean(leadDetail?.phone_valid && leadDetail?.phone_e164);
  const isOptOut = Boolean(leadDetail?.status === "OPT_OUT" || leadDetail?.whatsapp_status === "OPT_OUT" || leadDetail?.whatsapp_status === "BLOCKED");
  const hasConsent = Boolean(leadDetail && leadDetail.whatsapp_status === "CONSENT_RECORDED" && !isOptOut);
  const messageValid = Boolean(messageText.trim().length > 0);
  const canExecuteSend = Boolean(leadDetail && phoneIsValid && hasConsent && messageValid);

  const previewWaUrl = useMemo(() => {
    if (!phoneIsValid || !hasConsent || !leadDetail?.phone_e164 || !messageText.trim()) return "";
    const digits = String(leadDetail.phone_e164).replace(/\D/g, "");
    if (digits.length < 8) return "";
    return `https://wa.me/${digits}?text=${encodeURIComponent(messageText.trim())}`;
  }, [phoneIsValid, hasConsent, leadDetail?.phone_e164, messageText]);

  // PASSO 4 — Abrir WhatsApp (Modo Assistido), Enviar via Evolution API ou Enviar pela API Oficial Meta
  const handleExecuteWhatsAppAction = async (modeOverride?: "MANUAL" | "EVOLUTION" | "OFFICIAL") => {
    const effectiveMode =
      modeOverride ||
      (isEvoConnected && sendMode === "EVOLUTION"
        ? "EVOLUTION"
        : isOfficialConnected && sendMode === "OFFICIAL"
          ? "OFFICIAL"
          : "MANUAL");
    if (!leadDetail) {
      notifyFeedback("error", "Passo 1: selecione um contato antes de continuar.");
      return;
    }
    if (!phoneIsValid) {
      notifyFeedback("error", "Passo 3: este contato não possui telefone internacional válido (E.164).");
      return;
    }
    if (isOptOut) {
      notifyFeedback("error", "Passo 3: contato bloqueado por Opt-out LGPD.");
      return;
    }
    if (!hasConsent) {
      notifyFeedback("error", "Passo 3: registre o consentimento LGPD do destinatário antes de abrir ou enviar.");
      return;
    }
    if (!messageValid) {
      notifyFeedback("error", "Passo 2: escreva a mensagem ou escolha um modelo aprovado antes de continuar.");
      return;
    }

    if (effectiveMode === "MANUAL") {
      setBusyAction("open_whatsapp");
      setPopupBlockedHint(false);
      try {
        // 1. Prepara e valida no backend (PREPARED)
        const prep = await apiFetch(`/api/v1/local-leads/${leadDetail.id}/interact`, {
          method: "POST",
          body: JSON.stringify({
            channel: "WHATSAPP_MANUAL_LINK",
            interaction_type: "ASSISTED_MANUAL_PREPARE",
            template_id: selectedTplId ? Number(selectedTplId) : null,
            custom_message: messageText.trim(),
            operator_name: meData?.user?.full_name || meData?.user?.email?.split("@")[0] || "Equipe",
            idempotency_key: activeIdempotencyKey,
            confirm_send: true,
          }),
        });
        const waUrl = prep?.manual_whatsapp_link;
        if (!waUrl) {
          throw new Error("O servidor não retornou um link wa.me válido.");
        }

        // 2. Marca explicitamente WHATSAPP_OPENED ao clicar Abrir WhatsApp
        const openRes = await apiFetch(`/api/v1/local-leads/interactions/${prep.interaction_id}/mark-opened`, {
          method: "POST",
        });

        // 3. Abre link externo somente após clique explícito do usuário
        const openedWin = window.open(waUrl, "_blank", "noopener,noreferrer");
        if (!openedWin) {
          setPopupBlockedHint(true);
        }

        setOpenedResult({
          interaction_id: prep.interaction_id,
          mode: "MANUAL",
          status: openRes?.status || "PREPARED_MANUAL",
          delivery_status: openRes?.delivery_status || "WHATSAPP_OPENED",
          manual_whatsapp_link: waUrl,
          rendered_message: prep.rendered_message || messageText.trim(),
          message: "WhatsApp aberto. Revise a mensagem e conclua o envio no aplicativo.",
        });
        notifyFeedback("success", "WhatsApp aberto. Revise a mensagem e conclua o envio no aplicativo.");
        await loadWhatsAppData();
      } catch (err: any) {
        notifyFeedback("error", err?.message || "Erro ao preparar e abrir link do WhatsApp.");
      } finally {
        setBusyAction("");
      }
      return;
    }

    // Modo Evolution API v2 (QR Code conectado)
    if (effectiveMode === "EVOLUTION") {
      setBusyAction("send_evolution");
      try {
        const res = await apiFetch(`/api/v1/local-leads/${leadDetail.id}/interact`, {
          method: "POST",
          body: JSON.stringify({
            channel: "WHATSAPP_EVOLUTION",
            interaction_type: "EVOLUTION_SEND",
            template_id: selectedTplId ? Number(selectedTplId) : null,
            custom_message: messageText.trim(),
            operator_name: meData?.user?.full_name || meData?.user?.email?.split("@")[0] || "Equipe",
            idempotency_key: activeIdempotencyKey,
            confirm_send: true,
            send_now: true,
          }),
        });
        setOpenedResult({
          interaction_id: res.interaction_id,
          mode: "EVOLUTION",
          status: res.status,
          delivery_status: res.delivery_status,
          external_message_id: res.external_message_id,
          rendered_message: res.rendered_message,
          message: res.message,
        });
        setActiveIdempotencyKey(makeUuidLikeKey());
        notifyFeedback("success", res?.message || "Mensagem enviada pelo WhatsApp conectado.");
        await loadLeadDetail(leadDetail.id);
        await loadWhatsAppData();
      } catch (err: any) {
        notifyFeedback("error", err?.message || "Falha ao enviar pelo WhatsApp conectado (Evolution API).");
        await loadWhatsAppData();
      } finally {
        setBusyAction("");
      }
      return;
    }

    // Modo API Oficial Meta — envia diretamente com idempotência e registra aceitação ou falha real
    setBusyAction("send_official");
    try {
      const res = await apiFetch(`/api/v1/local-leads/${leadDetail.id}/interact`, {
        method: "POST",
        body: JSON.stringify({
          channel: "WHATSAPP_OFFICIAL",
          interaction_type: "OFFICIAL_WABA_SEND",
          template_id: selectedTplId ? Number(selectedTplId) : null,
          custom_message: messageText.trim(),
          operator_name: meData?.user?.full_name || meData?.user?.email?.split("@")[0] || "Equipe",
          idempotency_key: activeIdempotencyKey,
          confirm_send: true,
          send_now: true,
        }),
      });
      setOpenedResult({
        interaction_id: res.interaction_id,
        mode: "OFFICIAL",
        status: res.status,
        delivery_status: res.delivery_status,
        external_message_id: res.external_message_id,
        rendered_message: res.rendered_message,
        message: res.message,
      });
      setActiveIdempotencyKey(makeUuidLikeKey());
      notifyFeedback("success", res?.message || "Envio aceito pela API oficial da Meta.");
      await loadLeadDetail(leadDetail.id);
      await loadWhatsAppData();
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Falha ao enviar pela API oficial da Meta.");
      await loadWhatsAppData();
    } finally {
      setBusyAction("");
    }
  };

  // PASSO 5 — Registrar envio manual (confirmação explícita separada)
  const handleConfirmManualSent = async (interactionId: number) => {
    setBusyAction(`manual_ok_${interactionId}`);
    try {
      const res = await apiFetch(`/api/v1/local-leads/interactions/${interactionId}/confirm-manual-sent`, {
        method: "POST",
        body: JSON.stringify({ note: "Envio concluído no WhatsApp e confirmado pelo usuário." }),
      });
      if (openedResult?.interaction_id === interactionId) {
        setOpenedResult({
          ...openedResult,
          status: "SENT",
          delivery_status: "MANUAL_CONFIRMED_SENT",
          message: res?.message || "Envio manual confirmado pelo usuário e registrado no histórico.",
        });
      }
      setActiveIdempotencyKey(makeUuidLikeKey());
      await Promise.all([loadLeadDetail(selectedLeadId), loadWhatsAppData()]);
      notifyFeedback("success", res?.message || "Envio manual confirmado pelo usuário e registrado no histórico.");
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao registrar envio manual.");
    } finally {
      setBusyAction("");
    }
  };

  const handleSaveWhatsAppConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!waPnId.trim() && !waStatus?.has_phone_number_id) {
      notifyFeedback("error", "Informe o ID do número comercial (Phone Number ID).");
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
      await loadWhatsAppData();
      if (res?.ok) {
        notifyFeedback("success", res.message || "API oficial da Meta validada e conectada.");
      } else {
        notifyFeedback("error", res?.message || "Credenciais salvas, mas a validação na Meta falhou.");
      }
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao configurar API oficial do WhatsApp.");
    } finally {
      setBusyAction("");
    }
  };

  const handleTestWhatsApp = async () => {
    setBusyAction("test_wa");
    try {
      const res = await apiFetch("/api/v1/local-leads/whatsapp/test", { method: "POST" });
      await loadWhatsAppData();
      if (res?.ok) {
        notifyFeedback("success", res.message || "Conexão com Meta Cloud API aprovada.");
      } else {
        notifyFeedback("error", res?.message || "Falha ao validar conexão com a Meta.");
      }
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao testar conexão WhatsApp.");
    } finally {
      setBusyAction("");
    }
  };

  const handleDisconnectWhatsApp = async () => {
    setBusyAction("disc_wa");
    try {
      await apiFetch("/api/v1/local-leads/whatsapp/disconnect", { method: "POST" });
      setSendMode(isEvoConnected ? "EVOLUTION" : "MANUAL");
      await loadWhatsAppData();
      notifyFeedback("info", "Credenciais Meta removidas.");
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao desconectar WhatsApp.");
    } finally {
      setBusyAction("");
    }
  };

  const handleConnectEvolutionQR = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!evoRiskAck && !evoStatus?.risk_acknowledged) {
      const msg = "Marque a confirmação de ciência de risco acima antes de gerar o QR Code.";
      setEvoRiskHighlight(true);
      setEvoInlineFeedback({ type: "error", text: msg });
      notifyFeedback("error", msg);
      return;
    }
    setEvoRiskHighlight(false);
    setEvoInlineFeedback(null);
    setBusyAction("evo_connect");
    try {
      const res = await apiFetch("/api/v1/local-leads/whatsapp/evolution/connect", {
        method: "POST",
        body: JSON.stringify({
          instance_name: showCustomEvo ? evoInstanceName.trim() : "",
          api_url: showCustomEvo ? evoCustomUrl.trim() : "",
          api_key: showCustomEvo ? evoCustomKey.trim() : "",
          risk_acknowledged: true,
        }),
      });
      await loadWhatsAppData();
      if (res?.connected) {
        setEvoQrBase64("");
        setEvoPairingCode("");
        setSendMode("EVOLUTION");
        const okMsg = res.message || "WhatsApp conectado via Evolution API v2!";
        setEvoInlineFeedback({ type: "success", text: okMsg });
        notifyFeedback("success", okMsg);
      } else if (res?.ok && (res?.qrcode_base64 || res?.pairing_code)) {
        setEvoQrBase64(res.qrcode_base64 || "");
        setEvoPairingCode(res.pairing_code || "");
        const qrMsg = res.message || "QR Code gerado. Escaneie no seu WhatsApp Business.";
        setEvoInlineFeedback({ type: "info", text: qrMsg });
        notifyFeedback("info", qrMsg);
      } else {
        const errMsg = res?.message || "Não foi possível gerar o QR Code na Evolution API.";
        setEvoInlineFeedback({ type: "error", text: errMsg });
        notifyFeedback("error", errMsg);
      }
    } catch (err: any) {
      const errMsg = err?.message || "Erro ao iniciar conexão Evolution API.";
      setEvoInlineFeedback({ type: "error", text: errMsg });
      notifyFeedback("error", errMsg);
    } finally {
      setBusyAction("");
    }
  };

  const handleCheckEvolutionState = async () => {
    setBusyAction("evo_status");
    try {
      const res = await apiFetch("/api/v1/local-leads/whatsapp/evolution/status");
      await loadWhatsAppData();
      if (res?.connected) {
        setEvoQrBase64("");
        setEvoPairingCode("");
        setSendMode("EVOLUTION");
        setEvoInlineFeedback({ type: "success", text: "WhatsApp conectado via Evolution API v2!" });
        notifyFeedback("success", "WhatsApp conectado via Evolution API v2!");
      } else if (res?.qrcode_base64) {
        setEvoQrBase64(String(res.qrcode_base64));
        if (res?.pairing_code) setEvoPairingCode(String(res.pairing_code));
        setEvoInlineFeedback({ type: "info", text: "QR Code ativo! Escaneie com seu WhatsApp Business." });
      } else {
        const stMsg = res?.status?.connection_state_label || "Ainda aguardando leitura do QR Code.";
        setEvoInlineFeedback({ type: "info", text: stMsg });
        notifyFeedback("info", stMsg);
      }
    } catch (err: any) {
      const errMsg = err?.message || "Erro ao consultar status da sessão Evolution.";
      setEvoInlineFeedback({ type: "error", text: errMsg });
      notifyFeedback("error", errMsg);
    } finally {
      setBusyAction("");
    }
  };

  const handleDisconnectEvolution = async () => {
    setBusyAction("evo_disc");
    try {
      await apiFetch("/api/v1/local-leads/whatsapp/evolution/disconnect", { method: "POST" });
      setEvoQrBase64("");
      setEvoPairingCode("");
      setEvoInlineFeedback({ type: "info", text: "Sessão desconectada. Quando quiser conectar novamente, clique em Gerar QR Code para Conectar." });
      setSendMode(isOfficialConnected ? "OFFICIAL" : "MANUAL");
      await loadWhatsAppData();
      notifyFeedback("info", "Sessão WhatsApp (Evolution QR Code) desconectada.");
    } catch (err: any) {
      const errMsg = err?.message || "Erro ao desconectar sessão Evolution.";
      setEvoInlineFeedback({ type: "error", text: errMsg });
      notifyFeedback("error", errMsg);
    } finally {
      setBusyAction("");
    }
  };

  const handleEvolutionTestSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!evoTestPhone.trim() || !evoTestMsg.trim()) {
      notifyFeedback("error", "Informe o número autorizado e a mensagem de teste.");
      return;
    }
    if (!evoTestAuth) {
      notifyFeedback("error", "Marque a confirmação de destinatário de teste autorizado.");
      return;
    }
    setBusyAction("evo_test_send");
    try {
      const res = await apiFetch("/api/v1/local-leads/whatsapp/evolution/test-send", {
        method: "POST",
        body: JSON.stringify({
          to_phone: evoTestPhone.trim(),
          message: evoTestMsg.trim(),
          authorized_test_recipient: true,
        }),
      });
      await loadWhatsAppData();
      notifyFeedback("success", res?.message || "Mensagem de teste enviada pelo WhatsApp conectado!");
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao enviar mensagem de teste pela Evolution API.");
    } finally {
      setBusyAction("");
    }
  };

  const handleAuthorizedTestSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!testToPhone.trim() || !testMsg.trim()) {
      notifyFeedback("error", "Informe o número de teste autorizado e a mensagem.");
      return;
    }
    if (!testAuthorized) {
      notifyFeedback("error", "Confirme que o número pertence ao operador ou destinatário autorizado para teste.");
      return;
    }
    setBusyAction("test_send_wa");
    try {
      const res = await apiFetch("/api/v1/local-leads/whatsapp/test-send", {
        method: "POST",
        body: JSON.stringify({
          to_phone: testToPhone.trim(),
          message: testMsg.trim(),
          authorized_test_recipient: true,
        }),
      });
      notifyFeedback("success", res?.message || "Envio de teste aceito pela Meta API.");
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao enviar teste pela API oficial Meta.");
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
        notifyFeedback("info", "Modelo atualizado. Aprove a nova versão antes de usar.");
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
        notifyFeedback("info", "Modelo criado. Aprove para liberar na tela de envio.");
      }
      setTplModalOpen(false);
      setEditingTpl(null);
      await loadWhatsAppData();
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao salvar modelo.");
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
      notifyFeedback("success", "Regras operacionais de WhatsApp salvas.");
    } catch (err: any) {
      notifyFeedback("error", err?.message || "Erro ao salvar regras.");
    } finally {
      setBusyAction("");
    }
  };

  const copyText = async (txt: string, label = "Copiado para a área de transferência!") => {
    try {
      await navigator.clipboard.writeText(txt);
      notifyFeedback("success", label);
    } catch {
      notifyFeedback("info", "Selecione e copie o conteúdo exibido manualmente.");
    }
  };

  const filteredHistory = useMemo(() => {
    const list = hubData?.history || [];
    if (historyFilter === "ALL") return list;
    if (historyFilter === "INBOUND") return list.filter((h: any) => h.direction === "INBOUND");
    if (historyFilter === "WHATSAPP_OPENED") {
      return list.filter((h: any) => ["WHATSAPP_OPENED", "MANUAL_OPENED"].includes(h.delivery_status));
    }
    return list.filter((h: any) => h.delivery_status === historyFilter || h.status === historyFilter);
  }, [hubData?.history, historyFilter]);

  const selectedConversation = useMemo(() => {
    const list = hubData?.conversations || [];
    return list.find((c: any) => c.lead_id === selectedConvLeadId) || list[0] || null;
  }, [hubData?.conversations, selectedConvLeadId]);

  return (
    <div className="space-y-5 max-w-7xl mx-auto pb-24 ug-fade-in">
      <PageHeaderShell
        kicker="Comercial • WhatsApp Comercial & LGPD"
        title="Central de WhatsApp"
        subtitle="Envie mensagens imediatamente no Modo Assistido (wa.me) ou pela API Oficial da Meta, com registro real de cada etapa."
        badges={
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill
              status={isEvoConnected || isOfficialConnected ? "EXECUTED" : "NEEDS_CREDENTIALS"}
              label={
                isEvoConnected
                  ? `WhatsApp Conectado ${evoStatus?.connected_number || "(Evolution)"}`
                  : isOfficialConnected
                    ? waStatus?.connection_state_label || "API oficial conectada"
                    : waStatus?.connection_state_label || "Modo assistido"
              }
            />
          </div>
        }
        actions={
          <>
            {onNavigate && (
              <button
                type="button"
                onClick={() => onNavigate("crm")}
                className="px-3 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
              >
                <span>Leads &amp; CRM</span>
              </button>
            )}
            <button
              type="button"
              onClick={loadWhatsAppData}
              className="px-3 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
              aria-label="Atualizar dados do WhatsApp"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
              <span>Atualizar</span>
            </button>
          </>
        }
      />

      {inlineAlert && (
        <div
          role={inlineAlert.type === "error" ? "alert" : "status"}
          className={`p-3.5 rounded-xl border text-xs flex items-center justify-between gap-3 ${
            inlineAlert.type === "error"
              ? "bg-[var(--ug-danger-bg)] border-red-500/40 text-[var(--ug-danger-fg)] font-medium"
              : inlineAlert.type === "success"
                ? "bg-[var(--ug-success-bg)] border-emerald-500/40 text-[var(--ug-success-fg)] font-medium"
                : "bg-[var(--ug-info-bg)] border-[var(--ug-border)] text-[var(--ug-info-fg)] font-medium"
          }`}
        >
          <span>{inlineAlert.text}</span>
          <button type="button" onClick={() => setInlineAlert(null)} className="underline text-[11px] shrink-0">
            Fechar
          </button>
        </div>
      )}

      <MetricStrip
        items={[
          {
            key: "manual_confirmed",
            label: "Manuais Confirmados",
            value: waMetrics.manual_confirmed_sent ?? 0,
            subtext: `${waMetrics.whatsapp_opened ?? 0} abertos • ${waMetrics.prepared_only ?? 0} preparados`,
            origin: "REAL",
            source: "Confirmação Explícita",
            icon: <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "accepted",
            label: "Aceitas pela API Meta",
            value: waMetrics.accepted_by_provider ?? 0,
            subtext: isOfficialConnected ? "API Oficial ativa" : "Modo Assistido ativo",
            origin: "REAL",
            source: "Meta Cloud API",
            icon: <Send className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "delivered",
            label: "Entregues / Lidas",
            value: `${waMetrics.delivered ?? 0} / ${waMetrics.read ?? 0}`,
            subtext: `${waMetrics.inbound_replies ?? 0} respostas recebidas`,
            origin: "REAL",
            source: "Webhook Oficial",
            icon: <MessageSquare className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "failed_queue",
            label: "Falhas / Na Fila",
            value: `${waMetrics.failed ?? 0} / ${waMetrics.pending ?? 0}`,
            subtext: `${suppressionItems.length} bloqueados (Opt-out)`,
            origin: "REAL",
            source: "Auditoria",
            icon: <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />,
          },
        ]}
      />

      <FilterTabBar
        ariaLabel="Seções da Central de WhatsApp"
        activeId={activeTab}
        onChange={(id) => setActiveTab(id as WaTabId)}
        tabs={[
          { id: "compose", label: "Enviar WhatsApp", icon: <Send className="w-3.5 h-3.5" /> },
          { id: "qrcode", label: isEvoConnected ? "WhatsApp Conectado" : "Conectar QR Code (Grátis)", icon: <QrCode className="w-3.5 h-3.5" /> },
          { id: "history", label: "Histórico", count: (hubData?.history || []).length, icon: <History className="w-3.5 h-3.5" /> },
          { id: "conversations", label: "Conversas", count: (hubData?.conversations || []).length, icon: <MessageSquare className="w-3.5 h-3.5" /> },
          { id: "templates", label: "Modelos", count: templates.length, icon: <FileCheck2 className="w-3.5 h-3.5" /> },
          { id: "queue", label: "Fila & Bloqueios", count: queueItems.length, icon: <ListChecks className="w-3.5 h-3.5" /> },
          { id: "settings", label: "Configurar API Oficial", icon: <Settings className="w-3.5 h-3.5" /> },
        ]}
      />

      {/* ABA PRINCIPAL: ENVIAR WHATSAPP (PASSOS 1 A 5) */}
      {activeTab === "compose" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 text-xs">
          {/* Coluna Esquerda: Passo 1 e Passo 2 */}
          <div className="lg:col-span-7 space-y-4">
            <SectionCard
              title="1. Selecionar Contato"
              subtitle="Escolha qualquer contato de Prospecção ou do CRM, ou cadastre um número de teste autorizado."
              action={
                <button
                  type="button"
                  onClick={() => setNewContactOpen((v) => !v)}
                  className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-accent-fg)] font-semibold inline-flex items-center gap-1.5"
                >
                  <UserPlus className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>{newContactOpen ? "Cancelar" : "+ Novo Contato / Teste"}</span>
                </button>
              }
            >
              <div className="space-y-3">
                {newContactOpen && (
                  <form onSubmit={handleCreateManualContact} className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border)] space-y-2.5">
                    <div className="font-semibold text-[var(--ug-text-primary)]">Adicionar Contato ou Número de Teste Autorizado</div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <input
                        type="text"
                        aria-label="Nome do contato ou empresa"
                        value={ncName}
                        onChange={(e) => setNcName(e.target.value)}
                        placeholder="Nome da empresa / contato *"
                        required
                        className="min-w-0 min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                      />
                      <input
                        type="text"
                        aria-label="Telefone com DDD"
                        value={ncPhone}
                        onChange={(e) => setNcPhone(e.target.value)}
                        placeholder="Telefone ex: (14) 99999-0000 *"
                        required
                        className="min-w-0 min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                      />
                      <input
                        type="text"
                        aria-label="País do telefone"
                        value={ncCountry}
                        onChange={(e) => setNcCountry(e.target.value)}
                        placeholder="Brasil"
                        className="min-w-0 min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                      />
                      <input
                        type="text"
                        aria-label="Cidade do contato"
                        value={ncCity}
                        onChange={(e) => setNcCity(e.target.value)}
                        placeholder="Cidade"
                        className="min-w-0 min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                      />
                    </div>
                    <label className="flex items-center gap-2 cursor-pointer text-[var(--ug-text-secondary)]">
                      <input
                        type="checkbox"
                        checked={ncGrantConsent}
                        onChange={(e) => setNcGrantConsent(e.target.checked)}
                      />
                      <span>Registrar autorização / consentimento LGPD neste cadastro</span>
                    </label>
                    {ncGrantConsent && (
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <input
                          type="text"
                          value={ncConsentSource}
                          onChange={(e) => setNcConsentSource(e.target.value)}
                          placeholder="Origem (ex: Número próprio de teste / Formulário)"
                          className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                        />
                        <input
                          type="text"
                          value={ncConsentEvidence}
                          onChange={(e) => setNcConsentEvidence(e.target.value)}
                          placeholder="Evidência (ex: Solicitação via site #102)"
                          className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                        />
                      </div>
                    )}
                    <div className="flex justify-end">
                      <button
                        type="submit"
                        disabled={busyAction === "new_contact"}
                        className="px-3.5 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                      >
                        {busyAction === "new_contact" ? "Validando..." : "Salvar & Selecionar"}
                      </button>
                    </div>
                  </form>
                )}

                <div className="flex flex-col sm:flex-row sm:items-center gap-2">
                  <input
                    type="text"
                    aria-label="Filtrar contato por nome, cidade ou telefone"
                    value={contactSearch}
                    onChange={(e) => setContactSearch(e.target.value)}
                    placeholder="Filtrar contato por nome, telefone ou cidade..."
                    className="flex-1 min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                  <label className="inline-flex items-center gap-1.5 text-xs text-[var(--ug-text-secondary)] cursor-pointer shrink-0">
                    <input
                      type="checkbox"
                      checked={onlyValidPhoneContacts}
                      onChange={(e) => setOnlyValidPhoneContacts(e.target.checked)}
                    />
                    <span>Apenas com telefone válido</span>
                  </label>
                </div>
                <select
                  aria-label="Selecionar contato para WhatsApp"
                  value={selectedSelectValue}
                  disabled={busyAction === "sync_crm"}
                  onChange={(e) => handleSelectContact(e.target.value)}
                  className="w-full min-h-[40px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                >
                  <option value="">Escolha um contato apto ({filteredContacts.length} visíveis)...</option>
                  {eligibleContacts.length > 0 && (
                    <optgroup label={`Prontos para WhatsApp (${eligibleContacts.length})`}>
                      {eligibleContacts.map((c) => (
                        <option key={c.contact_key} value={c.contact_key}>
                          {c.business_name} • {c.phone_e164 || c.phone_original} • Autorizado LGPD [{c.source_table === "CRM" ? "CRM" : "Prospecção"}]
                        </option>
                      ))}
                    </optgroup>
                  )}
                  {pendingConsentContacts.length > 0 && (
                    <optgroup label={`Telefone válido — pendente consentimento LGPD (${pendingConsentContacts.length})`}>
                      {pendingConsentContacts.map((c) => (
                        <option key={c.contact_key} value={c.contact_key}>
                          {c.business_name} • {c.phone_e164 || c.phone_original} • Registrar LGPD [{c.source_table === "CRM" ? "CRM" : "Prospecção"}]
                        </option>
                      ))}
                    </optgroup>
                  )}
                  {blockedContacts.length > 0 && (
                    <optgroup label={`Bloqueados / Sem telefone ou Opt-out (${blockedContacts.length})`}>
                      {blockedContacts.map((c) => (
                        <option key={c.contact_key} value={c.contact_key} disabled>
                          {c.business_name} • {c.eligibility_reason || "Sem telefone / Opt-out"} [{c.source_table === "CRM" ? "CRM" : "Prospecção"}]
                        </option>
                      ))}
                    </optgroup>
                  )}
                </select>

                {leadDetail && (
                  <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] space-y-2.5">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[var(--ug-text-secondary)]">
                      <div>
                        <span className="text-[var(--ug-text-muted)] block">Empresa / Contato</span>
                        <strong className="text-[var(--ug-text-primary)]">{leadDetail.business_name}</strong>
                      </div>
                      <div>
                        <span className="text-[var(--ug-text-muted)] block">País</span>
                        <strong className="text-[var(--ug-text-primary)]">{leadDetail.phone_country || leadDetail.country || "BR"}</strong>
                      </div>
                      <div>
                        <span className="text-[var(--ug-text-muted)] block">Telefone informado</span>
                        <span className="font-mono text-[var(--ug-text-primary)]">{leadDetail.phone_original || "Não informado"}</span>
                      </div>
                      <div>
                        <span className="text-[var(--ug-text-muted)] block">Telefone normalizado (E.164)</span>
                        <span className="font-mono font-semibold text-[var(--ug-text-primary)]">{leadDetail.phone_e164 || "Inválido / Ausente"}</span>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(leadDetail.phone_verification_status)}`}>
                        {translateEnumLabel(leadDetail.phone_verification_status)}
                      </span>
                      <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(leadDetail.whatsapp_status)}`}>
                        {translateEnumLabel(leadDetail.whatsapp_status)}
                      </span>
                    </div>
                    {!leadDetail.whatsapp_confirmed && phoneIsValid && (
                      <p className="text-[11px] text-[var(--ug-text-muted)]">
                        Telefone válido no padrão internacional; isso não confirma se o número possui WhatsApp ativo.
                      </p>
                    )}

                    {!hasConsent && !isOptOut && (
                      <form onSubmit={handleQuickGrantConsent} className="p-3 rounded-lg ug-card border border-[var(--ug-border)] space-y-2">
                        <div className="font-semibold text-[var(--ug-warning-fg)]">
                          Consentimento LGPD obrigatório para liberar mensagens:
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          <input
                            type="text"
                            value={consentSource}
                            onChange={(e) => setConsentSource(e.target.value)}
                            placeholder="Origem da autorização *"
                            required
                            className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                          />
                          <input
                            type="text"
                            value={consentEvidence}
                            onChange={(e) => setConsentEvidence(e.target.value)}
                            placeholder="Evidência (ex: Formulário #123 / Teste operador) *"
                            required
                            className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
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

                    {isOptOut && (
                      <div className="p-2.5 rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium">
                        Contato em Opt-out LGPD. Mensagens estão bloqueadas por política de conformidade.
                      </div>
                    )}
                  </div>
                )}
              </div>
            </SectionCard>

            <SectionCard
              title="2. Escrever Mensagem"
              subtitle="Escreva livremente (com acentos, emojis ou texto longo) ou preencha a partir de um modelo aprovado."
            >
              <div className="space-y-3">
                <select
                  aria-label="Escolher modelo aprovado"
                  value={selectedTplId}
                  onChange={(e) => handleApplyTemplate(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                >
                  <option value="">Texto livre (ou carregar modelo aprovado: {approvedTemplates.length})</option>
                  {approvedTemplates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name} (v{t.version})
                    </option>
                  ))}
                </select>
                <textarea
                  rows={5}
                  aria-label="Mensagem WhatsApp"
                  value={messageText}
                  onChange={(e) => {
                    setMessageText(e.target.value);
                    setOpenedResult(null);
                    setPopupBlockedHint(false);
                    setActiveIdempotencyKey(makeUuidLikeKey());
                  }}
                  placeholder="Digite aqui a mensagem completa que deseja enviar..."
                  className="w-full p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
                <div className="flex justify-between text-[11px] text-[var(--ug-text-muted)]">
                  <span>Sem truncamento: acentos, emojis e mensagens longas são preservados integralmente.</span>
                  <span className="tabular-nums">{messageText.length} caracteres</span>
                </div>
              </div>
            </SectionCard>
          </div>

          {/* Coluna Direita: Passo 3, Passo 4 e Passo 5 */}
          <div className="lg:col-span-5 space-y-4">
            <SectionCard
              title="3. Visualizar &amp; Validar"
              subtitle="Confira exatamente como a mensagem será aberta ou enviada."
            >
              <div className="space-y-3">
                <div className="p-3 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border)] min-h-[110px] whitespace-pre-wrap break-words text-[var(--ug-text-primary)]">
                  {messageText.trim() || "A mensagem digitada aparecerá aqui na íntegra antes de abrir o WhatsApp."}
                </div>

                <div className="space-y-1.5 p-3 rounded-xl bg-[var(--ug-surface-2)]">
                  <div className="flex items-center justify-between">
                    <span>Telefone internacional válido</span>
                    <span className={phoneIsValid ? "text-[var(--ug-success-fg)] font-semibold" : "text-[var(--ug-danger-fg)] font-semibold"}>
                      {phoneIsValid ? `OK (${leadDetail?.phone_e164})` : "Pendente"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span>Consentimento LGPD ativo</span>
                    <span className={hasConsent ? "text-[var(--ug-success-fg)] font-semibold" : "text-[var(--ug-danger-fg)] font-semibold"}>
                      {isOptOut ? "Bloqueado (Opt-out)" : hasConsent ? "Autorizado" : "Pendente"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span>Conteúdo da mensagem</span>
                    <span className={messageValid ? "text-[var(--ug-success-fg)] font-semibold" : "text-[var(--ug-warning-fg)] font-semibold"}>
                      {messageValid ? "Pronto" : "Escreva a mensagem"}
                    </span>
                  </div>
                </div>

                {previewWaUrl && (
                  <div className="p-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] text-[11px] font-mono text-[var(--ug-text-muted)] break-all">
                    {previewWaUrl.length > 160 ? `${previewWaUrl.slice(0, 160)}...` : previewWaUrl}
                  </div>
                )}
              </div>
            </SectionCard>

            <SectionCard
              title="4. Abrir WhatsApp / Enviar"
              subtitle={
                isEvoConnected
                  ? "Seu WhatsApp está conectado via QR Code (Evolution API). Clique para enviar direto pelo sistema."
                  : isOfficialConnected
                    ? "API Oficial Meta ativa. Você pode enviar direto pela Meta ou abrir manualmente no WhatsApp."
                    : "Modo Assistido ativo (wa.me gratuito) — ou conecte seu WhatsApp por QR Code gratuitamente."
              }
            >
              <div className="space-y-3">
                {(isEvoConnected || isOfficialConnected) && (
                  <div className="flex flex-wrap gap-3 p-2.5 rounded-lg bg-[var(--ug-surface-2)]">
                    {isEvoConnected && (
                      <label className="inline-flex items-center gap-1.5 cursor-pointer">
                        <input
                          type="radio"
                          name="wa-send-mode"
                          checked={sendMode === "EVOLUTION"}
                          onChange={() => setSendMode("EVOLUTION")}
                        />
                        <span>WhatsApp Conectado (Evolution QR)</span>
                      </label>
                    )}
                    {isOfficialConnected && (
                      <label className="inline-flex items-center gap-1.5 cursor-pointer">
                        <input
                          type="radio"
                          name="wa-send-mode"
                          checked={sendMode === "OFFICIAL"}
                          onChange={() => setSendMode("OFFICIAL")}
                        />
                        <span>API Oficial Meta Cloud</span>
                      </label>
                    )}
                    <label className="inline-flex items-center gap-1.5 cursor-pointer">
                      <input
                        type="radio"
                        name="wa-send-mode"
                        checked={sendMode === "MANUAL"}
                        onChange={() => setSendMode("MANUAL")}
                      />
                      <span>Modo Assistido (wa.me)</span>
                    </label>
                  </div>
                )}

                <div className="flex flex-col gap-2">
                  {sendMode === "EVOLUTION" && isEvoConnected ? (
                    <button
                      type="button"
                      disabled={!canExecuteSend || busyAction === "send_evolution"}
                      onClick={() => handleExecuteWhatsAppAction("EVOLUTION")}
                      className="w-full py-2.5 px-4 min-h-[42px] rounded-lg bg-emerald-700 hover:bg-emerald-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold inline-flex items-center justify-center gap-2"
                    >
                      <Send className="w-4 h-4" aria-hidden="true" />
                      <span>{busyAction === "send_evolution" ? "Enviando pelo WhatsApp..." : "Enviar Agora pelo WhatsApp Conectado"}</span>
                    </button>
                  ) : sendMode === "OFFICIAL" && isOfficialConnected ? (
                    <button
                      type="button"
                      disabled={!canExecuteSend || busyAction === "send_official"}
                      onClick={() => handleExecuteWhatsAppAction("OFFICIAL")}
                      className="w-full py-2.5 px-4 min-h-[42px] rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold inline-flex items-center justify-center gap-2"
                    >
                      <Send className="w-4 h-4" aria-hidden="true" />
                      <span>{busyAction === "send_official" ? "Enviando pela Meta..." : "Enviar pela API Oficial"}</span>
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={!canExecuteSend || busyAction === "open_whatsapp"}
                      onClick={() => handleExecuteWhatsAppAction("MANUAL")}
                      className="w-full py-2.5 px-4 min-h-[42px] rounded-lg bg-emerald-700 hover:bg-emerald-600 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold inline-flex items-center justify-center gap-2"
                    >
                      <ExternalLink className="w-4 h-4" aria-hidden="true" />
                      <span>{busyAction === "open_whatsapp" ? "Abrindo WhatsApp..." : "Abrir WhatsApp"}</span>
                    </button>
                  )}

                  {(isEvoConnected || isOfficialConnected) && sendMode !== "MANUAL" && (
                    <button
                      type="button"
                      disabled={!canExecuteSend || busyAction === "open_whatsapp"}
                      onClick={() => handleExecuteWhatsAppAction("MANUAL")}
                      className="w-full py-2 px-3 min-h-[36px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] disabled:opacity-50 text-[var(--ug-text-primary)] font-medium"
                    >
                      Abrir WhatsApp (Manual wa.me)
                    </button>
                  )}

                  {!isEvoConnected && (
                    <button
                      type="button"
                      onClick={() => setActiveTab("qrcode")}
                      className="w-full py-2 px-3 min-h-[36px] rounded-lg border border-indigo-500/40 bg-indigo-500/10 hover:bg-indigo-500/20 text-[var(--ug-accent-fg)] font-semibold inline-flex items-center justify-center gap-1.5"
                    >
                      <QrCode className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Conectar WhatsApp Business por QR Code (Grátis)</span>
                    </button>
                  )}
                </div>

                {/* PASSO 5 — RESULTADO EXPLÍCITO & CONFIRMAÇÃO SEPARADA */}
                {openedResult && (
                  <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border)] space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <strong className="text-[var(--ug-text-primary)]">5. Resultado</strong>
                      <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(openedResult.delivery_status || openedResult.status)}`}>
                        {translateEnumLabel(openedResult.delivery_status || openedResult.status)}
                      </span>
                    </div>
                    <p className="text-[var(--ug-text-primary)] font-medium">{openedResult.message}</p>
                    {openedResult.external_message_id && (
                      <div className="font-mono text-[11px] text-[var(--ug-text-muted)] break-all">
                        ID Meta: {openedResult.external_message_id}
                      </div>
                    )}
                    {popupBlockedHint && openedResult.manual_whatsapp_link && (
                      <div className="p-2 rounded-lg bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]">
                        Caso a aba não tenha aberto automaticamente, clique no link direto abaixo.
                      </div>
                    )}
                    <div className="flex flex-wrap gap-2">
                      {openedResult.manual_whatsapp_link && (
                        <a
                          href={openedResult.manual_whatsapp_link}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium inline-flex items-center gap-1.5"
                        >
                          <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Link direto wa.me</span>
                        </a>
                      )}
                      {openedResult.mode === "MANUAL" &&
                        openedResult.delivery_status !== "MANUAL_CONFIRMED_SENT" &&
                        openedResult.interaction_id && (
                          <button
                            type="button"
                            disabled={busyAction === `manual_ok_${openedResult.interaction_id}`}
                            onClick={() => handleConfirmManualSent(openedResult.interaction_id)}
                            className="px-3.5 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                          >
                            {busyAction === `manual_ok_${openedResult.interaction_id}` ? "Registrando..." : "Registrar envio manual"}
                          </button>
                        )}
                      {openedResult.rendered_message && (
                        <button
                          type="button"
                          onClick={() => copyText(openedResult.rendered_message)}
                          className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card text-[var(--ug-text-secondary)] inline-flex items-center gap-1"
                        >
                          <ClipboardCopy className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Copiar texto</span>
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </SectionCard>
          </div>
        </div>
      )}

      {/* ABA CONECTAR WHATSAPP POR QR CODE (EVOLUTION API V2 — GRATUITO) */}
      {activeTab === "qrcode" && (
        <div className="space-y-5 text-xs">
          <SectionCard
            title="Conectar WhatsApp Business por QR Code (Evolution API v2)"
            subtitle="Solução gratuita hospedada no servidor da plataforma. Escaneie o QR Code no seu celular para enviar direto pelo sistema."
            action={
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyAction === "evo_status"}
                  onClick={handleCheckEvolutionState}
                  className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium inline-flex items-center gap-1.5"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${busyAction === "evo_status" ? "animate-spin" : ""}`} aria-hidden="true" />
                  <span>{busyAction === "evo_status" ? "Verificando..." : "Atualizar Status"}</span>
                </button>
                {evoStatus?.configured && (evoStatus?.connected || evoStatus?.connection_state === "AGUARDANDO_QR" || Boolean(evoQrBase64)) && (
                  <button
                    type="button"
                    disabled={busyAction === "evo_disc"}
                    onClick={handleDisconnectEvolution}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium inline-flex items-center gap-1"
                  >
                    <Unplug className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>{busyAction === "evo_disc" ? "Desconectando..." : "Desconectar Aparelho"}</span>
                  </button>
                )}
              </div>
            }
          >
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-7 space-y-4">
                <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--ug-text-primary)] inline-flex items-center gap-1.5">
                      <Smartphone className="w-4 h-4 text-emerald-500" aria-hidden="true" />
                      <span>Estado da Conexão</span>
                    </span>
                    <StatusPill
                      status={isEvoConnected ? "EXECUTED" : evoStatus?.connection_state === "ERRO_CONEXAO" ? "FAILED" : "PENDING"}
                      label={evoStatus?.connection_state_label || "Pronto para gerar QR Code"}
                    />
                  </div>
                  {isEvoConnected && (
                    <div className="text-[var(--ug-success-fg)] font-medium">
                      Número pareado: {evoStatus?.connected_number || evoStatus?.instance_name}
                      {evoStatus?.profile_name ? ` (${evoStatus.profile_name})` : ""}
                    </div>
                  )}
                  {evoStatus?.last_error && (
                    <div className="p-2.5 rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)]">
                      {evoStatus.last_error}
                    </div>
                  )}
                </div>

                {!isEvoConnected && (
                  <form onSubmit={handleConnectEvolutionQR} autoComplete="off" className="space-y-3">
                    <div
                      className={`p-3 rounded-xl bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)] space-y-1.5 border ${
                        evoRiskHighlight ? "border-amber-400 ring-2 ring-amber-400/50" : "border-transparent"
                      }`}
                    >
                      <div className="font-semibold">Aviso importante antes de conectar:</div>
                      <p>
                        A conexão por QR Code (Evolution API / WhatsApp Web) é gratuita, mas não é API oficial da Meta.
                        Disparos em massa sem autorização podem resultar em restrição do número. Recomendamos usar um chip secundário dedicado e respeitar limites moderados.
                      </p>
                      <label className="flex items-start gap-2 pt-1 cursor-pointer font-medium">
                        <input
                          type="checkbox"
                          checked={evoRiskAck}
                          onChange={(e) => {
                            setEvoRiskAck(e.target.checked);
                            if (e.target.checked) {
                              setEvoRiskHighlight(false);
                              setEvoInlineFeedback(null);
                            }
                          }}
                          className="mt-0.5"
                        />
                        <span>Entendo os riscos e quero conectar meu WhatsApp por QR Code agora.</span>
                      </label>
                    </div>

                    {evoInlineFeedback && (
                      <div
                        role="alert"
                        className={`p-3 rounded-xl text-xs font-medium ${
                          evoInlineFeedback.type === "error"
                            ? "bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)]"
                            : evoInlineFeedback.type === "success"
                              ? "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]"
                              : "bg-[var(--ug-surface-2)] text-[var(--ug-text-primary)] border border-[var(--ug-border)]"
                        }`}
                      >
                        {evoInlineFeedback.text}
                      </div>
                    )}

                    <button
                      type="submit"
                      disabled={busyAction === "evo_connect"}
                      className="w-full py-3 px-4 min-h-[44px] rounded-xl bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white font-semibold inline-flex items-center justify-center gap-2 text-sm"
                    >
                      <QrCode className="w-4 h-4" aria-hidden="true" />
                      <span>{busyAction === "evo_connect" ? "Gerando QR Code..." : evoQrBase64 ? "Gerar Novo QR Code" : "Gerar QR Code para Conectar"}</span>
                    </button>

                    <div className="pt-1">
                      <button
                        type="button"
                        onClick={() => setShowCustomEvo((prev) => !prev)}
                        className="text-[11px] text-[var(--ug-text-muted)] hover:text-[var(--ug-text-secondary)] underline"
                      >
                        {showCustomEvo
                          ? "Ocultar configuração avançada (usar servidor integrado da plataforma)"
                          : "Usar servidor Evolution próprio externo (opcional — avançado)"}
                      </button>
                      {showCustomEvo && (
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 mt-2.5 p-3 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)]">
                          <input
                            type="text"
                            name="ugos_evo_inst_custom"
                            autoComplete="off"
                            data-lpignore="true"
                            data-1p-ignore="true"
                            data-form-type="other"
                            value={evoInstanceName}
                            onChange={(e) => setEvoInstanceName(e.target.value)}
                            placeholder={`Instância (padrão: ${evoStatus?.instance_name || "automática"})`}
                            className="min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                          />
                          <input
                            type="url"
                            name="ugos_evo_url_custom"
                            autoComplete="off"
                            data-lpignore="true"
                            data-1p-ignore="true"
                            data-form-type="other"
                            value={evoCustomUrl}
                            onChange={(e) => setEvoCustomUrl(e.target.value)}
                            placeholder="https://sua-evolution-api.exemplo"
                            className="min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                          />
                          <input
                            type="text"
                            name="ugos_evo_key_custom"
                            autoComplete="new-password"
                            data-lpignore="true"
                            data-1p-ignore="true"
                            data-form-type="other"
                            value={evoCustomKey}
                            onChange={(e) => setEvoCustomKey(e.target.value)}
                            placeholder="API Key externa (opcional)"
                            className="min-h-[36px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                          />
                        </div>
                      )}
                    </div>
                  </form>
                )}

                {isEvoConnected && (
                  <div className="space-y-4">
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => setActiveTab("compose")}
                        className="px-4 py-2.5 min-h-[40px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold inline-flex items-center gap-2"
                      >
                        <Send className="w-4 h-4" aria-hidden="true" />
                        <span>Ir para Enviar WhatsApp Agora</span>
                      </button>
                    </div>

                    <form onSubmit={handleEvolutionTestSend} className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-3">
                      <div className="font-semibold text-[var(--ug-text-primary)]">Enviar Mensagem de Teste Rápido (Seu Próprio Celular)</div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                        <input
                          type="text"
                          value={evoTestPhone}
                          onChange={(e) => setEvoTestPhone(e.target.value)}
                          placeholder="Seu WhatsApp com DDD ex: (14) 99999-0000"
                          className="min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                        />
                        <input
                          type="text"
                          value={evoTestMsg}
                          onChange={(e) => setEvoTestMsg(e.target.value)}
                          placeholder="Mensagem de teste"
                          className="min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                        />
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <label className="flex items-center gap-2 cursor-pointer text-[var(--ug-text-secondary)]">
                          <input type="checkbox" checked={evoTestAuth} onChange={(e) => setEvoTestAuth(e.target.checked)} />
                          <span>Confirmo que este é um número autorizado para teste.</span>
                        </label>
                        <button
                          type="submit"
                          disabled={busyAction === "evo_test_send"}
                          className="px-3.5 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                        >
                          {busyAction === "evo_test_send" ? "Enviando..." : "Enviar Teste Agora"}
                        </button>
                      </div>
                    </form>
                  </div>
                )}
              </div>

              <div className="lg:col-span-5">
                <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border)] flex flex-col items-center justify-center min-h-[300px] text-center space-y-3">
                  {isEvoConnected ? (
                    <>
                      <CheckCircle2 className="w-12 h-12 text-emerald-500" aria-hidden="true" />
                      <div className="text-sm font-semibold text-[var(--ug-text-primary)]">WhatsApp Pareado e Ativo</div>
                      <p className="text-[var(--ug-text-secondary)]">
                        Agora você pode enviar mensagens diretamente na aba <strong>Enviar WhatsApp</strong> sem pagar taxas da Meta.
                      </p>
                    </>
                  ) : evoQrBase64 ? (
                    <>
                      <div className="p-3 bg-white rounded-xl">
                        <img src={evoQrBase64} alt="QR Code WhatsApp Evolution API" className="w-56 h-56 object-contain" />
                      </div>
                      {evoPairingCode && (
                        <div className="font-mono text-sm font-bold tracking-widest px-3 py-1.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]">
                          Código: {evoPairingCode}
                        </div>
                      )}
                      <ol className="text-left text-[var(--ug-text-secondary)] space-y-1 max-w-xs">
                        <li><strong>1.</strong> Abra o <strong>WhatsApp Business</strong> no celular.</li>
                        <li><strong>2.</strong> Toque em <strong>Aparelhos conectados → Conectar aparelho</strong>.</li>
                        <li><strong>3.</strong> Aponte a câmera para este QR Code e aguarde alguns segundos.</li>
                      </ol>
                    </>
                  ) : (
                    <>
                      <QrCode className="w-12 h-12 text-[var(--ug-text-muted)]" aria-hidden="true" />
                      <div className="font-semibold text-[var(--ug-text-primary)]">QR Code aparecerá aqui</div>
                      <p className="text-[var(--ug-text-muted)] max-w-xs">
                        Marque a ciência de risco ao lado e clique em <strong>Gerar QR Code para Conectar</strong> para parear seu WhatsApp Business.
                      </p>
                    </>
                  )}
                </div>
              </div>
            </div>
          </SectionCard>
        </div>
      )}

      {/* ABA HISTÓRICO */}
      {activeTab === "history" && (
        <SectionCard
          title="Histórico Auditável de Mensagens"
          subtitle="Diferencia claramente mensagem preparada, WhatsApp aberto, envio manual confirmado pelo usuário, envio aceito pela API, entrega, leitura e falha."
          action={
            <select
              aria-label="Filtrar histórico WhatsApp"
              value={historyFilter}
              onChange={(e) => setHistoryFilter(e.target.value)}
              className="min-h-[34px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
            >
              <option value="ALL">Todos os registros</option>
              <option value="PREPARED">Mensagem preparada</option>
              <option value="WHATSAPP_OPENED">WhatsApp aberto</option>
              <option value="MANUAL_CONFIRMED_SENT">Envio manual confirmado</option>
              <option value="ACCEPTED_BY_PROVIDER">Envio aceito pela API</option>
              <option value="DELIVERED">Mensagem entregue</option>
              <option value="READ">Mensagem lida</option>
              <option value="INBOUND">Respostas recebidas</option>
              <option value="FAILED">Falha</option>
            </select>
          }
        >
          {filteredHistory.length === 0 ? (
            <EmptyState
              icon={<History className="w-5 h-5" />}
              title="Nenhum histórico neste filtro"
              description="As mensagens preparadas, abertas ou enviadas aparecerão aqui."
            />
          ) : (
            <div className="overflow-x-auto text-xs">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[var(--ug-border)] text-[var(--ug-text-muted)]">
                    <th className="py-2.5 pr-3 font-medium">Data</th>
                    <th className="py-2.5 px-3 font-medium">Contato</th>
                    <th className="py-2.5 px-3 font-medium">Canal</th>
                    <th className="py-2.5 px-3 font-medium">Status</th>
                    <th className="py-2.5 px-3 font-medium">Mensagem</th>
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
                        {h.direction === "INBOUND"
                          ? "Recebida"
                          : h.channel === "WHATSAPP_MANUAL_LINK"
                            ? "Modo Assistido"
                            : h.channel === "WHATSAPP_EVOLUTION"
                              ? "WhatsApp Conectado (Evolution)"
                              : "API Oficial Meta"}
                      </td>
                      <td className="py-2.5 px-3">
                        <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(h.delivery_status)}`}>
                          {translateEnumLabel(h.delivery_status)}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 max-w-md whitespace-pre-wrap break-words text-[var(--ug-text-secondary)]">
                        {h.error_detail || h.message_preview || "—"}
                      </td>
                      <td className="py-2.5 pl-3 text-right">
                        {h.channel === "WHATSAPP_MANUAL_LINK" &&
                          !h.confirmed_by_operator &&
                          ["PREPARED", "WHATSAPP_OPENED", "MANUAL_OPENED"].includes(h.delivery_status) && (
                            <button
                              type="button"
                              disabled={busyAction === `manual_ok_${h.id}`}
                              onClick={() => handleConfirmManualSent(h.id)}
                              className="px-2.5 py-1 min-h-[30px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-medium"
                            >
                              {busyAction === `manual_ok_${h.id}` ? "Salvando..." : "Registrar envio manual"}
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

      {/* ABA CONVERSAS */}
      {activeTab === "conversations" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 text-xs">
          <div className="lg:col-span-5">
            <SectionCard title="Conversas" subtitle="Selecione um contato para ver a linha do tempo.">
              {(hubData?.conversations || []).length === 0 ? (
                <EmptyState
                  icon={<MessageSquare className="w-5 h-5" />}
                  title="Nenhuma conversa iniciada"
                  description="Use 'Enviar WhatsApp' para iniciar seu primeiro contato."
                  actionLabel="Ir para Enviar WhatsApp"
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
              title={selectedConversation ? selectedConversation.business_name : "Linha do Tempo"}
              subtitle={selectedConversation ? `${selectedConversation.phone_e164 || "Sem telefone"}` : "Selecione uma conversa."}
              action={
                selectedConversation && (
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedLeadId(selectedConversation.lead_id);
                      setActiveTab("compose");
                    }}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                  >
                    Nova mensagem
                  </button>
                )
              }
            >
              {!selectedConversation ? (
                <p className="text-[var(--ug-text-muted)]">Nenhuma conversa selecionada.</p>
              ) : (
                <div className="space-y-3 max-h-[500px] overflow-y-auto">
                  {(selectedConversation.messages || []).map((m: any) => (
                    <div key={m.id} className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--ug-text-primary)]">
                          {m.direction === "INBOUND" ? "Resposta recebida" : m.channel === "WHATSAPP_MANUAL_LINK" ? "Modo Assistido" : "API Oficial Meta"}
                        </span>
                        <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(m.delivery_status)}`}>
                          {translateEnumLabel(m.delivery_status)}
                        </span>
                      </div>
                      <p className="text-[var(--ug-text-secondary)] whitespace-pre-wrap break-words">{m.message_preview}</p>
                      {m.error_detail && <p className="text-[var(--ug-danger-fg)]">{m.error_detail}</p>}
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[var(--ug-text-muted)]">
                        <span>{formatDateBR(m.created_at, true)}</span>
                        {m.channel === "WHATSAPP_MANUAL_LINK" &&
                          !m.confirmed_by_operator &&
                          ["PREPARED", "WHATSAPP_OPENED", "MANUAL_OPENED"].includes(m.delivery_status) && (
                            <button
                              type="button"
                              disabled={busyAction === `manual_ok_${m.id}`}
                              onClick={() => handleConfirmManualSent(m.id)}
                              className="px-2.5 py-1 min-h-[32px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                            >
                              Registrar envio manual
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

      {/* ABA MODELOS */}
      {activeTab === "templates" && (
        <SectionCard
          title="Modelos de Mensagem"
          subtitle="Variáveis permitidas: {{nome_empresa}}, {{categoria}}, {{cidade}}, {{nome_operador}}."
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
                      {tpl.approved_by_operator ? "Aprovado" : "Pendente de aprovação"}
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
                    disabled={busyAction === `prev_tpl_${tpl.id}`}
                    onClick={async () => {
                      setBusyAction(`prev_tpl_${tpl.id}`);
                      try {
                        const res = await apiFetch(`/api/v1/local-leads/templates/${tpl.id}/preview`, {
                          method: "POST",
                          body: JSON.stringify({
                            lead_id: selectedLeadId || null,
                            nome_operador: meData?.user?.full_name || "Equipe",
                          }),
                        });
                        setPreviewTextByTpl((p) => ({ ...p, [tpl.id]: res.rendered_text || "" }));
                      } catch (err: any) {
                        notifyFeedback("error", err?.message || "Erro ao pré-visualizar modelo.");
                      } finally {
                        setBusyAction("");
                      }
                    }}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                  >
                    {busyAction === `prev_tpl_${tpl.id}` ? "Gerando..." : "Pré-visualizar"}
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
                      disabled={busyAction === `app_tpl_${tpl.id}`}
                      onClick={async () => {
                        setBusyAction(`app_tpl_${tpl.id}`);
                        try {
                          await apiFetch(`/api/v1/local-leads/templates/${tpl.id}/approve`, { method: "POST" });
                          notifyFeedback("success", "Modelo aprovado e liberado para uso.");
                          await loadWhatsAppData();
                        } catch (err: any) {
                          notifyFeedback("error", err?.message || "Erro ao aprovar modelo.");
                        } finally {
                          setBusyAction("");
                        }
                      }}
                      className="px-3 py-1.5 min-h-[34px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                    >
                      {busyAction === `app_tpl_${tpl.id}` ? "Aprovando..." : "Aprovar Modelo"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* ABA FILA & OPT-OUT */}
      {activeTab === "queue" && (
        <div className="space-y-5 text-xs">
          <SectionCard
            title="Fila Programada (API Oficial)"
            subtitle="Respeita horário comercial e limites configurados."
            action={
              <button
                type="button"
                disabled={busyAction === "process_queue"}
                onClick={async () => {
                  setBusyAction("process_queue");
                  try {
                    const res = await apiFetch("/api/v1/local-leads/queue/process", { method: "POST" });
                    notifyFeedback(
                      "info",
                      res?.skipped_reason
                        ? `Fila aguardando: ${translateEnumLabel(res.skipped_reason)}`
                        : `Fila processada: ${res?.processed ?? 0} verificados, ${res?.sent ?? 0} aceitos, ${res?.failed ?? 0} falhas.`
                    );
                    await loadWhatsAppData();
                  } catch (err: any) {
                    notifyFeedback("error", err?.message || "Erro ao processar fila.");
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
                description="Envios agendados para janela comercial aparecerão aqui."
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
                          disabled={busyAction === `cancel_q_${q.id}`}
                          onClick={async () => {
                            setBusyAction(`cancel_q_${q.id}`);
                            try {
                              await apiFetch(`/api/v1/local-leads/queue/${q.id}/cancel`, { method: "POST" });
                              notifyFeedback("info", "Envio cancelado na fila.");
                              await loadWhatsAppData();
                            } catch (err: any) {
                              notifyFeedback("error", err?.message || "Erro ao cancelar item.");
                            } finally {
                              setBusyAction("");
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

          <SectionCard title="Lista de Bloqueio (Opt-out LGPD)" subtitle="Números nesta lista são bloqueados para envio.">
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

      {/* ABA CONFIGURAÇÃO DA API OFICIAL */}
      {activeTab === "settings" && (
        <div className="space-y-5 text-xs">
          <SectionCard
            title="Configuração da API Oficial (Meta WhatsApp Cloud API)"
            subtitle="Sem credenciais da Meta, o Modo Assistido funciona normalmente. Tokens ficam criptografados no servidor."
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
            <div className="space-y-4">
              {waStatus?.last_error && (
                <div className="p-3 rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium">
                  Último erro: {waStatus.last_error}
                </div>
              )}

              {(waStatus?.missing_fields || []).length > 0 && !isOfficialConnected && (
                <div className="p-3 rounded-xl bg-[var(--ug-surface-2)] space-y-1">
                  <div className="font-semibold text-[var(--ug-text-primary)]">Credenciais necessárias para API Oficial:</div>
                  <ul className="list-disc pl-5 text-[var(--ug-text-muted)] space-y-0.5">
                    {(waStatus.missing_fields || []).map((f: string) => (
                      <li key={f}>{f}</li>
                    ))}
                  </ul>
                </div>
              )}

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
                      placeholder={waStatus?.masked_token || "Cole o Access Token da Meta"}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="wa-secret" className="block font-medium text-[var(--ug-text-secondary)]">
                      App Secret Meta (Assinatura Webhook)
                    </label>
                    <input
                      id="wa-secret"
                      type="password"
                      value={waAppSecret}
                      onChange={(e) => setWaAppSecret(e.target.value)}
                      placeholder={waStatus?.app_secret_configured ? "Configurado (oculto)" : "Obrigatório para webhook"}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="wa-vtok" className="block font-medium text-[var(--ug-text-secondary)]">
                      Verify Token do Webhook
                    </label>
                    <input
                      id="wa-vtok"
                      type="text"
                      value={waVerifyToken}
                      onChange={(e) => setWaVerifyToken(e.target.value)}
                      placeholder={waStatus?.verify_token_configured ? "Configurado" : "Palavra secreta do webhook"}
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

              {isOfficialConnected && (
                <form onSubmit={handleAuthorizedTestSend} className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-3 border border-[var(--ug-border-subtle)]">
                  <div className="font-semibold text-[var(--ug-text-primary)]">Teste Real de Envio pela API Oficial (Destinatário Autorizado)</div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <input
                      type="text"
                      value={testToPhone}
                      onChange={(e) => setTestToPhone(e.target.value)}
                      placeholder="Telefone autorizado para teste (+55...)"
                      className="min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                    <input
                      type="text"
                      value={testMsg}
                      onChange={(e) => setTestMsg(e.target.value)}
                      placeholder="Mensagem de teste"
                      className="min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="flex items-center gap-2 cursor-pointer text-[var(--ug-text-secondary)]">
                      <input type="checkbox" checked={testAuthorized} onChange={(e) => setTestAuthorized(e.target.checked)} />
                      <span>Confirmo que este destinatário é um número de teste autorizado.</span>
                    </label>
                    <button
                      type="submit"
                      disabled={busyAction === "test_send_wa"}
                      className="px-3.5 py-1.5 min-h-[34px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                    >
                      {busyAction === "test_send_wa" ? "Enviando..." : "Testar Envio Oficial"}
                    </button>
                  </div>
                </form>
              )}
            </div>
          </SectionCard>

          {cfgDraft && (
            <SectionCard
              title="Limites e Regras de Envio"
              subtitle="Envio automático permanece desabilitado por padrão até ativação consciente."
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
                      Limite diário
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
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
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
                      checked={Boolean(cfgDraft.global_messaging_paused)}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, global_messaging_paused: e.target.checked })}
                      className="mt-0.5"
                    />
                    <span>
                      <strong className="block text-[var(--ug-text-primary)]">Pausar todos os envios pela API</strong>
                      <span className="text-[var(--ug-text-muted)]">Interrompe envios automáticos sem afetar o Modo Assistido.</span>
                    </span>
                  </label>
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={busyAction === "save_cfg"}
                    className="px-4 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                  >
                    {busyAction === "save_cfg" ? "Salvando..." : "Salvar Regras"}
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
    </div>
  );
}
