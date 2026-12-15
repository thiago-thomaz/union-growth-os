"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  Bot,
  CheckCircle2,
  Compass,
  Cpu,
  Download,
  ExternalLink,
  Eye,
  EyeOff,
  History,
  KeyRound,
  Layers,
  Link2,
  Loader2,
  Lock,
  MessageSquare,
  Palette,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Sparkles,
  UserPlus,
  Users,
} from "lucide-react";
import {
  Drawer,
  EmptyState,
  FilterTabBar,
  ModalShell,
  PageHeaderShell,
  SectionCard,
  SkeletonTable,
  StatusPill,
  ToastTone,
} from "@/components/DesignSystem";
import { BrandIntelligenceCenter } from "@/components/BrandAndOnboardingHub";
import { PlansAndUsagePanel } from "@/components/AIEnginesHubWorkspace";
import { CostPresetId } from "@/components/QuickOnboardingWizard";
import { LegacyMenuId } from "@/lib/navigation";
import { formatDateBR } from "@/lib/formatters";
import { translateAgentLabel, translateEnumLabel } from "@/lib/plainLanguage";

export type SettingsTabId = "workspace" | "connections" | "ai_costs" | "team_security";

type BrandToneOption = "Executivo" | "Consultivo" | "Dinâmico";

const BRAND_TONE_PRESETS: Array<{ id: BrandToneOption; desc: string }> = [
  { id: "Executivo", desc: "Direto, estratégico e focado em retorno." },
  { id: "Consultivo", desc: "Claro, educativo e orientado a resultados." },
  { id: "Dinâmico", desc: "Ágil, moderno e próximo do mercado." },
];

const TIMEZONE_OPTIONS = [
  { value: "America/Sao_Paulo", label: "Brasília (America/Sao_Paulo — UTC-3)" },
  { value: "America/Manaus", label: "Amazonas (America/Manaus — UTC-4)" },
  { value: "America/Fortaleza", label: "Nordeste (America/Fortaleza — UTC-3)" },
  { value: "America/Belem", label: "Pará / Amapá (America/Belem — UTC-3)" },
  { value: "America/Cuiaba", label: "Mato Grosso (America/Cuiaba — UTC-4)" },
  { value: "UTC", label: "UTC Universal" },
];

const ROLE_LABELS: Record<string, string> = {
  owner: "Proprietário",
  admin: "Operador (Admin)",
  manager: "Operador",
  analyst: "Operador",
  viewer: "Visualizador",
};

function normalizeBrandTone(raw?: string): BrandToneOption {
  const txt = String(raw || "").toLowerCase();
  if (txt.includes("exec")) return "Executivo";
  if (txt.includes("din")) return "Dinâmico";
  return "Consultivo";
}

function computePasswordStrength(pwd: string): { score: number; label: string; color: string } {
  let score = 0;
  if (pwd.length >= 10) score++;
  if (/[A-Z]/.test(pwd)) score++;
  if (/[a-z]/.test(pwd)) score++;
  if (/[0-9]/.test(pwd)) score++;
  if (/[^A-Za-z0-9]/.test(pwd)) score++;
  if (score <= 2) return { score, label: "Fraca", color: "bg-red-500" };
  if (score === 3) return { score, label: "Média", color: "bg-amber-500" };
  if (score === 4) return { score, label: "Boa", color: "bg-sky-500" };
  return { score, label: "Forte", color: "bg-emerald-500" };
}

interface ConnectionCardProps {
  id: string;
  groupLabel: string;
  title: string;
  whereToGet: string;
  statusKind: "CONNECTED" | "AUTHENTICATED" | "ERROR" | "PENDING";
  statusText: string;
  primaryFieldLabel: string;
  primaryValue: string;
  onPrimaryChange: (v: string) => void;
  primaryPlaceholder: string;
  primaryIsSecret?: boolean;
  secondaryFieldLabel?: string;
  secondaryValue?: string;
  onSecondaryChange?: (v: string) => void;
  secondaryPlaceholder?: string;
  secondaryIsUrl?: boolean;
  busy: boolean;
  highlighted?: boolean;
  testFeedback?: { ok: boolean; msg: string } | null;
  onTestAndSave: () => void;
  extraAction?: { label: string; onClick: () => void };
}

function EasyConnectionCard({
  id,
  groupLabel,
  title,
  whereToGet,
  statusKind,
  statusText,
  primaryFieldLabel,
  primaryValue,
  onPrimaryChange,
  primaryPlaceholder,
  primaryIsSecret = true,
  secondaryFieldLabel,
  secondaryValue = "",
  onSecondaryChange,
  secondaryPlaceholder = "",
  secondaryIsUrl = false,
  busy,
  highlighted = false,
  testFeedback,
  onTestAndSave,
  extraAction,
}: ConnectionCardProps) {
  const [reveal, setReveal] = useState(false);

  const pillStatus =
    statusKind === "CONNECTED"
      ? "EXECUTED"
      : statusKind === "ERROR"
        ? "FAILED"
        : "PENDING";

  return (
    <div
      id={id}
      className={`ug-card rounded-xl p-4 flex flex-col justify-between gap-3 transition ${
        highlighted ? "ring-2 ring-indigo-500 border-indigo-500/60" : ""
      }`}
    >
      <div className="space-y-2.5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="text-[11px] font-medium text-[var(--ug-accent-fg)]">{groupLabel}</div>
            <h3 className="text-sm font-semibold text-[var(--ug-text-primary)] truncate">{title}</h3>
          </div>
          <StatusPill status={pillStatus} label={statusText} />
        </div>

        <p className="text-[11px] text-[var(--ug-text-muted)] leading-snug">{whereToGet}</p>

        {secondaryFieldLabel && onSecondaryChange && (
          <div>
            <label htmlFor={`${id}-sec`} className="block text-[11px] font-medium text-[var(--ug-text-secondary)] mb-1">
              {secondaryFieldLabel}
            </label>
            <input
              id={`${id}-sec`}
              type={secondaryIsUrl ? "url" : "text"}
              value={secondaryValue}
              onChange={(e) => onSecondaryChange(e.target.value)}
              placeholder={secondaryPlaceholder}
              className="ug-input"
            />
          </div>
        )}

        <div>
          <label htmlFor={`${id}-pri`} className="block text-[11px] font-medium text-[var(--ug-text-secondary)] mb-1">
            {primaryFieldLabel}
          </label>
          <div className="relative">
            <input
              id={`${id}-pri`}
              type={primaryIsSecret && !reveal ? "password" : "text"}
              autoComplete="new-password"
              data-lpignore="true"
              value={primaryValue}
              onChange={(e) => onPrimaryChange(e.target.value)}
              placeholder={primaryPlaceholder}
              className={`ug-input ${primaryIsSecret ? "pr-9" : ""}`}
            />
            {primaryIsSecret && (
              <button
                type="button"
                onClick={() => setReveal((v) => !v)}
                aria-label={reveal ? "Ocultar credencial" : "Mostrar credencial"}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
              >
                {reveal ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
              </button>
            )}
          </div>
        </div>

        {testFeedback && (
          <div className={`text-[11px] leading-snug ${testFeedback.ok ? "text-[var(--ug-success-fg)]" : "text-[var(--ug-warning-fg)]"}`}>
            {testFeedback.msg}
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 pt-1">
        <button
          type="button"
          disabled={busy}
          onClick={onTestAndSave}
          className="flex-1 min-h-[36px] px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition"
        >
          {busy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
          <span>{busy ? "Validando..." : "Testar e Salvar"}</span>
        </button>
        {extraAction && (
          <button
            type="button"
            onClick={extraAction.onClick}
            className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] hover:text-[var(--ug-text-primary)] text-xs font-medium inline-flex items-center gap-1"
          >
            <span>{extraAction.label}</span>
            <ExternalLink className="w-3 h-3" aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  );
}

export function UnifiedSettingsWorkspace({
  meData,
  integrationsData,
  aiEnginesConfig,
  agentsData,
  plansOverview,
  auditData,
  apiFetch,
  onReload,
  onNavigate,
  onOpenWizard,
  initialTab,
  focusProvider,
  focusSeq,
  onOpenPasswordModal,
  showNotice,
}: {
  meData: any;
  integrationsData: any[];
  aiEnginesConfig: any;
  agentsData: any;
  plansOverview: any;
  auditData: any;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  onNavigate: (view: LegacyMenuId) => void;
  onOpenWizard?: () => void;
  initialTab?: SettingsTabId;
  focusProvider?: string;
  focusSeq?: number;
  onOpenPasswordModal?: () => void;
  showNotice: (msg: string, tone?: ToastTone) => void;
}) {
  const tenant = meData?.active_tenant || {};
  const user = meData?.user || {};

  const [activeTab, setActiveTab] = useState<SettingsTabId>(initialTab || "workspace");

  useEffect(() => {
    if (focusSeq && initialTab) {
      setActiveTab(initialTab);
    }
  }, [focusSeq, initialTab]);

  // ABA 1 — Empresa & Marca
  const [companyName, setCompanyName] = useState(tenant.name || "");
  const [brandName, setBrandName] = useState(tenant.brand_name || "");
  const [domainUrl, setDomainUrl] = useState(tenant.domain || "");
  const [niche, setNiche] = useState(tenant.niche || "");
  const [brandTone, setBrandTone] = useState<BrandToneOption>(normalizeBrandTone(tenant.brand_voice));
  const [audience, setAudience] = useState(tenant.target_audience || "");
  const [primaryColor, setPrimaryColor] = useState(tenant.primary_color || "#6366F1");
  const [secondaryColor, setSecondaryColor] = useState(tenant.secondary_color || "#10B981");
  const [timezoneVal, setTimezoneVal] = useState(tenant.timezone || "America/Sao_Paulo");
  const [dpoEmail, setDpoEmail] = useState(tenant.lgpd_dpo_email || "dpo@empresa.com.br");
  const [retentionDays, setRetentionDays] = useState(String(tenant.data_retention_days || 365));
  const [modCrm, setModCrm] = useState(tenant.enabled_modules?.crm !== false);
  const [modSeo, setModSeo] = useState(tenant.enabled_modules?.seo !== false);
  const [modEditorial, setModEditorial] = useState(tenant.enabled_modules?.editorial !== false);
  const [newTenantName, setNewTenantName] = useState("");
  const [wsBusy, setWsBusy] = useState(false);

  // ABA 2 — Conexões & Redes Sociais (1 Clique)
  const [gscSiteUrl, setGscSiteUrl] = useState(tenant.domain || "");
  const [gscToken, setGscToken] = useState("");
  const [igAccountId, setIgAccountId] = useState("");
  const [igToken, setIgToken] = useState("");
  const [liUrn, setLiUrn] = useState("");
  const [liToken, setLiToken] = useState("");
  const [webhookUrlDraft, setWebhookUrlDraft] = useState(tenant.onboarding_state?.crm_webhook_url || "");
  const [aiKeyDraft, setAiKeyDraft] = useState<Record<string, string>>({});
  const [cardBusy, setCardBusy] = useState<string>("");
  const [cardTestStatus, setCardTestStatus] = useState<Record<string, { ok: boolean; msg: string }>>({});

  // ABA 3 — Inteligência Artificial & Custos
  const [costPreset, setCostPreset] = useState<CostPresetId>(
    (aiEnginesConfig?.configuration?.cost_preset as CostPresetId) ||
      (tenant.cost_preset as CostPresetId) ||
      "ECONOMIC_FREE"
  );
  const [requireHumanApproval, setRequireHumanApproval] = useState<boolean>(
    Number(tenant.autonomy_default_level ?? 2) <= 2
  );
  const [agentBusyId, setAgentBusyId] = useState<string>("");
  const [logsDrawerAgent, setLogsDrawerAgent] = useState<any>(null);
  const [agentLogsList, setAgentLogsList] = useState<any[]>([]);
  const [agentLogsLoading, setAgentLogsLoading] = useState(false);
  const [advancedAgent, setAdvancedAgent] = useState<any>(null);
  const [advTemp, setAdvTemp] = useState("0.4");
  const [advTopP, setAdvTopP] = useState("0.9");
  const [advCronSec, setAdvCronSec] = useState("3600");
  const [advRetries, setAdvRetries] = useState("2");

  // ABA 4 — Equipe & Segurança
  const [teamLoading, setTeamLoading] = useState(false);
  const [teamMembers, setTeamMembers] = useState<any[]>([]);
  const [recentSessions, setRecentSessions] = useState<any[]>([]);
  const [teamForbidden, setTeamForbidden] = useState(false);
  const [inviteName, setInviteName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<"owner" | "manager" | "viewer">("manager");
  const [secBusy, setSecBusy] = useState(false);
  const [curPwd, setCurPwd] = useState("");
  const [newPwd, setNewPwd] = useState("");
  const [confPwd, setConfPwd] = useState("");
  const [showPwdFields, setShowPwdFields] = useState(false);
  const [securityAuditData, setSecurityAuditData] = useState<any>(null);

  useEffect(() => {
    if (!tenant?.id) return;
    setCompanyName(tenant.name || "");
    setBrandName(tenant.brand_name || "");
    setDomainUrl(tenant.domain || "");
    setNiche(tenant.niche || "");
    setBrandTone(normalizeBrandTone(tenant.brand_voice));
    setAudience(tenant.target_audience || "");
    setPrimaryColor(tenant.primary_color || "#6366F1");
    setSecondaryColor(tenant.secondary_color || "#10B981");
    setTimezoneVal(tenant.timezone || "America/Sao_Paulo");
    setDpoEmail(tenant.lgpd_dpo_email || "dpo@empresa.com.br");
    setRetentionDays(String(tenant.data_retention_days || 365));
    setModCrm(tenant.enabled_modules?.crm !== false);
    setModSeo(tenant.enabled_modules?.seo !== false);
    setModEditorial(tenant.enabled_modules?.editorial !== false);
    setRequireHumanApproval(Number(tenant.autonomy_default_level ?? 2) <= 2);
    if (tenant.domain && !gscSiteUrl) setGscSiteUrl(tenant.domain);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenant?.id, tenant?.name, tenant?.brand_name, tenant?.brand_voice, tenant?.autonomy_default_level]);

  useEffect(() => {
    const preset = aiEnginesConfig?.configuration?.cost_preset || tenant?.cost_preset;
    if (preset) setCostPreset(preset as CostPresetId);
  }, [aiEnginesConfig?.configuration?.cost_preset, tenant?.cost_preset]);

  const loadTeamAndSecurity = useCallback(async () => {
    setTeamLoading(true);
    setTeamForbidden(false);
    try {
      const [tm, secAud] = await Promise.all([
        apiFetch("/api/v1/team/users"),
        apiFetch("/api/v1/security/audit").catch(() => null),
      ]);
      setTeamMembers(tm?.members || []);
      setRecentSessions(tm?.recent_sessions || []);
      if (secAud) setSecurityAuditData(secAud);
    } catch (err: any) {
      if (String(err?.message || "").includes("Permiss") || String(err?.message || "").includes("403")) {
        setTeamForbidden(true);
      }
    } finally {
      setTeamLoading(false);
    }
  }, [apiFetch]);

  useEffect(() => {
    if (activeTab === "team_security") {
      void loadTeamAndSecurity();
    }
  }, [activeTab, loadTeamAndSecurity]);

  const aiProvidersMap = useMemo(() => {
    const m: Record<string, any> = {};
    for (const p of aiEnginesConfig?.providers || []) m[p.provider_key] = p;
    return m;
  }, [aiEnginesConfig?.providers]);

  const intgMap = useMemo(() => {
    const m: Record<string, any> = {};
    for (const it of integrationsData || []) m[it.provider_key] = it;
    return m;
  }, [integrationsData]);

  // Setup Rápido do Workspace (4 Passos Objetivos)
  const setupProgress = useMemo(() => {
    const ob = tenant?.onboarding_state || {};
    const step1Brand = Boolean(
      String(tenant?.name || "").trim() &&
        String(tenant?.domain || "").trim() &&
        String(tenant?.niche || "").trim() &&
        String(tenant?.brand_voice || "").trim()
    );
    const hasConnectedIntg = (integrationsData || []).some(
      (i: any) =>
        i?.provider_key !== "google_pagespeed_insights" &&
        ["CONNECTED", "AUTHENTICATED"].includes(String(i?.status || "").toUpperCase())
    );
    const hasConnectedAi = Object.values(aiProvidersMap).some(
      (p: any) => p?.has_credential || p?.status === "CONNECTED"
    );
    const step2Conn = hasConnectedIntg || Boolean(ob.social_assisted_mode_confirmed);
    const step3Ai = Boolean(ob.ai_preset_confirmed || hasConnectedAi || costPreset !== "ECONOMIC_FREE" || Number(tenant?.autonomy_default_level ?? 2) > 0);
    const step4Sec = !user?.must_change_password;

    const steps = [
      {
        id: "brand",
        label: "Empresa & Marca",
        done: step1Brand,
        cta: "Completar Marca →",
        onClick: () => setActiveTab("workspace"),
      },
      {
        id: "conn",
        label: "Conexões & Redes",
        done: step2Conn,
        cta: "Conectar Redes →",
        onClick: () => setActiveTab("connections"),
      },
      {
        id: "ai",
        label: "Perfil de IA & Regras",
        done: step3Ai,
        cta: "Escolher Perfil →",
        onClick: () => setActiveTab("ai_costs"),
      },
      {
        id: "sec",
        label: "Segurança P0",
        done: step4Sec,
        cta: "Trocar Senha →",
        onClick: () => (onOpenPasswordModal ? onOpenPasswordModal() : setActiveTab("team_security")),
      },
    ];
    const doneCount = steps.filter((s) => s.done).length;
    const pct = Math.round((doneCount / steps.length) * 100);
    return { steps, doneCount, total: steps.length, pct };
  }, [tenant, integrationsData, aiProvidersMap, costPreset, user?.must_change_password, onOpenPasswordModal]);

  const handleSaveWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!companyName.trim()) {
      showNotice("Informe o Nome da Empresa.", "warning");
      return;
    }
    setWsBusy(true);
    try {
      const effectiveBrand = (brandName || companyName).trim();
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({
          name: companyName.trim(),
          brand_name: effectiveBrand,
          domain: domainUrl.trim(),
          niche: niche.trim(),
          brand_voice: brandTone,
          target_audience: audience.trim(),
          primary_color: primaryColor,
          secondary_color: secondaryColor,
          timezone: timezoneVal,
          lgpd_dpo_email: dpoEmail.trim(),
          data_retention_days: Math.max(30, Math.min(3650, Number(retentionDays) || 365)),
          enabled_modules: { crm: modCrm, seo: modSeo, editorial: modEditorial },
        }),
      });
      await onReload();
      showNotice(`Empresa & Tom de Voz (${brandTone}) salvos com sucesso!`, "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar Empresa & Marca.", "error");
    } finally {
      setWsBusy(false);
    }
  };

  const handleConfirmAssistedSocial = async () => {
    setCardBusy("assisted_social");
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({ onboarding_state: { social_assisted_mode_confirmed: true } }),
      });
      await onReload();
      showNotice("Modo Assistido de Redes Sociais confirmado! Pendência de credenciais resolvida.", "success");
    } catch (err: any) {
      showNotice(err?.message || "Não foi possível confirmar Modo Assistido.", "error");
    } finally {
      setCardBusy("");
    }
  };

  const handleConnectIntegrationCard = async (
    providerKey: string,
    credentials: Record<string, string>,
    emptyWarning: string,
    clearFn?: () => void
  ) => {
    const existing = intgMap[providerKey];
    const hasDraft = Object.values(credentials).some((v) => String(v || "").trim().length > 0);
    if (!hasDraft && !existing?.masked_credentials_preview) {
      showNotice(emptyWarning, "warning");
      return;
    }
    setCardBusy(`intg_${providerKey}`);
    try {
      let res: any;
      if (hasDraft) {
        res = await apiFetch("/api/v1/integrations/connect", {
          method: "POST",
          body: JSON.stringify({ provider_key: providerKey, credentials }),
        });
        clearFn?.();
      } else {
        res = await apiFetch(`/api/v1/integrations/${providerKey}/test`, { method: "POST" });
      }
      const ok = Boolean(res?.connected || res?.status === "CONNECTED");
      const msg = res?.message || (ok ? "Conexão validada!" : "Credencial salva; aguardando validação ao vivo.");
      setCardTestStatus((prev) => ({ ...prev, [providerKey]: { ok, msg } }));
      await onReload();
      showNotice(msg, ok ? "success" : res?.status === "ERROR" ? "error" : "warning");
    } catch (err: any) {
      const msg = err?.message || `Falha ao validar ${providerKey}.`;
      setCardTestStatus((prev) => ({ ...prev, [providerKey]: { ok: false, msg } }));
      showNotice(msg, "error");
    } finally {
      setCardBusy("");
    }
  };

  const handleSaveAndTestAIProvider = async (providerKey: string) => {
    const keyVal = (aiKeyDraft[providerKey] || "").trim();
    const prov = aiProvidersMap[providerKey];
    if (!keyVal && !prov?.has_credential) {
      showNotice(`Cole sua API Key de ${providerKey.toUpperCase()} antes de testar e salvar.`, "warning");
      return;
    }
    setCardBusy(`ai_${providerKey}`);
    try {
      if (keyVal) {
        await apiFetch("/api/v1/ai-engine-hub/credentials", {
          method: "POST",
          body: JSON.stringify({ provider_key: providerKey, api_key: keyVal, is_active: true }),
        });
        setAiKeyDraft((prev) => ({ ...prev, [providerKey]: "" }));
      }
      const res = await apiFetch("/api/v1/ai-engine-hub/test-connection", {
        method: "POST",
        body: JSON.stringify({ provider_key: providerKey }),
      });
      const ok = Boolean(res?.ok);
      const msg = res?.message || (ok ? "Motor de IA validado com sucesso!" : res?.error || "Falha na validação da chave.");
      setCardTestStatus((prev) => ({ ...prev, [providerKey]: { ok, msg } }));
      await onReload();
      showNotice(msg, ok ? "success" : "error");
    } catch (err: any) {
      const msg = err?.message || `Erro ao testar ${providerKey.toUpperCase()}.`;
      setCardTestStatus((prev) => ({ ...prev, [providerKey]: { ok: false, msg } }));
      showNotice(msg, "error");
    } finally {
      setCardBusy("");
    }
  };

  const handleSaveAndTestWebhookCRM = async () => {
    setCardBusy("intg_webhooks");
    try {
      if (webhookUrlDraft.trim()) {
        await apiFetch("/api/v1/tenants/current", {
          method: "PUT",
          body: JSON.stringify({ onboarding_state: { crm_webhook_url: webhookUrlDraft.trim() } }),
        });
      }
      const res = await apiFetch("/api/v1/integrations/free-connectors/test", {
        method: "POST",
        body: JSON.stringify({}),
      });
      const ok = (res?.operational_count || 0) > 0;
      const msg = webhookUrlDraft.trim()
        ? `Webhook CRM salvo e conectores testados (${res?.operational_count || 0}/${res?.total_tested || 5} ativos).`
        : `Conectores CRM nativos verificados (${res?.operational_count || 0}/${res?.total_tested || 5} operacionais).`;
      setCardTestStatus((prev) => ({ ...prev, webhooks_crm: { ok, msg } }));
      await onReload();
      showNotice(msg, ok ? "success" : "warning");
    } catch (err: any) {
      const msg = err?.message || "Erro ao validar Webhook CRM.";
      setCardTestStatus((prev) => ({ ...prev, webhooks_crm: { ok: false, msg } }));
      showNotice(msg, "error");
    } finally {
      setCardBusy("");
    }
  };

  const handleApplyCostPreset = async (presetId: CostPresetId) => {
    setCostPreset(presetId);
    setCardBusy(`preset_${presetId}`);
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({
          cost_preset: presetId,
          onboarding_state: { ai_preset_confirmed: true },
        }),
      });
      await onReload();
      const labels: Record<CostPresetId, string> = {
        ECONOMIC_FREE: "Econômico / Trava Gratuita Ativa",
        BALANCED: "Equilibrado",
        HIGH_PERFORMANCE: "Máxima Performance",
      };
      showNotice(`Perfil de IA alterado para "${labels[presetId]}".`, "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar perfil de IA.", "error");
    } finally {
      setCardBusy("");
    }
  };

  const handleToggleApprovalGate = async () => {
    const nextRequire = !requireHumanApproval;
    setRequireHumanApproval(nextRequire);
    setCardBusy("approval_gate");
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({
          autonomy_default_level: nextRequire ? 2 : 3,
          onboarding_state: { ai_preset_confirmed: true },
        }),
      });
      await onReload();
      showNotice(
        nextRequire
          ? "Aprovação humana exigida antes de enviar propostas ou publicar conteúdos."
          : "Modo autônomo direto ativado dentro dos tetos de segurança.",
        "success"
      );
    } catch (err: any) {
      setRequireHumanApproval(!nextRequire);
      showNotice(err?.message || "Erro ao atualizar regra de aprovação.", "error");
    } finally {
      setCardBusy("");
    }
  };

  const handlePatchAgent = async (agentId: string, body: Record<string, any>, feedbackLabel: string) => {
    setAgentBusyId(agentId);
    try {
      await apiFetch(`/api/v1/agents/${agentId}/config`, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      await onReload();
      showNotice(feedbackLabel, "success");
    } catch (err: any) {
      showNotice(err?.message || "Não foi possível atualizar o agente.", "error");
    } finally {
      setAgentBusyId("");
    }
  };

  const handleOpenAgentLogs = async (agent: any) => {
    setLogsDrawerAgent(agent);
    setAgentLogsLoading(true);
    try {
      const res = await apiFetch(`/api/v1/agents/execution-logs?agent_id=${encodeURIComponent(agent.agent_id)}&limit=25`);
      setAgentLogsList(res?.logs || []);
    } catch {
      setAgentLogsList((auditData?.agent_execution_logs || []).filter((l: any) => l.agent_id === agent.agent_id));
    } finally {
      setAgentLogsLoading(false);
    }
  };

  const handleOpenAdvancedAgent = (agent: any) => {
    const adv = agent.advanced_settings || {};
    setAdvTemp(String(adv.temperature ?? 0.4));
    setAdvTopP(String(adv.top_p ?? 0.9));
    setAdvCronSec(String(adv.cron_interval_seconds ?? 3600));
    setAdvRetries(String(adv.max_retries ?? 2));
    setAdvancedAgent(agent);
  };

  const handleSaveAdvancedAgent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!advancedAgent) return;
    await handlePatchAgent(
      advancedAgent.agent_id,
      {
        temperature: Math.max(0, Math.min(2, Number(advTemp) || 0.4)),
        top_p: Math.max(0, Math.min(1, Number(advTopP) || 0.9)),
        cron_interval_seconds: Math.max(60, Math.min(604800, Number(advCronSec) || 3600)),
        max_retries: Math.max(0, Math.min(10, Number(advRetries) || 2)),
      },
      `Ajustes avançados de ${translateAgentLabel(advancedAgent.agent_id)} salvos!`
    );
    setAdvancedAgent(null);
  };

  const handleInviteUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteName.trim() || !inviteEmail.trim()) {
      showNotice("Informe o nome completo e o e-mail corporativo.", "warning");
      return;
    }
    setSecBusy(true);
    try {
      const res = await apiFetch("/api/v1/team/invite", {
        method: "POST",
        body: JSON.stringify({
          full_name: inviteName.trim(),
          email: inviteEmail.trim(),
          role: inviteRole,
        }),
      });
      setInviteName("");
      setInviteEmail("");
      await loadTeamAndSecurity();
      showNotice(res?.message || "Membro convidado com sucesso!", "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao convidar membro.", "error");
    } finally {
      setSecBusy(false);
    }
  };

  const handleExportAuditCsv = async () => {
    setSecBusy(true);
    try {
      const tok = typeof window !== "undefined" ? localStorage.getItem("ug_token") || "" : "";
      const res = await fetch("/api/v1/audit-logs/export", {
        headers: {
          ...(tok ? { Authorization: `Bearer ${tok}` } : {}),
          ...(tenant?.id ? { "X-Tenant-Id": String(tenant.id) } : {}),
        },
      });
      if (!res.ok) throw new Error("Falha ao exportar auditoria.");
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "auditoria-workspace.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      showNotice("Logs de auditoria exportados em CSV!", "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao exportar auditoria.", "error");
    } finally {
      setSecBusy(false);
    }
  };

  const agentsList: any[] = (Array.isArray(agentsData) ? agentsData : agentsData?.agents || []).map(
    (ag: any) => ({ ...ag, agent_id: ag.agent_id || ag.id })
  );
  const pwdStrength = computePasswordStrength(newPwd);

  const resolveConnBadge = (providerKey: string): { kind: ConnectionCardProps["statusKind"]; label: string } => {
    const c = intgMap[providerKey];
    const st = String(c?.unified_status || c?.status || "").toUpperCase();
    if (st === "CONNECTED") return { kind: "CONNECTED", label: "Conectado" };
    if (st === "AUTHENTICATED") return { kind: "AUTHENTICATED", label: "Salvo (validar ao vivo)" };
    if (cardTestStatus[providerKey]?.ok === false || st === "ERROR") return { kind: "ERROR", label: "Erro" };
    return { kind: "PENDING", label: "Pendente" };
  };

  const socialAssistedDone = Boolean(tenant?.onboarding_state?.social_assisted_mode_confirmed);
  const waConn = intgMap.whatsapp_evolution?.status === "CONNECTED" || intgMap.whatsapp_business?.status === "CONNECTED";

  return (
    <div className="space-y-5 max-w-6xl mx-auto ug-fade-in">
      <PageHeaderShell
        kicker="Gestão • /configuracoes"
        title="Configuração Fácil"
        subtitle="Configure sua empresa, conexões, perfil de IA e equipe em menos de 2 minutos."
        actions={
          onOpenWizard && (
            <button
              type="button"
              onClick={onOpenWizard}
              className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
            >
              <Compass className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Assistente Inicial</span>
            </button>
          )
        }
      />

      {/* BARRA DE PROGRESSO — SETUP RÁPIDO DO WORKSPACE */}
      <section
        id="ug-setup-progress-bar"
        aria-label="Setup Rápido do Workspace"
        className="ug-card rounded-xl p-4 space-y-3 text-xs"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="space-y-0.5">
            <div className="text-sm font-semibold text-[var(--ug-text-primary)]">
              Setup Rápido do Workspace
            </div>
            <div className="text-[var(--ug-text-muted)]">
              <strong className="text-[var(--ug-text-primary)] tabular-nums">
                {setupProgress.doneCount} de {setupProgress.total} passos concluídos
              </strong>
              {setupProgress.doneCount === setupProgress.total
                ? " • Ambiente 100% configurado."
                : " • Conclua os itens pendentes abaixo em 1 clique."}
            </div>
          </div>
          <span
            className={`px-2.5 py-1 rounded-full font-semibold tabular-nums ${
              setupProgress.doneCount === setupProgress.total
                ? "bg-emerald-500/15 text-[var(--ug-success-fg)]"
                : "bg-indigo-500/15 text-[var(--ug-accent-fg)]"
            }`}
          >
            {setupProgress.pct}% concluído
          </span>
        </div>

        <div className="w-full h-2 rounded-full bg-[var(--ug-surface-2)] overflow-hidden" role="progressbar" aria-valuenow={setupProgress.pct} aria-valuemin={0} aria-valuemax={100}>
          <div
            className={`h-full transition-all duration-300 ${
              setupProgress.doneCount === setupProgress.total ? "bg-emerald-500" : "bg-indigo-500"
            }`}
            style={{ width: `${setupProgress.pct}%` }}
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
          {setupProgress.steps.map((st) => (
            <div
              key={st.id}
              className={`px-3 py-2 rounded-lg border flex items-center justify-between gap-2 ${
                st.done
                  ? "bg-emerald-500/5 border-emerald-500/25 text-[var(--ug-text-secondary)]"
                  : "bg-[var(--ug-surface-2)] border-amber-500/35 text-[var(--ug-text-primary)]"
              }`}
            >
              <span className="inline-flex items-center gap-1.5 truncate font-medium">
                {st.done ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-[var(--ug-success-fg)] shrink-0" aria-hidden="true" />
                ) : (
                  <span className="w-2 h-2 rounded-full bg-amber-400 shrink-0" aria-hidden="true" />
                )}
                <span className="truncate">{st.label}</span>
              </span>
              {st.done ? (
                <span className="text-[11px] text-[var(--ug-success-fg)] font-medium shrink-0">OK</span>
              ) : (
                <button
                  type="button"
                  onClick={st.onClick}
                  className="text-[11px] font-semibold text-[var(--ug-accent-fg)] hover:underline whitespace-nowrap shrink-0"
                >
                  {st.cta}
                </button>
              )}
            </div>
          ))}
        </div>
      </section>

      <FilterTabBar
        ariaLabel="Abas da Configuração Fácil"
        activeId={activeTab}
        onChange={(id) => setActiveTab(id as SettingsTabId)}
        tabs={[
          { id: "workspace", label: "Empresa & Marca", icon: <Palette className="w-3.5 h-3.5" aria-hidden="true" /> },
          { id: "connections", label: "Conexões & Redes Sociais", icon: <Link2 className="w-3.5 h-3.5" aria-hidden="true" /> },
          { id: "ai_costs", label: "Inteligência Artificial & Custos", icon: <Cpu className="w-3.5 h-3.5" aria-hidden="true" /> },
          { id: "team_security", label: "Equipe & Segurança", icon: <Users className="w-3.5 h-3.5" aria-hidden="true" /> },
        ]}
      />

      {/* ===================================================================== */}
      {/* ABA 1: EMPRESA & MARCA                                                */}
      {/* ===================================================================== */}
      {activeTab === "workspace" && (
        <div className="space-y-5">
          <SectionCard
            title="Empresa & Tom de Voz da Marca"
            subtitle="Preencha os dados essenciais da sua empresa. O agente de consistência de marca aplica o tom escolhido em todas as peças."
            badge={
              <StatusPill
                status={user?.lgpd_consent !== false ? "EXECUTED" : "PENDING"}
                label={user?.lgpd_consent !== false ? "LGPD Ativo" : "LGPD Pendente"}
              />
            }
          >
            <form onSubmit={handleSaveWorkspace} className="space-y-5 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <label htmlFor="ug-edit-company-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Nome da Empresa *
                  </label>
                  <input
                    id="ug-edit-company-input"
                    value={companyName}
                    onChange={(e) => {
                      setCompanyName(e.target.value);
                      if (!brandName || brandName === companyName) setBrandName(e.target.value);
                    }}
                    className="ug-input"
                    required
                  />
                </div>
                <div>
                  <label htmlFor="ug-edit-domain-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Site Oficial
                  </label>
                  <input
                    id="ug-edit-domain-input"
                    value={domainUrl}
                    onChange={(e) => setDomainUrl(e.target.value)}
                    placeholder="https://suaempresa.com.br"
                    className="ug-input"
                  />
                </div>
                <div>
                  <label htmlFor="ug-edit-niche-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Segmento / Nicho
                  </label>
                  <input
                    id="ug-edit-niche-input"
                    value={niche}
                    onChange={(e) => setNiche(e.target.value)}
                    placeholder="Ex.: Automação B2B, Saúde, Engenharia"
                    className="ug-input"
                  />
                </div>
              </div>

              <div className="space-y-2">
                <div className="font-medium text-[var(--ug-text-secondary)]">
                  Tom de Voz da Marca (aplicado automaticamente pelos agentes de conteúdo e marca)
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {BRAND_TONE_PRESETS.map((tone) => {
                    const selected = brandTone === tone.id;
                    return (
                      <button
                        key={tone.id}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => setBrandTone(tone.id)}
                        className={`p-3.5 rounded-xl border text-left transition space-y-1 ${
                          selected
                            ? "bg-[var(--ug-accent-soft)] border-[var(--ug-accent)] text-[var(--ug-text-primary)]"
                            : "bg-[var(--ug-bg)] border-[var(--ug-border)] hover:border-[var(--ug-border-strong)] text-[var(--ug-text-secondary)]"
                        }`}
                      >
                        <div className="font-semibold text-sm flex items-center justify-between gap-2">
                          <span>{tone.id}</span>
                          {selected && <CheckCircle2 className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />}
                        </div>
                        <p className="text-[11px] text-[var(--ug-text-muted)]">{tone.desc}</p>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[var(--ug-border-subtle)]">
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      const res = await apiFetch("/api/v1/growth-os/actions/decide", {
                        method: "POST",
                        body: JSON.stringify({ action_id: "act-brand-audit", decision: "EXECUTE" }),
                      });
                      await onReload();
                      showNotice(res?.message || "Consistência de marca auditada!", "success");
                    } catch (err: any) {
                      showNotice(err?.message || "Erro ao auditar marca.", "error");
                    }
                  }}
                  className="min-h-[36px] px-3.5 py-2 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] font-medium"
                >
                  Auditar Consistência com &ldquo;{brandTone}&rdquo;
                </button>
                <button
                  type="submit"
                  disabled={wsBusy}
                  className="min-h-[38px] px-5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center gap-1.5 transition"
                >
                  {wsBusy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                  <span>Salvar Empresa &amp; Marca</span>
                </button>
              </div>
            </form>
          </SectionCard>

          <details className="ug-card rounded-xl p-4 space-y-4 text-xs">
            <summary className="cursor-pointer font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
              <Layers className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Modo Avançado (Fuso Horário, LGPD, Módulos &amp; Nova Empresa)</span>
            </summary>
            <div className="space-y-5 pt-4 border-t border-[var(--ug-border-subtle)]">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                <div>
                  <label htmlFor="ug-edit-brand-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Nome Fantasia / Marca
                  </label>
                  <input id="ug-edit-brand-input" value={brandName} onChange={(e) => setBrandName(e.target.value)} className="ug-input" />
                </div>
                <div>
                  <label htmlFor="ug-edit-audience-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Público-Alvo Principal
                  </label>
                  <input id="ug-edit-audience-input" value={audience} onChange={(e) => setAudience(e.target.value)} className="ug-input" />
                </div>
                <div>
                  <label htmlFor="ug-edit-timezone" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Fuso Horário
                  </label>
                  <select id="ug-edit-timezone" value={timezoneVal} onChange={(e) => setTimezoneVal(e.target.value)} className="ug-input">
                    {TIMEZONE_OPTIONS.map((tz) => (
                      <option key={tz.value} value={tz.value}>{tz.label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="ug-lgpd-dpo" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    E-mail Encarregado LGPD (DPO)
                  </label>
                  <input id="ug-lgpd-dpo" type="email" value={dpoEmail} onChange={(e) => setDpoEmail(e.target.value)} className="ug-input" />
                </div>
                <div>
                  <label htmlFor="ug-lgpd-retention" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Retenção LGPD (dias)
                  </label>
                  <input id="ug-lgpd-retention" type="number" min={30} max={3650} value={retentionDays} onChange={(e) => setRetentionDays(e.target.value)} className="ug-input" />
                </div>
                <div className="flex items-center gap-3">
                  <div className="flex-1">
                    <label htmlFor="ug-color-primary" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Cor Primária</label>
                    <input id="ug-color-primary" type="color" value={primaryColor} onChange={(e) => setPrimaryColor(e.target.value)} className="h-9 w-12 rounded border border-[var(--ug-border)] bg-transparent cursor-pointer" />
                  </div>
                  <div className="flex-1">
                    <label htmlFor="ug-color-secondary" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Cor Secundária</label>
                    <input id="ug-color-secondary" type="color" value={secondaryColor} onChange={(e) => setSecondaryColor(e.target.value)} className="h-9 w-12 rounded border border-[var(--ug-border)] bg-transparent cursor-pointer" />
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-4">
                <span className="font-medium text-[var(--ug-text-muted)]">Módulos ativos:</span>
                {[
                  { label: "CRM", checked: modCrm, toggle: () => setModCrm((v) => !v) },
                  { label: "Auditoria SEO", checked: modSeo, toggle: () => setModSeo((v) => !v) },
                  { label: "Produção Editorial", checked: modEditorial, toggle: () => setModEditorial((v) => !v) },
                ].map((m) => (
                  <label key={m.label} className="inline-flex items-center gap-1.5 cursor-pointer text-[var(--ug-text-primary)]">
                    <input type="checkbox" checked={m.checked} onChange={m.toggle} />
                    <span>{m.label}</span>
                  </label>
                ))}
              </div>

              <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-3">
                <div className="font-semibold text-[var(--ug-text-primary)]">Adicionar Nova Empresa (Isolamento Multi-Tenant)</div>
                <div className="flex flex-wrap gap-2.5">
                  <input
                    value={newTenantName}
                    onChange={(e) => setNewTenantName(e.target.value)}
                    placeholder="Ex.: Nova Unidade Comercial Ltda"
                    aria-label="Nome da Nova Empresa"
                    className="flex-1 min-w-[220px] ug-input"
                  />
                  <button
                    type="button"
                    onClick={async () => {
                      if (!newTenantName.trim()) {
                        showNotice("Informe o nome da nova empresa.", "warning");
                        return;
                      }
                      try {
                        await apiFetch("/api/v1/tenants", {
                          method: "POST",
                          body: JSON.stringify({ name: newTenantName.trim(), brand_name: newTenantName.trim() }),
                        });
                        setNewTenantName("");
                        await onReload();
                        showNotice("Nova empresa criada com isolamento completo!", "success");
                      } catch (err: any) {
                        showNotice(err?.message || "Erro ao adicionar empresa.", "error");
                      }
                    }}
                    className="min-h-[38px] px-4 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                  >
                    Adicionar Empresa
                  </button>
                </div>
              </div>

              <PlansAndUsagePanel meData={meData} plansOverview={plansOverview} apiFetch={apiFetch} onReload={onReload} showNotice={showNotice} />
              <BrandIntelligenceCenter apiFetch={apiFetch} onReload={onReload} showNotice={showNotice} />
            </div>
          </details>
        </div>
      )}

      {/* ===================================================================== */}
      {/* ABA 2: CONEXÕES & REDES SOCIAIS (1 CLIQUE)                            */}
      {/* ===================================================================== */}
      {activeTab === "connections" && (
        <div className="space-y-5">
          {/* Opção 1 Clique para Modo Assistido sem token pago */}
          <div className="ug-card rounded-xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs border-indigo-500/25">
            <div className="space-y-0.5 min-w-0">
              <div className="font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Publicação &amp; Redes Sociais em Modo Assistido</span>
                {socialAssistedDone && <StatusPill status="EXECUTED" label="Modo Assistido Ativo" />}
              </div>
              <p className="text-[var(--ug-text-muted)]">
                Não possui token oficial da Meta ou LinkedIn neste momento? Confirme o Modo Assistido para gerar conteúdo e copiar posts em 1 clique sem custo.
              </p>
            </div>
            {!socialAssistedDone && (
              <button
                type="button"
                id="ug-confirm-assisted-social-btn"
                disabled={cardBusy === "assisted_social"}
                onClick={() => void handleConfirmAssistedSocial()}
                className="min-h-[36px] px-4 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white font-semibold whitespace-nowrap transition"
              >
                {cardBusy === "assisted_social" ? "Confirmando..." : "Usar Modo Assistido (1 Clique)"}
              </button>
            )}
          </div>

          <div id="ug-social-connections-grid" className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
            {/* 1. Google / SEO */}
            {(() => {
              const b = resolveConnBadge("google_search_console");
              return (
                <EasyConnectionCard
                  id="ug-conn-gsc"
                  groupLabel="Google / SEO"
                  title="Google Search Console"
                  whereToGet="Onde pegar: Google Cloud Console → API Search Console → OAuth 2.0 Token."
                  statusKind={b.kind}
                  statusText={b.label}
                  secondaryFieldLabel="Site verificado"
                  secondaryValue={gscSiteUrl}
                  onSecondaryChange={setGscSiteUrl}
                  secondaryPlaceholder="https://seusite.com.br"
                  secondaryIsUrl
                  primaryFieldLabel="Token OAuth Google"
                  primaryValue={gscToken}
                  onPrimaryChange={setGscToken}
                  primaryPlaceholder={intgMap.google_search_console?.masked_credentials_preview || "ya29... (cole o token OAuth)"}
                  busy={cardBusy === "intg_google_search_console"}
                  highlighted={focusProvider === "google_search_console"}
                  testFeedback={cardTestStatus.google_search_console || null}
                  onTestAndSave={() =>
                    void handleConnectIntegrationCard(
                      "google_search_console",
                      { site_url: gscSiteUrl.trim() || domainUrl.trim(), oauth_access_token: gscToken.trim() },
                      "Cole seu Token OAuth do Google Search Console.",
                      () => setGscToken("")
                    )
                  }
                />
              );
            })()}

            {/* 2. Instagram Graph API */}
            {(() => {
              const b = resolveConnBadge("instagram");
              return (
                <EasyConnectionCard
                  id="ug-conn-instagram"
                  groupLabel="Instagram / Redes Sociais"
                  title="Instagram Business"
                  whereToGet="Onde pegar: Meta for Developers → App Business → Token da Página + ID da conta IG."
                  statusKind={b.kind}
                  statusText={b.label}
                  secondaryFieldLabel="ID da conta Instagram (IG User ID)"
                  secondaryValue={igAccountId}
                  onSecondaryChange={setIgAccountId}
                  secondaryPlaceholder="Ex.: 17841400000000000"
                  primaryFieldLabel="Token da Página / Graph API"
                  primaryValue={igToken}
                  onPrimaryChange={setIgToken}
                  primaryPlaceholder={intgMap.instagram?.masked_credentials_preview || "EAA... (Access Token Meta)"}
                  busy={cardBusy === "intg_instagram"}
                  highlighted={focusProvider === "instagram"}
                  testFeedback={cardTestStatus.instagram || null}
                  onTestAndSave={() =>
                    void handleConnectIntegrationCard(
                      "instagram",
                      { ig_user_id: igAccountId.trim(), page_access_token: igToken.trim() },
                      "Informe o ID Instagram e cole o Access Token Meta.",
                      () => setIgToken("")
                    )
                  }
                />
              );
            })()}

            {/* 3. LinkedIn Corporativo */}
            {(() => {
              const b = resolveConnBadge("linkedin");
              return (
                <EasyConnectionCard
                  id="ug-conn-linkedin"
                  groupLabel="LinkedIn / B2B"
                  title="LinkedIn Share API"
                  whereToGet="Onde pegar: LinkedIn Developers → Auth → Token OAuth2 + URN da empresa/perfil."
                  statusKind={b.kind}
                  statusText={b.label}
                  secondaryFieldLabel="URN da Página ou Perfil"
                  secondaryValue={liUrn}
                  onSecondaryChange={setLiUrn}
                  secondaryPlaceholder="urn:li:organization:123456"
                  primaryFieldLabel="Access Token LinkedIn"
                  primaryValue={liToken}
                  onPrimaryChange={setLiToken}
                  primaryPlaceholder={intgMap.linkedin?.masked_credentials_preview || "AQV... (Bearer Token)"}
                  busy={cardBusy === "intg_linkedin"}
                  highlighted={focusProvider === "linkedin"}
                  testFeedback={cardTestStatus.linkedin || null}
                  onTestAndSave={() =>
                    void handleConnectIntegrationCard(
                      "linkedin",
                      { organization_urn_or_person_urn: liUrn.trim(), oauth_access_token: liToken.trim() },
                      "Informe a URN e cole o Access Token do LinkedIn.",
                      () => setLiToken("")
                    )
                  }
                />
              );
            })()}

            {/* 4. WhatsApp / CRM */}
            <div className="ug-card rounded-xl p-4 flex flex-col justify-between gap-3">
              <div className="space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-[11px] font-medium text-[var(--ug-accent-fg)]">WhatsApp / CRM</div>
                    <h3 className="text-sm font-semibold text-[var(--ug-text-primary)]">WhatsApp &amp; Webhook CRM</h3>
                  </div>
                  <StatusPill
                    status={waConn || webhookUrlDraft ? "EXECUTED" : "PENDING"}
                    label={waConn || webhookUrlDraft ? "Conectado" : "Pronto p/ QR Code"}
                  />
                </div>
                <p className="text-[11px] text-[var(--ug-text-muted)] leading-snug">
                  Onde pegar: Abra a Central WhatsApp para ler o QR Code no celular, ou cole sua URL de Webhook CRM.
                </p>
                <div>
                  <label htmlFor="ug-conn-webhook-input" className="block text-[11px] font-medium text-[var(--ug-text-secondary)] mb-1">
                    URL de Webhook CRM (opcional)
                  </label>
                  <input
                    id="ug-conn-webhook-input"
                    type="url"
                    value={webhookUrlDraft}
                    onChange={(e) => setWebhookUrlDraft(e.target.value)}
                    placeholder="https://seu-crm.com/webhook"
                    className="ug-input"
                  />
                </div>
                {cardTestStatus.webhooks_crm && (
                  <div className={`text-[11px] ${cardTestStatus.webhooks_crm.ok ? "text-[var(--ug-success-fg)]" : "text-[var(--ug-warning-fg)]"}`}>
                    {cardTestStatus.webhooks_crm.msg}
                  </div>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <button
                  type="button"
                  disabled={cardBusy === "intg_webhooks"}
                  onClick={() => void handleSaveAndTestWebhookCRM()}
                  className="flex-1 min-h-[36px] px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold"
                >
                  {cardBusy === "intg_webhooks" ? "Validando..." : "Testar e Salvar"}
                </button>
                <button
                  type="button"
                  onClick={() => onNavigate("whatsapp")}
                  className="min-h-[36px] px-3 py-1.5 rounded-lg border border-emerald-500/35 bg-emerald-500/10 text-[var(--ug-success-fg)] hover:bg-emerald-500/20 font-semibold inline-flex items-center gap-1"
                >
                  <MessageSquare className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Abrir WhatsApp</span>
                </button>
              </div>
            </div>

            {/* 5 & 6. Provedores de IA (Gemini, Groq, OpenAI) */}
            {[
              {
                key: "gemini",
                title: "Google Gemini",
                where: "Onde pegar: Google AI Studio (aistudio.google.com) → Get API Key (cota gratuita).",
                placeholder: "AIza... (API Key Gemini)",
              },
              {
                key: "groq",
                title: "Groq Cloud",
                where: "Onde pegar: Groq Console (console.groq.com/keys) → Create API Key (cota gratuita).",
                placeholder: "gsk_... (API Key Groq)",
              },
              {
                key: "openai",
                title: "OpenAI (Opcional)",
                where: "Onde pegar: OpenAI Platform (platform.openai.com/api-keys) → Create new secret key.",
                placeholder: "sk-... (API Key OpenAI)",
              },
            ].map((ai) => {
              const p = aiProvidersMap[ai.key];
              const isConnected = p?.status === "CONNECTED";
              const isSavedOnly = Boolean(p?.has_credential) && !isConnected;
              const errMsg = cardTestStatus[ai.key]?.ok === false;
              const statusKind: ConnectionCardProps["statusKind"] = errMsg
                ? "ERROR"
                : isConnected
                  ? "CONNECTED"
                  : isSavedOnly
                    ? "AUTHENTICATED"
                    : "PENDING";
              const statusText = errMsg ? "Erro" : isConnected ? "Conectado" : isSavedOnly ? "Chave Salva" : "Pendente";

              return (
                <EasyConnectionCard
                  key={ai.key}
                  id={`ug-conn-ai-${ai.key}`}
                  groupLabel="Provedor de IA"
                  title={ai.title}
                  whereToGet={ai.where}
                  statusKind={statusKind}
                  statusText={statusText}
                  primaryFieldLabel="Chave da API"
                  primaryValue={aiKeyDraft[ai.key] || ""}
                  onPrimaryChange={(v) => setAiKeyDraft((prev) => ({ ...prev, [ai.key]: v }))}
                  primaryPlaceholder={p?.masked_credential ? `Atual: ${p.masked_credential}` : ai.placeholder}
                  busy={cardBusy === `ai_${ai.key}`}
                  testFeedback={cardTestStatus[ai.key] || null}
                  onTestAndSave={() => void handleSaveAndTestAIProvider(ai.key)}
                />
              );
            })}
          </div>

          <details className="ug-card rounded-xl p-4 text-xs space-y-3">
            <summary className="cursor-pointer font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Modo Avançado (Catálogo Completo de {(integrationsData || []).length} Integrações &amp; Estúdios IA)</span>
            </summary>
            <div className="pt-3 border-t border-[var(--ug-border-subtle)] flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={() => onNavigate("integrations")}
                className="px-3.5 py-2 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
              >
                Abrir Catálogo Completo de Integrações →
              </button>
              <button
                type="button"
                onClick={() => onNavigate("ai_engines")}
                className="px-3.5 py-2 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
              >
                Abrir Central Avançada de Motores IA →
              </button>
            </div>
          </details>
        </div>
      )}

      {/* ===================================================================== */}
      {/* ABA 3: INTELIGÊNCIA ARTIFICIAL & CUSTOS (ZERO TERMOS TÉCNICOS)        */}
      {/* ===================================================================== */}
      {activeTab === "ai_costs" && (
        <div className="space-y-5">
          <SectionCard
            title="Perfil de Custos & Governança Simples"
            subtitle="Escolha como os assistentes operam no seu dia a dia sem precisar ajustar modelos ou parâmetros técnicos."
            badge={
              <StatusPill
                status={costPreset === "HIGH_PERFORMANCE" ? "PENDING" : "EXECUTED"}
                label={
                  costPreset === "HIGH_PERFORMANCE"
                    ? "Máxima Performance"
                    : costPreset === "BALANCED"
                      ? "Equilibrado"
                      : "Trava Gratuita Ativa"
                }
              />
            }
          >
            <div className="space-y-5 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {[
                  {
                    id: "ECONOMIC_FREE" as CostPresetId,
                    title: "Econômico / Trava Gratuita Ativa",
                    desc: "Prioriza cotas 100% gratuitas e impede cobranças sem sua autorização.",
                  },
                  {
                    id: "BALANCED" as CostPresetId,
                    title: "Equilibrado",
                    desc: "Combina velocidade e qualidade alternando entre motores gratuitos disponíveis.",
                  },
                  {
                    id: "HIGH_PERFORMANCE" as CostPresetId,
                    title: "Máxima Performance",
                    desc: "Libera modelos avançados quando você conectar uma chave própria na aba Conexões.",
                  },
                ].map((pr) => {
                  const active = costPreset === pr.id;
                  return (
                    <button
                      key={pr.id}
                      type="button"
                      disabled={cardBusy === `preset_${pr.id}`}
                      onClick={() => void handleApplyCostPreset(pr.id)}
                      className={`p-4 rounded-xl border text-left transition space-y-1.5 ${
                        active
                          ? "bg-[var(--ug-accent-soft)] border-[var(--ug-accent)] text-[var(--ug-text-primary)]"
                          : "bg-[var(--ug-bg)] border-[var(--ug-border)] hover:border-[var(--ug-border-strong)] text-[var(--ug-text-secondary)]"
                      }`}
                    >
                      <div className="font-semibold text-sm flex items-center justify-between gap-2">
                        <span>{pr.title}</span>
                        {active && <CheckCircle2 className="w-4 h-4 text-[var(--ug-accent-fg)] shrink-0" aria-hidden="true" />}
                      </div>
                      <p className="text-[var(--ug-text-muted)] leading-snug">{pr.desc}</p>
                    </button>
                  );
                })}
              </div>

              <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] flex items-center justify-between gap-4">
                <div className="space-y-0.5">
                  <div className="text-sm font-semibold text-[var(--ug-text-primary)]">
                    Exigir minha aprovação antes de enviar propostas ou publicar conteúdos
                  </div>
                  <p className="text-[var(--ug-text-muted)]">
                    Quando ativado, nada sai para clientes ou redes sociais sem seu clique em &ldquo;Aprovar&rdquo;.
                  </p>
                </div>
                <button
                  id="ug-approval-switch"
                  type="button"
                  role="switch"
                  aria-checked={requireHumanApproval}
                  aria-label="Exigir minha aprovação antes de enviar propostas ou publicar conteúdos"
                  disabled={cardBusy === "approval_gate"}
                  onClick={() => void handleToggleApprovalGate()}
                  className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors ${
                    requireHumanApproval ? "bg-emerald-600" : "bg-[var(--ug-surface-hover)]"
                  }`}
                >
                  <span
                    className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow transition ${
                      requireHumanApproval ? "translate-x-5" : "translate-x-0"
                    }`}
                  />
                </button>
              </div>
            </div>
          </SectionCard>

          <details id="ug-ai-advanced-accordion" className="ug-card rounded-xl p-4 space-y-4 text-xs">
            <summary className="cursor-pointer font-semibold text-sm text-[var(--ug-text-primary)] flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-2">
                <Sliders className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Modo Avançado (12 Agentes, Temperatura, Tokens e Cron)</span>
              </span>
              <span className="text-xs font-normal text-[var(--ug-text-muted)]">{agentsList.length || 12} especialistas</span>
            </summary>

            <div className="space-y-4 pt-3 border-t border-[var(--ug-border-subtle)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[var(--ug-text-muted)]">
                  Controle individual de autonomia, temperatura de geração e intervalos de rotina Python.
                </span>
                <button
                  type="button"
                  onClick={() => onNavigate("automations")}
                  className="px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
                >
                  Ver Rotinas 24/7 →
                </button>
              </div>

              {!agentsData ? (
                <SkeletonTable rows={4} cols={3} />
              ) : (
                <div className="divide-y divide-[var(--ug-border-subtle)]">
                  {agentsList.map((ag: any) => {
                    const enabled = ag.enabled !== false && ag.autonomy_mode !== "PAUSED";
                    const mode: "AUTO" | "APPROVAL" | "PAUSED" =
                      ag.autonomy_mode === "AUTO" || ag.autonomy_mode === "PAUSED"
                        ? ag.autonomy_mode
                        : ag.effective_autonomy_level >= 3
                          ? "AUTO"
                          : "APPROVAL";
                    const busyThis = agentBusyId === ag.agent_id;
                    return (
                      <div key={ag.agent_id} className="py-3 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                        <div className="flex items-start gap-3 min-w-0">
                          <button
                            type="button"
                            role="switch"
                            aria-checked={enabled}
                            disabled={busyThis}
                            aria-label={`${enabled ? "Desativar" : "Ativar"} agente ${translateAgentLabel(ag.agent_id)}`}
                            onClick={() =>
                              handlePatchAgent(
                                ag.agent_id,
                                { enabled: !enabled, autonomy_mode: !enabled ? "APPROVAL" : "PAUSED" },
                                `${translateAgentLabel(ag.agent_id)} ${!enabled ? "ativado" : "pausado"}!`
                              )
                            }
                            className={`mt-0.5 relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors ${
                              enabled ? "bg-emerald-600" : "bg-[var(--ug-surface-hover)]"
                            }`}
                          >
                            <span className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition ${enabled ? "translate-x-4" : "translate-x-0"}`} />
                          </button>
                          <div className="min-w-0">
                            <div className="font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
                              <span>{translateAgentLabel(ag.agent_id)}</span>
                              <span className="text-[11px] font-normal text-[var(--ug-text-muted)] tabular-nums">{ag.executions_count || 0} execuções</span>
                            </div>
                            <p className="text-[var(--ug-text-muted)] line-clamp-1">{ag.role || ag.description}</p>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2 shrink-0">
                          <div className="inline-flex rounded-lg border border-[var(--ug-border)] bg-[var(--ug-bg)] p-0.5">
                            {[
                              { id: "AUTO", label: "Automático" },
                              { id: "APPROVAL", label: "Aprovação" },
                              { id: "PAUSED", label: "Pausado" },
                            ].map((opt) => (
                              <button
                                key={opt.id}
                                type="button"
                                disabled={busyThis}
                                onClick={() =>
                                  handlePatchAgent(
                                    ag.agent_id,
                                    { autonomy_mode: opt.id, enabled: opt.id !== "PAUSED" },
                                    `${translateAgentLabel(ag.agent_id)} em "${opt.label}".`
                                  )
                                }
                                className={`min-h-[28px] px-2.5 py-1 rounded-md text-[11px] font-medium transition ${
                                  mode === opt.id ? "bg-indigo-600 text-white" : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                                }`}
                              >
                                {opt.label}
                              </button>
                            ))}
                          </div>
                          <button
                            type="button"
                            onClick={() => void handleOpenAgentLogs(ag)}
                            className="min-h-[30px] px-2.5 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] inline-flex items-center gap-1"
                          >
                            <History className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>Logs</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleOpenAdvancedAgent(ag)}
                            className="min-h-[30px] px-2.5 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] inline-flex items-center gap-1"
                          >
                            <Sliders className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>Parâmetros</span>
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </details>
        </div>
      )}

      {/* ===================================================================== */}
      {/* ABA 4: EQUIPE & SEGURANÇA                                             */}
      {/* ===================================================================== */}
      {activeTab === "team_security" && (
        <div className="space-y-5">
          {/* Troca Rápida de Senha */}
          <SectionCard
            title="Troca Rápida de Senha & Sessões"
            subtitle={`Atualizar a senha revoga sessões antigas em outros dispositivos (Sessão atual v${user?.token_version ?? 1}).`}
            action={
              <button
                type="button"
                disabled={secBusy}
                onClick={async () => {
                  setSecBusy(true);
                  try {
                    const res = await apiFetch("/api/v1/auth/logout-all", { method: "POST" });
                    if (res?.new_access_token && typeof window !== "undefined") {
                      localStorage.setItem("ug_token", res.new_access_token);
                      window.dispatchEvent(new CustomEvent("ug:token-updated", { detail: res.new_access_token }));
                    }
                    await onReload();
                    await loadTeamAndSecurity();
                    showNotice(res?.message || "Outras sessões encerradas!", "success");
                  } catch (err: any) {
                    showNotice(err?.message || "Erro ao encerrar sessões.", "error");
                  } finally {
                    setSecBusy(false);
                  }
                }}
                className="min-h-[34px] px-3 py-1.5 rounded-lg border border-red-500/35 text-[var(--ug-danger-fg)] hover:bg-red-500/10 text-xs font-medium inline-flex items-center gap-1.5"
              >
                <KeyRound className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Encerrar Outras Sessões</span>
              </button>
            }
          >
            <div className="space-y-3 text-xs">
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (newPwd.length < 10) {
                    showNotice("A nova senha deve ter no mínimo 10 caracteres.", "warning");
                    return;
                  }
                  if (newPwd !== confPwd) {
                    showNotice("A confirmação da nova senha não confere.", "warning");
                    return;
                  }
                  setSecBusy(true);
                  try {
                    const res = await apiFetch("/api/v1/auth/change-password", {
                      method: "POST",
                      body: JSON.stringify({ current_password: curPwd, new_password: newPwd }),
                    });
                    if (res?.new_access_token && typeof window !== "undefined") {
                      localStorage.setItem("ug_token", res.new_access_token);
                      window.dispatchEvent(new CustomEvent("ug:token-updated", { detail: res.new_access_token }));
                    }
                    setCurPwd("");
                    setNewPwd("");
                    setConfPwd("");
                    await onReload();
                    await loadTeamAndSecurity();
                    showNotice("Senha atualizada e pendência de segurança resolvida!", "success");
                  } catch (err: any) {
                    showNotice(err?.message || "Não foi possível atualizar a senha.", "error");
                  } finally {
                    setSecBusy(false);
                  }
                }}
                className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end"
              >
                <div>
                  <label htmlFor="ug-sec-cur-pwd" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Senha Atual</label>
                  <input id="ug-sec-cur-pwd" type={showPwdFields ? "text" : "password"} autoComplete="current-password" required value={curPwd} onChange={(e) => setCurPwd(e.target.value)} className="ug-input" />
                </div>
                <div>
                  <label htmlFor="ug-sec-new-pwd" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Nova Senha (mín. 10)</label>
                  <div className="relative">
                    <input id="ug-sec-new-pwd" type={showPwdFields ? "text" : "password"} autoComplete="new-password" required value={newPwd} onChange={(e) => setNewPwd(e.target.value)} className="ug-input pr-9" />
                    <button
                      type="button"
                      onClick={() => setShowPwdFields((v) => !v)}
                      aria-label={showPwdFields ? "Ocultar senhas" : "Mostrar senhas"}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--ug-text-muted)]"
                    >
                      {showPwdFields ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                    </button>
                  </div>
                </div>
                <div>
                  <label htmlFor="ug-sec-conf-pwd" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Confirmar Nova Senha</label>
                  <input id="ug-sec-conf-pwd" type={showPwdFields ? "text" : "password"} autoComplete="new-password" required value={confPwd} onChange={(e) => setConfPwd(e.target.value)} className="ug-input" />
                </div>
                <button type="submit" disabled={secBusy} className="min-h-[38px] px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold">
                  {secBusy ? "Salvando..." : "Atualizar Senha"}
                </button>
              </form>

              {newPwd.length > 0 && (
                <div className="flex items-center gap-3 text-[11px]">
                  <div className="w-32 h-1.5 rounded-full bg-[var(--ug-surface-2)] overflow-hidden">
                    <div className={`h-full transition-all ${pwdStrength.color}`} style={{ width: `${Math.round((pwdStrength.score / 5) * 100)}%` }} />
                  </div>
                  <span className="text-[var(--ug-text-muted)]">
                    Força: <strong className="text-[var(--ug-text-primary)]">{pwdStrength.label}</strong>
                  </span>
                </div>
              )}
            </div>
          </SectionCard>

          {/* Equipe & Convites com 3 Papéis Simples (Proprietário, Operador, Visualizador) */}
          <SectionCard
            title="Equipe da Empresa"
            subtitle="Convide membros por e-mail escolhendo entre Proprietário, Operador ou Visualizador."
          >
            {teamForbidden ? (
              <EmptyState
                icon={<Lock className="w-5 h-5" />}
                title="Gerenciamento de equipe restrito a Administradores"
                description="Solicite ao proprietário do workspace para convidar membros."
              />
            ) : (
              <div className="space-y-4 text-xs">
                <form onSubmit={handleInviteUser} className="grid grid-cols-1 md:grid-cols-12 gap-2.5 items-end p-3.5 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)]">
                  <div className="md:col-span-4">
                    <label htmlFor="ug-invite-name" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Nome Completo *</label>
                    <input id="ug-invite-name" required value={inviteName} onChange={(e) => setInviteName(e.target.value)} placeholder="Ex.: Mariana Silva" className="ug-input" />
                  </div>
                  <div className="md:col-span-4">
                    <label htmlFor="ug-invite-email" className="block font-medium text-[var(--ug-text-secondary)] mb-1">E-mail Corporativo *</label>
                    <input id="ug-invite-email" type="email" required value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} placeholder="mariana@empresa.com.br" className="ug-input" />
                  </div>
                  <div className="md:col-span-2">
                    <label htmlFor="ug-invite-role" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Papel</label>
                    <select id="ug-invite-role" value={inviteRole} onChange={(e) => setInviteRole(e.target.value as any)} className="ug-input">
                      <option value="owner">Proprietário</option>
                      <option value="manager">Operador</option>
                      <option value="viewer">Visualizador</option>
                    </select>
                  </div>
                  <div className="md:col-span-2">
                    <button type="submit" disabled={secBusy} className="w-full min-h-[38px] px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center justify-center gap-1.5">
                      <UserPlus className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Convidar</span>
                    </button>
                  </div>
                </form>

                {teamLoading ? (
                  <SkeletonTable rows={3} cols={4} />
                ) : teamMembers.length === 0 ? (
                  <EmptyState icon={<Users className="w-5 h-5" />} title="Nenhum colaborador cadastrado" description="Use o formulário acima para convidar sua equipe." />
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="border-b border-[var(--ug-border)] text-[var(--ug-text-muted)]">
                          <th className="py-2 pr-3 font-medium">Usuário</th>
                          <th className="py-2 px-3 font-medium">Papel</th>
                          <th className="py-2 px-3 font-medium">Último acesso</th>
                          <th className="py-2 pl-3 text-right font-medium">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--ug-border-subtle)]">
                        {teamMembers.map((m: any) => (
                          <tr key={m.id}>
                            <td className="py-2.5 pr-3">
                              <div className="font-semibold text-[var(--ug-text-primary)]">{m.full_name}</div>
                              <div className="text-[var(--ug-text-muted)]">{m.email}</div>
                            </td>
                            <td className="py-2.5 px-3">
                              {m.role === "owner" ? (
                                <span className="font-medium text-[var(--ug-accent-fg)]">Proprietário</span>
                              ) : (
                                <select
                                  aria-label={`Papel de ${m.full_name}`}
                                  value={m.role === "viewer" ? "viewer" : "manager"}
                                  onChange={async (e) => {
                                    const nextRole = e.target.value;
                                    try {
                                      await apiFetch(`/api/v1/team/users/${m.id}`, {
                                        method: "PATCH",
                                        body: JSON.stringify({ role: nextRole }),
                                      });
                                      await loadTeamAndSecurity();
                                      showNotice(`Papel de ${m.full_name} atualizado para ${ROLE_LABELS[nextRole] || nextRole}.`, "success");
                                    } catch (err: any) {
                                      showNotice(err?.message || "Erro ao alterar papel.", "error");
                                    }
                                  }}
                                  className="min-h-[32px] px-2 py-1 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
                                >
                                  <option value="owner">Proprietário</option>
                                  <option value="manager">Operador</option>
                                  <option value="viewer">Visualizador</option>
                                </select>
                              )}
                            </td>
                            <td className="py-2.5 px-3 text-[var(--ug-text-muted)]">
                              {m.last_login_at ? formatDateBR(m.last_login_at, true) : "Aguardando primeiro acesso"}
                            </td>
                            <td className="py-2.5 pl-3 text-right">
                              {m.role === "owner" ? (
                                <StatusPill status="EXECUTED" label="Ativo" />
                              ) : (
                                <button
                                  type="button"
                                  onClick={async () => {
                                    try {
                                      await apiFetch(`/api/v1/team/users/${m.id}`, {
                                        method: "PATCH",
                                        body: JSON.stringify({ is_active: !m.is_active }),
                                      });
                                      await loadTeamAndSecurity();
                                      showNotice(`${m.full_name} ${!m.is_active ? "reativado" : "desativado"}.`, "success");
                                    } catch (err: any) {
                                      showNotice(err?.message || "Erro ao atualizar status.", "error");
                                    }
                                  }}
                                >
                                  <StatusPill status={m.is_active ? "EXECUTED" : "BLOCKED"} label={m.is_active ? "Ativo" : "Inativo"} />
                                </button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </SectionCard>

          {/* Logs de Auditoria & Segurança Multi-Tenant */}
          <SectionCard
            title="Logs de Auditoria do Workspace"
            subtitle="Histórico isolado de alterações, conexões, convites e segurança da empresa."
            action={
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleExportAuditCsv}
                  disabled={secBusy}
                  className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
                >
                  <Download className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                  <span>Exportar CSV</span>
                </button>
                <button
                  type="button"
                  onClick={() => onNavigate("audit")}
                  className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)]"
                >
                  Auditoria Completa →
                </button>
              </div>
            }
          >
            <div className="space-y-3 text-xs">
              {securityAuditData && (
                <div className="flex flex-wrap gap-3 text-[var(--ug-text-secondary)] p-2.5 rounded-lg bg-[var(--ug-surface-2)]">
                  <span>Controles verificados: <strong>{securityAuditData.security_score ?? 100}%</strong></span>
                  <span>Isolamento: <strong>Multi-Tenant Estrito</strong></span>
                  <span>Criptografia: <strong>AES-128 Fernet + bcrypt</strong></span>
                </div>
              )}

              {((auditData?.audit_logs || []).length === 0 && recentSessions.length === 0) ? (
                <EmptyState icon={<ShieldAlert className="w-5 h-5" />} title="Nenhum log de auditoria recente" description="Ações administrativas e logins aparecem aqui automaticamente." />
              ) : (
                <div className="divide-y divide-[var(--ug-border-subtle)] max-h-[280px] overflow-y-auto">
                  {(auditData?.audit_logs || recentSessions).slice(0, 12).map((ev: any) => (
                    <div key={ev.id} className="py-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <span className="text-[var(--ug-text-secondary)]">
                        <strong className="text-[var(--ug-text-primary)]">{ev.actor}</strong> • {translateEnumLabel(ev.action)}
                      </span>
                      <span className="text-[var(--ug-text-muted)] tabular-nums">
                        {ev.ip_address ? `IP ${ev.ip_address} • ` : ""}{formatDateBR(ev.created_at, true)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </SectionCard>
        </div>
      )}

      {/* Drawer de Logs por Agente */}
      <Drawer
        open={Boolean(logsDrawerAgent)}
        onClose={() => setLogsDrawerAgent(null)}
        title={logsDrawerAgent ? `Logs — ${translateAgentLabel(logsDrawerAgent.agent_id)}` : "Logs do Agente"}
        subtitle="Histórico auditável de execuções deste especialista"
      >
        {agentLogsLoading ? (
          <SkeletonTable rows={4} cols={3} />
        ) : agentLogsList.length === 0 ? (
          <EmptyState
            icon={<Activity className="w-5 h-5" />}
            title="Nenhuma execução registrada para este agente"
            description="Execute o especialista agora para registrar o primeiro log."
            actionLabel="Executar Agente Agora"
            onAction={async () => {
              if (!logsDrawerAgent) return;
              try {
                await apiFetch(`/api/v1/agents/${logsDrawerAgent.agent_id}/execute`, {
                  method: "POST",
                  body: JSON.stringify({ task_name: "execute_primary_mission" }),
                });
                await handleOpenAgentLogs(logsDrawerAgent);
                await onReload();
                showNotice("Execução concluída!", "success");
              } catch (err: any) {
                showNotice(err?.message || "Erro ao executar agente.", "error");
              }
            }}
          />
        ) : (
          <div className="divide-y divide-[var(--ug-border-subtle)] text-xs">
            {agentLogsList.map((lg: any) => (
              <div key={lg.id} className="py-3 space-y-1">
                <div className="flex items-center justify-between font-semibold text-[var(--ug-accent-fg)]">
                  <span>{lg.task_name}</span>
                  <span className="tabular-nums">{lg.duration_ms}ms • {translateEnumLabel(lg.status)}</span>
                </div>
                <div className="text-[var(--ug-text-muted)]">
                  Execução: {lg.workflow_run_id} • {formatDateBR(lg.created_at, true)}
                </div>
              </div>
            ))}
          </div>
        )}
      </Drawer>

      {/* Modal Ajustes Avançados do Agente */}
      <ModalShell
        open={Boolean(advancedAgent)}
        onClose={() => setAdvancedAgent(null)}
        title={advancedAgent ? `Ajustes Avançados — ${translateAgentLabel(advancedAgent.agent_id)}` : "Ajustes Avançados"}
        subtitle="Parâmetros técnicos de geração e frequência do agendador Python"
        icon={<Bot className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />}
        maxWidthClass="max-w-md"
      >
        <form onSubmit={handleSaveAdvancedAgent} className="space-y-4 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="ug-adv-temp" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Temperatura (0.0 – 2.0)</label>
              <input id="ug-adv-temp" type="number" step="0.1" min={0} max={2} value={advTemp} onChange={(e) => setAdvTemp(e.target.value)} className="ug-input" />
            </div>
            <div>
              <label htmlFor="ug-adv-topp" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Top-P (0.0 – 1.0)</label>
              <input id="ug-adv-topp" type="number" step="0.05" min={0} max={1} value={advTopP} onChange={(e) => setAdvTopP(e.target.value)} className="ug-input" />
            </div>
            <div>
              <label htmlFor="ug-adv-cron" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Intervalo Cron (seg)</label>
              <input id="ug-adv-cron" type="number" min={60} max={604800} value={advCronSec} onChange={(e) => setAdvCronSec(e.target.value)} className="ug-input" />
            </div>
            <div>
              <label htmlFor="ug-adv-retries" className="block font-medium text-[var(--ug-text-secondary)] mb-1">Máx. Retentativas</label>
              <input id="ug-adv-retries" type="number" min={0} max={10} value={advRetries} onChange={(e) => setAdvRetries(e.target.value)} className="ug-input" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAdvancedAgent(null)} className="px-3.5 py-2 rounded-lg border border-[var(--ug-border)] text-[var(--ug-text-secondary)]">
              Cancelar
            </button>
            <button type="submit" disabled={Boolean(agentBusyId)} className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">
              Salvar Parâmetros
            </button>
          </div>
        </form>
      </ModalShell>
    </div>
  );
}
