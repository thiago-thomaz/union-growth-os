"use client";

import React, { useMemo, useState } from "react";
import { translateEnumLabel } from "@/lib/plainLanguage";
import { formatBRL } from "@/lib/formatters";
import {
  ArrowRight,
  CheckCircle2,
  Compass,
  Info,
  Loader2,
  Play,
  Send,
  Sparkles,
  XCircle,
} from "lucide-react";
import { LegacyMenuId } from "@/lib/navigation";
import { UIMode, simplifyTechnicalText } from "@/lib/plainLanguage";
import { Drawer, ModalShell, OriginBadge, SkeletonMetrics, SkeletonTable, ToastTone } from "@/components/DesignSystem";
import { ExecutiveBarChart, ExecutiveFunnelChart } from "@/components/Charts";
import { BusinessHealthAndScoreDrawer } from "@/components/GrowthCommandCenter";
import { QuickOnboardingWizard } from "@/components/QuickOnboardingWizard";
import { AgentSquadsCompactPanel, buildNormalizedAgentsMap } from "@/components/AgentSquadsSection";

type PeriodWindow = "7D" | "30D" | "ALL";

function pluralizePt(count: number, singular: string, plural: string): string {
  return `${count} ${count === 1 ? singular : plural}`;
}

function polishBackendPt(text: string): string {
  if (!text) return "";
  return text
    .replace(/(\d+)\s+([a-zA-ZÀ-ÿ]+)\(s\)/g, (_, n, w) => `${n} ${Number(n) === 1 ? w : `${w}s`}`)
    .replace(/(\d+)\s+decisão\(ões\)/g, (_, n) => pluralizePt(Number(n), "decisão", "decisões"))
    .replace(/(\d+)\s+negociação\(ões\)/g, (_, n) => pluralizePt(Number(n), "negociação", "negociações"));
}

export function HomeWorkspace({
  meData,
  overviewData,
  commandCenterData,
  activationData,
  agentsData,
  crmData,
  financeData,
  marketingData,
  approvalsData,
  integrationsData,
  systemAlerts,
  contentFactoryItems,
  automationsData: _automationsData,
  aiEnginesConfig,
  uiMode,
  dataMode = "PRODUCTION",
  period: periodProp,
  onPeriodChange,
  showOnboardingWizard,
  setShowOnboardingWizard,
  favoriteIds: _favoriteIds,
  recentIds: _recentIds,
  onboardingDismissed,
  onDismissOnboarding: _onDismissOnboarding,
  onRestoreOnboarding: _onRestoreOnboarding,
  onNavigate,
  onOpenSettingsTab,
  onOpenPasswordModal,
  onRunOrchestrator: _onRunOrchestrator,
  apiFetch,
  onReload,
  showNotice,
}: {
  meData: any;
  overviewData: any;
  commandCenterData: any;
  activationData?: any;
  agentsData?: any;
  crmData: any;
  financeData?: any;
  marketingData: any;
  approvalsData: any[];
  integrationsData: any[];
  systemAlerts: any[];
  contentFactoryItems: any[];
  automationsData?: any;
  aiEnginesConfig?: any;
  uiMode: UIMode;
  dataMode?: "PRODUCTION" | "SIMULATION";
  period?: PeriodWindow;
  onPeriodChange?: (p: PeriodWindow) => void;
  showOnboardingWizard: boolean;
  setShowOnboardingWizard: React.Dispatch<React.SetStateAction<boolean>>;
  favoriteIds: LegacyMenuId[];
  recentIds: LegacyMenuId[];
  onboardingDismissed: boolean;
  onDismissOnboarding: () => void;
  onRestoreOnboarding: () => void;
  onNavigate: (view: LegacyMenuId) => void;
  onOpenSettingsTab?: (tab: "workspace" | "connections" | "ai_costs" | "team_security", focusKey?: string) => void;
  onOpenPasswordModal?: () => void;
  onRunOrchestrator: () => Promise<void>;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  showNotice: (msg: string, tone?: ToastTone) => void;
}) {
  const [localPeriod, setLocalPeriod] = useState<PeriodWindow>("ALL");
  const period: PeriodWindow = periodProp ?? localPeriod;
  const setPeriod = (nextP: PeriodWindow) => {
    setLocalPeriod(nextP);
    onPeriodChange?.(nextP);
  };
  const [askInput, setAskInput] = useState("");
  const [askBusy, setAskBusy] = useState(false);
  const [askResult, setAskResult] = useState<any>(null);
  const [execBusyId, setExecBusyId] = useState("");
  const [healthDrawerOpen, setHealthDrawerOpen] = useState(false);
  const [gsTooltipOpen, setGsTooltipOpen] = useState(false);
  const [chartViewOverride, setChartViewOverride] = useState<"AUTO" | "FUNNEL" | "FINANCE">("AUTO");
  const [execModalState, setExecModalState] = useState<{
    open: boolean;
    item: { id: string; what: string; why: string; execActionId?: string } | null;
    stepIndex: number;
    running: boolean;
    error: string;
    result: any;
  }>({
    open: false,
    item: null,
    stepIndex: 0,
    running: false,
    error: "",
    result: null,
  });

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Bom dia" : hour < 18 ? "Boa tarde" : "Boa noite";
  const cleanUserName = String(meData?.user?.full_name || "Diretor").split(/\s+[—–]\s+/)[0].trim();
  const firstName = cleanUserName.split(/\s+/)[0] || "Diretor";

  const rawTodayFormatted = new Intl.DateTimeFormat("pt-BR", {
    weekday: "long",
    day: "2-digit",
    month: "long",
  }).format(new Date());
  const todayFormatted = rawTodayFormatted
    ? rawTodayFormatted.charAt(0).toUpperCase() + rawTodayFormatted.slice(1)
    : "";

  // Dados reais consolidados (sem misturar dados TEST / SIMULATION / DEMO)
  const gs = commandCenterData?.growth_score || { score: 0, max_score: 100 };
  const execActions: any[] = commandCenterData?.executive_actions || [];
  const opportunities: any[] = commandCenterData?.opportunity_radar || [];

  const simMode = dataMode === "SIMULATION";

  const allRealLeads = useMemo(
    () =>
      (crmData?.leads || []).filter((l: any) => {
        const isSim = ["TEST", "SANDBOX", "SIMULATION", "DEMO"].includes((l.data_origin || "REAL").toUpperCase());
        return simMode ? isSim : !isSim;
      }),
    [crmData?.leads, simMode]
  );

  const allRealDeals = useMemo(
    () =>
      (crmData?.deals || []).filter((d: any) => {
        const isSim = ["TEST", "SANDBOX", "SIMULATION", "DEMO"].includes((d.data_origin || "REAL").toUpperCase());
        return simMode ? isSim : !isSim;
      }),
    [crmData?.deals, simMode]
  );

  const allRealFinRecords = useMemo(
    () =>
      (financeData?.records || []).filter((r: any) => {
        const isSim = ["TEST", "SANDBOX", "SIMULATION", "DEMO"].includes((r.data_origin || "REAL").toUpperCase());
        return simMode ? isSim : !isSim;
      }),
    [financeData?.records, simMode]
  );

  // Filtragem honesta por período a partir dos timestamps reais do backend
  const windowStats = useMemo(() => {
    const nowMs = Date.now();
    const dayMs = 86400 * 1000;
    const windowDays = period === "7D" ? 7 : period === "30D" ? 30 : null;
    const cutoffMs = windowDays ? nowMs - windowDays * dayMs : null;
    const prevCutoffMs = windowDays ? nowMs - windowDays * 2 * dayMs : null;

    const parseTs = (item: any) => {
      const raw = item?.period_date || item?.created_at || item?.updated_at;
      if (!raw) return null;
      const t = new Date(raw).getTime();
      return Number.isNaN(t) ? null : t;
    };

    const inCurrent = (item: any) => {
      if (!cutoffMs) return true;
      const t = parseTs(item);
      return t !== null && t >= cutoffMs;
    };

    const inPrevious = (item: any) => {
      if (!cutoffMs || !prevCutoffMs) return false;
      const t = parseTs(item);
      return t !== null && t >= prevCutoffMs && t < cutoffMs;
    };

    const curFin = allRealFinRecords.filter(inCurrent);
    const prevFin = allRealFinRecords.filter(inPrevious);

    const calcFin = (rows: any[]) => {
      let rev = 0;
      let cost = 0;
      let hasImported = false;
      for (const r of rows) {
        const amt = Number(r.amount ?? r.amount_brl ?? 0);
        const kind = String(r.record_type || r.type || "").toUpperCase();
        if (kind === "REVENUE" || kind === "INCOME" || kind === "ENTRADA") {
          rev += amt;
          if ((r.data_origin || "").toUpperCase() === "IMPORTED") hasImported = true;
        } else if (kind === "COST" || kind === "EXPENSE" || kind === "SAIDA" || kind === "AD_SPEND") {
          cost += amt;
        }
      }
      return { rev, cost, profit: rev - cost, hasImported };
    };

    const backendSyncedFin =
      financeData?.kpis &&
      (!financeData?.period || financeData.period === period) &&
      (!financeData?.data_mode || financeData.data_mode === dataMode);

    const baseRev = Number(financeData?.kpis?.real_revenue ?? overviewData?.kpis?.real_revenue ?? 0);
    const baseCost = Number(financeData?.kpis?.real_total_costs ?? overviewData?.kpis?.real_total_costs ?? 0);
    const baseProfit = Number(financeData?.kpis?.real_profit ?? (baseRev - baseCost));

    const curFinTotals =
      backendSyncedFin
        ? {
          rev: baseRev,
          cost: baseCost,
          profit: baseProfit,
          hasImported: !simMode && (Boolean(financeData?.has_imported_revenue) || calcFin(curFin).hasImported || baseRev > 0),
        }
        : period === "ALL"
          ? {
            rev: baseRev > 0 ? baseRev : calcFin(curFin).rev,
            cost: baseCost > 0 ? baseCost : calcFin(curFin).cost,
            profit: baseRev > 0 || baseCost > 0 ? baseProfit : calcFin(curFin).profit,
            hasImported: !simMode && (Boolean(financeData?.has_imported_revenue) || calcFin(curFin).hasImported || baseRev > 0),
          }
          : allRealFinRecords.length === 0
            ? { rev: 0, cost: 0, profit: 0, hasImported: false }
            : calcFin(curFin);

    const prevFinTotals = calcFin(prevFin);
    let revDeltaLabel: string | undefined;
    let revDeltaTone: "positive" | "negative" | "neutral" = "neutral";
    if (windowDays && prevFinTotals.rev > 0) {
      const pct = Math.round(((curFinTotals.rev - prevFinTotals.rev) / prevFinTotals.rev) * 100);
      revDeltaLabel = `${pct >= 0 ? "+" : ""}${pct}% vs ${windowDays}d ant.`;
      revDeltaTone = pct > 0 ? "positive" : pct < 0 ? "negative" : "neutral";
    } else if (curFinTotals.rev > 0) {
      revDeltaLabel = `Resultado ${formatBRL(curFinTotals.profit)}`;
      revDeltaTone = curFinTotals.profit >= 0 ? "positive" : "negative";
    }

    const curLeads = allRealLeads.filter(inCurrent);
    const prevLeads = allRealLeads.filter(inPrevious);
    let leadsDeltaLabel: string | undefined;
    let leadsDeltaTone: "positive" | "negative" | "neutral" = "neutral";
    if (windowDays && prevLeads.length > 0) {
      const diff = curLeads.length - prevLeads.length;
      leadsDeltaLabel = `${diff >= 0 ? "+" : ""}${diff} vs ${windowDays}d ant.`;
      leadsDeltaTone = diff > 0 ? "positive" : diff < 0 ? "negative" : "neutral";
    }

    const curDeals = allRealDeals.filter(inCurrent);
    const activeDeals = curDeals.filter(
      (d: any) => !["CLOSED_WON", "CLOSED_LOST"].includes((d.stage || d.status || "").toUpperCase())
    );
    const openDealsCount =
      crmData?.deals !== undefined
        ? activeDeals.length
        : Number(overviewData?.kpis?.open_deals_count ?? crmData?.open_deals_count ?? 0);
    const pipelineValue =
      crmData?.deals !== undefined
        ? activeDeals.reduce((sum: number, d: any) => sum + Number(d.value ?? d.value_brl ?? 0), 0)
        : Number(overviewData?.kpis?.pipeline_value_brl ?? 0);
    const leadsTotalCount =
      crmData?.leads !== undefined
        ? curLeads.length
        : Number(overviewData?.kpis?.leads_total ?? 0);

    return {
      revenueBrl: curFinTotals.rev,
      costBrl: curFinTotals.cost,
      profitBrl: curFinTotals.profit,
      revenueOrigin: curFinTotals.hasImported || curFinTotals.rev > 0 ? "IMPORTED" : "REAL",
      revDeltaLabel,
      revDeltaTone,
      leadsCount: leadsTotalCount,
      leadsDeltaLabel,
      leadsDeltaTone,
      curLeads,
      curDeals,
      openDealsCount,
      pipelineValue,
    };
  }, [allRealFinRecords, allRealLeads, allRealDeals, crmData, financeData, overviewData, period]);

  const campaignsCount = Number(overviewData?.unified_metrics?.marketing?.campaigns_total ?? (marketingData?.campaigns || []).length);
  const readyContentCount = Number(
    overviewData?.unified_metrics?.marketing?.content_factory_ready ??
      (contentFactoryItems || []).filter((c: any) => c.status !== "PUBLISHED" && !c.published_post_id).length
  );
  const pendingApprovals = (approvalsData || []).filter((a: any) => a.status === "PENDING");
  const pendingApprovalsCount = Math.max(
    pendingApprovals.length,
    Number(overviewData?.unified_metrics?.approvals?.pending_total ?? 0)
  );
  const openAlerts = (systemAlerts || []).filter((a: any) => !a.is_resolved && a.status !== "RESOLVED");

  // Pulso consolidado dos 12 Agentes (unificado na Visão geral)
  const agentPulseSummary = useMemo(() => {
    const map = buildNormalizedAgentsMap(agentsData);
    const keys = Object.keys(map);
    const total = keys.length || 12;
    const active = keys.length
      ? keys.filter((k) => map[k]?.enabled !== false && String(map[k]?.autonomy_mode || "").toUpperCase() !== "PAUSED").length
      : 12;
    const costPolicy = String(aiEnginesConfig?.configuration?.cost_policy_mode || "FREE_ONLY").toUpperCase();
    return {
      active,
      total,
      policyLabel: costPolicy === "FREE_ONLY" ? "Trava gratuita ativa" : "Sob aprovação de orçamento",
    };
  }, [agentsData, aiEnginesConfig]);

  // Lógica realista do Growth Score com desconto proporcional por P0/credenciais pendentes e lista exata para 100/100
  const effectiveGrowthScore = useMemo(() => {
    const backendScore = Number(gs.score ?? 0);
    const backendPenalties: Array<{ code?: string; points?: number; label?: string }> = Array.isArray(gs.penalties)
      ? gs.penalties
      : [];
    const hasBackendP0 = backendPenalties.some((p) => p.code === "P0_SECURITY");
    const hasBackendCred = backendPenalties.some((p) => p.code === "PENDING_CREDENTIALS");

    const obState = meData?.active_tenant?.onboarding_state || {};
    const socialAssistedConfirmed = Boolean(obState.social_assisted_mode_confirmed);
    const aiProvList: any[] = Array.isArray(aiEnginesConfig?.providers) ? aiEnginesConfig.providers : [];
    const hasConnectedAi = aiProvList.some(
      (p: any) => p?.status === "CONNECTED" && p?.provider_key !== "pollinations_free"
    );

    const clientP0Active = Boolean(meData?.user?.must_change_password);
    const clientCredAlert = openAlerts.some((a: any) => /credencia/i.test(String(a?.title || "")));
    const integrationsLoaded = Array.isArray(integrationsData) && integrationsData.length > 0;
    const hasConnectedExt = (integrationsData || []).some(
      (i: any) => String(i?.status || "").toUpperCase() === "CONNECTED" && i?.provider_key !== "google_pagespeed_insights"
    );
    const hasVerifiedConn = hasConnectedExt || hasConnectedAi || socialAssistedConfirmed;
    const clientCredPending = integrationsLoaded
      ? clientCredAlert || !hasVerifiedConn
      : hasBackendCred || clientCredAlert;

    let adjusted = backendScore;
    if (clientP0Active && !hasBackendP0) adjusted -= 10;
    if (!clientP0Active && hasBackendP0) adjusted += 10;
    if (clientCredPending && !hasBackendCred) adjusted -= 5;
    if (integrationsLoaded && !clientCredPending && hasBackendCred) adjusted += 5;
    adjusted = Math.max(0, Math.min(100, adjusted));

    const missing: string[] = [];
    if (clientP0Active || hasBackendP0) {
      if (clientP0Active) {
        missing.push("Pendência de Segurança P0: atualize sua senha administrativa padrão (-10 pts).");
      }
    }
    if (clientCredPending || hasBackendCred) {
      missing.push("Credenciais oficiais obrigatórias pendentes (Google/Meta/WhatsApp/IA) (-5 pts).");
    }
    const backendHints: string[] = Array.isArray(gs.missing_to_100)
      ? gs.missing_to_100
      : Array.isArray(gs.next_actions_to_improve)
        ? gs.next_actions_to_improve
        : [];
    for (const h of backendHints) {
      if (!clientP0Active && /segurança p0|senha administrativa/i.test(h)) continue;
      if (!missing.some((m) => m.slice(0, 22) === h.slice(0, 22))) {
        missing.push(h);
      }
    }

    const isAttention = adjusted < 90 || clientP0Active || clientCredPending || hasBackendCred;
    const isCritical = adjusted < 50;
    const statusWord = isCritical ? "Crítico" : isAttention ? "• Atenção" : "Saudável";
    const tone: "positive" | "warning" | "negative" = isCritical ? "negative" : isAttention ? "warning" : "positive";

    return {
      score: adjusted,
      maxScore: gs.max_score || 100,
      statusWord,
      tone,
      missing: adjusted >= 100 ? [] : missing.slice(0, 5),
    };
  }, [gs, meData?.user?.must_change_password, openAlerts, integrationsData]);

  // Onboarding: mostrar barra super discreta SOMENTE quando incompleto (< 100%)
  const totalObSteps = Number(activationData?.total_milestones || 6);
  const currentObStep = Math.min(
    totalObSteps,
    Math.max(1, Number(activationData?.completed_milestones ?? meData?.active_tenant?.onboarding_step ?? 1))
  );
  const isOnboardingComplete = currentObStep >= totalObSteps || Boolean(activationData?.first_value_achieved);

  // Indicadores executivos unificados na Visão geral (Receita, Pipeline, Growth Score realista e Pulso da IA)
  interface ExecutiveKpi {
    key: string;
    label: string;
    value: string;
    delta?: string;
    deltaTone?: "positive" | "warning" | "negative" | "neutral";
    context: string;
    originLabel?: string;
    isImported?: boolean;
    tooltipItems?: string[];
    onClick: () => void;
  }

  const primaryKpis: ExecutiveKpi[] = useMemo(() => {
    const kpis: ExecutiveKpi[] = [];

    const allTimeRevBrl = Number(overviewData?.kpis?.real_revenue ?? financeData?.kpis?.real_revenue ?? 0);
    const hasGlobalRevenue = allTimeRevBrl > 0 || windowStats.revenueBrl > 0 || windowStats.costBrl > 0 || simMode;

    if (hasGlobalRevenue) {
      const originLabel = simMode
        ? "Simulação"
        : windowStats.revenueOrigin === "IMPORTED"
          ? "Importado"
          : windowStats.revenueOrigin === "MIXED"
            ? "Real + Importado"
            : "Dado real";
      kpis.push({
        key: "revenue",
        label: simMode
          ? "Receita simulada"
          : windowStats.revenueOrigin === "IMPORTED"
            ? "Receita importada"
            : "Receita consolidada",
        value: formatBRL(windowStats.revenueBrl),
        delta: windowStats.revDeltaLabel,
        deltaTone: windowStats.revDeltaTone,
        originLabel,
        isImported: !simMode && (windowStats.revenueOrigin === "IMPORTED" || windowStats.revenueOrigin === "MIXED"),
        context:
          windowStats.revenueBrl === 0 && windowStats.costBrl === 0 && period !== "ALL" && allTimeRevBrl > 0
            ? `Sem lançamentos no período • Acumulado: ${formatBRL(allTimeRevBrl)}`
            : `Custos ${formatBRL(windowStats.costBrl)}`,
        onClick: () => onNavigate("finance"),
      });
    } else if (campaignsCount > 0) {
      kpis.push({
        key: "campaigns",
        label: "Campanhas ativas",
        value: String(campaignsCount),
        delta: readyContentCount > 0 ? pluralizePt(readyContentCount, "peça pronta", "peças prontas") : undefined,
        deltaTone: readyContentCount > 0 ? "positive" : "neutral",
        originLabel: "Dado real",
        context: "Campanhas e conteúdos",
        onClick: () => onNavigate("marketing"),
      });
    } else {
      kpis.push({
        key: "revenue_empty",
        label: "Receita registrada",
        value: formatBRL(0),
        originLabel: "Dado real",
        context: "Registrar no Financeiro",
        onClick: () => onNavigate("finance"),
      });
    }

    const contextStr = simMode
      ? `${pluralizePt(windowStats.leadsCount, "lead simulado", "leads simulados")} • ${pluralizePt(windowStats.openDealsCount, "simulação ativa", "simulações ativas")}`
      : `${pluralizePt(windowStats.leadsCount, "lead real", "leads reais")} • ${pluralizePt(windowStats.openDealsCount, "negociação ativa", "negociações ativas")}`;

    kpis.push({
      key: "pipeline",
      label: windowStats.pipelineValue > 0 ? "Pipeline comercial" : "Leads & Negociações",
      value:
        windowStats.pipelineValue > 0
          ? formatBRL(windowStats.pipelineValue)
          : pluralizePt(windowStats.leadsCount, "lead", "leads"),
      delta: windowStats.leadsDeltaLabel,
      deltaTone: windowStats.leadsDeltaTone,
      originLabel: simMode ? "Simulação" : "Dado real",
      context: contextStr,
      onClick: () => onNavigate("commercial"),
    });

    kpis.push({
      key: "growth_score",
      label: "Growth Score",
      value: `${effectiveGrowthScore.score}/${effectiveGrowthScore.maxScore}`,
      delta: effectiveGrowthScore.statusWord,
      deltaTone: effectiveGrowthScore.tone,
      originLabel: "Auditado",
      context:
        effectiveGrowthScore.missing.length > 0
          ? `${effectiveGrowthScore.missing.length} ajuste(s) p/ 100/100`
          : "Diagnóstico em 12 dimensões",
      tooltipItems: effectiveGrowthScore.missing,
      onClick: () => setHealthDrawerOpen(true),
    });

    kpis.push({
      key: "ai_pulse",
      label: "Pulso da IA",
      value: `${agentPulseSummary.active}/${agentPulseSummary.total} ativos`,
      delta: "12 especialistas",
      deltaTone: agentPulseSummary.active === agentPulseSummary.total ? "positive" : "warning",
      originLabel: "Autônomo",
      context: agentPulseSummary.policyLabel,
      onClick: () => onNavigate("ai_team_overview"),
    });

    return kpis;
  }, [
    windowStats,
    campaignsCount,
    readyContentCount,
    effectiveGrowthScore,
    agentPulseSummary,
    onNavigate,
  ]);

  // Seção Central: "Prioridades" — máximo 3 recomendações reais ordenadas por importância
  interface PriorityItem {
    id: string;
    what: string;
    why: string;
    actionLabel: string;
    urgency: "HIGH" | "MEDIUM" | "NORMAL";
    targetView: LegacyMenuId;
    execActionId?: string;
    onCustomAction?: () => void;
  }

  const topPriorities: PriorityItem[] = useMemo(() => {
    const list: PriorityItem[] = [];

    if (pendingApprovalsCount > 0) {
      list.push({
        id: "approvals",
        what: `${pluralizePt(pendingApprovalsCount, "decisão aguarda", "decisões aguardam")} sua aprovação`,
        why: "Publicações ou ações externas estão pausadas até confirmação.",
        actionLabel: "Revisar agora",
        urgency: "HIGH",
        targetView: "approvals",
      });
    }

    if (openAlerts.length > 0) {
      const topAlert = openAlerts[0];
      const alertTitle = String(topAlert?.title || "");
      const isCredentialAlert =
        String(topAlert?.category || "").toUpperCase() === "SOCIAL_API" ||
        /credencia|redes sociais|oauth/i.test(alertTitle);
      const isSecurityAlert = /p0|senha|seguran/i.test(alertTitle);

      list.push({
        id: isCredentialAlert ? "alerts-social-cred" : "alerts",
        what: simplifyTechnicalText(
          alertTitle || `${pluralizePt(openAlerts.length, "alerta ativo", "alertas ativos")} em monitoramento`,
          uiMode
        ),
        why: isCredentialAlert
          ? "Abra as Conexões para colar seu token oficial ou confirmar operação em Modo Assistido."
          : openAlerts.length > 1
            ? `Mais ${pluralizePt(openAlerts.length - 1, "aviso operacional aberto", "avisos operacionais abertos")} em Trabalho.`
            : "Requer verificação rápida para manter a operação contínua.",
        actionLabel: "Verificar",
        urgency: "HIGH",
        targetView: isCredentialAlert ? "settings" : "my_work",
        onCustomAction: isCredentialAlert && onOpenSettingsTab
          ? () => onOpenSettingsTab("connections", "instagram")
          : isSecurityAlert && onOpenPasswordModal
            ? onOpenPasswordModal
            : undefined,
      });
    }

    for (const act of execActions) {
      if (list.length >= 3) break;
      list.push({
        id: act.id,
        what: polishBackendPt(act.what_to_do || ""),
        why: polishBackendPt(simplifyTechnicalText(act.why_do_it || act.expected_result || "Recomendação prioritária de crescimento.", uiMode)),
        actionLabel: "Executar",
        urgency: act.risk === "ALTO" ? "HIGH" : "MEDIUM",
        targetView: act.target_view || "overview",
        execActionId: act.id,
      });
    }

    const newLeadsCount = allRealLeads.filter((l: any) => l.pipeline_stage === "NEW_LEAD").length;
    if (newLeadsCount > 0 && list.length < 3) {
      list.push({
        id: "crm-new-leads",
        what: `Qualificar ${pluralizePt(newLeadsCount, "novo lead", "novos leads")} no CRM`,
        why: "Contatos recentes prontos para abordagem comercial.",
        actionLabel: "Abrir CRM",
        urgency: "MEDIUM",
        targetView: "crm",
      });
    }

    if (opportunities.length > 0 && list.length < 3) {
      const topOp = opportunities[0];
      list.push({
        id: `op-${topOp.id}`,
        what: topOp.name || "Oportunidade prioritária",
        why: simplifyTechnicalText(topOp.description || topOp.estimated_impact || "Gap identificado nos indicadores atuais.", uiMode),
        actionLabel: topOp.next_action_label || "Abrir",
        urgency: topOp.priority === "ALTA" ? "HIGH" : "NORMAL",
        targetView: topOp.target_view || "growth",
      });
    }

    return list.slice(0, 3);
  }, [pendingApprovals.length, openAlerts, execActions, allRealLeads, opportunities, uiMode]);

  // Dados para a ÚNICA visualização principal na Home
  const funnelChartData = useMemo(() => {
    const defs = [
      { key: "NEW_LEAD", label: "Novos leads" },
      { key: "QUALIFICATION", label: "Qualificação" },
      { key: "PROPOSAL", label: "Proposta enviada" },
      { key: "NEGOTIATION", label: "Em negociação" },
      { key: "CLOSED_WON", label: "Venda ganha" },
    ];
    return defs.map((st) => {
      const stLeads = windowStats.curLeads.filter((l: any) => (l.pipeline_stage || "").toUpperCase() === st.key).length;
      const stDeals = windowStats.curDeals.filter((d: any) => (d.stage || d.status || "").toUpperCase() === st.key);
      const stVal = stDeals.reduce((acc: number, d: any) => acc + Number(d.value ?? d.value_brl ?? 0), 0);
      return {
        key: st.key,
        label: st.label,
        count: stDeals.length > 0 ? stDeals.length : stLeads,
        valueLabel: stVal > 0 ? formatBRL(stVal) : undefined,
      };
    });
  }, [windowStats.curLeads, windowStats.curDeals]);

  const hasFunnelActivity = funnelChartData.some((s) => s.count > 0);
  const hasFinancialActivity = windowStats.revenueBrl > 0 || windowStats.costBrl > 0;
  const activeChartMode: "FUNNEL" | "FINANCE" =
    chartViewOverride !== "AUTO"
      ? chartViewOverride
      : hasFinancialActivity && !hasFunnelActivity
        ? "FINANCE"
        : hasFunnelActivity
          ? "FUNNEL"
          : "FINANCE";

  const financialChartData =
    hasFinancialActivity
      ? [
        {
          key: "rev",
          label: windowStats.revenueOrigin === "IMPORTED" ? "Receita importada" : "Receita",
          value: windowStats.revenueBrl,
          displayValue: formatBRL(windowStats.revenueBrl),
          color: "var(--ug-chart-2)",
        },
        {
          key: "cost",
          label: "Custos",
          value: windowStats.costBrl,
          displayValue: formatBRL(windowStats.costBrl),
          color: "var(--ug-chart-4)",
        },
        {
          key: "profit",
          label: "Resultado",
          value: Math.max(0, windowStats.profitBrl),
          displayValue: formatBRL(windowStats.profitBrl),
          color: "var(--ug-chart-1)",
        },
      ]
      : (gs.components || []).slice(0, 4).map((c: any) => ({
        key: c.pillar,
        label: c.pillar,
        value: Number(c.score || 0),
        displayValue: `${c.score}/${c.max}`,
      }));

  const submitAskUnion = async (customPrompt?: string) => {
    const q = (customPrompt ?? askInput).trim();
    if (!q || q.length < 2) {
      showNotice("Escreva pelo menos 2 caracteres para perguntar ao Ask Union.", "warning");
      return;
    }
    setAskBusy(true);
    try {
      const res = await apiFetch(`/api/v1/growth-os/ask-union?data_mode=${encodeURIComponent(dataMode)}`, {
        method: "POST",
        body: JSON.stringify({ prompt: q, auto_execute_safe: false }),
      });
      setAskResult(res);
      if (!customPrompt) setAskInput("");
      await onReload();
    } catch (e: any) {
      showNotice(e?.message || "Erro ao consultar ASK UNION.");
    } finally {
      setAskBusy(false);
    }
  };

  const handleActionDecision = async (actionId: string, decision: "EXECUTE" | "SCHEDULE" | "APPROVE" | "REJECT") => {
    setExecBusyId(`${actionId}:${decision}`);
    try {
      const res = await apiFetch("/api/v1/growth-os/actions/decide", {
        method: "POST",
        body: JSON.stringify({ action_id: actionId, decision }),
      });
      await onReload();
      showNotice(res?.message || "Ação processada.", "success");
    } catch (e: any) {
      showNotice(e?.message || "Erro ao executar ação.", "error");
    } finally {
      setExecBusyId("");
    }
  };

  const handleOpenPriorityExecution = async (item: PriorityItem) => {
    if (item.onCustomAction) {
      item.onCustomAction();
      return;
    }
    if (!item.execActionId) {
      onNavigate(item.targetView);
      return;
    }
    setExecModalState({
      open: true,
      item,
      stepIndex: 0,
      running: true,
      error: "",
      result: null,
    });
    setExecBusyId(`${item.execActionId}:EXECUTE`);
    try {
      setExecModalState((prev) => ({ ...prev, stepIndex: 1 }));
      const res = await apiFetch("/api/v1/growth-os/actions/decide", {
        method: "POST",
        body: JSON.stringify({ action_id: item.execActionId, decision: "EXECUTE" }),
      });
      setExecModalState((prev) => ({ ...prev, stepIndex: 2 }));
      await onReload();
      setExecModalState((prev) => ({
        ...prev,
        stepIndex: 3,
        running: false,
        result: res,
      }));
      showNotice(res?.message || "Ação executada com sucesso.", "success");
    } catch (e: any) {
      const errMsg = e?.message || "Não foi possível concluir a execução.";
      setExecModalState((prev) => ({
        ...prev,
        running: false,
        error: errMsg,
      }));
      showNotice(errMsg, "error");
    } finally {
      setExecBusyId("");
    }
  };

  const periodLabel = period === "7D" ? "Últimos 7 dias" : period === "30D" ? "Últimos 30 dias" : "Todo período";

  if (!overviewData && !commandCenterData) {
    return (
      <div className="max-w-5xl mx-auto space-y-5 sm:space-y-6" aria-busy="true" aria-label="Carregando visão geral">
        <SkeletonMetrics count={3} />
        <SkeletonTable rows={4} cols={3} />
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto space-y-5 sm:space-y-6 ug-fade-in">
      {/* 1. ÁREA SUPERIOR — Título objetivo, Saudação, Data e Período */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <div className="text-xs text-[var(--ug-text-muted)]">
            {greeting}, {firstName} • {todayFormatted}
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--ug-text-primary)]">
            Visão geral
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!isOnboardingComplete && !onboardingDismissed && (
            <button
              type="button"
              onClick={() => setShowOnboardingWizard((v) => !v)}
              className="min-h-[34px] px-3 py-1 rounded-lg border border-[var(--ug-border-subtle)] hover:border-[var(--ug-border)] bg-[var(--ug-surface)] text-xs font-medium text-[var(--ug-text-secondary)] hover:text-[var(--ug-text-primary)] inline-flex items-center gap-1.5 transition"
            >
              <Compass className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Configuração {currentObStep}/{totalObSteps}</span>
            </button>
          )}

          <div
            role="group"
            aria-label="Selecionar período"
            className="inline-flex items-center p-0.5 rounded-lg border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)] text-xs"
          >
            {[
              { id: "7D", label: "7 dias" },
              { id: "30D", label: "30 dias" },
              { id: "ALL", label: "Acumulado" },
            ].map((opt) => (
              <button
                key={opt.id}
                type="button"
                aria-pressed={period === opt.id}
                onClick={() => setPeriod(opt.id as PeriodWindow)}
                className={`min-h-[30px] px-2.5 py-1 rounded-md font-medium transition ${period === opt.id
                  ? "bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-semibold"
                  : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                  }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {showOnboardingWizard && (
        <QuickOnboardingWizard
          meData={meData}
          aiEnginesConfig={aiEnginesConfig}
          apiFetch={apiFetch}
          onReload={onReload}
          onSkip={async () => {
            const tid = meData?.active_tenant?.id;
            if (tid && typeof window !== "undefined") {
              localStorage.setItem(`ug_wizard_done_${tid}`, "1");
            }
            setShowOnboardingWizard(false);
            try {
              await apiFetch("/api/v1/tenants/current", {
                method: "PUT",
                body: JSON.stringify({
                  onboarding_state: { quick_wizard_skipped: true },
                }),
              });
            } catch {
              // ignore non-critical preference save failure
            }
            showNotice("Configuração rápida adiada. Retome quando quiser em Configurações.");
          }}
          onComplete={() => {
            const tid = meData?.active_tenant?.id;
            if (tid && typeof window !== "undefined") {
              localStorage.setItem(`ug_wizard_done_${tid}`, "1");
            }
            setShowOnboardingWizard(false);
          }}
          showNotice={showNotice}
        />
      )}

      {/* 2. INDICADORES PRINCIPAIS — KPIs executivos, Growth Score realista e Pulso da IA */}
      <section aria-label="Indicadores principais">
        <div className="rounded-xl border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[var(--ug-border-subtle)]">
          {primaryKpis.map((kpi) => {
            const deltaTextClass =
              kpi.deltaTone === "positive"
                ? "text-[var(--ug-success-fg)]"
                : kpi.deltaTone === "warning"
                  ? "text-[var(--ug-warning-fg)]"
                  : kpi.deltaTone === "negative"
                    ? "text-[var(--ug-danger-fg)]"
                    : "text-[var(--ug-text-muted)]";
            const hasTooltip = kpi.key === "growth_score" && Array.isArray(kpi.tooltipItems);
            return (
              <div
                key={kpi.key}
                className="relative min-w-0 px-4 py-3.5 md:px-5 md:py-4 text-left flex sm:block items-center justify-between gap-3 sm:space-y-2 hover:bg-[var(--ug-surface-hover)] transition"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 sm:justify-between min-w-0">
                    <span className="text-xs font-medium text-[var(--ug-text-muted)] inline-flex items-center gap-1.5 min-w-0">
                      <button
                        type="button"
                        onClick={kpi.onClick}
                        className="truncate text-left hover:text-[var(--ug-text-primary)] focus:outline-none focus-visible:underline"
                      >
                        {kpi.label}
                      </button>
                      {hasTooltip && (
                        <button
                          type="button"
                          id="ug-growth-score-tooltip-btn"
                          aria-label="Ver o que falta para atingir 100/100"
                          onMouseEnter={() => setGsTooltipOpen(true)}
                          onMouseLeave={() => setGsTooltipOpen(false)}
                          onFocus={() => setGsTooltipOpen(true)}
                          onBlur={() => setGsTooltipOpen(false)}
                          onClick={() => setGsTooltipOpen((v) => !v)}
                          className="p-0.5 rounded text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] transition shrink-0"
                        >
                          <Info className="w-3.5 h-3.5" aria-hidden="true" />
                        </button>
                      )}
                    </span>
                    {kpi.originLabel && (
                      <span
                        className={`inline-flex items-center gap-1.5 text-xs font-medium whitespace-nowrap ${kpi.isImported ? "text-[var(--ug-info-fg)]" : "text-[var(--ug-text-muted)]"
                          }`}
                      >
                        <span
                          className={`w-1.5 h-1.5 rounded-full shrink-0 ${kpi.isImported ? "bg-sky-500" : "bg-[var(--ug-border-strong)]"
                            }`}
                          aria-hidden="true"
                        />
                        <span>{kpi.originLabel}</span>
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-[var(--ug-text-muted)] sm:hidden">
                    {kpi.context}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={kpi.onClick}
                  className="w-full text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded-md"
                >
                  <div className="flex flex-col items-end sm:items-baseline sm:flex-row sm:flex-wrap gap-1 sm:gap-2 shrink-0">
                    <span className="text-xl sm:text-2xl font-semibold tracking-tight text-[var(--ug-text-primary)] tabular-nums leading-none">
                      {kpi.value}
                    </span>
                    {kpi.delta && (
                      <span className={`text-xs font-semibold tabular-nums shrink-0 ${deltaTextClass}`}>
                        {kpi.delta}
                      </span>
                    )}
                  </div>

                  <div className="hidden sm:block text-xs text-[var(--ug-text-muted)] truncate mt-1.5">
                    {kpi.context}
                  </div>
                </button>

                {hasTooltip && gsTooltipOpen && (
                  <div
                    role="tooltip"
                    onClick={(e) => e.stopPropagation()}
                    className="absolute left-2 right-2 top-full mt-1.5 z-40 rounded-xl border border-[var(--ug-border)] ug-surface-elevated p-3 shadow-2xl text-xs space-y-1.5 ug-fade-in"
                  >
                    <div className="font-semibold text-[var(--ug-text-primary)]">
                      {effectiveGrowthScore.missing.length > 0
                        ? "O que falta para atingir 100/100:"
                        : "Score máximo atingido!"}
                    </div>
                    {effectiveGrowthScore.missing.length > 0 ? (
                      <div className="space-y-2">
                        <ul className="list-disc pl-4 space-y-1 text-[11px] text-[var(--ug-text-secondary)] leading-snug">
                          {effectiveGrowthScore.missing.map((reason, idx) => (
                            <li key={idx}>{simplifyTechnicalText(reason, uiMode)}</li>
                          ))}
                        </ul>
                        <div className="pt-1 flex flex-wrap gap-1.5 border-t border-[var(--ug-border-subtle)]">
                          {meData?.user?.must_change_password && onOpenPasswordModal && (
                            <button
                              type="button"
                              onClick={() => {
                                setGsTooltipOpen(false);
                                onOpenPasswordModal();
                              }}
                              className="px-2 py-1 rounded bg-amber-500/15 text-[var(--ug-warning-fg)] hover:bg-amber-500/25 text-[11px] font-medium"
                            >
                              Resolver Senha P0 →
                            </button>
                          )}
                          {onOpenSettingsTab && effectiveGrowthScore.missing.some((m) => /credencia/i.test(m)) && (
                            <button
                              type="button"
                              onClick={() => {
                                setGsTooltipOpen(false);
                                onOpenSettingsTab("connections", "instagram");
                              }}
                              className="px-2 py-1 rounded bg-indigo-500/15 text-[var(--ug-accent-fg)] hover:bg-indigo-500/25 text-[11px] font-medium"
                            >
                              Abrir Conexões →
                            </button>
                          )}
                        </div>
                      </div>
                    ) : (
                      <p className="text-[11px] text-[var(--ug-success-fg)]">
                        Segurança, credenciais e todos os 5 pilares em 100%.
                      </p>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* 3. SEÇÃO CENTRAL — PRIORIDADES (Máximo 3 ações, destaque claro na #1) */}
      <section aria-label="Prioridades" className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
            Prioridades
          </h2>
          <button
            type="button"
            onClick={() => onNavigate("my_work")}
            className="text-xs font-medium text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] inline-flex items-center gap-1 transition"
          >
            <span>Ver fila completa</span>
            <ArrowRight className="w-3 h-3" aria-hidden="true" />
          </button>
        </div>

        {topPriorities.length === 0 ? (
          <div className="rounded-xl border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)] px-5 py-5 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <CheckCircle2 className="w-5 h-5 text-[var(--ug-success-fg)] shrink-0" aria-hidden="true" />
              <div className="min-w-0">
                <div className="text-sm font-medium text-[var(--ug-text-primary)]">Tudo em dia</div>
                <p className="text-xs text-[var(--ug-text-muted)]">
                  Nenhuma aprovação pendente ou alerta crítico neste momento.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("crm")}
              className="min-h-[32px] px-3 py-1.5 rounded-lg border border-[var(--ug-border-subtle)] hover:border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)] transition"
            >
              Abrir CRM
            </button>
          </div>
        ) : (
          <div className="rounded-xl border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)] divide-y divide-[var(--ug-border-subtle)] overflow-hidden">
            {topPriorities.map((item, idx) => {
              const isPrimary = idx === 0;
              const isBusy = Boolean(execBusyId && item.execActionId && execBusyId.startsWith(item.execActionId));
              return (
                <div
                  key={item.id}
                  className={`px-4 sm:px-5 py-3.5 sm:py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 transition ${isPrimary
                    ? "bg-[var(--ug-surface-2)] border-l-2 border-l-[var(--ug-accent)] hover:bg-[var(--ug-surface-hover)]"
                    : "hover:bg-[var(--ug-surface-hover)]"
                    }`}
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <span
                      className={`mt-1.5 w-2 h-2 rounded-full shrink-0 ${isPrimary ? "bg-[var(--ug-accent)]" : "bg-[var(--ug-border-strong)]"
                        }`}
                      aria-hidden="true"
                    />
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-medium text-[var(--ug-text-primary)] leading-snug">
                          {item.what}
                        </span>
                        {isPrimary && (
                          <span className="text-xs font-medium text-[var(--ug-accent-fg)]">
                            • Principal
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-[var(--ug-text-muted)] leading-relaxed line-clamp-2 sm:line-clamp-1">
                        {item.why}
                      </p>
                    </div>
                  </div>

                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleOpenPriorityExecution(item)}
                    className={`self-start sm:self-auto min-h-[32px] px-3.5 py-1.5 rounded-lg text-xs font-medium inline-flex items-center justify-center gap-1.5 shrink-0 transition ${isPrimary
                      ? "bg-indigo-600 hover:bg-indigo-500 text-white shadow-sm"
                      : "border border-[var(--ug-border-subtle)] hover:border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] hover:text-[var(--ug-text-primary)]"
                      }`}
                  >
                    {item.execActionId && (
                      <Play className={`w-3 h-3 ${isPrimary ? "text-white" : "text-[var(--ug-text-muted)]"}`} aria-hidden="true" />
                    )}
                    <span>{isBusy ? "Executando..." : item.actionLabel}</span>
                    {!item.execActionId && (
                      <ArrowRight className={`w-3 h-3 ${isPrimary ? "text-white/90" : "text-[var(--ug-text-muted)]"}`} aria-hidden="true" />
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* 3.5 PAINEL COMPACTO DOS 3 SQUADS DE AGENTES NA VISÃO GERAL */}
      <AgentSquadsCompactPanel
        agentsData={agentsData}
        approvalsData={approvalsData}
        apiFetch={apiFetch}
        onReload={onReload}
        showNotice={showNotice}
      />

      {/* 4. ASK UNION COMPACTO — Barra discreta + resposta sob demanda em Drawer */}
      <section aria-label="Ask Union — Assistente executivo" className="space-y-2">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitAskUnion();
          }}
          className="rounded-xl border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)] px-3 py-1.5 flex items-center gap-2.5 focus-within:border-[var(--ug-accent)] transition"
        >
          <Sparkles className="w-4 h-4 text-[var(--ug-text-muted)] shrink-0" aria-hidden="true" />
          <input
            id="ug-ask-union-input"
            value={askInput}
            onChange={(e) => setAskInput(e.target.value)}
            aria-label="Perguntar ao Ask Union"
            placeholder="Ask Union — pergunte sobre vendas, leads, conteúdo ou automações..."
            className="flex-1 min-w-0 bg-transparent text-sm text-[var(--ug-text-primary)] placeholder:text-[var(--ug-text-muted)] focus:outline-none border-none"
          />
          <button
            type="submit"
            disabled={askBusy || askInput.trim().length < 2}
            className={`min-h-[32px] px-3 py-1.5 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 shrink-0 transition ${askInput.trim().length >= 2
              ? "bg-indigo-600 hover:bg-indigo-500 text-white"
              : "border border-[var(--ug-border-subtle)] bg-[var(--ug-surface-2)] text-[var(--ug-text-muted)] cursor-not-allowed opacity-70"
              }`}
          >
            <Send className="w-3 h-3" aria-hidden="true" />
            <span>{askBusy ? "Analisando..." : "Perguntar"}</span>
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--ug-text-muted)] px-1">
          <span>Sugestões:</span>
          {[
            "Quero vender mais",
            "Divulgar site nas redes",
            "Automatizar novos leads",
          ].map((pill) => (
            <button
              key={pill}
              type="button"
              onClick={() => submitAskUnion(pill)}
              className="hover:text-[var(--ug-text-primary)] underline-offset-2 hover:underline transition"
            >
              {pill}
            </button>
          ))}
        </div>
      </section>

      {/* 5. GRÁFICO PRINCIPAL ÚNICO — Visualização mais relevante para o período */}
      <section aria-label="Análise principal do período" className="rounded-xl border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)] p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-0.5">
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
              {activeChartMode === "FUNNEL"
                ? "Funil comercial"
                : hasFinancialActivity
                  ? "Receita e custos"
                  : "Pilares do negócio"}
            </h2>
            <p className="text-xs text-[var(--ug-text-muted)]">
              {activeChartMode === "FUNNEL"
                ? `Distribuição de oportunidades (${periodLabel.toLowerCase()})`
                : hasFinancialActivity
                  ? `Consolidado financeiro (${periodLabel.toLowerCase()})`
                  : "Pontuação atual nos pilares avaliados"}
            </p>
          </div>

          <div className="flex items-center gap-3">
            {hasFunnelActivity && hasFinancialActivity && (
              <div
                role="group"
                aria-label="Alternar visualização"
                className="inline-flex items-center p-0.5 rounded-lg border border-[var(--ug-border-subtle)] bg-[var(--ug-bg)] text-xs"
              >
                <button
                  type="button"
                  onClick={() => setChartViewOverride("FUNNEL")}
                  className={`px-2.5 py-1 rounded-md font-medium transition ${activeChartMode === "FUNNEL"
                    ? "bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)]"
                    : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                    }`}
                >
                  Funil
                </button>
                <button
                  type="button"
                  onClick={() => setChartViewOverride("FINANCE")}
                  className={`px-2.5 py-1 rounded-md font-medium transition ${activeChartMode === "FINANCE"
                    ? "bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)]"
                    : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                    }`}
                >
                  Financeiro
                </button>
              </div>
            )}
            <button
              type="button"
              onClick={() => onNavigate(activeChartMode === "FUNNEL" ? "commercial" : "reports")}
              className="text-xs font-medium text-[var(--ug-accent-fg)] hover:underline inline-flex items-center gap-1"
            >
              <span>Ver detalhes</span>
              <ArrowRight className="w-3 h-3" aria-hidden="true" />
            </button>
          </div>
        </div>

        {activeChartMode === "FUNNEL" ? (
          <ExecutiveFunnelChart
            stages={funnelChartData}
            ariaLabel="Funil comercial do período"
          />
        ) : (
          <ExecutiveBarChart
            data={financialChartData}
            unitLabel={hasFinancialActivity ? "BRL (R$)" : "Pontos"}
            ariaLabel={hasFinancialActivity ? "Comparativo financeiro do período" : "Pilares do Growth Score"}
          />
        )}
      </section>

      {/* DRAWER ASK UNION (Resposta sob demanda sem poluir a Home) */}
      <Drawer
        open={Boolean(askResult)}
        onClose={() => setAskResult(null)}
        title={`Ask Union — ${askResult?.intent_label || translateEnumLabel(askResult?.intent, "Plano recomendado")}`}
        subtitle={
          simMode
            ? "Resposta baseada nos dados do Modo Simulação"
            : "Resposta gerada com base na fonte única de métricas reais do workspace"
        }
      >
        {askResult && (
          <div className="space-y-4 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-sm text-[var(--ug-text-primary)]">Resposta</span>
              <OriginBadge origin={simMode ? "SIMULATION" : "REAL"} />
            </div>
            <p className="text-sm text-[var(--ug-text-secondary)] leading-relaxed">{askResult.diagnosis}</p>

            {(askResult.plan_steps || []).length > 0 && (
              <div className="space-y-2 pt-2 border-t border-[var(--ug-border-subtle)]">
                <div className="font-semibold text-[var(--ug-text-primary)]">Próximos passos</div>
                <ul className="space-y-1.5 text-[var(--ug-text-secondary)] list-disc pl-4">
                  {askResult.plan_steps.map((st: string, i: number) => (
                    <li key={i}>{simplifyTechnicalText(st, uiMode)}</li>
                  ))}
                </ul>
              </div>
            )}

            {(askResult.suggested_actions || []).length > 0 && (
              <div className="space-y-2 pt-3 border-t border-[var(--ug-border-subtle)]">
                <div className="font-semibold text-[var(--ug-text-primary)]">Ações sugeridas</div>
                <div className="flex flex-wrap gap-2">
                  {askResult.suggested_actions.map((sa: any) => (
                    <div key={sa.id} className="inline-flex items-center gap-1.5">
                      {sa.id !== "act-create-conv-auto" && (
                        <button
                          type="button"
                          disabled={execBusyId === `${sa.id}:EXECUTE`}
                          onClick={() => handleActionDecision(sa.id, "EXECUTE")}
                          className="min-h-[34px] px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium inline-flex items-center gap-1.5"
                        >
                          <Play className="w-3 h-3" aria-hidden="true" />
                          <span>{execBusyId === `${sa.id}:EXECUTE` ? "Executando..." : sa.label}</span>
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          setAskResult(null);
                          onNavigate(sa.target_view);
                        }}
                        className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] text-xs"
                      >
                        {translateEnumLabel(sa.target_view, "Abrir tela")} →
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Drawer>

      <BusinessHealthAndScoreDrawer
        open={healthDrawerOpen}
        onClose={() => setHealthDrawerOpen(false)}
        commandCenter={{
          ...(commandCenterData || {}),
          growth_score: {
            ...gs,
            score: effectiveGrowthScore.score,
            missing_to_100: effectiveGrowthScore.missing,
          },
        }}
        uiMode={uiMode}
      />

      {/* MODAL DE EXECUÇÃO EM TEMPO REAL DE PRIORIDADES */}
      <ModalShell
        open={execModalState.open}
        onClose={() => {
          if (!execModalState.running) {
            setExecModalState((prev) => ({ ...prev, open: false }));
          }
        }}
        title={execModalState.item?.what || "Execução de Ação Prioritária"}
        subtitle="Progresso em tempo real e resultado auditável no workspace"
        icon={
          execModalState.running ? (
            <Loader2 className="w-4 h-4 text-[var(--ug-accent-fg)] animate-spin" aria-hidden="true" />
          ) : execModalState.error ? (
            <XCircle className="w-4 h-4 text-[var(--ug-danger-fg)]" aria-hidden="true" />
          ) : (
            <CheckCircle2 className="w-4 h-4 text-[var(--ug-success-fg)]" aria-hidden="true" />
          )
        }
        maxWidthClass="max-w-lg"
        closeLabel="Fechar painel de execução"
      >
        <div className="space-y-4 text-xs">
          <div className="space-y-2 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] p-3.5">
            {[
              "Validando contexto multi-tenant e regras do workspace",
              "Executando ação no motor autônomo Python",
              "Registrando trilha de auditoria e atualizando indicadores",
            ].map((stepLabel, idx) => {
              const isDone = !execModalState.error && execModalState.stepIndex > idx;
              const isCurrent = execModalState.running && execModalState.stepIndex === idx;
              return (
                <div key={stepLabel} className="flex items-center gap-2.5">
                  {isDone ? (
                    <CheckCircle2 className="w-4 h-4 text-[var(--ug-success-fg)] shrink-0" aria-hidden="true" />
                  ) : isCurrent ? (
                    <Loader2 className="w-4 h-4 text-[var(--ug-accent-fg)] animate-spin shrink-0" aria-hidden="true" />
                  ) : (
                    <span className="w-4 h-4 rounded-full border border-[var(--ug-border)] inline-block shrink-0" aria-hidden="true" />
                  )}
                  <span
                    className={
                      isDone
                        ? "text-[var(--ug-text-primary)] font-medium"
                        : isCurrent
                          ? "text-[var(--ug-accent-fg)] font-medium"
                          : "text-[var(--ug-text-muted)]"
                    }
                  >
                    {stepLabel}
                  </span>
                </div>
              );
            })}
          </div>

          {execModalState.error && (
            <div role="alert" className="p-3 rounded-xl bg-red-500/12 border border-red-500/35 text-[var(--ug-danger-fg)]">
              {execModalState.error}
            </div>
          )}

          {execModalState.result && (
            <div className="space-y-3 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border)] p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[var(--ug-success-fg)]">Execução concluída</span>
                <OriginBadge origin="REAL" />
              </div>
              <p className="text-sm text-[var(--ug-text-primary)] font-medium leading-snug">
                {execModalState.result.message}
              </p>
              {execModalState.result.result && typeof execModalState.result.result === "object" && (
                <div className="grid grid-cols-2 gap-2 pt-2 border-t border-[var(--ug-border-subtle)]">
                  {Object.entries(execModalState.result.result)
                    .filter(([, v]) => ["string", "number", "boolean"].includes(typeof v))
                    .slice(0, 6)
                    .map(([k, v]) => (
                      <div key={k} className="px-2.5 py-1.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)]">
                        <div className="text-[10px] uppercase tracking-wide text-[var(--ug-text-muted)]">
                          {translateEnumLabel(k, k)}
                        </div>
                        <div className="font-semibold text-[var(--ug-text-primary)] truncate tabular-nums">
                          {String(v)}
                        </div>
                      </div>
                    ))}
                </div>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              disabled={execModalState.running}
              onClick={() => setExecModalState((prev) => ({ ...prev, open: false }))}
              className="min-h-[36px] px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-semibold transition"
            >
              {execModalState.running ? "Processando..." : "Concluir"}
            </button>
          </div>
        </div>
      </ModalShell>
    </div>
  );
}
