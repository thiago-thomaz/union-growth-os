"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Bot,
  CheckCircle2,
  Compass,
  Cpu,
  Download,
  Eye,
  EyeOff,
  History,
  KeyRound,
  Layers,
  Loader2,
  Lock,
  Palette,
  RefreshCw,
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

type SettingsTabId = "workspace" | "ai_integrations" | "agents" | "team_security";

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
  admin: "Administrador",
  manager: "Operador",
  analyst: "Analista",
  viewer: "Leitura",
};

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
  showNotice: (msg: string, tone?: ToastTone) => void;
}) {
  const tenant = meData?.active_tenant || {};
  const user = meData?.user || {};

  const [activeTab, setActiveTab] = useState<SettingsTabId>("workspace");

  // ABA 1 — Workspace & Empresa
  const [companyName, setCompanyName] = useState(tenant.name || "");
  const [brandName, setBrandName] = useState(tenant.brand_name || "");
  const [domainUrl, setDomainUrl] = useState(tenant.domain || "");
  const [niche, setNiche] = useState(tenant.niche || "");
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

  // ABA 2 — Motores de IA & Integrações
  const [costPreset, setCostPreset] = useState<CostPresetId>(
    (aiEnginesConfig?.configuration?.cost_preset as CostPresetId) ||
      (tenant.cost_preset as CostPresetId) ||
      "ECONOMIC_FREE"
  );
  const [aiKeyDraft, setAiKeyDraft] = useState<Record<string, string>>({});
  const [aiKeyVisible, setAiKeyVisible] = useState<Record<string, boolean>>({});
  const [gscSiteUrl, setGscSiteUrl] = useState(tenant.domain || "");
  const [gscToken, setGscToken] = useState("");
  const [webhookUrlDraft, setWebhookUrlDraft] = useState(tenant.onboarding_state?.crm_webhook_url || "");
  const [cardBusy, setCardBusy] = useState<string>("");
  const [cardTestStatus, setCardTestStatus] = useState<Record<string, { ok: boolean; msg: string }>>({});

  // ABA 3 — Agentes & Automações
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
  const [inviteRole, setInviteRole] = useState<"admin" | "manager" | "viewer">("manager");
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
    setAudience(tenant.target_audience || "");
    setPrimaryColor(tenant.primary_color || "#6366F1");
    setSecondaryColor(tenant.secondary_color || "#10B981");
    setTimezoneVal(tenant.timezone || "America/Sao_Paulo");
    setDpoEmail(tenant.lgpd_dpo_email || "dpo@empresa.com.br");
    setRetentionDays(String(tenant.data_retention_days || 365));
    setModCrm(tenant.enabled_modules?.crm !== false);
    setModSeo(tenant.enabled_modules?.seo !== false);
    setModEditorial(tenant.enabled_modules?.editorial !== false);
    if (tenant.domain && !gscSiteUrl) setGscSiteUrl(tenant.domain);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenant?.id, tenant?.name, tenant?.brand_name]);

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

  const handleSaveWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!companyName.trim() || !brandName.trim()) {
      showNotice("Preencha o Nome Oficial e o Nome da Marca.", "warning");
      return;
    }
    setWsBusy(true);
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({
          name: companyName.trim(),
          brand_name: brandName.trim(),
          domain: domainUrl.trim(),
          niche: niche.trim(),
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
      showNotice("Configurações do workspace salvas com sucesso!", "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar configurações do workspace.", "error");
    } finally {
      setWsBusy(false);
    }
  };

  const handleApplyCostPreset = async (presetId: CostPresetId) => {
    setCostPreset(presetId);
    setCardBusy(`preset_${presetId}`);
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({ cost_preset: presetId }),
      });
      await onReload();
      const labels: Record<CostPresetId, string> = {
        ECONOMIC_FREE: "Econômico / Free-Tier",
        BALANCED: "Equilibrado",
        HIGH_PERFORMANCE: "Alta Performance",
      };
      showNotice(`Preset global de custos alterado para "${labels[presetId]}".`, "success");
    } catch (err: any) {
      showNotice(err?.message || "Não foi possível alterar o preset de custos.", "error");
    } finally {
      setCardBusy("");
    }
  };

  const handleSaveAndTestAIProvider = async (providerKey: string, runTest: boolean) => {
    const keyVal = (aiKeyDraft[providerKey] || "").trim();
    setCardBusy(`ai_${providerKey}`);
    try {
      if (keyVal) {
        await apiFetch("/api/v1/ai-engine-hub/credentials", {
          method: "POST",
          body: JSON.stringify({ provider_key: providerKey, api_key: keyVal, is_active: true }),
        });
        setAiKeyDraft((prev) => ({ ...prev, [providerKey]: "" }));
      }
      if (runTest) {
        const res = await apiFetch("/api/v1/ai-engine-hub/test-connection", {
          method: "POST",
          body: JSON.stringify({ provider_key: providerKey }),
        });
        const ok = Boolean(res?.ok);
        const msg = res?.message || (ok ? "Conexão validada!" : "Falha na validação.");
        setCardTestStatus((prev) => ({ ...prev, [providerKey]: { ok, msg } }));
        showNotice(msg, ok ? "success" : "error");
      } else {
        showNotice(`Credencial ${providerKey.toUpperCase()} criptografada e salva!`, "success");
      }
      await onReload();
    } catch (err: any) {
      const msg = err?.message || `Erro ao testar ${providerKey.toUpperCase()}.`;
      setCardTestStatus((prev) => ({ ...prev, [providerKey]: { ok: false, msg } }));
      showNotice(msg, "error");
    } finally {
      setCardBusy("");
    }
  };

  const handleSaveAndTestGSC = async (runTest: boolean) => {
    setCardBusy("intg_gsc");
    try {
      if (gscToken.trim() || gscSiteUrl.trim()) {
        await apiFetch("/api/v1/integrations/connect", {
          method: "POST",
          body: JSON.stringify({
            provider_key: "google_search_console",
            credentials: {
              site_url: gscSiteUrl.trim() || domainUrl.trim(),
              oauth_access_token: gscToken.trim(),
            },
          }),
        });
        if (gscToken.trim()) setGscToken("");
      }
      if (runTest) {
        const res = await apiFetch("/api/v1/integrations/google_search_console/test", { method: "POST" });
        const ok = Boolean(res?.ok || res?.connected || res?.status === "CONNECTED");
        const msg = res?.message || (ok ? "Google Search Console validado!" : "Credenciais pendentes no Search Console.");
        setCardTestStatus((prev) => ({ ...prev, google_search_console: { ok, msg } }));
        showNotice(msg, ok ? "success" : "warning");
      } else {
        showNotice("Configuração do Google Search Console salva.", "success");
      }
      await onReload();
    } catch (err: any) {
      const msg = err?.message || "Erro ao validar Google Search Console.";
      setCardTestStatus((prev) => ({ ...prev, google_search_console: { ok: false, msg } }));
      showNotice(msg, "error");
    } finally {
      setCardBusy("");
    }
  };

  const handleSaveAndTestWebhooksCRM = async (runTest: boolean) => {
    setCardBusy("intg_webhooks");
    try {
      if (webhookUrlDraft.trim()) {
        await apiFetch("/api/v1/tenants/current", {
          method: "PUT",
          body: JSON.stringify({
            onboarding_state: { crm_webhook_url: webhookUrlDraft.trim() },
          }),
        });
      }
      if (runTest) {
        const res = await apiFetch("/api/v1/integrations/free-connectors/test", {
          method: "POST",
          body: JSON.stringify({}),
        });
        const ok = (res?.operational_count || 0) > 0;
        const msg = `Webhooks & Conectores CRM verificados (${res?.operational_count || 0}/${res?.total_tested || 5} operacionais).`;
        setCardTestStatus((prev) => ({ ...prev, webhooks_crm: { ok, msg } }));
        showNotice(msg, ok ? "success" : "warning");
      } else {
        showNotice("URL de Webhook CRM salva com segurança.", "success");
      }
      await onReload();
    } catch (err: any) {
      const msg = err?.message || "Erro ao testar Webhooks / CRM.";
      setCardTestStatus((prev) => ({ ...prev, webhooks_crm: { ok: false, msg } }));
      showNotice(msg, "error");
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
      showNotice(err?.message || "Não foi possível atualizar a configuração do agente.", "error");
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
      showNotice("Informe o nome completo e o e-mail corporativo do colaborador.", "warning");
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
      showNotice(res?.message || "Colaborador convidado com sucesso!", "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao convidar usuário.", "error");
    } finally {
      setSecBusy(false);
    }
  };

  const handleExportAuditCsv = async () => {
    setSecBusy(true);
    try {
      const token = typeof window !== "undefined" ? localStorage.getItem("ug_token") || "" : "";
      const res = await fetch("/api/v1/audit-logs/export", {
        headers: {
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...(tenant?.id ? { "X-Tenant-Id": String(tenant.id) } : {}),
        },
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Falha ao exportar auditoria." }));
        throw new Error(err.detail || "Falha ao exportar auditoria.");
      }
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "auditoria-workspace.csv";
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      showNotice("Log de auditoria exportado em CSV com sucesso!", "success");
    } catch (err: any) {
      showNotice(err?.message || "Não foi possível exportar o log de auditoria.", "error");
    } finally {
      setSecBusy(false);
    }
  };

  const aiProvidersMap: Record<string, any> = {};
  for (const p of aiEnginesConfig?.providers || []) {
    aiProvidersMap[p.provider_key] = p;
  }
  const intgMap: Record<string, any> = {};
  for (const it of integrationsData || []) {
    intgMap[it.provider_key] = it;
  }

  const agentsList: any[] = (Array.isArray(agentsData) ? agentsData : agentsData?.agents || []).map(
    (ag: any) => ({ ...ag, agent_id: ag.agent_id || ag.id })
  );
  const pwdStrength = computePasswordStrength(newPwd);

  return (
    <div className="space-y-5 max-w-7xl mx-auto ug-fade-in">
      <PageHeaderShell
        kicker="Gestão • /configuracoes"
        title="Configurações do Sistema"
        subtitle="Central consolidada da sua empresa, motores de IA, equipe de agentes, colaboradores e segurança."
        actions={
          onOpenWizard && (
            <button
              type="button"
              onClick={onOpenWizard}
              className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
            >
              <Compass className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Wizard Inicial</span>
            </button>
          )
        }
      />

      <FilterTabBar
        ariaLabel="Abas de Configurações"
        activeId={activeTab}
        onChange={(id) => setActiveTab(id as SettingsTabId)}
        tabs={[
          { id: "workspace", label: "Workspace & Empresa", icon: <Palette className="w-3.5 h-3.5" aria-hidden="true" /> },
          { id: "ai_integrations", label: "Motores de IA & Integrações", icon: <Cpu className="w-3.5 h-3.5" aria-hidden="true" /> },
          { id: "agents", label: "Agentes & Automações", count: agentsList.length, icon: <Bot className="w-3.5 h-3.5" aria-hidden="true" /> },
          { id: "team_security", label: "Equipe & Segurança", icon: <Users className="w-3.5 h-3.5" aria-hidden="true" /> },
        ]}
      />

      {/* ===================================================================== */}
      {/* ABA 1: WORKSPACE & EMPRESA                                            */}
      {/* ===================================================================== */}
      {activeTab === "workspace" && (
        <div className="space-y-5">
          <SectionCard
            title="Dados da Empresa, Identidade Visual & LGPD"
            subtitle="As configurações abaixo isolam seu workspace e orientam propostas, campanhas e políticas de dados."
            badge={
              <StatusPill
                status={user?.lgpd_consent !== false ? "EXECUTED" : "PENDING"}
                label={user?.lgpd_consent !== false ? "LGPD Conforme" : "Aceite LGPD Pendente"}
              />
            }
          >
            <form onSubmit={handleSaveWorkspace} className="space-y-4 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
                <div>
                  <label htmlFor="ug-edit-company-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Nome Oficial da Empresa *
                  </label>
                  <input
                    id="ug-edit-company-input"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    className="ug-input"
                    required
                  />
                </div>
                <div>
                  <label htmlFor="ug-edit-brand-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Nome da Marca *
                  </label>
                  <input
                    id="ug-edit-brand-input"
                    value={brandName}
                    onChange={(e) => setBrandName(e.target.value)}
                    className="ug-input"
                    required
                  />
                </div>
                <div>
                  <label htmlFor="ug-edit-domain-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Domínio Principal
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
                    Nicho / Segmento
                  </label>
                  <input
                    id="ug-edit-niche-input"
                    value={niche}
                    onChange={(e) => setNiche(e.target.value)}
                    className="ug-input"
                  />
                </div>
                <div>
                  <label htmlFor="ug-edit-timezone" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Fuso Horário
                  </label>
                  <select
                    id="ug-edit-timezone"
                    value={timezoneVal}
                    onChange={(e) => setTimezoneVal(e.target.value)}
                    className="ug-input"
                  >
                    {TIMEZONE_OPTIONS.map((tz) => (
                      <option key={tz.value} value={tz.value}>
                        {tz.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="ug-edit-audience-input" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Público-Alvo Principal
                  </label>
                  <input
                    id="ug-edit-audience-input"
                    value={audience}
                    onChange={(e) => setAudience(e.target.value)}
                    className="ug-input"
                  />
                </div>
                <div className="flex items-center gap-3">
                  <div className="flex-1">
                    <label htmlFor="ug-color-primary" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                      Cor Primária
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        id="ug-color-primary"
                        type="color"
                        value={primaryColor}
                        onChange={(e) => setPrimaryColor(e.target.value)}
                        className="h-9 w-11 rounded border border-[var(--ug-border)] bg-transparent cursor-pointer"
                      />
                      <span className="font-mono text-[var(--ug-text-muted)]">{primaryColor}</span>
                    </div>
                  </div>
                  <div className="flex-1">
                    <label htmlFor="ug-color-secondary" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                      Cor Secundária
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        id="ug-color-secondary"
                        type="color"
                        value={secondaryColor}
                        onChange={(e) => setSecondaryColor(e.target.value)}
                        className="h-9 w-11 rounded border border-[var(--ug-border)] bg-transparent cursor-pointer"
                      />
                      <span className="font-mono text-[var(--ug-text-muted)]">{secondaryColor}</span>
                    </div>
                  </div>
                </div>
                <div>
                  <label htmlFor="ug-lgpd-dpo" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    E-mail Encarregado LGPD (DPO)
                  </label>
                  <input
                    id="ug-lgpd-dpo"
                    type="email"
                    value={dpoEmail}
                    onChange={(e) => setDpoEmail(e.target.value)}
                    className="ug-input"
                  />
                </div>
                <div>
                  <label htmlFor="ug-lgpd-retention" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Retenção LGPD (dias)
                  </label>
                  <input
                    id="ug-lgpd-retention"
                    type="number"
                    min={30}
                    max={3650}
                    value={retentionDays}
                    onChange={(e) => setRetentionDays(e.target.value)}
                    className="ug-input"
                  />
                </div>
              </div>

              <div className="pt-2 border-t border-[var(--ug-border-subtle)] flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="text-[var(--ug-text-muted)] font-medium">Módulos ativos:</span>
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
                <button
                  type="submit"
                  disabled={wsBusy}
                  className="min-h-[38px] px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center gap-1.5 transition"
                >
                  {wsBusy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                  <span>Salvar Configurações do Workspace</span>
                </button>
              </div>
            </form>
          </SectionCard>

          <details className="ug-card rounded-xl p-4 space-y-4 text-xs">
            <summary className="cursor-pointer font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
              <Layers className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Configurações Avançadas (Nova Empresa, Planos &amp; Identidade Detalhada)</span>
            </summary>
            <div className="space-y-5 pt-4 border-t border-[var(--ug-border-subtle)]">
              <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-3">
                <div className="font-semibold text-[var(--ug-text-primary)]">
                  Adicionar Nova Empresa / Unidade (Isolamento Multi-Tenant)
                </div>
                <div className="flex flex-wrap gap-2.5">
                  <input
                    value={newTenantName}
                    onChange={(e) => setNewTenantName(e.target.value)}
                    placeholder="Ex.: Nova Unidade Comercial Ltda"
                    aria-label="Nome da Nova Empresa ou Filial"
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

              <PlansAndUsagePanel
                meData={meData}
                plansOverview={plansOverview}
                apiFetch={apiFetch}
                onReload={onReload}
                showNotice={showNotice}
              />
              <BrandIntelligenceCenter apiFetch={apiFetch} onReload={onReload} showNotice={showNotice} />
            </div>
          </details>
        </div>
      )}

      {/* ===================================================================== */}
      {/* ABA 2: MOTORES DE IA & INTEGRAÇÕES                                    */}
      {/* ===================================================================== */}
      {activeTab === "ai_integrations" && (
        <div className="space-y-5">
          {/* Preset Global de Custos */}
          <SectionCard
            title="Preset Global de Custos & Governança de IA"
            subtitle="Define automaticamente os limites diários, fallback entre motores e proteção contra gastos não autorizados."
            badge={
              <StatusPill
                status={costPreset === "HIGH_PERFORMANCE" ? "PENDING" : "EXECUTED"}
                label={
                  costPreset === "HIGH_PERFORMANCE"
                    ? "Alta Performance (Aprovado)"
                    : costPreset === "BALANCED"
                      ? "Equilibrado (Cota Gratuita)"
                      : "Econômico / Free-Tier"
                }
              />
            }
          >
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
              {[
                {
                  id: "ECONOMIC_FREE" as CostPresetId,
                  title: "Econômico / Free-Tier",
                  desc: "Prioriza cotas gratuitas (Gemini/Groq) com bloqueio de modelos pagos.",
                },
                {
                  id: "BALANCED" as CostPresetId,
                  title: "Equilibrado",
                  desc: "Alterna entre motores gratuitos disponíveis garantindo alta disponibilidade.",
                },
                {
                  id: "HIGH_PERFORMANCE" as CostPresetId,
                  title: "Alta Performance",
                  desc: "Autoriza modelos avançados conectados quando houver chave configurada.",
                },
              ].map((pr) => {
                const active = costPreset === pr.id;
                return (
                  <button
                    key={pr.id}
                    type="button"
                    disabled={cardBusy === `preset_${pr.id}`}
                    onClick={() => handleApplyCostPreset(pr.id)}
                    className={`p-4 rounded-xl border text-left transition space-y-1 ${
                      active
                        ? "bg-[var(--ug-accent-soft)] border-[var(--ug-accent)] text-[var(--ug-text-primary)]"
                        : "bg-[var(--ug-bg)] border-[var(--ug-border)] hover:border-[var(--ug-border-strong)] text-[var(--ug-text-secondary)]"
                    }`}
                  >
                    <div className="font-semibold flex items-center justify-between gap-2">
                      <span>{pr.title}</span>
                      {active && <CheckCircle2 className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />}
                    </div>
                    <p className="text-[var(--ug-text-muted)] leading-snug">{pr.desc}</p>
                  </button>
                );
              })}
            </div>
          </SectionCard>

          {/* Cards de Integração Prioritária (Gemini, OpenAI, Groq, Webhooks/CRM, Google Search Console) */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
            {[
              {
                key: "gemini",
                title: "Google Gemini",
                subtitle: "Motor prioritário (Gemini 2.5 Flash — Free Tier)",
                connected: Boolean(aiProvidersMap.gemini?.has_credential),
                statusLabel: aiProvidersMap.gemini?.has_credential ? "Conectado" : "Pendente",
                masked: aiProvidersMap.gemini?.masked_credential || "",
                placeholder: "AIza... (Chave Google AI Studio)",
                testResult: cardTestStatus.gemini,
              },
              {
                key: "openai",
                title: "OpenAI",
                subtitle: "Modelos GPT-4o / GPT-4o mini sob sua própria chave",
                connected: Boolean(aiProvidersMap.openai?.has_credential),
                statusLabel: aiProvidersMap.openai?.has_credential ? "Conectado" : "Pendente",
                masked: aiProvidersMap.openai?.masked_credential || "",
                placeholder: "sk-... (API Key OpenAI)",
                testResult: cardTestStatus.openai,
              },
              {
                key: "groq",
                title: "Groq",
                subtitle: "Inferência ultrarrápida Llama com cota gratuita",
                connected: Boolean(aiProvidersMap.groq?.has_credential),
                statusLabel: aiProvidersMap.groq?.has_credential ? "Conectado" : "Pendente",
                masked: aiProvidersMap.groq?.masked_credential || "",
                placeholder: "gsk_... (API Key Groq)",
                testResult: cardTestStatus.groq,
              },
            ].map((card) => {
              const hasErr = card.testResult && !card.testResult.ok;
              return (
                <div key={card.key} className="ug-card rounded-xl p-4 flex flex-col justify-between gap-3">
                  <div className="space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold text-[var(--ug-text-primary)]">{card.title}</h3>
                        <p className="text-[11px] text-[var(--ug-text-muted)]">{card.subtitle}</p>
                      </div>
                      <StatusPill
                        status={hasErr ? "FAILED" : card.connected ? "EXECUTED" : "PENDING"}
                        label={hasErr ? "Erro" : card.statusLabel}
                      />
                    </div>

                    <div className="relative">
                      <input
                        type={aiKeyVisible[card.key] ? "text" : "password"}
                        autoComplete="new-password"
                        data-lpignore="true"
                        value={aiKeyDraft[card.key] || ""}
                        onChange={(e) => setAiKeyDraft((p) => ({ ...p, [card.key]: e.target.value }))}
                        placeholder={card.masked ? `Chave atual: ${card.masked}` : card.placeholder}
                        aria-label={`Chave API ${card.title}`}
                        className="ug-input pr-9"
                      />
                      <button
                        type="button"
                        onClick={() => setAiKeyVisible((p) => ({ ...p, [card.key]: !p[card.key] }))}
                        aria-label={aiKeyVisible[card.key] ? "Ocultar chave" : "Mostrar chave"}
                        className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                      >
                        {aiKeyVisible[card.key] ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                      </button>
                    </div>
                    {card.testResult && (
                      <div className={card.testResult.ok ? "text-[var(--ug-success-fg)]" : "text-[var(--ug-danger-fg)]"}>
                        {card.testResult.msg}
                      </div>
                    )}
                  </div>

                  <div className="flex items-center gap-2 pt-1">
                    <button
                      type="button"
                      disabled={cardBusy === `ai_${card.key}` || !(aiKeyDraft[card.key] || "").trim()}
                      onClick={() => handleSaveAndTestAIProvider(card.key, false)}
                      className="px-3 py-1.5 min-h-[34px] rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] disabled:opacity-50 text-[var(--ug-text-primary)] font-medium"
                    >
                      Salvar
                    </button>
                    <button
                      type="button"
                      disabled={cardBusy === `ai_${card.key}`}
                      onClick={() => handleSaveAndTestAIProvider(card.key, true)}
                      className="flex-1 px-3 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center justify-center gap-1.5"
                    >
                      {cardBusy === `ai_${card.key}` && <Loader2 className="w-3 h-3 animate-spin" aria-hidden="true" />}
                      <span>Testar Conexão</span>
                    </button>
                  </div>
                </div>
              );
            })}

            {/* Card 4: Webhooks / CRM */}
            <div className="ug-card rounded-xl p-4 flex flex-col justify-between gap-3">
              <div className="space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-[var(--ug-text-primary)]">Webhooks / CRM</h3>
                    <p className="text-[11px] text-[var(--ug-text-muted)]">Assinatura HMAC-SHA256 &amp; endpoint CRM externo</p>
                  </div>
                  <StatusPill
                    status={
                      cardTestStatus.webhooks_crm?.ok === false
                        ? "FAILED"
                        : webhookUrlDraft || cardTestStatus.webhooks_crm?.ok
                          ? "EXECUTED"
                          : "PENDING"
                    }
                    label={
                      cardTestStatus.webhooks_crm?.ok === false
                        ? "Erro"
                        : webhookUrlDraft || cardTestStatus.webhooks_crm?.ok
                          ? "Conectado"
                          : "Pendente"
                    }
                  />
                </div>
                <input
                  type="url"
                  autoComplete="off"
                  value={webhookUrlDraft}
                  onChange={(e) => setWebhookUrlDraft(e.target.value)}
                  placeholder="https://seu-crm.com/webhook (opcional)"
                  aria-label="Endpoint Webhook CRM"
                  className="ug-input"
                />
                {cardTestStatus.webhooks_crm && (
                  <div className={cardTestStatus.webhooks_crm.ok ? "text-[var(--ug-success-fg)]" : "text-[var(--ug-danger-fg)]"}>
                    {cardTestStatus.webhooks_crm.msg}
                  </div>
                )}
              </div>
              <div className="flex items-center gap-2 pt-1">
                <button
                  type="button"
                  disabled={cardBusy === "intg_webhooks" || !webhookUrlDraft.trim()}
                  onClick={() => handleSaveAndTestWebhooksCRM(false)}
                  className="px-3 py-1.5 min-h-[34px] rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] disabled:opacity-50 text-[var(--ug-text-primary)] font-medium"
                >
                  Salvar
                </button>
                <button
                  type="button"
                  disabled={cardBusy === "intg_webhooks"}
                  onClick={() => handleSaveAndTestWebhooksCRM(true)}
                  className="flex-1 px-3 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center justify-center gap-1.5"
                >
                  {cardBusy === "intg_webhooks" && <Loader2 className="w-3 h-3 animate-spin" aria-hidden="true" />}
                  <span>Testar Conexão</span>
                </button>
              </div>
            </div>

            {/* Card 5: Google Search Console */}
            {(() => {
              const gscConn = intgMap.google_search_console;
              const gscOk = gscConn?.unified_status === "CONNECTED" || gscConn?.status === "CONNECTED";
              const gscErr = cardTestStatus.google_search_console?.ok === false || gscConn?.status === "ERROR";
              return (
                <div className="ug-card rounded-xl p-4 flex flex-col justify-between gap-3">
                  <div className="space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold text-[var(--ug-text-primary)]">Google Search Console</h3>
                        <p className="text-[11px] text-[var(--ug-text-muted)]">Impressões, cliques e indexação orgânica</p>
                      </div>
                      <StatusPill
                        status={gscErr ? "FAILED" : gscOk ? "EXECUTED" : "PENDING"}
                        label={gscErr ? "Erro" : gscOk ? "Conectado" : "Pendente"}
                      />
                    </div>
                    <input
                      type="url"
                      value={gscSiteUrl}
                      onChange={(e) => setGscSiteUrl(e.target.value)}
                      placeholder="https://seusite.com.br"
                      aria-label="URL do site no Search Console"
                      className="ug-input"
                    />
                    <input
                      type="password"
                      autoComplete="new-password"
                      data-lpignore="true"
                      value={gscToken}
                      onChange={(e) => setGscToken(e.target.value)}
                      placeholder={gscConn?.masked_credentials_preview || "Token OAuth Google Search Console"}
                      aria-label="Token OAuth Search Console"
                      className="ug-input"
                    />
                    {cardTestStatus.google_search_console && (
                      <div className={cardTestStatus.google_search_console.ok ? "text-[var(--ug-success-fg)]" : "text-[var(--ug-warning-fg)]"}>
                        {cardTestStatus.google_search_console.msg}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-2 pt-1">
                    <button
                      type="button"
                      disabled={cardBusy === "intg_gsc" || (!gscToken.trim() && !gscSiteUrl.trim())}
                      onClick={() => handleSaveAndTestGSC(false)}
                      className="px-3 py-1.5 min-h-[34px] rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] disabled:opacity-50 text-[var(--ug-text-primary)] font-medium"
                    >
                      Salvar
                    </button>
                    <button
                      type="button"
                      disabled={cardBusy === "intg_gsc"}
                      onClick={() => handleSaveAndTestGSC(true)}
                      className="flex-1 px-3 py-1.5 min-h-[34px] rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center justify-center gap-1.5"
                    >
                      {cardBusy === "intg_gsc" && <Loader2 className="w-3 h-3 animate-spin" aria-hidden="true" />}
                      <span>Testar Conexão</span>
                    </button>
                  </div>
                </div>
              );
            })()}
          </div>

          <details className="ug-card rounded-xl p-4 text-xs space-y-3">
            <summary className="cursor-pointer font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Configurações Avançadas (Catálogo Completo de Integrações &amp; Roteamento de Modelos)</span>
            </summary>
            <div className="pt-3 border-t border-[var(--ug-border-subtle)] flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={() => onNavigate("integrations")}
                className="px-3.5 py-2 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
              >
                Abrir Catálogo Completo de Integrações ({(integrationsData || []).length}) →
              </button>
              <button
                type="button"
                onClick={() => onNavigate("ai_engines")}
                className="px-3.5 py-2 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
              >
                Abrir Roteamento Avançado de Modelos &amp; Estúdios →
              </button>
              <button
                type="button"
                onClick={() => onNavigate("whatsapp")}
                className="px-3.5 py-2 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
              >
                Abrir Central WhatsApp (QR Code / Meta) →
              </button>
            </div>
          </details>
        </div>
      )}

      {/* ===================================================================== */}
      {/* ABA 3: AGENTES & AUTOMAÇÕES                                           */}
      {/* ===================================================================== */}
      {activeTab === "agents" && (
        <div className="space-y-5">
          <SectionCard
            title={`Gestão Simplificada dos ${agentsList.length || 12} Agentes`}
            subtitle="Ative, ajuste a autonomia (Automático, Aprovação Humana ou Pausado) ou inspecione logs de cada especialista."
            action={
              <button
                type="button"
                onClick={() => onNavigate("automations")}
                className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)]"
              >
                Ver Rotinas 24/7 →
              </button>
            }
          >
            {!agentsData ? (
              <SkeletonTable rows={6} cols={4} />
            ) : agentsList.length === 0 ? (
              <EmptyState
                icon={<Bot className="w-5 h-5" />}
                title="Nenhum agente carregado neste workspace"
                description="Recarregue os dados do sistema para sincronizar os 12 especialistas disponíveis."
                actionLabel="Atualizar Agentes"
                onAction={() => void onReload()}
              />
            ) : (
              <div className="divide-y divide-[var(--ug-border-subtle)] text-xs">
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
                    <div
                      key={ag.agent_id}
                      className="py-3.5 flex flex-col lg:flex-row lg:items-center justify-between gap-3"
                    >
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
                          <span
                            className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition ${
                              enabled ? "translate-x-4" : "translate-x-0"
                            }`}
                          />
                        </button>
                        <div className="min-w-0 space-y-0.5">
                          <div className="font-semibold text-[var(--ug-text-primary)] flex flex-wrap items-center gap-2">
                            <span>{translateAgentLabel(ag.agent_id)}</span>
                            <span className="text-[11px] font-normal text-[var(--ug-text-muted)] tabular-nums">
                              {ag.executions_count || 0} execuções
                            </span>
                          </div>
                          <p className="text-[var(--ug-text-muted)] line-clamp-1">{ag.role || ag.description}</p>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 shrink-0">
                        <div
                          role="group"
                          aria-label={`Autonomia de ${translateAgentLabel(ag.agent_id)}`}
                          className="inline-flex rounded-lg border border-[var(--ug-border)] bg-[var(--ug-bg)] p-0.5"
                        >
                          {[
                            { id: "AUTO", label: "Automático" },
                            { id: "APPROVAL", label: "Aprovação Humana" },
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
                                  `${translateAgentLabel(ag.agent_id)} definido para "${opt.label}".`
                                )
                              }
                              className={`min-h-[30px] px-2.5 py-1 rounded-md text-[11px] font-medium transition ${
                                mode === opt.id
                                  ? "bg-indigo-600 text-white"
                                  : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                              }`}
                            >
                              {opt.label}
                            </button>
                          ))}
                        </div>

                        <button
                          type="button"
                          onClick={() => void handleOpenAgentLogs(ag)}
                          className="min-h-[32px] px-2.5 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] font-medium inline-flex items-center gap-1"
                        >
                          <History className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Ver Logs</span>
                        </button>

                        <button
                          type="button"
                          onClick={() => handleOpenAdvancedAgent(ag)}
                          className="min-h-[32px] px-2.5 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] inline-flex items-center gap-1"
                        >
                          <Sliders className="w-3.5 h-3.5" aria-hidden="true" />
                          <span className="hidden sm:inline">Avançado</span>
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </SectionCard>

          <details className="ug-card rounded-xl p-4 text-xs space-y-3">
            <summary className="cursor-pointer font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Configurações Avançadas (Autonomia Global &amp; Limites de Segurança)</span>
            </summary>
            <div className="pt-3 border-t border-[var(--ug-border-subtle)] grid grid-cols-1 md:grid-cols-3 gap-3">
              {[
                { level: 1, title: "Nível 1 — Assistido", desc: "Analisa e sugere; operador executa." },
                { level: 2, title: "Nível 2 — Aprovação Humana", desc: "Prepara ações e pede aprovação antes de envios." },
                { level: 3, title: "Nível 3 — Autônomo", desc: "Executa dentro dos tetos de segurança e orçamento." },
              ].map((lvl) => (
                <button
                  key={lvl.level}
                  type="button"
                  onClick={async () => {
                    await apiFetch("/api/v1/tenants/current", {
                      method: "PUT",
                      body: JSON.stringify({ autonomy_default_level: lvl.level }),
                    });
                    await onReload();
                    showNotice(`Autonomia padrão atualizada para ${lvl.title}!`, "success");
                  }}
                  className={`p-3.5 rounded-xl border text-left transition ${
                    tenant.autonomy_default_level === lvl.level
                      ? "bg-[var(--ug-accent-soft)] border-[var(--ug-accent)] text-[var(--ug-text-primary)]"
                      : "bg-[var(--ug-bg)] border-[var(--ug-border)] text-[var(--ug-text-secondary)]"
                  }`}
                >
                  <div className="font-semibold mb-0.5">{lvl.title}</div>
                  <div className="text-[var(--ug-text-muted)]">{lvl.desc}</div>
                </button>
              ))}
            </div>
          </details>
        </div>
      )}

      {/* ===================================================================== */}
      {/* ABA 4: EQUIPE & SEGURANÇA                                             */}
      {/* ===================================================================== */}
      {activeTab === "team_security" && (
        <div className="space-y-5">
          {/* Convite & Membros da Equipe */}
          <SectionCard
            title="Equipe & Permissões por Empresa"
            subtitle="Convide colaboradores com 3 papéis objetivos: Administrador, Operador ou Leitura."
            action={
              <button
                type="button"
                onClick={handleExportAuditCsv}
                disabled={secBusy}
                className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-primary)] inline-flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Exportar Auditoria (CSV)</span>
              </button>
            }
          >
            {teamForbidden ? (
              <EmptyState
                icon={<Lock className="w-5 h-5" />}
                title="Gerenciamento de equipe restrito a Administradores"
                description="Seu perfil atual possui permissão operacional ou de leitura. Solicite ao proprietário do workspace para convidar membros."
              />
            ) : (
              <div className="space-y-4 text-xs">
                <form onSubmit={handleInviteUser} className="grid grid-cols-1 md:grid-cols-12 gap-2.5 items-end p-3.5 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)]">
                  <div className="md:col-span-4">
                    <label htmlFor="ug-invite-name" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                      Nome do Colaborador *
                    </label>
                    <input
                      id="ug-invite-name"
                      required
                      value={inviteName}
                      onChange={(e) => setInviteName(e.target.value)}
                      placeholder="Ex.: Mariana Silva"
                      className="ug-input"
                    />
                  </div>
                  <div className="md:col-span-4">
                    <label htmlFor="ug-invite-email" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                      E-mail Corporativo *
                    </label>
                    <input
                      id="ug-invite-email"
                      type="email"
                      required
                      value={inviteEmail}
                      onChange={(e) => setInviteEmail(e.target.value)}
                      placeholder="mariana@empresa.com.br"
                      className="ug-input"
                    />
                  </div>
                  <div className="md:col-span-2">
                    <label htmlFor="ug-invite-role" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                      Papel
                    </label>
                    <select
                      id="ug-invite-role"
                      value={inviteRole}
                      onChange={(e) => setInviteRole(e.target.value as any)}
                      className="ug-input"
                    >
                      <option value="admin">Administrador</option>
                      <option value="manager">Operador</option>
                      <option value="viewer">Leitura</option>
                    </select>
                  </div>
                  <div className="md:col-span-2">
                    <button
                      type="submit"
                      disabled={secBusy}
                      className="w-full min-h-[38px] px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center justify-center gap-1.5"
                    >
                      <UserPlus className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Convidar</span>
                    </button>
                  </div>
                </form>

                {teamLoading ? (
                  <SkeletonTable rows={3} cols={4} />
                ) : teamMembers.length === 0 ? (
                  <EmptyState
                    icon={<Users className="w-5 h-5" />}
                    title="Nenhum colaborador adicional cadastrado"
                    description="Use o formulário acima para convidar administradores, operadores ou usuários de leitura."
                  />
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
                                  value={m.role === "admin" || m.role === "manager" || m.role === "viewer" ? m.role : "manager"}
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
                                  <option value="admin">Administrador</option>
                                  <option value="manager">Operador</option>
                                  <option value="viewer">Leitura</option>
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
                                      showNotice(err?.message || "Erro ao atualizar membro.", "error");
                                    }
                                  }}
                                  className="inline-flex items-center"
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

          {/* Rotação de Senha + Gestão de Sessões Ativas */}
          <SectionCard
            title="Segurança da Conta, Rotação de Senha & Sessões Ativas"
            subtitle={`Ao atualizar sua senha, todos os dispositivos anteriores são desconectados (Versão de Sessão: ${user?.token_version ?? 1}).`}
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
                    showNotice(res?.message || "Todas as outras sessões foram encerradas!", "success");
                  } catch (err: any) {
                    showNotice(err?.message || "Erro ao revogar sessões.", "error");
                  } finally {
                    setSecBusy(false);
                  }
                }}
                className="min-h-[34px] px-3 py-1.5 rounded-lg border border-red-500/35 text-[var(--ug-danger-fg)] hover:bg-red-500/10 text-xs font-medium inline-flex items-center gap-1.5"
              >
                <KeyRound className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Encerrar Outras Sessões Ativas</span>
              </button>
            }
          >
            <div className="space-y-4 text-xs">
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
                    showNotice("Senha atualizada e sessões antigas revogadas!", "success");
                  } catch (err: any) {
                    showNotice(err?.message || "Não foi possível atualizar a senha.", "error");
                  } finally {
                    setSecBusy(false);
                  }
                }}
                className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end"
              >
                <div>
                  <label htmlFor="ug-sec-cur-pwd" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Senha Atual
                  </label>
                  <input
                    id="ug-sec-cur-pwd"
                    type={showPwdFields ? "text" : "password"}
                    autoComplete="current-password"
                    required
                    value={curPwd}
                    onChange={(e) => setCurPwd(e.target.value)}
                    className="ug-input"
                  />
                </div>
                <div>
                  <label htmlFor="ug-sec-new-pwd" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Nova Senha Forte (mín. 10)
                  </label>
                  <div className="relative">
                    <input
                      id="ug-sec-new-pwd"
                      type={showPwdFields ? "text" : "password"}
                      autoComplete="new-password"
                      required
                      value={newPwd}
                      onChange={(e) => setNewPwd(e.target.value)}
                      className="ug-input pr-9"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPwdFields((v) => !v)}
                      aria-label={showPwdFields ? "Ocultar senhas" : "Visualizar senhas"}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[var(--ug-text-muted)]"
                    >
                      {showPwdFields ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                    </button>
                  </div>
                </div>
                <div>
                  <label htmlFor="ug-sec-conf-pwd" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                    Confirmar Nova Senha
                  </label>
                  <input
                    id="ug-sec-conf-pwd"
                    type={showPwdFields ? "text" : "password"}
                    autoComplete="new-password"
                    required
                    value={confPwd}
                    onChange={(e) => setConfPwd(e.target.value)}
                    className="ug-input"
                  />
                </div>
                <button
                  type="submit"
                  disabled={secBusy}
                  className="min-h-[38px] px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold"
                >
                  {secBusy ? "Atualizando..." : "Atualizar Senha"}
                </button>
              </form>

              {newPwd.length > 0 && (
                <div className="flex items-center gap-3 text-[11px]">
                  <div className="w-32 h-1.5 rounded-full bg-[var(--ug-surface-2)] overflow-hidden">
                    <div
                      className={`h-full transition-all ${pwdStrength.color}`}
                      style={{ width: `${Math.round((pwdStrength.score / 5) * 100)}%` }}
                    />
                  </div>
                  <span className="text-[var(--ug-text-muted)]">
                    Força da senha: <strong className="text-[var(--ug-text-primary)]">{pwdStrength.label}</strong>
                  </span>
                </div>
              )}

              {recentSessions.length > 0 && (
                <div className="pt-3 border-t border-[var(--ug-border-subtle)] space-y-2">
                  <div className="font-semibold text-[var(--ug-text-primary)]">Eventos Recentes de Acesso &amp; Sessão</div>
                  <div className="divide-y divide-[var(--ug-border-subtle)]">
                    {recentSessions.slice(0, 5).map((ev: any) => (
                      <div key={ev.id} className="py-1.5 flex flex-wrap justify-between gap-2 text-[11px]">
                        <span className="text-[var(--ug-text-secondary)]">
                          <strong>{ev.actor}</strong> — {translateEnumLabel(ev.action)}
                        </span>
                        <span className="text-[var(--ug-text-muted)] tabular-nums">
                          {ev.ip_address} • {formatDateBR(ev.created_at, true)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </SectionCard>

          <details className="ug-card rounded-xl p-4 text-xs space-y-3">
            <summary className="cursor-pointer font-semibold text-sm text-[var(--ug-text-primary)] flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Configurações Avançadas (Auditoria Completa &amp; Políticas de Segurança)</span>
            </summary>
            <div className="pt-3 border-t border-[var(--ug-border-subtle)] space-y-3">
              {securityAuditData && (
                <div className="flex flex-wrap gap-3 text-[var(--ug-text-secondary)]">
                  <span>Controles verificados: <strong>{securityAuditData.security_score ?? 100}%</strong></span>
                  <span>Multi-tenant: <strong>Estrito</strong></span>
                  <span>Criptografia em repouso: <strong>AES-128 Fernet + bcrypt</strong></span>
                </div>
              )}
              <button
                type="button"
                onClick={() => onNavigate("audit")}
                className="px-3.5 py-2 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
              >
                Abrir Central Completa de Auditoria &amp; Logs →
              </button>
            </div>
          </details>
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
            description="Execute o especialista pelo módulo correspondente ou acione uma rotina para gerar o primeiro registro."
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
                showNotice("Execução concluída e registrada nos logs!", "success");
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

      {/* Modal Ajustes Avançados do Agente (Oculta parâmetros técnicos do fluxo normal) */}
      <ModalShell
        open={Boolean(advancedAgent)}
        onClose={() => setAdvancedAgent(null)}
        title={advancedAgent ? `Ajustes Avançados — ${translateAgentLabel(advancedAgent.agent_id)}` : "Ajustes Avançados do Agente"}
        subtitle="Parâmetros técnicos de geração e frequência do agendador Python"
        icon={<Sparkles className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />}
        maxWidthClass="max-w-md"
      >
        <form onSubmit={handleSaveAdvancedAgent} className="space-y-4 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="ug-adv-temp" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                Temperatura (0.0 – 2.0)
              </label>
              <input
                id="ug-adv-temp"
                type="number"
                step="0.1"
                min={0}
                max={2}
                value={advTemp}
                onChange={(e) => setAdvTemp(e.target.value)}
                className="ug-input"
              />
            </div>
            <div>
              <label htmlFor="ug-adv-topp" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                Top P (0.0 – 1.0)
              </label>
              <input
                id="ug-adv-topp"
                type="number"
                step="0.05"
                min={0}
                max={1}
                value={advTopP}
                onChange={(e) => setAdvTopP(e.target.value)}
                className="ug-input"
              />
            </div>
            <div>
              <label htmlFor="ug-adv-cron" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                Intervalo Cron (segundos)
              </label>
              <input
                id="ug-adv-cron"
                type="number"
                min={60}
                max={604800}
                value={advCronSec}
                onChange={(e) => setAdvCronSec(e.target.value)}
                className="ug-input"
              />
            </div>
            <div>
              <label htmlFor="ug-adv-retries" className="block font-medium text-[var(--ug-text-secondary)] mb-1">
                Retentativas (retries)
              </label>
              <input
                id="ug-adv-retries"
                type="number"
                min={0}
                max={10}
                value={advRetries}
                onChange={(e) => setAdvRetries(e.target.value)}
                className="ug-input"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setAdvancedAgent(null)}
              className="px-3 py-1.5 rounded-lg border border-[var(--ug-border)] text-[var(--ug-text-secondary)]"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={Boolean(agentBusyId)}
              className="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
            >
              Salvar Ajustes Avançados
            </button>
          </div>
        </form>
      </ModalShell>
    </div>
  );
}
