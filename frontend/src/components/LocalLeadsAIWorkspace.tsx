"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ClipboardCopy,
  Download,
  ExternalLink,
  FileCheck2,
  Globe,
  MapPin,
  MessageSquare,
  PauseCircle,
  Phone,
  Play,
  PlayCircle,
  Plus,
  RefreshCw,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  UserCheck,
} from "lucide-react";
import {
  Drawer,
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

const PRESET_CATEGORIES = [
  "Eletricistas",
  "Encanadores",
  "Pedreiros",
  "Pintores",
  "Técnicos de ar-condicionado",
  "Mecânicos",
  "Jardineiros",
  "Empresas de limpeza",
  "Prestadores de manutenção",
];

type TabId = "discovery" | "templates" | "communication" | "governance";

export function LocalLeadsAIWorkspace({
  apiFetch,
  token,
  activeTenantId,
  meData,
  showNotice,
  onReload,
}: {
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  token: string;
  activeTenantId: number | null;
  meData: any;
  showNotice: (msg: string) => void;
  onReload: () => Promise<void>;
}) {
  const [activeTab, setActiveTab] = useState<TabId>("discovery");
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);

  const [metrics, setMetrics] = useState<any>(null);
  const [leads, setLeads] = useState<any[]>([]);
  const [leadsTotal, setLeadsTotal] = useState(0);
  const [searches, setSearches] = useState<any[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [queueItems, setQueueItems] = useState<any[]>([]);
  const [suppressionItems, setSuppressionItems] = useState<any[]>([]);
  const [routines, setRoutines] = useState<any[]>([]);
  const [config, setConfig] = useState<any>(null);

  // Formulário de Descoberta Local
  const [searchCity, setSearchCity] = useState("Campinas");
  const [searchState, setSearchState] = useState("SP");
  const [searchCategory, setSearchCategory] = useState("Eletricistas");
  const [searchSubcategory, setSearchSubcategory] = useState("");
  const [searchRadius, setSearchRadius] = useState("15");
  const [searchMaxResults, setSearchMaxResults] = useState("20");
  const [selectedSources, setSelectedSources] = useState<string[]>(["openstreetmap", "website", "directory"]);
  const [seedUrlsText, setSeedUrlsText] = useState("");
  const [scheduleCron, setScheduleCron] = useState("");

  // Filtros de Base
  const [filterSearch, setFilterSearch] = useState("");
  const [filterCity, setFilterCity] = useState("");
  const [filterCategory, setFilterCategory] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [filterWaStatus, setFilterWaStatus] = useState("");
  const [filterMinScore, setFilterMinScore] = useState("0");

  // Drawer de Detalhe do Lead
  const [selectedLead, setSelectedLead] = useState<any>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [consentStatus, setConsentStatus] = useState<"GRANTED" | "REVOKED" | "PENDING">("GRANTED");
  const [consentSource, setConsentSource] = useState("Formulário de solicitação comercial");
  const [consentEvidence, setConsentEvidence] = useState("Solicitação confirmada pelo responsável comercial");
  const [consentPurpose, setConsentPurpose] = useState("Apresentação e orçamento de serviços compatíveis via contato autorizado");
  const [interactTemplateId, setInteractTemplateId] = useState<string>("");
  const [interactMessage, setInteractMessage] = useState("");
  const [lastPreparedInteract, setLastPreparedInteract] = useState<any>(null);
  const [leadNotesDraft, setLeadNotesDraft] = useState("");
  const [leadStatusDraft, setLeadStatusDraft] = useState("NEW");

  // Modelos Comerciais
  const [newTplOpen, setNewTplOpen] = useState(false);
  const [tplName, setTplName] = useState("");
  const [tplObjective, setTplObjective] = useState("");
  const [tplCategoryKey, setTplCategoryKey] = useState("PRESENTATION");
  const [tplBody, setTplBody] = useState(
    "Olá {{nome_empresa}}, sou {{nome_operador}} ({{cidade}}). Conforme sua autorização sobre {{categoria}}, podemos seguir com os detalhes? Responda SAIR para cancelar."
  );
  const [editingTpl, setEditingTpl] = useState<any>(null);
  const [previewTextByTpl, setPreviewTextByTpl] = useState<Record<number, string>>({});

  // Configurações
  const [cfgDraft, setCfgDraft] = useState<any>(null);
  const [cfgBusy, setCfgBusy] = useState(false);

  const loadModuleData = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (filterSearch.trim()) qs.set("search", filterSearch.trim());
      if (filterCity.trim()) qs.set("city", filterCity.trim());
      if (filterCategory.trim()) qs.set("category", filterCategory.trim());
      if (filterStatus) qs.set("status", filterStatus);
      if (filterWaStatus) qs.set("whatsapp_status", filterWaStatus);
      if (Number(filterMinScore) > 0) qs.set("min_score", filterMinScore);

      const [mRes, lRes, sRes, tRes, qRes, supRes, rRes, cRes] = await Promise.all([
        apiFetch("/api/v1/local-leads/metrics"),
        apiFetch(`/api/v1/local-leads?${qs.toString()}`),
        apiFetch("/api/v1/local-leads/searches"),
        apiFetch("/api/v1/local-leads/templates"),
        apiFetch("/api/v1/local-leads/queue"),
        apiFetch("/api/v1/local-leads/suppression"),
        apiFetch("/api/v1/local-leads/routines"),
        apiFetch("/api/v1/local-leads/config"),
      ]);
      setMetrics(mRes);
      setLeads(lRes?.items || []);
      setLeadsTotal(lRes?.total || 0);
      setSearches(sRes?.items || []);
      setTemplates(tRes?.items || []);
      setQueueItems(qRes?.items || []);
      setSuppressionItems(supRes?.items || []);
      setRoutines(rRes?.items || []);
      setConfig(cRes);
      setCfgDraft((prev: any) =>
        prev || {
          ...cRes,
          operator_phone: cRes?.operator_phone_e164 || "",
        }
      );
    } catch (err: any) {
      showNotice(err?.message || "Erro ao carregar módulo Local Leads AI.");
    } finally {
      setLoading(false);
    }
  }, [apiFetch, filterSearch, filterCity, filterCategory, filterStatus, filterWaStatus, filterMinScore, showNotice]);

  useEffect(() => {
    loadModuleData();
  }, [loadModuleData, activeTenantId]);

  const openLeadDetail = async (leadId: number) => {
    try {
      const detail = await apiFetch(`/api/v1/local-leads/${leadId}`);
      setSelectedLead(detail);
      setLeadNotesDraft(detail?.notes || "");
      setLeadStatusDraft(detail?.status || "NEW");
      setLastPreparedInteract(null);
      const firstApproved = templates.find((t) => t.approved_by_operator);
      if (firstApproved && !interactTemplateId) {
        setInteractTemplateId(String(firstApproved.id));
      }
      setDrawerOpen(true);
    } catch (err: any) {
      showNotice(err?.message || "Erro ao carregar detalhes do lead.");
    }
  };

  const handleRunSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchCity.trim() || !searchCategory.trim()) {
      showNotice("Informe cidade e categoria profissional.");
      return;
    }
    setSearching(true);
    try {
      const seeds = seedUrlsText
        .split(/[\n,;]+/)
        .map((x) => x.trim())
        .filter((x) => x.startsWith("http"));
      const res = await apiFetch("/api/v1/local-leads/search", {
        method: "POST",
        body: JSON.stringify({
          city: searchCity.trim(),
          state: searchState.trim(),
          category: searchCategory.trim(),
          subcategory: searchSubcategory.trim(),
          radius_km: Number(searchRadius) || 15,
          max_results: Math.max(1, Math.min(100, Number(searchMaxResults) || 20)),
          sources: selectedSources.length > 0 ? selectedSources : ["openstreetmap"],
          seed_urls: seeds,
          schedule_cron: scheduleCron.trim(),
        }),
      });
      showNotice(
        `Descoberta concluída: ${res?.found_count ?? 0} empresas (${res?.new_count ?? 0} novas, ${res?.duplicate_count ?? 0} duplicadas).`
      );
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao executar descoberta local.");
    } finally {
      setSearching(false);
    }
  };

  const handleExportCsv = async () => {
    try {
      const qs = new URLSearchParams();
      if (filterCity.trim()) qs.set("city", filterCity.trim());
      if (filterCategory.trim()) qs.set("category", filterCategory.trim());
      if (filterStatus) qs.set("status", filterStatus);
      const headers: Record<string, string> = {};
      if (token) headers["Authorization"] = `Bearer ${token}`;
      if (activeTenantId) headers["X-Tenant-Id"] = String(activeTenantId);
      const res = await fetch(`/api/v1/local-leads/export?${qs.toString()}`, { headers });
      if (!res.ok) {
        const b = await res.json().catch(() => ({}));
        throw new Error(b?.detail || `Erro HTTP ${res.status}`);
      }
      const csvText = await res.text();
      const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "union_local_leads.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showNotice("CSV exportado com proteção de fórmulas e registro de auditoria.");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao exportar CSV.");
    }
  };

  const handleRecordConsent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedLead) return;
    try {
      const res = await apiFetch(`/api/v1/local-leads/${selectedLead.id}/consent`, {
        method: "POST",
        body: JSON.stringify({
          consent_status: consentStatus,
          consent_source: consentSource,
          consent_evidence: consentEvidence,
          purpose: consentPurpose,
        }),
      });
      showNotice(`Consentimento ${translateEnumLabel(res.consent_status)} registrado com sucesso.`);
      await openLeadDetail(selectedLead.id);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao registrar consentimento.");
    }
  };

  const handleOptOut = async (leadId: number) => {
    try {
      await apiFetch(`/api/v1/local-leads/${leadId}/opt-out`, {
        method: "POST",
        body: JSON.stringify({
          reason: "Solicitação de opt-out pelo titular/operador",
          source: "OPERATOR_OPT_OUT",
        }),
      });
      showNotice("Opt-out aplicado: bloqueio permanente de envios e fila cancelada.");
      if (selectedLead?.id === leadId) {
        await openLeadDetail(leadId);
      }
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao aplicar opt-out.");
    }
  };

  const handlePrepareInteraction = async (channel: "WHATSAPP_MANUAL_LINK" | "WHATSAPP_OFFICIAL" | "PHONE_CALL") => {
    if (!selectedLead) return;
    try {
      const res = await apiFetch(`/api/v1/local-leads/${selectedLead.id}/interact`, {
        method: "POST",
        body: JSON.stringify({
          channel,
          interaction_type: channel === "PHONE_CALL" ? "CALL_LOG" : "AUTHORIZED_OUTREACH",
          template_id: interactTemplateId ? Number(interactTemplateId) : null,
          custom_message: interactMessage,
          operator_name: meData?.user?.full_name || meData?.user?.email?.split("@")[0] || "Equipe Comercial",
        }),
      });
      setLastPreparedInteract(res);
      showNotice(res?.message || `Interação registrada (${translateEnumLabel(res?.status)}).`);
      await openLeadDetail(selectedLead.id);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Bloqueio de conformidade ao preparar contato.");
    }
  };

  const handlePromoteToCrm = async (leadId: number) => {
    try {
      const res = await apiFetch(`/api/v1/local-leads/${leadId}/promote`, { method: "POST" });
      showNotice(`Lead integrado ao CRM principal (#${res?.crm_lead_id}).`);
      await loadModuleData();
      await onReload();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao promover lead para CRM.");
    }
  };

  const handleDeleteLeadLgpd = async (leadId: number) => {
    try {
      await apiFetch(`/api/v1/local-leads/${leadId}?reason=LGPD_TITULAR_REQUEST`, { method: "DELETE" });
      showNotice("Registro excluído conforme solicitação LGPD.");
      setDrawerOpen(false);
      setSelectedLead(null);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao excluir lead.");
    }
  };

  const handleSaveTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingTpl) {
        await apiFetch(`/api/v1/local-leads/templates/${editingTpl.id}`, {
          method: "PUT",
          body: JSON.stringify({
            name: tplName,
            objective: tplObjective,
            body_text: tplBody,
          }),
        });
        showNotice("Modelo atualizado (nova versão exige nova aprovação antes de uso).");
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
        showNotice("Novo modelo criado. Aprove antes de utilizá-lo em comunicações.");
      }
      setNewTplOpen(false);
      setEditingTpl(null);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar modelo.");
    }
  };

  const handleApproveTemplate = async (tplId: number) => {
    try {
      await apiFetch(`/api/v1/local-leads/templates/${tplId}/approve`, { method: "POST" });
      showNotice("Modelo aprovado pelo operador e liberado para comunicações autorizadas.");
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao aprovar modelo.");
    }
  };

  const handlePreviewTemplate = async (tplId: number) => {
    try {
      const sampleLead = leads[0];
      const res = await apiFetch(`/api/v1/local-leads/templates/${tplId}/preview`, {
        method: "POST",
        body: JSON.stringify({
          lead_id: sampleLead?.id || null,
          nome_empresa: sampleLead?.business_name || "Silva Serviços Elétricos Ltda",
          categoria: sampleLead?.category || searchCategory,
          cidade: sampleLead?.city || searchCity,
          nome_operador: meData?.user?.full_name || "Consultor Union",
        }),
      });
      setPreviewTextByTpl((prev) => ({ ...prev, [tplId]: res.rendered_text || "" }));
    } catch (err: any) {
      showNotice(err?.message || "Erro ao pré-visualizar modelo.");
    }
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cfgDraft) return;
    setCfgBusy(true);
    try {
      const saved = await apiFetch("/api/v1/local-leads/config", {
        method: "PUT",
        body: JSON.stringify({
          default_city: cfgDraft.default_city,
          default_state: cfgDraft.default_state,
          default_radius_km: Number(cfgDraft.default_radius_km) || 15,
          operator_phone: cfgDraft.operator_phone || "",
          business_hours_start: cfgDraft.business_hours_start || "08:00",
          business_hours_end: cfgDraft.business_hours_end || "18:00",
          business_days: cfgDraft.business_days || [0, 1, 2, 3, 4],
          timezone_name: cfgDraft.timezone_name || "America/Sao_Paulo",
          daily_message_limit: Number(cfgDraft.daily_message_limit) || 30,
          hourly_message_limit: Number(cfgDraft.hourly_message_limit) || 10,
          global_messaging_paused: Boolean(cfgDraft.global_messaging_paused),
          retention_days: Number(cfgDraft.retention_days) || 180,
        }),
      });
      setConfig(saved);
      setCfgDraft({ ...saved, operator_phone: saved.operator_phone_e164 || "" });
      showNotice("Configurações operacionais e LGPD salvas com sucesso.");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar configurações.");
    } finally {
      setCfgBusy(false);
    }
  };

  const toggleSource = (src: string) => {
    setSelectedSources((prev) =>
      prev.includes(src) ? prev.filter((x) => x !== src) : [...prev, src]
    );
  };

  const copyText = async (txt: string) => {
    try {
      await navigator.clipboard.writeText(txt);
      showNotice("Mensagem copiada para a área de transferência.");
    } catch {
      showNotice("Copie manualmente o texto exibido na pré-visualização.");
    }
  };

  const kpis = metrics?.kpis || {};
  const waStatus = metrics?.whatsapp_status || {};
  const waPendingConfig = waStatus?.status !== "CONNECTED";

  const statusBadgeClass = (st: string) => {
    const s = String(st || "").toUpperCase();
    if (s === "OPT_OUT" || s === "BLOCKED" || s === "FAILED") {
      return "bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)]";
    }
    if (s === "AUTHORIZED" || s === "CONVERTED" || s === "CONSENT_RECORDED" || s === "SENT" || s === "COMPLETED") {
      return "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]";
    }
    if (s === "QUALIFIED" || s === "CONTACTED" || s === "NEGOTIATING") {
      return "bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)]";
    }
    if (s === "PENDING_CONFIGURATION" || s === "AWAITING_CONSENT") {
      return "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]";
    }
    return "bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)]";
  };

  const approvedTemplates = useMemo(
    () => templates.filter((t) => t.approved_by_operator && t.is_active),
    [templates]
  );

  return (
    <div className="space-y-6">
      <PageHeaderShell
        kicker="Comercial • Prospecção Ética & LGPD"
        title="Union Local Leads AI"
        subtitle="Localize prestadores de serviços locais em fontes públicas autorizadas, normalize telefones em E.164, registre consentimento verificável e conduza contatos comerciais em conformidade com a LGPD."
        badges={
          <StatusPill
            status={waPendingConfig ? "NEEDS_CREDENTIALS" : "EXECUTED"}
            label={waPendingConfig ? "WhatsApp Oficial Pendente" : "WhatsApp Oficial Conectado"}
          />
        }
        actions={
          <>
            <button
              type="button"
              onClick={loadModuleData}
              className="px-3.5 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5 transition"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
              <span>Atualizar</span>
            </button>
            <button
              type="button"
              onClick={handleExportCsv}
              className="px-3.5 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold inline-flex items-center gap-1.5 transition"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Exportar CSV</span>
            </button>
          </>
        }
      />

      {waPendingConfig && (
        <div className="ug-card rounded-2xl px-4 py-3 border border-[var(--ug-border)] flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-start gap-2.5 min-w-0">
            <ShieldCheck className="w-4 h-4 text-[var(--ug-info-fg)] shrink-0 mt-0.5" aria-hidden="true" />
            <div className="space-y-0.5 text-[var(--ug-text-secondary)] leading-relaxed">
              <span className="font-semibold text-[var(--ug-text-primary)]">
                WhatsApp Cloud API Oficial não configurado ({translateEnumLabel(waStatus?.status || "PENDING_CONFIGURATION")}):
              </span>{" "}
              o envio automático permanece desativado sem custos extras nem APIs não oficiais. Você pode preparar link individual manual (wa.me) após registrar consentimento.
            </div>
          </div>
        </div>
      )}

      <MetricStrip
        items={[
          {
            key: "total_businesses",
            label: "Empresas Localizadas",
            value: kpis.total_businesses ?? 0,
            subtext: `${kpis.valid_phones ?? 0} telefones E.164 válidos`,
            origin: "REAL",
            source: "Fontes públicas autorizadas",
            icon: <Building2 className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "qualified_leads",
            label: "Leads Qualificados",
            value: kpis.qualified_leads ?? 0,
            subtext: `${kpis.new_leads ?? 0} novos na base`,
            origin: "REAL",
            source: "Critérios objetivos 0–100",
            icon: <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "consents_registered",
            label: "Contatos Autorizados",
            value: kpis.authorized_contacts ?? 0,
            subtext: `${kpis.consents_registered ?? 0} consentimentos ativos`,
            origin: "REAL",
            source: "LGPD Auditável",
            icon: <UserCheck className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "opt_outs_suppressed",
            label: "Opt-out & Supressão",
            value: kpis.opt_outs_suppressed ?? 0,
            subtext: `Duplicidade evitada: ${kpis.duplication_rate_pct ?? 0}%`,
            origin: "REAL",
            source: "Proteção anti-spam",
            icon: <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />,
          },
        ]}
      />

      <FilterTabBar
        ariaLabel="Seções do Union Local Leads AI"
        activeId={activeTab}
        onChange={(id) => setActiveTab(id as TabId)}
        tabs={[
          { id: "discovery", label: "Descoberta & Base", count: leadsTotal, icon: <Search className="w-3.5 h-3.5" /> },
          { id: "templates", label: "Modelos Comerciais", count: templates.length, icon: <FileCheck2 className="w-3.5 h-3.5" /> },
          { id: "communication", label: "Comunicação & WhatsApp", count: queueItems.length, icon: <MessageSquare className="w-3.5 h-3.5" /> },
          { id: "governance", label: "Automações & LGPD", count: routines.length, icon: <SlidersHorizontal className="w-3.5 h-3.5" /> },
        ]}
      />

      {/* ABA 1: DESCOBERTA & BASE DE PRESTADORES */}
      {activeTab === "discovery" && (
        <div className="space-y-6">
          <SectionCard
            title="Nova Descoberta Local Responsável"
            subtitle="Configure cidade, categoria e fontes públicas oficiais (respeita robots.txt, rate limit e bloqueia CAPTCHA/WhatsApp Web não oficial)."
            icon={<MapPin className="w-4 h-4" />}
          >
            <form onSubmit={handleRunSearch} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="space-y-1">
                  <label htmlFor="ll-city" className="block font-medium text-[var(--ug-text-secondary)]">
                    Cidade *
                  </label>
                  <input
                    id="ll-city"
                    type="text"
                    value={searchCity}
                    onChange={(e) => setSearchCity(e.target.value)}
                    placeholder="Ex: Campinas"
                    required
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--ug-focus-ring)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="ll-state" className="block font-medium text-[var(--ug-text-secondary)]">
                    Estado (UF)
                  </label>
                  <input
                    id="ll-state"
                    type="text"
                    value={searchState}
                    onChange={(e) => setSearchState(e.target.value)}
                    placeholder="SP"
                    maxLength={20}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--ug-focus-ring)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="ll-category" className="block font-medium text-[var(--ug-text-secondary)]">
                    Categoria Profissional *
                  </label>
                  <input
                    id="ll-category"
                    type="text"
                    list="ll-category-presets"
                    value={searchCategory}
                    onChange={(e) => setSearchCategory(e.target.value)}
                    placeholder="Ex: Eletricistas"
                    required
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--ug-focus-ring)]"
                  />
                  <datalist id="ll-category-presets">
                    {PRESET_CATEGORIES.map((c) => (
                      <option key={c} value={c} />
                    ))}
                  </datalist>
                </div>
                <div className="space-y-1">
                  <label htmlFor="ll-subcat" className="block font-medium text-[var(--ug-text-secondary)]">
                    Subcategoria (opcional)
                  </label>
                  <input
                    id="ll-subcat"
                    type="text"
                    value={searchSubcategory}
                    onChange={(e) => setSearchSubcategory(e.target.value)}
                    placeholder="Ex: Residencial / Industrial"
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--ug-focus-ring)]"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="space-y-1">
                  <label htmlFor="ll-radius" className="block font-medium text-[var(--ug-text-secondary)]">
                    Raio (km)
                  </label>
                  <input
                    id="ll-radius"
                    type="number"
                    min={1}
                    max={100}
                    value={searchRadius}
                    onChange={(e) => setSearchRadius(e.target.value)}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="ll-max" className="block font-medium text-[var(--ug-text-secondary)]">
                    Limite por execução
                  </label>
                  <input
                    id="ll-max"
                    type="number"
                    min={1}
                    max={100}
                    value={searchMaxResults}
                    onChange={(e) => setSearchMaxResults(e.target.value)}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="ll-seeds" className="block font-medium text-[var(--ug-text-secondary)]">
                    Sites institucionais (opcional)
                  </label>
                  <input
                    id="ll-seeds"
                    type="text"
                    value={seedUrlsText}
                    onChange={(e) => setSeedUrlsText(e.target.value)}
                    placeholder="https://site1.com.br, https://site2.com.br"
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="ll-cron" className="block font-medium text-[var(--ug-text-secondary)]">
                    Recorrência (opcional)
                  </label>
                  <select
                    id="ll-cron"
                    value={scheduleCron}
                    onChange={(e) => setScheduleCron(e.target.value)}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  >
                    <option value="">Execução única agora</option>
                    <option value="0 */6 * * *">Recorrente (a cada 6h)</option>
                    <option value="0 9 * * 1-5">Diária em horário comercial</option>
                  </select>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  <span className="font-medium text-[var(--ug-text-muted)]">Fontes autorizadas:</span>
                  {[
                    { id: "openstreetmap", label: "OpenStreetMap (ODbL)" },
                    { id: "website", label: "Sites Públicos (robots.txt)" },
                    { id: "directory", label: "Diretório Aberto Configurado" },
                  ].map((s) => (
                    <label
                      key={s.id}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)] cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={selectedSources.includes(s.id)}
                        onChange={() => toggleSource(s.id)}
                        className="rounded border-[var(--ug-border)]"
                      />
                      <span>{s.label}</span>
                    </label>
                  ))}
                </div>

                <button
                  type="submit"
                  disabled={searching}
                  className="px-4 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-xs font-semibold inline-flex items-center gap-2 transition"
                >
                  <Search className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>{searching ? "Buscando em fontes oficiais..." : "Buscar Prestadores"}</span>
                </button>
              </div>
            </form>
          </SectionCard>

          <SectionCard
            title="Base de Prestadores Descobertos"
            subtitle="Validade estrutural do telefone (E.164) é exibida separadamente do status de WhatsApp e do consentimento LGPD."
            badge={
              <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)] tabular-nums">
                {leadsTotal} registros
              </span>
            }
          >
            <div className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 text-xs">
                <input
                  type="text"
                  aria-label="Filtrar por empresa ou telefone"
                  value={filterSearch}
                  onChange={(e) => setFilterSearch(e.target.value)}
                  placeholder="Buscar nome ou telefone..."
                  className="min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] lg:col-span-2"
                />
                <input
                  type="text"
                  aria-label="Filtrar por cidade"
                  value={filterCity}
                  onChange={(e) => setFilterCity(e.target.value)}
                  placeholder="Cidade..."
                  className="min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
                <input
                  type="text"
                  aria-label="Filtrar por categoria"
                  value={filterCategory}
                  onChange={(e) => setFilterCategory(e.target.value)}
                  placeholder="Categoria..."
                  className="min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
                <select
                  aria-label="Filtrar por status do funil"
                  value={filterStatus}
                  onChange={(e) => setFilterStatus(e.target.value)}
                  className="min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                >
                  <option value="">Todos os status</option>
                  {["NEW", "QUALIFIED", "AWAITING_CONSENT", "AUTHORIZED", "CONTACTED", "NEGOTIATING", "CONVERTED", "INCOMPLETE", "OPT_OUT"].map(
                    (st) => (
                      <option key={st} value={st}>
                        {translateEnumLabel(st)}
                      </option>
                    )
                  )}
                </select>
                <select
                  aria-label="Filtrar por status WhatsApp LGPD"
                  value={filterWaStatus}
                  onChange={(e) => setFilterWaStatus(e.target.value)}
                  className="min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                >
                  <option value="">WhatsApp: todos</option>
                  {["UNVERIFIED", "SELF_REPORTED", "CONSENT_RECORDED", "OPT_OUT", "BLOCKED"].map((w) => (
                    <option key={w} value={w}>
                      {translateEnumLabel(w)}
                    </option>
                  ))}
                </select>
              </div>

              {leads.length === 0 ? (
                <EmptyState
                  icon={<Building2 className="w-5 h-5" />}
                  title="Nenhum prestador localizado neste filtro"
                  description="Execute uma nova descoberta local escolhendo cidade, categoria e fontes públicas oficiais (OpenStreetMap ODbL ou sites autorizados)."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-[var(--ug-border)] text-[var(--ug-text-muted)]">
                        <th className="py-2.5 pr-3 font-medium">Empresa & Origem</th>
                        <th className="py-2.5 px-3 font-medium">Categoria & Local</th>
                        <th className="py-2.5 px-3 font-medium">Telefone E.164</th>
                        <th className="py-2.5 px-3 font-medium">Status WhatsApp</th>
                        <th className="py-2.5 px-3 font-medium">Score</th>
                        <th className="py-2.5 px-3 font-medium">Pipeline</th>
                        <th className="py-2.5 pl-3 text-right font-medium">Ações</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--ug-border-subtle)]">
                      {leads.map((ld) => (
                        <tr key={ld.id} className="hover:bg-[var(--ug-surface-2)]/60 transition">
                          <td className="py-3 pr-3 align-top">
                            <div className="font-semibold text-[var(--ug-text-primary)]">{ld.business_name}</div>
                            <div className="text-[var(--ug-text-muted)] mt-0.5 flex flex-wrap items-center gap-1.5">
                              <span>{translateEnumLabel(ld.source_name)}</span>
                              {ld.source_url && (
                                <a
                                  href={ld.source_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-flex items-center gap-0.5 text-[var(--ug-accent-fg)] hover:underline"
                                >
                                  <span>Fonte</span>
                                  <ExternalLink className="w-3 h-3" aria-hidden="true" />
                                </a>
                              )}
                            </div>
                          </td>
                          <td className="py-3 px-3 align-top text-[var(--ug-text-secondary)]">
                            <div>{ld.category}</div>
                            <div className="text-[var(--ug-text-muted)]">
                              {ld.city}
                              {ld.state ? `-${ld.state}` : ""}
                            </div>
                          </td>
                          <td className="py-3 px-3 align-top">
                            <div className="font-mono text-[var(--ug-text-primary)] tabular-nums">
                              {ld.phone_e164 || ld.phone_original || "Sem telefone"}
                            </div>
                            <div className="text-[var(--ug-text-muted)]">
                              {translateEnumLabel(ld.phone_type)} • {ld.phone_valid ? "Estrutura válida" : "Não validado"}
                            </div>
                          </td>
                          <td className="py-3 px-3 align-top">
                            <span className={`inline-flex items-center px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(ld.whatsapp_status)}`}>
                              {translateEnumLabel(ld.whatsapp_status)}
                            </span>
                          </td>
                          <td className="py-3 px-3 align-top tabular-nums font-semibold text-[var(--ug-text-primary)]">
                            {ld.qualification_score}/100
                          </td>
                          <td className="py-3 px-3 align-top">
                            <span className={`inline-flex items-center px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(ld.status)}`}>
                              {translateEnumLabel(ld.status)}
                            </span>
                          </td>
                          <td className="py-3 pl-3 align-top text-right">
                            <div className="inline-flex flex-wrap justify-end gap-1.5">
                              <button
                                type="button"
                                onClick={() => openLeadDetail(ld.id)}
                                className="px-2.5 py-1.5 min-h-[34px] rounded-lg bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)] hover:opacity-90 font-medium transition"
                              >
                                Abrir & Consentimento
                              </button>
                              {ld.status !== "OPT_OUT" && (
                                <button
                                  type="button"
                                  onClick={() => handleOptOut(ld.id)}
                                  className="px-2.5 py-1.5 min-h-[34px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] hover:opacity-90 font-medium transition"
                                >
                                  Opt-out
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </SectionCard>

          {searches.length > 0 && (
            <SectionCard
              title="Pesquisas Recentes & Agendadas"
              subtitle="Pause ou retome coletas recorrentes a qualquer momento."
            >
              <div className="space-y-2 text-xs">
                {searches.slice(0, 8).map((s) => (
                  <div
                    key={s.id}
                    className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="space-y-0.5">
                      <div className="font-semibold text-[var(--ug-text-primary)]">
                        {s.category} em {s.city}
                        {s.state ? `-${s.state}` : ""}
                      </div>
                      <div className="text-[var(--ug-text-muted)] tabular-nums">
                        Encontrados: {s.found_count} • Novos: {s.new_count} • Duplicados: {s.duplicate_count} • Telefones válidos: {s.valid_phone_count}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(s.status)}`}>
                        {translateEnumLabel(s.status)}
                      </span>
                      {s.status === "PAUSED" ? (
                        <button
                          type="button"
                          onClick={async () => {
                            await apiFetch(`/api/v1/local-leads/searches/${s.id}/resume`, { method: "POST" });
                            showNotice("Pesquisa retomada.");
                            await loadModuleData();
                          }}
                          className="px-2.5 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] inline-flex items-center gap-1"
                        >
                          <PlayCircle className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Retomar</span>
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={async () => {
                            await apiFetch(`/api/v1/local-leads/searches/${s.id}/pause`, { method: "POST" });
                            showNotice("Pesquisa pausada.");
                            await loadModuleData();
                          }}
                          className="px-2.5 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] inline-flex items-center gap-1"
                        >
                          <PauseCircle className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Pausar</span>
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </SectionCard>
          )}
        </div>
      )}

      {/* ABA 2: MODELOS COMERCIAIS */}
      {activeTab === "templates" && (
        <div className="space-y-4">
          <SectionCard
            title="Modelos de Comunicação Autorizados"
            subtitle="Variáveis permitidas: {{nome_empresa}}, {{categoria}}, {{cidade}}, {{nome_operador}}. Spintax e variações automatizadas são bloqueadas."
            action={
              <button
                type="button"
                onClick={() => {
                  setEditingTpl(null);
                  setTplName("");
                  setTplObjective("");
                  setNewTplOpen(true);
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
                <div
                  key={tpl.id}
                  className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-3 flex flex-col justify-between"
                >
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-semibold text-sm text-[var(--ug-text-primary)]">
                        {tpl.name} <span className="text-xs font-normal text-[var(--ug-text-muted)]">v{tpl.version}</span>
                      </div>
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
                      <div className="p-3 rounded-lg bg-[var(--ug-accent-soft)] text-[var(--ug-text-primary)] space-y-1">
                        <div className="font-semibold text-[var(--ug-accent-fg)]">Prévia Renderizada:</div>
                        <div>{previewTextByTpl[tpl.id]}</div>
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-2">
                    <button
                      type="button"
                      onClick={() => handlePreviewTemplate(tpl.id)}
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
                        setNewTplOpen(true);
                      }}
                      className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                    >
                      Editar
                    </button>
                    {!tpl.approved_by_operator && (
                      <button
                        type="button"
                        onClick={() => handleApproveTemplate(tpl.id)}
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
        </div>
      )}

      {/* ABA 3: COMUNICAÇÃO & WHATSAPP */}
      {activeTab === "communication" && (
        <div className="space-y-6">
          <SectionCard
            title="Provedor WhatsApp Business & Fila de Comunicação"
            subtitle="Sem APIs não oficiais ou envio em massa. Apenas contatos com consentimento ativo entram em fila ou recebem link individual manual."
            action={
              <button
                type="button"
                onClick={async () => {
                  const res = await apiFetch("/api/v1/local-leads/queue/process", { method: "POST" });
                  showNotice(`Fila processada: ${res?.processed ?? 0} verificados, ${res?.sent ?? 0} enviados.`);
                  await loadModuleData();
                }}
                className="px-3.5 py-2 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold inline-flex items-center gap-1.5"
              >
                <Play className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Processar Fila</span>
              </button>
            }
          >
            <div className="space-y-4 text-xs">
              <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="font-semibold text-[var(--ug-text-primary)]">
                    OfficialMetaWhatsAppCloudAPI — {translateEnumLabel(waStatus?.status || "PENDING_CONFIGURATION")}
                  </div>
                  <div className="text-[var(--ug-text-muted)]">
                    Envio automático: {waStatus?.auto_send_enabled ? "Habilitado" : "Desativado (use link manual individual por lead)"}
                  </div>
                </div>
                <span className={`px-2.5 py-1 rounded-full font-medium ${statusBadgeClass(waStatus?.status || "PENDING_CONFIGURATION")}`}>
                  {translateEnumLabel(waStatus?.status || "PENDING_CONFIGURATION")}
                </span>
              </div>

              {queueItems.length === 0 ? (
                <EmptyState
                  icon={<MessageSquare className="w-5 h-5" />}
                  title="Nenhuma mensagem na fila"
                  description="Abra um lead qualificado, registre o consentimento verificável LGPD e prepare um contato manual ou oficial."
                />
              ) : (
                <div className="space-y-2">
                  {queueItems.map((q) => (
                    <div
                      key={q.id}
                      className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap items-center justify-between gap-3"
                    >
                      <div className="space-y-1 min-w-0 flex-1">
                        <div className="font-semibold text-[var(--ug-text-primary)]">
                          {q.business_name} • {q.channel}
                        </div>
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
                              await apiFetch(`/api/v1/local-leads/queue/${q.id}/cancel`, { method: "POST" });
                              showNotice("Envio cancelado na fila.");
                              await loadModuleData();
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
            </div>
          </SectionCard>

          <SectionCard
            title="Lista de Supressão Permanente (Opt-out)"
            subtitle="Números nesta lista são bloqueados automaticamente contra qualquer contato ou futura reimportação ativa."
          >
            {suppressionItems.length === 0 ? (
              <p className="text-xs text-[var(--ug-text-muted)]">Nenhum número em lista de supressão no momento.</p>
            ) : (
              <div className="space-y-2 text-xs">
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

      {/* ABA 4: AUTOMAÇÕES & LGPD */}
      {activeTab === "governance" && (
        <div className="space-y-6">
          {cfgDraft && (
            <SectionCard
              title="Regras Operacionais, Horário Comercial & Retenção LGPD"
              subtitle="Defina janelas permitidas, limites diários por hora e retenção de dados no tenant."
            >
              <form onSubmit={handleSaveConfig} className="space-y-4 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  <div className="space-y-1">
                    <label htmlFor="cfg-city" className="block font-medium text-[var(--ug-text-secondary)]">
                      Cidade padrão
                    </label>
                    <input
                      id="cfg-city"
                      type="text"
                      value={cfgDraft.default_city || ""}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, default_city: e.target.value })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="cfg-phone" className="block font-medium text-[var(--ug-text-secondary)]">
                      Telefone do operador
                    </label>
                    <input
                      id="cfg-phone"
                      type="text"
                      value={cfgDraft.operator_phone || ""}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, operator_phone: e.target.value })}
                      placeholder="(11) 99999-8888"
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="cfg-start" className="block font-medium text-[var(--ug-text-secondary)]">
                      Início horário comercial
                    </label>
                    <input
                      id="cfg-start"
                      type="text"
                      value={cfgDraft.business_hours_start || "08:00"}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, business_hours_start: e.target.value })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="cfg-end" className="block font-medium text-[var(--ug-text-secondary)]">
                      Fim horário comercial
                    </label>
                    <input
                      id="cfg-end"
                      type="text"
                      value={cfgDraft.business_hours_end || "18:00"}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, business_hours_end: e.target.value })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="cfg-daily" className="block font-medium text-[var(--ug-text-secondary)]">
                      Limite diário mensagens
                    </label>
                    <input
                      id="cfg-daily"
                      type="number"
                      min={1}
                      max={500}
                      value={cfgDraft.daily_message_limit ?? 30}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, daily_message_limit: Number(e.target.value) })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="cfg-hourly" className="block font-medium text-[var(--ug-text-secondary)]">
                      Limite por hora
                    </label>
                    <input
                      id="cfg-hourly"
                      type="number"
                      min={1}
                      max={100}
                      value={cfgDraft.hourly_message_limit ?? 10}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, hourly_message_limit: Number(e.target.value) })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label htmlFor="cfg-ret" className="block font-medium text-[var(--ug-text-secondary)]">
                      Retenção LGPD (dias)
                    </label>
                    <input
                      id="cfg-ret"
                      type="number"
                      min={30}
                      max={1825}
                      value={cfgDraft.retention_days ?? 180}
                      onChange={(e) => setCfgDraft({ ...cfgDraft, retention_days: Number(e.target.value) })}
                      className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                    />
                  </div>
                  <div className="flex items-end pb-2">
                    <label className="inline-flex items-center gap-2 font-medium text-[var(--ug-text-primary)] cursor-pointer">
                      <input
                        type="checkbox"
                        checked={Boolean(cfgDraft.global_messaging_paused)}
                        onChange={(e) => setCfgDraft({ ...cfgDraft, global_messaging_paused: e.target.checked })}
                      />
                      <span>Pausar fila global de mensageria</span>
                    </label>
                  </div>
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={cfgBusy}
                    className="px-4 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                  >
                    {cfgBusy ? "Salvando..." : "Salvar Regras LGPD"}
                  </button>
                </div>
              </form>
            </SectionCard>
          )}

          <SectionCard
            title="Rotinas Autônomas Nativas (APScheduler Python — Zero n8n)"
            subtitle="8 rotinas internas monitoradas com rastreabilidade de duração, registros processados e retentativas."
          >
            <div className="space-y-2.5 text-xs">
              {routines.map((r) => (
                <div
                  key={r.key}
                  className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="space-y-0.5 min-w-0 flex-1">
                    <div className="font-semibold text-[var(--ug-text-primary)]">
                      {r.name} <span className="text-[var(--ug-text-muted)] font-normal">• {r.interval_label}</span>
                    </div>
                    <div className="text-[var(--ug-text-muted)]">{r.description}</div>
                    {r.latest_run && (
                      <div className="text-[var(--ug-text-secondary)] tabular-nums">
                        Última execução: {formatDateBR(r.latest_run.finished_at || r.latest_run.started_at)} • {r.latest_run.duration_ms}ms • {r.latest_run.summary}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    {r.latest_run && (
                      <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(r.latest_run.status)}`}>
                        {translateEnumLabel(r.latest_run.status)}
                      </span>
                    )}
                    <button
                      type="button"
                      onClick={async () => {
                        const res = await apiFetch(`/api/v1/local-leads/routines/${r.key}/run`, { method: "POST" });
                        showNotice(`${r.name}: ${res?.summary || "Concluída"}`);
                        await loadModuleData();
                      }}
                      className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium inline-flex items-center gap-1"
                    >
                      <Play className="w-3 h-3" aria-hidden="true" />
                      <span>Executar agora</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </SectionCard>
        </div>
      )}

      {/* MODAL: NOVO / EDITAR MODELO COMERCIAL */}
      <ModalShell
        open={newTplOpen}
        onClose={() => setNewTplOpen(false)}
        title={editingTpl ? `Editar Modelo v${editingTpl.version}` : "Novo Modelo de Mensagem Comercial"}
        subtitle="Use apenas {{nome_empresa}}, {{categoria}}, {{cidade}} e {{nome_operador}}."
      >
        <form onSubmit={handleSaveTemplate} className="space-y-4 text-xs">
          <div className="space-y-1">
            <label htmlFor="tpl-name" className="block font-medium text-[var(--ug-text-secondary)]">
              Nome do modelo *
            </label>
            <input
              id="tpl-name"
              type="text"
              value={tplName}
              onChange={(e) => setTplName(e.target.value)}
              required
              className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="tpl-obj" className="block font-medium text-[var(--ug-text-secondary)]">
              Objetivo comercial *
            </label>
            <input
              id="tpl-obj"
              type="text"
              value={tplObjective}
              onChange={(e) => setTplObjective(e.target.value)}
              required
              className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="tpl-body" className="block font-medium text-[var(--ug-text-secondary)]">
              Texto do modelo *
            </label>
            <textarea
              id="tpl-body"
              rows={5}
              value={tplBody}
              onChange={(e) => setTplBody(e.target.value)}
              required
              className="w-full p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setNewTplOpen(false)}
              className="px-3.5 py-2 min-h-[38px] rounded-lg ug-card text-[var(--ug-text-secondary)]"
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="px-4 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
            >
              Salvar Modelo
            </button>
          </div>
        </form>
      </ModalShell>

      {/* DRAWER LATERAL: DETALHES DO LEAD, CONSENTIMENTO LGPD & CONTATO */}
      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={selectedLead?.business_name || "Lead Local"}
        subtitle={`${selectedLead?.category || ""} • ${selectedLead?.city || ""}${selectedLead?.state ? `-${selectedLead.state}` : ""}`}
        widthClass="max-w-2xl"
      >
        {selectedLead && (
          <div className="space-y-5 text-xs">
            {/* Dados Estruturados & Qualidade Verificável */}
            <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
                  <Phone className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                  <span>{selectedLead.phone_e164 || selectedLead.phone_original || "Sem telefone"}</span>
                </div>
                <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(selectedLead.whatsapp_status)}`}>
                  {translateEnumLabel(selectedLead.whatsapp_status)}
                </span>
              </div>
              <div className="text-[var(--ug-text-muted)]">
                Tipo: {translateEnumLabel(selectedLead.phone_type)} • Validade estrutural: {selectedLead.phone_valid ? "Válido (E.164)" : "Inválido/ausente"}. Validade telefônica não comprova existência de WhatsApp.
              </div>
              <div className="text-[var(--ug-text-secondary)]">
                Endereço: {selectedLead.address || "Não informado"} {selectedLead.postal_code ? `(${selectedLead.postal_code})` : ""}
              </div>
              <div className="flex flex-wrap gap-3 text-[var(--ug-text-muted)]">
                <span>Origem: {translateEnumLabel(selectedLead.source_name)}</span>
                <span>Base legal: {selectedLead.legal_basis}</span>
                <span>Score verificável: {selectedLead.qualification_score}/100</span>
              </div>
            </div>

            {/* Registrar ou Revogar Consentimento LGPD */}
            <form onSubmit={handleRecordConsent} className="p-4 rounded-xl ug-card space-y-3">
              <div className="font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-[var(--ug-success-fg)]" aria-hidden="true" />
                <span>Registro Auditável de Consentimento LGPD</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div>
                  <label htmlFor="cs-status" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Decisão do titular
                  </label>
                  <select
                    id="cs-status"
                    value={consentStatus}
                    onChange={(e) => setConsentStatus(e.target.value as any)}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  >
                    <option value="GRANTED">Consentimento concedido</option>
                    <option value="PENDING">Aguardando confirmação</option>
                    <option value="REVOKED">Revogar consentimento</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="cs-source" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Origem da autorização
                  </label>
                  <input
                    id="cs-source"
                    type="text"
                    value={consentSource}
                    onChange={(e) => setConsentSource(e.target.value)}
                    required
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="cs-evidence" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                  Evidência verificável
                </label>
                <input
                  id="cs-evidence"
                  type="text"
                  value={consentEvidence}
                  onChange={(e) => setConsentEvidence(e.target.value)}
                  required
                  className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
              </div>
              <div>
                <label htmlFor="cs-purpose" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                  Finalidade específica
                </label>
                <input
                  id="cs-purpose"
                  type="text"
                  value={consentPurpose}
                  onChange={(e) => setConsentPurpose(e.target.value)}
                  required
                  className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
              </div>
              <div className="flex flex-wrap justify-between gap-2">
                <button
                  type="button"
                  onClick={() => handleOptOut(selectedLead.id)}
                  className="px-3 py-2 min-h-[36px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-semibold"
                >
                  Registrar Opt-out Definitivo
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 min-h-[36px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                >
                  Salvar Consentimento
                </button>
              </div>
            </form>

            {/* Preparar Mensagem Autorizada / WhatsApp Oficial ou Manual */}
            <div className="p-4 rounded-xl ug-card space-y-3">
              <div className="font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
                <Send className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Contato Comercial Autorizado</span>
              </div>
              <div>
                <label htmlFor="int-tpl" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                  Modelo aprovado ({approvedTemplates.length} disponível/is)
                </label>
                <select
                  id="int-tpl"
                  value={interactTemplateId}
                  onChange={(e) => setInteractTemplateId(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                >
                  <option value="">Mensagem personalizada (ou selecione um modelo aprovado)</option>
                  {approvedTemplates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name} (v{t.version})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="int-msg" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                  Complemento ou mensagem personalizada (opcional se modelo selecionado)
                </label>
                <textarea
                  id="int-msg"
                  rows={2}
                  value={interactMessage}
                  onChange={(e) => setInteractMessage(e.target.value)}
                  className="w-full p-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
              </div>
              {!selectedLead.phone_e164 && (
                <p className="text-[var(--ug-warning-fg)] bg-[var(--ug-warning-bg)] px-3 py-2 rounded-lg">
                  Este cadastro não possui telefone E.164 válido. Utilize registro de ligação/nota ou aguarde enriquecimento antes de abrir contato via WhatsApp.
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={!selectedLead.phone_e164}
                  onClick={() => handlePrepareInteraction("WHATSAPP_MANUAL_LINK")}
                  className="px-3 py-2 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold"
                >
                  Preparar Link WhatsApp Manual
                </button>
                <button
                  type="button"
                  disabled={!selectedLead.phone_e164}
                  onClick={() => handlePrepareInteraction("WHATSAPP_OFFICIAL")}
                  className="px-3 py-2 min-h-[36px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] disabled:opacity-50 disabled:cursor-not-allowed text-[var(--ug-text-primary)] font-medium"
                >
                  Enfileirar WhatsApp Cloud API
                </button>
                <button
                  type="button"
                  onClick={() => handlePrepareInteraction("PHONE_CALL")}
                  className="px-3 py-2 min-h-[36px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                >
                  Registrar Ligação
                </button>
              </div>

              {lastPreparedInteract && (
                <div className="p-3 rounded-lg bg-[var(--ug-surface-2)] space-y-2 border border-[var(--ug-border)]">
                  <div className="font-semibold text-[var(--ug-text-primary)]">
                    Status: {translateEnumLabel(lastPreparedInteract.status)}
                  </div>
                  {lastPreparedInteract.rendered_message && (
                    <p className="text-[var(--ug-text-secondary)]">{lastPreparedInteract.rendered_message}</p>
                  )}
                  <div className="flex flex-wrap gap-2">
                    {lastPreparedInteract.manual_whatsapp_link && (
                      <a
                        href={lastPreparedInteract.manual_whatsapp_link}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="px-3 py-1.5 min-h-[34px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold inline-flex items-center gap-1.5"
                      >
                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Abrir conversa individual (wa.me)</span>
                      </a>
                    )}
                    {lastPreparedInteract.rendered_message && (
                      <button
                        type="button"
                        onClick={() => copyText(lastPreparedInteract.rendered_message)}
                        className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
                      >
                        <ClipboardCopy className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Copiar mensagem</span>
                      </button>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Pipeline, CRM & Exclusão LGPD */}
            <div className="p-4 rounded-xl ug-card space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label htmlFor="ld-st" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Estágio do Pipeline
                  </label>
                  <select
                    id="ld-st"
                    value={leadStatusDraft}
                    onChange={(e) => setLeadStatusDraft(e.target.value)}
                    className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                  >
                    {["NEW", "INCOMPLETE", "QUALIFIED", "AWAITING_CONSENT", "AUTHORIZED", "CONTACTED", "NEGOTIATING", "CONVERTED", "NOT_INTERESTED", "OPT_OUT"].map(
                      (s) => (
                        <option key={s} value={s}>
                          {translateEnumLabel(s)}
                        </option>
                      )
                    )}
                  </select>
                </div>
                <div className="flex items-end gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        await apiFetch(`/api/v1/local-leads/${selectedLead.id}`, {
                          method: "PATCH",
                          body: JSON.stringify({ status: leadStatusDraft, notes: leadNotesDraft }),
                        });
                        showNotice("Estágio e notas atualizados.");
                        await openLeadDetail(selectedLead.id);
                        await loadModuleData();
                      } catch (err: any) {
                        showNotice(err?.message || "Erro ao atualizar lead.");
                      }
                    }}
                    className="px-3.5 py-2 min-h-[38px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                  >
                    Atualizar Pipeline
                  </button>
                  <button
                    type="button"
                    onClick={() => handlePromoteToCrm(selectedLead.id)}
                    className="px-3.5 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                  >
                    {selectedLead.crm_lead_id ? `No CRM (#${selectedLead.crm_lead_id})` : "Enviar para CRM"}
                  </button>
                </div>
              </div>
              <div>
                <label htmlFor="ld-notes" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                  Observações comerciais
                </label>
                <textarea
                  id="ld-notes"
                  rows={2}
                  value={leadNotesDraft}
                  onChange={(e) => setLeadNotesDraft(e.target.value)}
                  className="w-full p-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
              </div>
              <div className="flex justify-between items-center pt-1">
                <button
                  type="button"
                  onClick={() => handleDeleteLeadLgpd(selectedLead.id)}
                  className="px-3 py-1.5 min-h-[34px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium inline-flex items-center gap-1.5"
                >
                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Excluir Lead (LGPD)</span>
                </button>
                <span className="text-[var(--ug-text-muted)]">
                  Retenção prevista: {formatDateBR(selectedLead.retention_until)}
                </span>
              </div>
            </div>

            {/* Trilha Histórica de Consentimentos & Interações */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] space-y-2">
                <div className="font-semibold text-[var(--ug-text-primary)]">Histórico de Consentimentos</div>
                {(selectedLead.consents || []).length === 0 ? (
                  <p className="text-[var(--ug-text-muted)]">Nenhum consentimento registrado.</p>
                ) : (
                  (selectedLead.consents || []).map((c: any) => (
                    <div key={c.id} className="border-t border-[var(--ug-border-subtle)] pt-1.5 space-y-0.5">
                      <div className="font-medium text-[var(--ug-text-primary)]">
                        {translateEnumLabel(c.consent_status)} • {c.consent_source}
                      </div>
                      <div className="text-[var(--ug-text-muted)]">{c.consent_evidence}</div>
                    </div>
                  ))
                )}
              </div>
              <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] space-y-2">
                <div className="font-semibold text-[var(--ug-text-primary)]">Histórico de Interações</div>
                {(selectedLead.interactions || []).length === 0 ? (
                  <p className="text-[var(--ug-text-muted)]">Nenhuma interação registrada.</p>
                ) : (
                  (selectedLead.interactions || []).map((ix: any) => (
                    <div key={ix.id} className="border-t border-[var(--ug-border-subtle)] pt-1.5 space-y-0.5">
                      <div className="font-medium text-[var(--ug-text-primary)]">
                        {ix.channel} • {translateEnumLabel(ix.status)}
                      </div>
                      <div className="text-[var(--ug-text-muted)] truncate">
                        {ix.error_detail || ix.message_preview || "Registro concluído"}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
