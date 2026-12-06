"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Coins,
  Download,
  ExternalLink,
  Globe,
  Mail,
  MapPin,
  MessageSquare,
  PauseCircle,
  Phone,
  PlayCircle,
  RefreshCw,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  UserCheck,
  UserPlus,
} from "lucide-react";
import {
  Drawer,
  EmptyState,
  MetricStrip,
  ModalShell,
  PageHeaderShell,
  SectionCard,
  StatusPill,
} from "@/components/DesignSystem";
import { formatDateBR } from "@/lib/formatters";
import { translateEnumLabel } from "@/lib/plainLanguage";

const PRESET_CATEGORIES = [
  "Oficinas mecânicas",
  "Clínicas odontológicas",
  "Restaurantes",
  "Contabilidades",
  "Imobiliárias",
  "Clínicas médicas",
  "Advocacia",
  "Academias",
  "Salões de beleza",
  "Farmácias",
  "Pet shops",
  "Supermercados",
  "Eletricistas",
  "Encanadores",
  "Técnicos de ar-condicionado",
  "Empresas de limpeza",
];

const QUICK_SEARCH_EXAMPLES = [
  { label: "Oficinas mecânicas em Bauru - SP", query: "Oficinas mecânicas em Bauru - SP", category: "Oficinas mecânicas", city: "Bauru", state: "SP" },
  { label: "Clínicas odontológicas em Campinas - SP", query: "Clínicas odontológicas em Campinas - SP", category: "Clínicas odontológicas", city: "Campinas", state: "SP" },
  { label: "Restaurantes em São Paulo - SP", query: "Restaurantes em São Paulo - SP", category: "Restaurantes", city: "São Paulo", state: "SP" },
  { label: "Contabilidades em Ribeirão Preto - SP", query: "Contabilidades em Ribeirão Preto - SP", category: "Contabilidades", city: "Ribeirão Preto", state: "SP" },
  { label: "Imobiliárias em Bauru - SP", query: "Imobiliárias em Bauru - SP", category: "Imobiliárias", city: "Bauru", state: "SP" },
];

export function LocalLeadsAIWorkspace({
  apiFetch,
  token,
  activeTenantId,
  meData,
  showNotice,
  onReload,
  onNavigate,
  onOpenWhatsAppForLead,
}: {
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  token: string;
  activeTenantId: number | null;
  meData: any;
  showNotice: (msg: string) => void;
  onReload: () => Promise<void>;
  onNavigate?: (view: any) => void;
  onOpenWhatsAppForLead?: (leadId: number) => void;
}) {
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [busyAction, setBusyAction] = useState<string>("");

  const [metrics, setMetrics] = useState<any>(null);
  const [gpStatus, setGpStatus] = useState<any>(null);
  const [leads, setLeads] = useState<any[]>([]);
  const [leadsTotal, setLeadsTotal] = useState(0);
  const [searches, setSearches] = useState<any[]>([]);
  const [lastSearchResult, setLastSearchResult] = useState<any>(null);

  // Formulário de Pesquisa Simples ("Prospecção Inteligente")
  const [queryText, setQueryText] = useState("");
  const [searchCity, setSearchCity] = useState("Bauru");
  const [searchState, setSearchState] = useState("SP");
  const [searchCountry, setSearchCountry] = useState("Brasil");
  const [searchCategory, setSearchCategory] = useState("Oficinas mecânicas");
  const [searchRadius, setSearchRadius] = useState("15");
  const [searchMaxResults, setSearchMaxResults] = useState("20");
  const [selectedSources, setSelectedSources] = useState<string[]>(["openstreetmap", "website"]);
  const [seedUrlsText, setSeedUrlsText] = useState("");
  const [scheduleCron, setScheduleCron] = useState("");

  // Filtros de Tabela
  const [filterSearch, setFilterSearch] = useState("");
  const [filterCity, setFilterCity] = useState("");
  const [filterCategory, setFilterCategory] = useState("");
  const [filterHasPhone, setFilterHasPhone] = useState<string>("");
  const [filterHasSite, setFilterHasSite] = useState<string>("");
  const [filterHasEmail, setFilterHasEmail] = useState<boolean>(false);
  const [filterPhoneValid, setFilterPhoneValid] = useState<string>("");
  const [filterDupStatus, setFilterDupStatus] = useState<string>("");
  const [filterSource, setFilterSource] = useState<string>("");
  const [filterWaStatus, setFilterWaStatus] = useState<string>("");

  // Seleção múltipla & Inclusão em Lote CRM
  const [selectedLeadIds, setSelectedLeadIds] = useState<number[]>([]);
  const [batchStage, setBatchStage] = useState("NEW_LEAD");
  const [batchClassification, setBatchClassification] = useState("");
  const [batchAssignee, setBatchAssignee] = useState("");

  // Modal Controle Financeiro Google Places
  const [gpModalOpen, setGpModalOpen] = useState(false);
  const [gpApiKeyInput, setGpApiKeyInput] = useState("");
  const [gpBillingAuth, setGpBillingAuth] = useState(false);
  const [gpEnabled, setGpEnabled] = useState(true);
  const [gpIncludeContacts, setGpIncludeContacts] = useState(true);
  const [gpDailyLimit, setGpDailyLimit] = useState("25");

  // Drawer Detalhes do Contato & Consentimento LGPD
  const [selectedLead, setSelectedLead] = useState<any>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [consentStatus, setConsentStatus] = useState<"GRANTED" | "REVOKED" | "PENDING">("GRANTED");
  const [consentSource, setConsentSource] = useState("Solicitação comercial confirmada");
  const [consentEvidence, setConsentEvidence] = useState("Autorização formal do responsável comercial");
  const [consentPurpose, setConsentPurpose] = useState("Apresentação de serviços e atendimento autorizado via WhatsApp");
  const [leadNotesDraft, setLeadNotesDraft] = useState("");
  const [leadStatusDraft, setLeadStatusDraft] = useState("NEW");

  const loadModuleData = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (filterSearch.trim()) qs.set("search", filterSearch.trim());
      if (filterCity.trim()) qs.set("city", filterCity.trim());
      if (filterCategory.trim()) qs.set("category", filterCategory.trim());
      if (filterHasPhone === "true" || filterHasPhone === "false") qs.set("has_phone", filterHasPhone);
      if (filterHasSite === "true" || filterHasSite === "false") qs.set("has_website", filterHasSite);
      if (filterHasEmail) qs.set("has_email", "true");
      if (filterPhoneValid === "true" || filterPhoneValid === "false") qs.set("phone_valid", filterPhoneValid);
      if (filterDupStatus) qs.set("duplicate_status", filterDupStatus);
      if (filterSource) qs.set("source_name", filterSource);
      if (filterWaStatus) qs.set("whatsapp_status", filterWaStatus);

      const [mRes, gpRes, lRes, sRes] = await Promise.all([
        apiFetch("/api/v1/local-leads/metrics"),
        apiFetch("/api/v1/local-leads/google-places/status"),
        apiFetch(`/api/v1/local-leads?${qs.toString()}`),
        apiFetch("/api/v1/local-leads/searches"),
      ]);
      setMetrics(mRes);
      setGpStatus(gpRes);
      setGpBillingAuth(Boolean(gpRes?.billing_authorized));
      setGpEnabled(gpRes?.enabled !== false);
      setGpIncludeContacts(gpRes?.include_contact_fields !== false);
      setGpDailyLimit(String(gpRes?.daily_call_limit || 25));
      setLeads(lRes?.items || []);
      setLeadsTotal(lRes?.total || 0);
      setSearches(sRes?.items || []);
    } catch (err: any) {
      showNotice(err?.message || "Erro ao carregar Prospecção Inteligente.");
    } finally {
      setLoading(false);
    }
  }, [
    apiFetch,
    filterSearch,
    filterCity,
    filterCategory,
    filterHasPhone,
    filterHasSite,
    filterHasEmail,
    filterPhoneValid,
    filterDupStatus,
    filterSource,
    filterWaStatus,
    showNotice,
  ]);

  useEffect(() => {
    loadModuleData();
  }, [loadModuleData, activeTenantId]);

  const openLeadDetail = async (leadId: number) => {
    try {
      const detail = await apiFetch(`/api/v1/local-leads/${leadId}`);
      setSelectedLead(detail);
      setLeadNotesDraft(detail?.notes || "");
      setLeadStatusDraft(detail?.status || "NEW");
      setDrawerOpen(true);
    } catch (err: any) {
      showNotice(err?.message || "Erro ao abrir detalhes da empresa.");
    }
  };

  const handleRunSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!queryText.trim() && (!searchCity.trim() || !searchCategory.trim())) {
      showNotice("Descreva o que deseja encontrar ou informe cidade e categoria.");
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
          query_text: queryText.trim(),
          city: searchCity.trim(),
          state: searchState.trim(),
          country: searchCountry.trim() || "Brasil",
          category: searchCategory.trim(),
          radius_km: Number(searchRadius) || 15,
          max_results: Math.max(1, Math.min(100, Number(searchMaxResults) || 20)),
          sources: selectedSources.length > 0 ? selectedSources : ["openstreetmap"],
          seed_urls: seeds,
          schedule_cron: scheduleCron.trim(),
        }),
      });
      setLastSearchResult(res);
      if (res?.found_count > 0) {
        showNotice(
          `Pesquisa concluída: ${res.found_count} empresas (${res.new_count} novas, ${res.valid_phone_count} telefones válidos).`
        );
      } else {
        showNotice(res?.helpful_explanation || "Pesquisa concluída sem resultados nessas fontes.");
      }
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao executar pesquisa de empresas.");
    } finally {
      setSearching(false);
    }
  };

  const handleBatchPromoteToCrm = async () => {
    if (selectedLeadIds.length === 0) return;
    setBusyAction("batch_crm");
    try {
      const res = await apiFetch("/api/v1/local-leads/promote-batch", {
        method: "POST",
        body: JSON.stringify({
          lead_ids: selectedLeadIds,
          assigned_to_email: batchAssignee.trim(),
          pipeline_stage: batchStage,
          classification: batchClassification,
        }),
      });
      showNotice(
        `${res?.promoted_count ?? 0} lead(s) adicionados ao CRM (${res?.already_in_crm_count ?? 0} já vinculados). Consentimento WhatsApp permanece rigorosamente separado.`
      );
      setSelectedLeadIds([]);
      await loadModuleData();
      await onReload();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao incluir selecionados no CRM.");
    } finally {
      setBusyAction("");
    }
  };

  const handleEnrichWebsite = async (leadId: number) => {
    setBusyAction(`enrich_${leadId}`);
    try {
      const res = await apiFetch(`/api/v1/local-leads/${leadId}/enrich`, { method: "POST" });
      showNotice(res?.message || "Enriquecimento concluído.");
      if (selectedLead?.id === leadId) await openLeadDetail(leadId);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao enriquecer empresa pelo site oficial.");
    } finally {
      setBusyAction("");
    }
  };

  const handleResolveDuplicate = async (leadId: number, action: "CONFIRM_UNIQUE" | "MERGE_INTO_EXISTING") => {
    setBusyAction(`dup_${leadId}`);
    try {
      await apiFetch(`/api/v1/local-leads/${leadId}/resolve-duplicate`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      showNotice(action === "CONFIRM_UNIQUE" ? "Empresa confirmada como registro único." : "Registros unificados com segurança.");
      if (selectedLead?.id === leadId) await openLeadDetail(leadId);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao revisar possível duplicado.");
    } finally {
      setBusyAction("");
    }
  };

  const handleSaveGooglePlaces = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusyAction("save_gp");
    try {
      const res = await apiFetch("/api/v1/local-leads/google-places/configure", {
        method: "POST",
        body: JSON.stringify({
          api_key: gpApiKeyInput.trim(),
          billing_authorized: gpBillingAuth,
          enabled: gpEnabled,
          include_contact_fields: gpIncludeContacts,
          max_calls_per_day: Math.max(1, Math.min(500, Number(gpDailyLimit) || 25)),
        }),
      });
      setGpApiKeyInput("");
      setGpStatus(res);
      showNotice(`Google Places atualizado: ${res?.state_label || "Salvo"}.`);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao configurar Google Places.");
    } finally {
      setBusyAction("");
    }
  };

  const handleTestGooglePlaces = async () => {
    setBusyAction("test_gp");
    try {
      const res = await apiFetch("/api/v1/local-leads/google-places/test", { method: "POST" });
      showNotice(res?.message || "Teste Google Places executado.");
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao testar Google Places.");
    } finally {
      setBusyAction("");
    }
  };

  const handleDisconnectGooglePlaces = async () => {
    setBusyAction("disc_gp");
    try {
      const res = await apiFetch("/api/v1/local-leads/google-places/disconnect", { method: "POST" });
      setGpStatus(res);
      setSelectedSources((prev) => prev.filter((s) => s !== "google_places"));
      showNotice("Google Places desativado com segurança.");
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao desativar Google Places.");
    } finally {
      setBusyAction("");
    }
  };

  const handleRecordConsent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedLead) return;
    setBusyAction("save_consent");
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
      showNotice(`Consentimento ${translateEnumLabel(res.consent_status)} salvo.`);
      await openLeadDetail(selectedLead.id);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar consentimento.");
    } finally {
      setBusyAction("");
    }
  };

  const handleOptOut = async (leadId: number) => {
    setBusyAction(`optout_${leadId}`);
    try {
      await apiFetch(`/api/v1/local-leads/${leadId}/opt-out`, {
        method: "POST",
        body: JSON.stringify({
          reason: "Solicitação de opt-out pelo titular/operador",
          source: "OPERATOR_OPT_OUT",
        }),
      });
      showNotice("Opt-out aplicado com bloqueio permanente de comunicação.");
      if (selectedLead?.id === leadId) await openLeadDetail(leadId);
      await loadModuleData();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao aplicar opt-out.");
    } finally {
      setBusyAction("");
    }
  };

  const handleExportCsv = async () => {
    try {
      const qs = new URLSearchParams();
      if (filterCity.trim()) qs.set("city", filterCity.trim());
      if (filterCategory.trim()) qs.set("category", filterCategory.trim());
      const headers: Record<string, string> = {};
      if (token) headers["Authorization"] = `Bearer ${token}`;
      if (activeTenantId) headers["X-Tenant-Id"] = String(activeTenantId);
      const res = await fetch(`/api/v1/local-leads/export?${qs.toString()}`, { headers });
      if (!res.ok) throw new Error(`Erro HTTP ${res.status}`);
      const csvText = await res.text();
      const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "prospeccao_inteligente_empresas.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showNotice("CSV exportado com rastreabilidade e respeito às políticas das fontes.");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao exportar CSV.");
    }
  };

  const toggleSource = (src: string) => {
    setSelectedSources((prev) => (prev.includes(src) ? prev.filter((x) => x !== src) : [...prev, src]));
  };

  const toggleSelectLead = (leadId: number) => {
    setSelectedLeadIds((prev) => (prev.includes(leadId) ? prev.filter((x) => x !== leadId) : [...prev, leadId]));
  };

  const toggleSelectAllVisible = () => {
    const visibleIds = leads.map((l) => l.id);
    if (visibleIds.every((id) => selectedLeadIds.includes(id))) {
      setSelectedLeadIds([]);
    } else {
      setSelectedLeadIds(visibleIds);
    }
  };

  const statusBadgeClass = (st: string) => {
    const s = String(st || "").toUpperCase();
    if (s === "OPT_OUT" || s === "BLOCKED" || s === "ERRO_CONFIGURACAO" || s === "PHONE_MISSING") {
      return "bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)]";
    }
    if (s === "CONSENT_RECORDED" || s === "WHATSAPP_CONFIRMED" || s === "TESTE_CONEXAO_APROVADO" || s === "CONFIGURADO") {
      return "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]";
    }
    if (s === "POSSIBLE_DUPLICATE" || s === "AGUARDANDO_AUTORIZACAO_COBRANCA" || s === "WHATSAPP_UNVERIFIED") {
      return "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]";
    }
    if (s === "GOOGLE_PLACES") {
      return "bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)]";
    }
    return "bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)]";
  };

  const kpis = metrics?.kpis || {};
  const waStatus = metrics?.whatsapp_status || {};
  const gpUsable = Boolean(gpStatus?.usable_for_search);

  return (
    <div className="space-y-6">
      <PageHeaderShell
        kicker="Comercial • Prospecção Inteligente 2.0"
        title="Prospecção Inteligente"
        subtitle="Pesquise empresas no Google Places oficial ou fontes abertas gratuitas, valide contatos sem inventar dados, evite duplicidades e organize no CRM ou WhatsApp."
        badges={
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill
              status={gpUsable ? "EXECUTED" : "PENDING"}
              label={`Google Places: ${gpStatus?.state_label || "NÃO CONFIGURADO"}`}
            />
            <StatusPill
              status={waStatus?.status === "CONNECTED" ? "EXECUTED" : "NEEDS_CREDENTIALS"}
              label={waStatus?.status === "CONNECTED" ? "WhatsApp API Oficial" : "WhatsApp Modo Assistido"}
            />
          </div>
        }
        actions={
          <>
            {onNavigate && (
              <button
                type="button"
                onClick={() => onNavigate("whatsapp")}
                className="px-3.5 py-2 min-h-[38px] rounded-lg bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)] hover:opacity-90 text-xs font-semibold inline-flex items-center gap-1.5"
              >
                <MessageSquare className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Central de WhatsApp</span>
              </button>
            )}
            <button
              type="button"
              onClick={handleExportCsv}
              className="px-3.5 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Exportar CSV</span>
            </button>
            <button
              type="button"
              onClick={loadModuleData}
              className="px-3 py-2 min-h-[38px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1"
              aria-label="Atualizar prospecção"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            </button>
          </>
        }
      />

      {/* Indicadores de Classificação dos Resultados */}
      <MetricStrip
        items={[
          {
            key: "total",
            label: "Empresas Encontradas",
            value: kpis.total_businesses ?? 0,
            subtext: `${kpis.incomplete_contacts ?? 0} incompletos • ${kpis.possible_duplicates ?? 0} possíveis duplicados`,
            origin: "REAL",
            source: "Base Multi-Fonte",
            icon: <Building2 className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "phones",
            label: "Com Telefone / Válidos",
            value: `${kpis.with_phone ?? 0} / ${kpis.valid_phones ?? 0}`,
            subtext: `${kpis.whatsapp_confirmed ?? 0} WhatsApp confirmado • ${kpis.unverified_whatsapp_phones ?? 0} não verif.`,
            origin: "REAL",
            source: "E.164 vs Meta Real",
            icon: <Phone className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "sites",
            label: "Sites & E-mails Públicos",
            value: `${kpis.with_website ?? 0} sites`,
            subtext: `${kpis.with_public_email ?? 0} e-mails empresariais públicos`,
            origin: "REAL",
            source: "Enriquecimento Web",
            icon: <Globe className="w-3.5 h-3.5" aria-hidden="true" />,
          },
          {
            key: "consent",
            label: "Consentimentos LGPD",
            value: kpis.authorized_contacts ?? 0,
            subtext: `${kpis.opt_outs_suppressed ?? 0} bloqueados (Opt-out)`,
            origin: "REAL",
            source: "Conformidade LGPD",
            icon: <UserCheck className="w-3.5 h-3.5" aria-hidden="true" />,
          },
        ]}
      />

      {/* Tela de Pesquisa */}
      <SectionCard
        title="Buscar Empresas e Contatos"
        subtitle="Digite o que deseja encontrar com poucos cliques ou preencha cidade e categoria. Fontes abertas gratuitas funcionam imediatamente."
        icon={<Search className="w-4 h-4" />}
        action={
          <button
            type="button"
            onClick={() => setGpModalOpen(true)}
            className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-accent-fg)] inline-flex items-center gap-1.5"
          >
            <Coins className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Google Places &amp; Custos</span>
          </button>
        }
      >
        <form onSubmit={handleRunSearch} className="space-y-4 text-xs">
          {/* Exemplos rápidos 1 clique */}
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[var(--ug-text-muted)] mr-1">Exemplos rápidos:</span>
            {QUICK_SEARCH_EXAMPLES.map((ex) => (
              <button
                key={ex.label}
                type="button"
                onClick={() => {
                  setQueryText(ex.query);
                  setSearchCategory(ex.category);
                  setSearchCity(ex.city);
                  setSearchState(ex.state);
                  setSearchCountry("Brasil");
                }}
                className="px-2.5 py-1 rounded-full bg-[var(--ug-surface-2)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] transition"
              >
                {ex.label}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
            <div className="md:col-span-5 space-y-1">
              <label htmlFor="pi-query" className="block font-medium text-[var(--ug-text-secondary)]">
                O que deseja encontrar?
              </label>
              <input
                id="pi-query"
                type="text"
                value={queryText}
                onChange={(e) => setQueryText(e.target.value)}
                placeholder="Ex: Oficinas mecânicas em Bauru - SP"
                className="w-full min-h-[40px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
            </div>
            <div className="md:col-span-3 space-y-1">
              <label htmlFor="pi-category" className="block font-medium text-[var(--ug-text-secondary)]">
                Categoria empresarial
              </label>
              <input
                id="pi-category"
                type="text"
                list="pi-cat-list"
                value={searchCategory}
                onChange={(e) => setSearchCategory(e.target.value)}
                placeholder="Ex: Oficinas mecânicas"
                className="w-full min-h-[40px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
              <datalist id="pi-cat-list">
                {PRESET_CATEGORIES.map((c) => (
                  <option key={c} value={c} />
                ))}
              </datalist>
            </div>
            <div className="md:col-span-2 space-y-1">
              <label htmlFor="pi-city" className="block font-medium text-[var(--ug-text-secondary)]">
                Cidade
              </label>
              <input
                id="pi-city"
                type="text"
                value={searchCity}
                onChange={(e) => setSearchCity(e.target.value)}
                placeholder="Bauru"
                className="w-full min-h-[40px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
            </div>
            <div className="md:col-span-2 space-y-1">
              <label htmlFor="pi-state" className="block font-medium text-[var(--ug-text-secondary)]">
                Estado (UF)
              </label>
              <input
                id="pi-state"
                type="text"
                value={searchState}
                onChange={(e) => setSearchState(e.target.value)}
                placeholder="SP"
                className="w-full min-h-[40px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="space-y-1">
              <label htmlFor="pi-country" className="block font-medium text-[var(--ug-text-secondary)]">
                País
              </label>
              <input
                id="pi-country"
                type="text"
                value={searchCountry}
                onChange={(e) => setSearchCountry(e.target.value)}
                className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="pi-radius" className="block font-medium text-[var(--ug-text-secondary)]">
                Raio (km)
              </label>
              <input
                id="pi-radius"
                type="number"
                min={1}
                max={100}
                value={searchRadius}
                onChange={(e) => setSearchRadius(e.target.value)}
                className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="pi-max" className="block font-medium text-[var(--ug-text-secondary)]">
                Quantidade máxima
              </label>
              <input
                id="pi-max"
                type="number"
                min={1}
                max={100}
                value={searchMaxResults}
                onChange={(e) => setSearchMaxResults(e.target.value)}
                className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="pi-seeds" className="block font-medium text-[var(--ug-text-secondary)]">
                Sites para enriquecer (opcional)
              </label>
              <input
                id="pi-seeds"
                type="text"
                value={seedUrlsText}
                onChange={(e) => setSeedUrlsText(e.target.value)}
                placeholder="https://empresa.com.br"
                className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
            </div>
          </div>

          {/* Fontes disponíveis com identificação transparente */}
          <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="font-medium text-[var(--ug-text-primary)]">Fontes de pesquisa:</span>
              <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg ug-card cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedSources.includes("openstreetmap")}
                  onChange={() => toggleSource("openstreetmap")}
                />
                <span>OpenStreetMap / Nominatim / Photon</span>
                <span className="text-[11px] text-[var(--ug-success-fg)] font-semibold">(Gratuito)</span>
              </label>
              <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg ug-card cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedSources.includes("website")}
                  onChange={() => toggleSource("website")}
                />
                <span>Sites Públicos</span>
                <span className="text-[11px] text-[var(--ug-success-fg)] font-semibold">(Gratuito)</span>
              </label>
              <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg ug-card cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedSources.includes("google_places")}
                  onChange={() => toggleSource("google_places")}
                />
                <span>Google Places Oficial</span>
                <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${statusBadgeClass(gpStatus?.state_code || "NAO_CONFIGURADO")}`}>
                  {gpStatus?.state_label || "NÃO CONFIGURADO"}
                </span>
              </label>
            </div>

            <button
              type="submit"
              disabled={searching}
              className="px-5 py-2.5 min-h-[40px] rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center gap-2"
            >
              <Search className="w-4 h-4" aria-hidden="true" />
              <span>{searching ? "Consultando fontes..." : "Buscar Empresas"}</span>
            </button>
          </div>
        </form>
      </SectionCard>

      {/* Resumo Transparente da Última Pesquisa (Seção 10.1) */}
      {lastSearchResult && (
        <SectionCard
          title="Resumo da Pesquisa Executada"
          subtitle={`Tempo: ${Math.round((lastSearchResult.execution_time_ms || 0) / 100) / 10}s • Retornados: ${lastSearchResult.found_count} • Novos: ${lastSearchResult.new_count} • Duplicados exatos: ${lastSearchResult.duplicate_count} • Possíveis duplicados: ${lastSearchResult.possible_duplicate_count} • Incompletos: ${lastSearchResult.incomplete_count}`}
        >
          <div className="space-y-3 text-xs">
            {lastSearchResult.helpful_explanation && (
              <div className="p-3 rounded-xl bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)] font-medium">
                {lastSearchResult.helpful_explanation}
              </div>
            )}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {Object.entries(lastSearchResult.source_summary || {}).map(([key, info]: [string, any]) => (
                <div key={key} className="p-3 rounded-xl bg-[var(--ug-surface-2)] space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--ug-text-primary)]">{info.display_name || key}</span>
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${statusBadgeClass(info.status)}`}>
                      {info.status}
                    </span>
                  </div>
                  <div className="text-[var(--ug-text-muted)] tabular-nums">
                    Retornados: {info.returned ?? 0} • Tempo: {info.duration_ms ?? 0}ms {info.enriched ? `• Enriquecidos: ${info.enriched}` : ""}
                  </div>
                  {info.error && <div className="text-[var(--ug-danger-fg)]">{info.error}</div>}
                </div>
              ))}
            </div>
          </div>
        </SectionCard>
      )}

      {/* Resultados & Tabela Profissional (Seção 10) */}
      <SectionCard
        title="Empresas Encontradas & Organização Comercial"
        subtitle="Cada resultado exibe sua procedência real, validade do telefone separada do consentimento e permite envio selecionado ao CRM."
        badge={
          <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)] tabular-nums">
            {leadsTotal} empresas
          </span>
        }
      >
        <div className="space-y-4 text-xs">
          {/* Filtros completos */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
            <input
              type="text"
              aria-label="Buscar empresa, telefone ou e-mail"
              value={filterSearch}
              onChange={(e) => setFilterSearch(e.target.value)}
              placeholder="Empresa, telefone ou e-mail..."
              className="min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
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
              aria-label="Filtrar por fonte"
              value={filterSource}
              onChange={(e) => setFilterSource(e.target.value)}
              className="min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
            >
              <option value="">Todas as fontes</option>
              <option value="openstreetmap">OpenStreetMap</option>
              <option value="google_places">Google Places</option>
              <option value="website">Site público</option>
              <option value="directory">Diretório aberto</option>
            </select>
            <select
              aria-label="Filtrar por consentimento"
              value={filterWaStatus}
              onChange={(e) => setFilterWaStatus(e.target.value)}
              className="min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
            >
              <option value="">Consentimento: todos</option>
              <option value="UNVERIFIED">Sem consentimento registrado</option>
              <option value="CONSENT_RECORDED">Consentimento registrado</option>
              <option value="OPT_OUT">Opt-out (bloqueado)</option>
              <option value="BLOCKED">Revogado/Bloqueado</option>
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filtrar com telefone"
              value={filterHasPhone}
              onChange={(e) => setFilterHasPhone(e.target.value)}
              className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-secondary)]"
            >
              <option value="">Telefone: todos</option>
              <option value="true">Com telefone</option>
              <option value="false">Sem telefone</option>
            </select>
            <select
              aria-label="Filtrar telefone válido"
              value={filterPhoneValid}
              onChange={(e) => setFilterPhoneValid(e.target.value)}
              className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-secondary)]"
            >
              <option value="">Validade E.164: todas</option>
              <option value="true">Telefone válido</option>
              <option value="false">Telefone inválido/ausente</option>
            </select>
            <select
              aria-label="Filtrar com site"
              value={filterHasSite}
              onChange={(e) => setFilterHasSite(e.target.value)}
              className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-secondary)]"
            >
              <option value="">Site: todos</option>
              <option value="true">Com site</option>
              <option value="false">Sem site</option>
            </select>
            <select
              aria-label="Filtrar duplicados"
              value={filterDupStatus}
              onChange={(e) => setFilterDupStatus(e.target.value)}
              className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-secondary)]"
            >
              <option value="">Duplicidade: todas</option>
              <option value="POSSIBLE_DUPLICATE">Possível duplicado (revisar)</option>
              <option value="UNIQUE">Únicos</option>
            </select>
            <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)] cursor-pointer">
              <input type="checkbox" checked={filterHasEmail} onChange={(e) => setFilterHasEmail(e.target.checked)} />
              <span>Com e-mail</span>
            </label>
          </div>

          {/* Barra de Ação em Lote para CRM */}
          {selectedLeadIds.length > 0 && (
            <div className="p-3.5 rounded-xl bg-[var(--ug-accent-soft)] border border-[var(--ug-accent-border)] flex flex-wrap items-center justify-between gap-3">
              <span className="font-semibold text-[var(--ug-accent-fg)]">
                {selectedLeadIds.length} empresa(s) selecionada(s)
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Estágio inicial no CRM"
                  value={batchStage}
                  onChange={(e) => setBatchStage(e.target.value)}
                  className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                >
                  <option value="NEW_LEAD">Estágio: Novo Lead</option>
                  <option value="QUALIFICATION">Estágio: Qualificação</option>
                </select>
                <input
                  type="text"
                  aria-label="Responsável no CRM"
                  value={batchAssignee}
                  onChange={(e) => setBatchAssignee(e.target.value)}
                  placeholder="Responsável (e-mail opcional)"
                  className="min-h-[34px] px-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
                <button
                  type="button"
                  disabled={busyAction === "batch_crm"}
                  onClick={handleBatchPromoteToCrm}
                  className="px-3.5 py-1.5 min-h-[34px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold inline-flex items-center gap-1.5"
                >
                  <UserPlus className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>{busyAction === "batch_crm" ? "Enviando..." : "Adicionar ao CRM"}</span>
                </button>
              </div>
            </div>
          )}

          {/* Tabela Limpa */}
          {leads.length === 0 ? (
            <EmptyState
              icon={<Building2 className="w-5 h-5" />}
              title="Nenhuma empresa exibida"
              description="Faça uma pesquisa acima escolhendo cidade, categoria e fontes disponíveis. Não criamos resultados fictícios quando a busca não retorna empresas."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[var(--ug-border)] text-[var(--ug-text-muted)]">
                    <th className="py-2.5 pr-2">
                      <input
                        type="checkbox"
                        aria-label="Selecionar todas as empresas visíveis"
                        checked={leads.length > 0 && leads.every((l) => selectedLeadIds.includes(l.id))}
                        onChange={toggleSelectAllVisible}
                      />
                    </th>
                    <th className="py-2.5 px-2 font-medium">Empresa</th>
                    <th className="py-2.5 px-2 font-medium">Categoria</th>
                    <th className="py-2.5 px-2 font-medium">Cidade</th>
                    <th className="py-2.5 px-2 font-medium">Telefone</th>
                    <th className="py-2.5 px-2 font-medium">Site</th>
                    <th className="py-2.5 px-2 font-medium">Origem</th>
                    <th className="py-2.5 px-2 font-medium">Qualidade do contato</th>
                    <th className="py-2.5 px-2 font-medium">Status de consentimento</th>
                    <th className="py-2.5 pl-2 text-right font-medium">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--ug-border-subtle)]">
                  {leads.map((ld) => (
                    <tr key={ld.id} className="hover:bg-[var(--ug-surface-2)]/60 transition">
                      <td className="py-3 pr-2 align-top">
                        <input
                          type="checkbox"
                          aria-label={`Selecionar ${ld.business_name}`}
                          checked={selectedLeadIds.includes(ld.id)}
                          onChange={() => toggleSelectLead(ld.id)}
                        />
                      </td>
                      <td className="py-3 px-2 align-top max-w-[220px]">
                        <div className="font-semibold text-[var(--ug-text-primary)]">{ld.business_name}</div>
                        {ld.address && <div className="text-[var(--ug-text-muted)] truncate">{ld.address}</div>}
                        {ld.email && (
                          <div className="text-[var(--ug-accent-fg)] flex items-center gap-1 mt-0.5">
                            <Mail className="w-3 h-3 shrink-0" aria-hidden="true" />
                            <span className="truncate">{ld.email}</span>
                          </div>
                        )}
                        {ld.duplicate_status === "POSSIBLE_DUPLICATE" && (
                          <div className="mt-1 flex flex-wrap items-center gap-1">
                            <span className="px-1.5 py-0.5 rounded bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)] text-[10px] font-semibold">
                              Possível duplicado ({Math.round((ld.duplicate_similarity_score || 0) * 100)}%)
                            </span>
                            <button
                              type="button"
                              onClick={() => handleResolveDuplicate(ld.id, "CONFIRM_UNIQUE")}
                              className="text-[11px] underline text-[var(--ug-accent-fg)]"
                            >
                              É única
                            </button>
                          </div>
                        )}
                      </td>
                      <td className="py-3 px-2 align-top text-[var(--ug-text-secondary)]">{ld.category}</td>
                      <td className="py-3 px-2 align-top text-[var(--ug-text-secondary)] whitespace-nowrap">
                        {ld.city}
                        {ld.state ? `-${ld.state}` : ""}
                      </td>
                      <td className="py-3 px-2 align-top whitespace-nowrap">
                        <div className="font-mono text-[var(--ug-text-primary)] tabular-nums">
                          {ld.phone_e164 || ld.phone_original || "Sem telefone"}
                        </div>
                        <div className="text-[11px] text-[var(--ug-text-muted)]">
                          {translateEnumLabel(ld.phone_verification_status)}
                        </div>
                      </td>
                      <td className="py-3 px-2 align-top max-w-[150px]">
                        {ld.website ? (
                          <a
                            href={ld.website}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-[var(--ug-accent-fg)] hover:underline truncate max-w-full"
                          >
                            <Globe className="w-3 h-3 shrink-0" aria-hidden="true" />
                            <span className="truncate">{ld.domain_normalized || "Visitar site"}</span>
                          </a>
                        ) : (
                          <span className="text-[var(--ug-text-muted)]">—</span>
                        )}
                      </td>
                      <td className="py-3 px-2 align-top">
                        <span className={`px-2 py-0.5 rounded-full font-medium whitespace-nowrap ${statusBadgeClass(ld.source_name)}`}>
                          {translateEnumLabel(ld.source_name)}
                        </span>
                      </td>
                      <td className="py-3 px-2 align-top tabular-nums font-semibold text-[var(--ug-text-primary)] whitespace-nowrap">
                        {ld.qualification_score}/100
                      </td>
                      <td className="py-3 px-2 align-top">
                        <span className={`px-2 py-0.5 rounded-full font-medium whitespace-nowrap ${statusBadgeClass(ld.whatsapp_status)}`}>
                          {translateEnumLabel(ld.whatsapp_status)}
                        </span>
                      </td>
                      <td className="py-3 pl-2 align-top text-right whitespace-nowrap">
                        <div className="inline-flex flex-wrap justify-end gap-1">
                          <button
                            type="button"
                            onClick={() => openLeadDetail(ld.id)}
                            className="px-2.5 py-1.5 min-h-[32px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                          >
                            Visualizar
                          </button>
                          <button
                            type="button"
                            disabled={busyAction === `crm_${ld.id}`}
                            onClick={async () => {
                              setBusyAction(`crm_${ld.id}`);
                              try {
                                const r = await apiFetch(`/api/v1/local-leads/${ld.id}/promote`, { method: "POST", body: "{}" });
                                showNotice(`Lead no CRM (#${r?.crm_lead_id}). Consentimento só é marcado se já registrado.`);
                                await loadModuleData();
                                await onReload();
                              } finally {
                                setBusyAction("");
                              }
                            }}
                            className="px-2.5 py-1.5 min-h-[32px] rounded-lg bg-[var(--ug-surface-2)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                          >
                            {ld.crm_lead_id ? `CRM #${ld.crm_lead_id}` : "Adicionar ao CRM"}
                          </button>
                          {ld.status !== "OPT_OUT" && ld.phone_e164 && onOpenWhatsAppForLead && (
                            <button
                              type="button"
                              onClick={() => onOpenWhatsAppForLead(ld.id)}
                              className="px-2.5 py-1.5 min-h-[32px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                            >
                              WhatsApp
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

      {/* Pesquisas Agendadas Recentes */}
      {searches.length > 0 && (
        <SectionCard title="Histórico de Pesquisas" subtitle="Acompanhe os resultados reais por busca ou pause coletas recorrentes.">
          <div className="space-y-2 text-xs">
            {searches.slice(0, 6).map((s) => (
              <div key={s.id} className="p-3 rounded-xl bg-[var(--ug-surface-2)] flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-0.5">
                  <div className="font-semibold text-[var(--ug-text-primary)]">
                    {s.query_text || `${s.category} em ${s.city}${s.state ? `-${s.state}` : ""}`}
                  </div>
                  <div className="text-[var(--ug-text-muted)] tabular-nums">
                    Retornados: {s.found_count} • Novos: {s.new_count} • Duplicados: {s.duplicate_count} • Telefones válidos: {s.valid_phone_count}
                    {s.execution_time_ms ? ` • ${Math.round(s.execution_time_ms / 100) / 10}s` : ""}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(s.status)}`}>
                    {translateEnumLabel(s.status)}
                  </span>
                  {s.schedule_cron && (
                    <button
                      type="button"
                      onClick={async () => {
                        const ep = s.status === "PAUSED" ? "resume" : "pause";
                        await apiFetch(`/api/v1/local-leads/searches/${s.id}/${ep}`, { method: "POST" });
                        showNotice(ep === "pause" ? "Coleta pausada." : "Coleta retomada.");
                        await loadModuleData();
                      }}
                      className="px-2.5 py-1 min-h-[32px] rounded-lg ug-card text-[var(--ug-text-primary)] inline-flex items-center gap-1"
                    >
                      {s.status === "PAUSED" ? <PlayCircle className="w-3.5 h-3.5" /> : <PauseCircle className="w-3.5 h-3.5" />}
                      <span>{s.status === "PAUSED" ? "Retomar" : "Pausar"}</span>
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* MODAL: CONTROLE FINANCEIRO E CONFIGURAÇÃO GOOGLE PLACES API (NEW) */}
      <ModalShell
        open={gpModalOpen}
        onClose={() => setGpModalOpen(false)}
        maxWidthClass="max-w-2xl"
        title="Google Places API (New) — Controle Financeiro e Credenciais"
        subtitle={`Status atual: ${gpStatus?.state_label || "NÃO CONFIGURADO"}`}
      >
        <div className="space-y-4 text-xs">
          <div className="p-3.5 rounded-xl bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)] space-y-1">
            <div className="font-semibold">Controle Financeiro Obrigatório (Google Maps Platform)</div>
            <p>
              Nenhuma cobrança ou projeto é criado automaticamente. A busca Google Places permanece bloqueada até que exista API Key e sua autorização expressa abaixo. Fontes abertas gratuitas continuam funcionando normalmente sem o Google.
            </p>
          </div>

          {/* 5 informações obrigatórias da Seção 6.2 */}
          {gpStatus?.financial_disclosure && (
            <div className="p-3.5 rounded-xl bg-[var(--ug-surface-2)] space-y-2.5">
              <div className="font-semibold text-[var(--ug-text-primary)]">Transparência de APIs, SKUs e Custos Oficiais</div>
              <div>
                <strong>1. APIs necessárias:</strong> {gpStatus.financial_disclosure.apis_needed.join("; ")}
              </div>
              <div>
                <strong>2. Campos consultados:</strong> Nome, Place ID, Endereço, Localização, Link Maps e (opcional) Telefone/Site.
              </div>
              <div>
                <strong>3. SKUs aplicáveis:</strong>
                <ul className="list-disc pl-5 mt-1 space-y-0.5 text-[var(--ug-text-secondary)]">
                  {gpStatus.financial_disclosure.skus_triggered.map((s: any) => (
                    <li key={s.sku}>
                      <strong>{s.sku}</strong> ({s.tier}): {s.free_monthly_cap} grátis/mês; excedente US$ {s.price_per_1000_usd.toFixed(2)}/1.000 — {s.trigger}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <strong>4. Estimativa por volume:</strong>
                <ul className="list-disc pl-5 mt-1 space-y-0.5 text-[var(--ug-text-secondary)]">
                  {gpStatus.financial_disclosure.cost_estimate_per_volume.map((c: any) => (
                    <li key={c.volume_searches}>
                      {c.volume_searches} buscas ({c.estimated_results}): <strong>US$ {c.estimated_cost_usd.toFixed(2)}</strong> {c.note ? `— ${c.note}` : ""}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <strong>5. Alternativas gratuitas ativas:</strong> {gpStatus.financial_disclosure.free_alternatives.join(" • ")}
              </div>
              <div className="text-[11px] text-[var(--ug-text-muted)] pt-1 border-t border-[var(--ug-border-subtle)]">
                {gpStatus.financial_disclosure.retention_terms_notice}
              </div>
            </div>
          )}

          <form onSubmit={handleSaveGooglePlaces} className="space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1">
                <label htmlFor="gp-key" className="block font-medium text-[var(--ug-text-secondary)]">
                  Google Places API Key
                </label>
                <input
                  id="gp-key"
                  type="password"
                  value={gpApiKeyInput}
                  onChange={(e) => setGpApiKeyInput(e.target.value)}
                  placeholder={gpStatus?.masked_api_key || "Cole sua API Key autorizada"}
                  className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="gp-limit" className="block font-medium text-[var(--ug-text-secondary)]">
                  Limite diário preventivo de chamadas
                </label>
                <input
                  id="gp-limit"
                  type="number"
                  min={1}
                  max={500}
                  value={gpDailyLimit}
                  onChange={(e) => setGpDailyLimit(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
              </div>
            </div>

            <div className="space-y-2">
              <label className="flex items-start gap-2 cursor-pointer text-[var(--ug-text-primary)]">
                <input type="checkbox" checked={gpIncludeContacts} onChange={(e) => setGpIncludeContacts(e.target.checked)} className="mt-0.5" />
                <span>Incluir Telefone e Site Oficial na consulta (SKU Enterprise; desmarque para modo Pro sem telefone)</span>
              </label>
              <label className="flex items-start gap-2 cursor-pointer text-[var(--ug-text-primary)]">
                <input type="checkbox" checked={gpEnabled} onChange={(e) => setGpEnabled(e.target.checked)} className="mt-0.5" />
                <span>Manter conector habilitado neste workspace</span>
              </label>
              <label className="flex items-start gap-2 cursor-pointer text-[var(--ug-warning-fg)] font-semibold">
                <input type="checkbox" checked={gpBillingAuth} onChange={(e) => setGpBillingAuth(e.target.checked)} className="mt-0.5" />
                <span>Autorizo expressamente o uso da minha API Key Google Places e eventual faturamento Google caso o volume exceda as cotas gratuitas.</span>
              </label>
            </div>

            <div className="flex flex-wrap justify-between gap-2 pt-2">
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={busyAction === "test_gp"}
                  onClick={handleTestGooglePlaces}
                  className="px-3 py-2 min-h-[36px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                >
                  {busyAction === "test_gp" ? "Testando..." : "Testar Conexão (IDs Only $0)"}
                </button>
                {gpStatus?.has_api_key && (
                  <button
                    type="button"
                    disabled={busyAction === "disc_gp"}
                    onClick={handleDisconnectGooglePlaces}
                    className="px-3 py-2 min-h-[36px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium"
                  >
                    Desativar
                  </button>
                )}
              </div>
              <button
                type="submit"
                disabled={busyAction === "save_gp"}
                className="px-4 py-2 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
              >
                {busyAction === "save_gp" ? "Salvando..." : "Salvar Configuração"}
              </button>
            </div>
          </form>
        </div>
      </ModalShell>

      {/* DRAWER DETALHES DA EMPRESA, ENRIQUECIMENTO & CONSENTIMENTO LGPD */}
      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title={selectedLead?.business_name || "Detalhes da Empresa"}
        subtitle={`${selectedLead?.category || ""} • ${selectedLead?.city || ""}${selectedLead?.state ? `-${selectedLead.state}` : ""}`}
        widthClass="max-w-2xl"
      >
        {selectedLead && (
          <div className="space-y-4 text-xs">
            <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-semibold text-sm text-[var(--ug-text-primary)]">
                  {selectedLead.phone_e164 || selectedLead.phone_original || "Sem telefone"}
                </span>
                <span className={`px-2 py-0.5 rounded-full font-medium ${statusBadgeClass(selectedLead.phone_verification_status)}`}>
                  {translateEnumLabel(selectedLead.phone_verification_status)}
                </span>
              </div>
              <div className="text-[var(--ug-text-secondary)]">
                Endereço: {selectedLead.address || "Não informado"} {selectedLead.postal_code ? `(${selectedLead.postal_code})` : ""}
              </div>
              <div className="flex flex-wrap gap-3 text-[var(--ug-text-muted)]">
                <span>Origem: {translateEnumLabel(selectedLead.source_name)}</span>
                {selectedLead.email && <span>E-mail: {selectedLead.email}</span>}
                {selectedLead.google_place_id && <span>Place ID: {selectedLead.google_place_id}</span>}
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {selectedLead.website && (
                  <button
                    type="button"
                    disabled={busyAction === `enrich_${selectedLead.id}`}
                    onClick={() => handleEnrichWebsite(selectedLead.id)}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg ug-card hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                  >
                    {busyAction === `enrich_${selectedLead.id}` ? "Consultando site..." : "Enriquecer Contatos do Site"}
                  </button>
                )}
                {selectedLead.phone_e164 && selectedLead.status !== "OPT_OUT" && onOpenWhatsAppForLead && (
                  <button
                    type="button"
                    onClick={() => {
                      setDrawerOpen(false);
                      onOpenWhatsAppForLead(selectedLead.id);
                    }}
                    className="px-3 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold inline-flex items-center gap-1.5"
                  >
                    <Send className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Preparar Mensagem no WhatsApp</span>
                  </button>
                )}
              </div>
            </div>

            {/* Consentimento LGPD */}
            <form onSubmit={handleRecordConsent} className="p-4 rounded-xl ug-card space-y-3">
              <div className="font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-[var(--ug-success-fg)]" aria-hidden="true" />
                <span>Consentimento LGPD Auditável</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <select
                  aria-label="Decisão do titular"
                  value={consentStatus}
                  onChange={(e) => setConsentStatus(e.target.value as any)}
                  className="min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                >
                  <option value="GRANTED">Consentimento concedido</option>
                  <option value="PENDING">Aguardando confirmação</option>
                  <option value="REVOKED">Revogar consentimento</option>
                </select>
                <input
                  type="text"
                  value={consentSource}
                  onChange={(e) => setConsentSource(e.target.value)}
                  placeholder="Origem da autorização"
                  required
                  className="min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                />
              </div>
              <input
                type="text"
                value={consentEvidence}
                onChange={(e) => setConsentEvidence(e.target.value)}
                placeholder="Evidência verificável"
                required
                className="w-full min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
              <input
                type="text"
                value={consentPurpose}
                onChange={(e) => setConsentPurpose(e.target.value)}
                placeholder="Finalidade comercial específica"
                required
                className="w-full min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
              <div className="flex flex-wrap justify-between gap-2">
                <button
                  type="button"
                  onClick={() => handleOptOut(selectedLead.id)}
                  className="px-3 py-1.5 min-h-[34px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-semibold"
                >
                  Registrar Opt-out Definitivo
                </button>
                <button
                  type="submit"
                  disabled={busyAction === "save_consent"}
                  className="px-4 py-1.5 min-h-[34px] rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                >
                  Salvar Consentimento
                </button>
              </div>
            </form>

            {/* Pipeline, Notas & Exclusão LGPD */}
            <div className="p-4 rounded-xl ug-card space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <select
                  aria-label="Estágio"
                  value={leadStatusDraft}
                  onChange={(e) => setLeadStatusDraft(e.target.value)}
                  className="min-h-[36px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
                >
                  {["NEW", "INCOMPLETE", "QUALIFIED", "AWAITING_CONSENT", "AUTHORIZED", "CONTACTED", "NEGOTIATING", "CONVERTED", "NOT_INTERESTED", "OPT_OUT"].map(
                    (s) => (
                      <option key={s} value={s}>
                        {translateEnumLabel(s)}
                      </option>
                    )
                  )}
                </select>
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await apiFetch(`/api/v1/local-leads/${selectedLead.id}`, {
                        method: "PATCH",
                        body: JSON.stringify({ status: leadStatusDraft, notes: leadNotesDraft }),
                      });
                      showNotice("Dados atualizados.");
                      await openLeadDetail(selectedLead.id);
                      await loadModuleData();
                    } catch (err: any) {
                      showNotice(err?.message || "Erro ao atualizar.");
                    }
                  }}
                  className="px-3 py-1.5 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                >
                  Salvar Observações
                </button>
              </div>
              <textarea
                rows={2}
                value={leadNotesDraft}
                onChange={(e) => setLeadNotesDraft(e.target.value)}
                placeholder="Observações comerciais..."
                className="w-full p-2.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]"
              />
              <div className="flex justify-between items-center pt-1">
                <button
                  type="button"
                  onClick={async () => {
                    await apiFetch(`/api/v1/local-leads/${selectedLead.id}?reason=LGPD_TITULAR_REQUEST`, { method: "DELETE" });
                    showNotice("Empresa excluída conforme LGPD.");
                    setDrawerOpen(false);
                    setSelectedLead(null);
                    await loadModuleData();
                  }}
                  className="px-3 py-1.5 min-h-[34px] rounded-lg bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)] font-medium inline-flex items-center gap-1"
                >
                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Excluir (LGPD)</span>
                </button>
                <span className="text-[var(--ug-text-muted)]">Retenção: {formatDateBR(selectedLead.retention_until)}</span>
              </div>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
