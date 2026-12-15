"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowRight,
  Bot,
  CalendarClock,
  CheckCircle2,
  Cpu,
  Globe,
  Loader2,
  Moon,
  Play,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  TrendingUp,
} from "lucide-react";
import {
  Drawer,
  EmptyState,
  SkeletonCard,
  SkeletonTable,
  StatusPill,
  ToastTone,
} from "@/components/DesignSystem";
import { LegacyMenuId } from "@/lib/navigation";
import { formatBRL, formatDateBR } from "@/lib/formatters";
import { translateAgentLabel, translateEnumLabel } from "@/lib/plainLanguage";

type DashboardPeriod = "TODAY" | "7D" | "30D" | "90D";

interface SquadDefinition {
  id: "revenue" | "growth" | "ops";
  name: string;
  subtitle: string;
  agentIds: [string, string, string, string];
}

const SQUAD_DEFINITIONS: SquadDefinition[] = [
  {
    id: "revenue",
    name: "Squad Receita",
    subtitle: "Prospecção, Qualificação, Propostas PDF e Follow-up",
    agentIds: ["AGENT_08_SALES", "AGENT_07_GROWTH", "AGENT_06_COPYWRITER", "AGENT_11_CS"],
  },
  {
    id: "growth",
    name: "Squad Crescimento",
    subtitle: "Auditoria SEO, Clusters, Redação Editorial e Estúdio Criativo",
    agentIds: ["AGENT_03_SEO", "AGENT_09_COMPETITIVE", "AGENT_04_SOCIAL", "AGENT_05_CREATIVE"],
  },
  {
    id: "ops",
    name: "Squad Operações",
    subtitle: "Razão Financeiro, Governança LGPD, Curadoria e Orquestrador 24/7",
    agentIds: ["AGENT_10_FINANCE", "AGENT_12_DATA_ANALYST", "AGENT_02_CMO", "AGENT_01_CEO"],
  },
];

function MiniSparkline({
  points,
  tone = "indigo",
  ariaLabel,
}: {
  points: number[];
  tone?: "indigo" | "emerald" | "amber";
  ariaLabel: string;
}) {
  const strokeMap = {
    indigo: "#6366F1",
    emerald: "#10B981",
    amber: "#F59E0B",
  };
  const stroke = strokeMap[tone];
  const safePts = points.length >= 2 ? points : [0, 0];
  const maxVal = Math.max(1, ...safePts);
  const minVal = Math.min(0, ...safePts);
  const span = Math.max(1, maxVal - minVal);
  const w = 96;
  const h = 28;
  const coords = safePts.map((v, i) => {
    const x = (i / Math.max(1, safePts.length - 1)) * w;
    const norm = (v - minVal) / span;
    const y = h - 3 - norm * (h - 6);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-16 h-6 shrink-0" role="img" aria-label={ariaLabel}>
      <polyline
        fill="none"
        stroke={stroke}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={coords.join(" ")}
      />
    </svg>
  );
}

function RevenueVsGoalChart({
  buckets,
}: {
  buckets: Array<{ label: string; realized: number; target: number }>;
}) {
  const maxVal = Math.max(
    1,
    ...buckets.flatMap((b) => [Math.max(0, b.realized), Math.max(0, b.target)])
  );
  return (
    <div className="space-y-2.5" role="region" aria-label="Comparativo de Receita Realizada versus Meta/Projeção">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="font-medium text-[var(--ug-text-secondary)]">
          Receita Realizada vs. Meta / Projeção Ponderada
        </span>
        <div className="flex items-center gap-4 text-[var(--ug-text-muted)]">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-emerald-500" aria-hidden="true" />
            <span>Realizada</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-indigo-500/80" aria-hidden="true" />
            <span>Meta / Projeção</span>
          </span>
        </div>
      </div>

      <div className="grid gap-3 pt-1" style={{ gridTemplateColumns: `repeat(${buckets.length}, minmax(0, 1fr))` }}>
        {buckets.map((b) => {
          const hReal = Math.max(4, Math.round((Math.max(0, b.realized) / maxVal) * 84));
          const hTarget = Math.max(4, Math.round((Math.max(0, b.target) / maxVal) * 84));
          return (
            <div key={b.label} className="flex flex-col items-center gap-1.5 min-w-0">
              <div className="w-full h-24 flex items-end justify-center gap-1.5 px-1 border-b border-[var(--ug-border-subtle)] pb-1">
                <div
                  title={`Realizada (${b.label}): ${formatBRL(b.realized)}`}
                  className="w-4 sm:w-5 rounded-t bg-emerald-500 transition-all duration-300"
                  style={{ height: `${b.realized > 0 ? hReal : 4}px`, opacity: b.realized > 0 ? 1 : 0.25 }}
                />
                <div
                  title={`Meta / Projeção (${b.label}): ${formatBRL(b.target)}`}
                  className="w-4 sm:w-5 rounded-t bg-indigo-500/75 transition-all duration-300"
                  style={{ height: `${b.target > 0 ? hTarget : 4}px`, opacity: b.target > 0 ? 0.9 : 0.2 }}
                />
              </div>
              <span className="text-[11px] font-medium text-[var(--ug-text-muted)] truncate max-w-full">
                {b.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function ExecutiveDashboardWorkspace({
  meData,
  activeTenantId,
  onSelectTenant,
  overviewData,
  ceoData,
  crmData,
  financeData,
  mbDashboard,
  seoData,
  calendarData,
  contentFactoryItems,
  analyticsAttrData,
  integrationsData,
  approvalsData,
  systemAlerts,
  agentsData,
  auditData,
  aiEnginesConfig,
  resourceCosts,
  versionInfo,
  themeMode,
  onToggleTheme,
  loading,
  apiFetch,
  onReload,
  onNavigate,
  showNotice,
}: {
  meData: any;
  activeTenantId: number | null;
  onSelectTenant: (tid: number) => void;
  overviewData: any;
  ceoData: any;
  crmData: any;
  financeData: any;
  mbDashboard: any;
  seoData: any;
  calendarData: any[];
  contentFactoryItems: any[];
  analyticsAttrData: any;
  integrationsData: any[];
  approvalsData: any[];
  systemAlerts: any[];
  agentsData: any;
  auditData: any;
  aiEnginesConfig: any;
  resourceCosts: any;
  versionInfo: any;
  themeMode: "dark" | "light";
  onToggleTheme: () => void;
  loading: boolean;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  onNavigate: (view: LegacyMenuId) => void;
  showNotice: (msg: string, tone?: ToastTone) => void;
}) {
  const [period, setPeriod] = useState<DashboardPeriod>("30D");
  const [selectedSquadId, setSelectedSquadId] = useState<SquadDefinition["id"] | null>(null);
  const [squadLogsByAgent, setSquadLogsByAgent] = useState<Record<string, any[]>>({});
  const [drawerLoading, setDrawerLoading] = useState(false);
  const [busyActionId, setBusyActionId] = useState<string>("");

  const activeTenant = meData?.active_tenant || {};
  const availableTenants: any[] = meData?.available_tenants || [];

  // Sincronização real vs simulação (conforme regra do razão financeiro)
  const finRecordsAll: any[] = Array.isArray(financeData?.records) ? financeData.records : [];
  const dealsAll: any[] = Array.isArray(crmData?.deals) ? crmData.deals : [];
  const leadsAll: any[] = Array.isArray(crmData?.leads) ? crmData.leads : [];

  const isSimulationEnv = useMemo(() => {
    const envLabel = String(versionInfo?.environment || versionInfo?.environment_label || "").toUpperCase();
    if (["SIMULATION", "SANDBOX", "DEMO", "STAGING"].includes(envLabel)) return true;
    const onlySimFin =
      finRecordsAll.length > 0 &&
      finRecordsAll.every((r) => ["SIMULATION", "SANDBOX", "DEMO", "TEST"].includes(String(r.data_origin || "REAL").toUpperCase()));
    const onlySimDeals =
      dealsAll.length > 0 &&
      dealsAll.every((d) => ["SIMULATION", "SANDBOX", "DEMO", "TEST"].includes(String(d.data_origin || "REAL").toUpperCase()));
    return onlySimFin && onlySimDeals;
  }, [versionInfo, finRecordsAll, dealsAll]);

  const [ledgerMode, setLedgerMode] = useState<"PRODUCTION" | "SIMULATION">(
    isSimulationEnv ? "SIMULATION" : "PRODUCTION"
  );

  useEffect(() => {
    setLedgerMode(isSimulationEnv ? "SIMULATION" : "PRODUCTION");
  }, [isSimulationEnv, activeTenant?.id]);

  // Janela temporal única (Hoje / 7d / 30d / 90d)
  const timeWindow = useMemo(() => {
    const now = new Date();
    const nowMs = now.getTime();
    const dayMs = 86400 * 1000;
    const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const days = period === "TODAY" ? 1 : period === "7D" ? 7 : period === "30D" ? 30 : 90;
    const cutoffMs = period === "TODAY" ? startOfToday : nowMs - days * dayMs;
    const prevCutoffMs = cutoffMs - days * dayMs;

    const getTs = (item: any): number | null => {
      const raw = item?.period_date || item?.created_at || item?.updated_at;
      if (!raw) return null;
      const parsed = new Date(raw).getTime();
      return Number.isNaN(parsed) ? null : parsed;
    };

    const inCurrent = (item: any) => {
      const ts = getTs(item);
      if (ts === null) return period !== "TODAY";
      return ts >= cutoffMs;
    };

    const inPrevious = (item: any) => {
      const ts = getTs(item);
      return ts !== null && ts >= prevCutoffMs && ts < cutoffMs;
    };

    return { nowMs, dayMs, days, cutoffMs, prevCutoffMs, getTs, inCurrent, inPrevious };
  }, [period]);

  const matchesOriginMode = useCallback(
    (item: any) => {
      const orig = String(item?.data_origin || "REAL").toUpperCase();
      const isSim = ["SIMULATION", "SANDBOX", "DEMO", "TEST"].includes(orig);
      return ledgerMode === "SIMULATION" ? isSim : !isSim;
    },
    [ledgerMode]
  );

  // Filtragens consistentes sob o filtro global temporal e modo Real vs Simulação
  const metrics = useMemo(() => {
    const filteredFin = finRecordsAll.filter(matchesOriginMode);
    const curFin = filteredFin.filter(timeWindow.inCurrent);
    const prevFin = filteredFin.filter(timeWindow.inPrevious);

    const sumRev = (rows: any[]) =>
      rows.reduce((sum, r) => {
        const k = String(r.record_type || r.type || "").toUpperCase();
        return ["REVENUE", "INCOME", "ENTRADA"].includes(k) ? sum + Number(r.amount ?? r.amount_brl ?? 0) : sum;
      }, 0);

    const confirmedRevenue = sumRev(curFin);
    const prevRevenue = sumRev(prevFin);
    const revDeltaPct =
      prevRevenue > 0 ? Math.round(((confirmedRevenue - prevRevenue) / prevRevenue) * 100) : null;

    const bucketCount = 6;
    const revBuckets: Array<{ label: string; realized: number; target: number }> = [];
    const spanMs = Math.max(timeWindow.dayMs, timeWindow.nowMs - timeWindow.cutoffMs);
    const monthlyGoal = Number(
      (ceoData?.goals || []).find((g: any) => ["MRR", "RECEITA", "REVENUE"].includes(String(g.metric_name || "").toUpperCase()))
        ?.target_value ||
        mbDashboard?.monthly_revenue_goal_brl ||
        crmData?.commercial_summary?.weighted_forecast_brl ||
        0
    );
    const periodTargetTotal = monthlyGoal > 0 ? (monthlyGoal * timeWindow.days) / 30 : 0;
    const perBucketTarget = periodTargetTotal / bucketCount;

    for (let i = 0; i < bucketCount; i++) {
      const bStart = timeWindow.cutoffMs + (spanMs * i) / bucketCount;
      const bEnd = timeWindow.cutoffMs + (spanMs * (i + 1)) / bucketCount;
      const bRealized = curFin.reduce((acc, r) => {
        const ts = timeWindow.getTs(r) ?? timeWindow.cutoffMs;
        if (ts >= bStart && ts <= bEnd) {
          const k = String(r.record_type || r.type || "").toUpperCase();
          if (["REVENUE", "INCOME", "ENTRADA"].includes(k)) {
            return acc + Number(r.amount ?? r.amount_brl ?? 0);
          }
        }
        return acc;
      }, 0);
      const d = new Date(bEnd);
      const lbl =
        period === "TODAY"
          ? `${String(d.getHours()).padStart(2, "0")}h`
          : `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
      revBuckets.push({ label: lbl, realized: bRealized, target: perBucketTarget });
    }

    // Pipeline & Funil
    const filteredDeals = dealsAll.filter(matchesOriginMode);
    const curDeals = filteredDeals.filter(timeWindow.inCurrent);
    const prevDeals = filteredDeals.filter(timeWindow.inPrevious);
    const activeOpenDeals = curDeals.filter(
      (d) => !["CLOSED_WON", "CLOSED_LOST"].includes(String(d.stage || d.status || "").toUpperCase())
    );
    const activePipelineVal = activeOpenDeals.reduce(
      (s, d) => s + Number(d.value ?? d.value_brl ?? 0),
      0
    );
    const prevPipelineVal = prevDeals
      .filter((d) => !["CLOSED_WON", "CLOSED_LOST"].includes(String(d.stage || d.status || "").toUpperCase()))
      .reduce((s, d) => s + Number(d.value ?? d.value_brl ?? 0), 0);
    const pipeDeltaPct =
      prevPipelineVal > 0 ? Math.round(((activePipelineVal - prevPipelineVal) / prevPipelineVal) * 100) : null;

    const dealSparkPoints = Array.from({ length: 6 }, (_, idx) => {
      const bStart = timeWindow.cutoffMs + (spanMs * idx) / 6;
      const bEnd = timeWindow.cutoffMs + (spanMs * (idx + 1)) / 6;
      return activeOpenDeals.reduce((sum, d) => {
        const ts = timeWindow.getTs(d) ?? timeWindow.cutoffMs;
        return ts >= bStart && ts <= bEnd ? sum + Number(d.value ?? d.value_brl ?? 0) : sum;
      }, 0);
    });

    const filteredLeads = leadsAll.filter(matchesOriginMode).filter(timeWindow.inCurrent);
    const qualifiedLeads = filteredLeads.filter(
      (l) =>
        Number(l.lead_score || 0) >= 60 ||
        ["MQL", "SQL", "QUALIFIED"].includes(String(l.qualification_status || "").toUpperCase())
    );
    const proposalsList: any[] = (mbDashboard?.proposals || []).filter(timeWindow.inCurrent);
    const proposalStageDeals = curDeals.filter((d) =>
      ["PROPOSAL", "NEGOTIATION"].includes(String(d.stage || "").toUpperCase())
    );
    const proposalCount = Math.max(proposalsList.length, proposalStageDeals.length);
    const wonDealsCount = curDeals.filter(
      (d) => String(d.stage || d.status || "").toUpperCase() === "CLOSED_WON"
    ).length;

    const convRate = (next: number, prev: number) =>
      prev > 0 ? `${Math.min(100, Math.round((next / prev) * 100))}%` : "—";

    // Tráfego Orgânico (estritamente honesto sem números inventados)
    const connectedGscOrGa = (integrationsData || []).some(
      (it: any) => ["ga4", "google_search_console"].includes(it.provider_key) && it.status === "CONNECTED"
    );
    const organicLeads = filteredLeads.filter((l) =>
      /organic|seo|google|busca/i.test(String(l.source_channel || l.campaign_attribution || ""))
    );
    const seoAudits: any[] = Array.isArray(seoData?.audits) ? seoData.audits : [];
    const curSeoAudits = seoAudits.filter(timeWindow.inCurrent);
    const prevSeoAudits = seoAudits.filter(timeWindow.inPrevious);
    const prevOrganicLeads = leadsAll
      .filter(matchesOriginMode)
      .filter(timeWindow.inPrevious)
      .filter((l) => /organic|seo|google|busca/i.test(String(l.source_channel || "")));
    const organicDeltaPct =
      prevOrganicLeads.length > 0
        ? Math.round(((organicLeads.length - prevOrganicLeads.length) / prevOrganicLeads.length) * 100)
        : prevSeoAudits.length > 0
          ? Math.round(((curSeoAudits.length - prevSeoAudits.length) / prevSeoAudits.length) * 100)
          : null;

    return {
      confirmedRevenue,
      revDeltaPct,
      revBuckets,
      activeOpenDealsCount: activeOpenDeals.length,
      activePipelineVal,
      pipeDeltaPct,
      dealSparkPoints,
      funnel: [
        { key: "lead", label: "Lead", count: filteredLeads.length, convToNext: convRate(qualifiedLeads.length, filteredLeads.length) },
        { key: "qualified", label: "Qualificado", count: qualifiedLeads.length, convToNext: convRate(proposalCount, qualifiedLeads.length) },
        { key: "proposal", label: "Proposta PDF", count: proposalCount, convToNext: convRate(wonDealsCount, proposalCount) },
        { key: "won", label: "Fechado", count: wonDealsCount, convToNext: null },
      ],
      connectedGscOrGa,
      organicLeadsCount: organicLeads.length,
      organicDeltaPct,
      seoAudits,
      curSeoAudits,
    };
  }, [finRecordsAll, dealsAll, leadsAll, mbDashboard, seoData, seoData?.audits, ceoData, crmData, integrationsData, matchesOriginMode, timeWindow, period]);

  // Pulso da IA & Agentes em Squads
  const normalizedAgents = useMemo(() => {
    const raw: any[] = Array.isArray(agentsData) ? agentsData : agentsData?.agents || [];
    const byId: Record<string, any> = {};
    for (const a of raw) {
      const aid = a.agent_id || a.id;
      if (aid) byId[aid] = { ...a, agent_id: aid };
    }
    return byId;
  }, [agentsData]);

  const aiPulse = useMemo(() => {
    const allAgents = Object.values(normalizedAgents);
    const total = allAgents.length || 12;
    const active = allAgents.filter(
      (a: any) => a.enabled !== false && a.autonomy_mode !== "PAUSED"
    ).length;
    const freeOnly = (aiEnginesConfig?.configuration?.cost_policy_mode || "FREE_ONLY") === "FREE_ONLY";
    const dailyCostBrl = freeOnly ? 0 : Number(resourceCosts?.ai_estimated_cost_brl ?? 0);
    const logs: any[] = Array.isArray(auditData?.agent_execution_logs) ? auditData.agent_execution_logs : [];
    const execSpark = Array.from({ length: 6 }, (_, idx) => {
      const bStart = timeWindow.cutoffMs + ((timeWindow.nowMs - timeWindow.cutoffMs) * idx) / 6;
      const bEnd = timeWindow.cutoffMs + ((timeWindow.nowMs - timeWindow.cutoffMs) * (idx + 1)) / 6;
      return logs.filter((lg) => {
        const t = timeWindow.getTs(lg);
        return t !== null && t >= bStart && t <= bEnd;
      }).length;
    });
    return { total, active, freeOnly, dailyCostBrl, execSpark };
  }, [normalizedAgents, aiEnginesConfig, resourceCosts, auditData, timeWindow]);

  // Atenção Executiva (Human-in-the-Loop): no máximo 4 pendências prioritárias
  const hitlQueue = useMemo(() => {
    const items: Array<{
      uid: string;
      kind: "APPROVAL" | "PROPOSAL" | "CONTENT" | "ALERT";
      title: string;
      meta: string;
      rawId?: number;
      targetMenu: LegacyMenuId;
    }> = [];

    for (const ap of approvalsData || []) {
      if (ap.status === "PENDING") {
        items.push({
          uid: `ap-${ap.id}`,
          kind: "APPROVAL",
          title: ap.action_type || ap.title || `Aprovação #${ap.id}`,
          meta: `Agente ${translateAgentLabel(ap.requested_by_agent || ap.agent_id)} • Aguardando decisão`,
          rawId: ap.id,
          targetMenu: "approvals",
        });
      }
    }
    for (const pr of mbDashboard?.proposals || []) {
      if (["DRAFT", "GENERATED", "PENDING"].includes(String(pr.status || "").toUpperCase())) {
        items.push({
          uid: `pr-${pr.id}`,
          kind: "PROPOSAL",
          title: `Proposta PDF: ${pr.title || pr.client_name || `#${pr.id}`}`,
          meta: `${formatBRL(pr.total_value_brl || pr.value_brl || 0)} • Pronta para envio`,
          targetMenu: "multibusiness",
        });
      }
    }
    for (const cal of calendarData || []) {
      if (["PENDING", "PENDING_APPROVAL", "DRAFT"].includes(String(cal.approval_status || cal.status || "").toUpperCase())) {
        items.push({
          uid: `cal-${cal.id}`,
          kind: "CONTENT",
          title: cal.title || `Conteúdo ${cal.platform || ""}`,
          meta: `${cal.platform || "Editorial"} • Aguardando revisão`,
          targetMenu: "social",
        });
      }
    }
    for (const al of systemAlerts || []) {
      if (!al.is_resolved && al.status !== "RESOLVED") {
        items.push({
          uid: `al-${al.id}`,
          kind: "ALERT",
          title: al.title || "Alerta operacional",
          meta: translateEnumLabel(al.severity || "HIGH"),
          targetMenu: "operational247",
        });
      }
    }
    return items.slice(0, 4);
  }, [approvalsData, mbDashboard, calendarData, systemAlerts]);

  // Tração Orgânica & Calendário Editorial
  const seoAndEditorial = useMemo(() => {
    const latestAudit = metrics.seoAudits[0];
    const seoScore = latestAudit?.overall_score !== undefined ? Number(latestAudit.overall_score) : null;
    const clusters: any[] = Array.isArray(seoData?.keyword_clusters) ? seoData.keyword_clusters : [];
    const articles: any[] = Array.isArray(seoData?.articles) ? seoData.articles : [];

    const nowDate = new Date();
    const monthStart = new Date(nowDate.getFullYear(), nowDate.getMonth(), 1).getTime();
    const publishedArticlesCount = articles.filter((a) => {
      const ts = timeWindow.getTs(a) ?? monthStart;
      return ts >= monthStart;
    }).length;
    const publishedSocialCount = [...(calendarData || []), ...(contentFactoryItems || [])].filter((item) => {
      const pub = item.published_at || item.created_at;
      const st = String(item.status || "").toUpperCase();
      if (!pub || (st && !["PUBLISHED", "COMPLETED", "APPROVED", "EXECUTED"].includes(st) && !item.published_at)) {
        return false;
      }
      const t = new Date(pub).getTime();
      return !Number.isNaN(t) && t >= monthStart;
    }).length;
    const publishedThisMonth = publishedArticlesCount + publishedSocialCount;

    const upcomingCalendar = [...(calendarData || [])]
      .filter((c) => String(c.status || "").toUpperCase() !== "CANCELLED")
      .sort((a, b) => {
        const ta = new Date(a.scheduled_for || a.created_at || 0).getTime();
        const tb = new Date(b.scheduled_for || b.created_at || 0).getTime();
        return ta - tb;
      })
      .slice(0, 2);

    return {
      seoScore,
      clusters,
      topClusters: clusters.slice(0, 3),
      publishedThisMonth,
      upcomingCalendar,
    };
  }, [metrics.seoAudits, seoData, calendarData, contentFactoryItems, timeWindow]);

  // Estatísticas das últimas 24h por Squad
  const squadStats24h = useMemo(() => {
    const logs: any[] = Array.isArray(auditData?.agent_execution_logs) ? auditData.agent_execution_logs : [];
    const cut24h = Date.now() - 86400 * 1000;
    const map: Record<string, number> = { revenue: 0, growth: 0, ops: 0 };
    for (const sq of SQUAD_DEFINITIONS) {
      const ids = new Set(sq.agentIds);
      map[sq.id] = logs.filter((lg) => {
        if (!ids.has(lg.agent_id)) return false;
        const ts = lg.created_at ? new Date(lg.created_at).getTime() : 0;
        return !Number.isNaN(ts) && ts >= cut24h;
      }).length;
    }
    return map;
  }, [auditData]);

  const handleOpenSquadDrawer = async (sqId: SquadDefinition["id"]) => {
    setSelectedSquadId(sqId);
    const sq = SQUAD_DEFINITIONS.find((s) => s.id === sqId);
    if (!sq) return;
    setDrawerLoading(true);
    try {
      const results = await Promise.all(
        sq.agentIds.map((aid) =>
          apiFetch(`/api/v1/agents/execution-logs?agent_id=${encodeURIComponent(aid)}&limit=3`)
            .then((r) => [aid, r?.logs || []] as const)
            .catch(() => [aid, []] as const)
        )
      );
      setSquadLogsByAgent((prev) => ({
        ...prev,
        ...Object.fromEntries(results),
      }));
    } finally {
      setDrawerLoading(false);
    }
  };

  const handleQuickApprove = async (reqId: number) => {
    setBusyActionId(`ap-${reqId}`);
    try {
      await apiFetch(`/api/v1/approvals/${reqId}/decide`, {
        method: "POST",
        body: JSON.stringify({
          decision: "APPROVE",
          review_notes: "Aprovação rápida no Dashboard Executivo",
          confirmation_token: meData?.high_impact_confirmation_token || "CONFIRMED_BY_HUMAN",
        }),
      });
      await onReload();
      showNotice("Aprovação concluída com sucesso!", "success");
    } catch (err: any) {
      showNotice(err?.message || "Não foi possível aprovar a solicitação.", "error");
    } finally {
      setBusyActionId("");
    }
  };

  const handleToggleAgent = async (agentId: string, currentlyEnabled: boolean) => {
    setBusyActionId(`toggle-${agentId}`);
    try {
      await apiFetch(`/api/v1/agents/${agentId}/config`, {
        method: "PATCH",
        body: JSON.stringify({
          enabled: !currentlyEnabled,
          autonomy_mode: !currentlyEnabled ? "APPROVAL" : "PAUSED",
        }),
      });
      await onReload();
      showNotice(`${translateAgentLabel(agentId)} ${!currentlyEnabled ? "ativado" : "pausado"}!`, "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao alterar estado do agente.", "error");
    } finally {
      setBusyActionId("");
    }
  };

  const handleExecuteAgentNow = async (agentId: string) => {
    setBusyActionId(`exec-${agentId}`);
    try {
      await apiFetch(`/api/v1/agents/${agentId}/execute`, {
        method: "POST",
        body: JSON.stringify({ task_name: "execute_primary_mission" }),
      });
      if (selectedSquadId) await handleOpenSquadDrawer(selectedSquadId);
      await onReload();
      showNotice(`${translateAgentLabel(agentId)} executado com sucesso!`, "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao executar agente agora.", "error");
    } finally {
      setBusyActionId("");
    }
  };

  const activeSquad = SQUAD_DEFINITIONS.find((s) => s.id === selectedSquadId) || null;
  const isInitialLoading = loading && !overviewData && !crmData && !financeData;

  return (
    <div className="max-w-7xl mx-auto space-y-6 ug-fade-in">
      {/* 1. HEADER EXECUTIVO & CONTROLES GLOBAIS FIXO */}
      <section
        aria-label="Controles globais do Dashboard Executivo"
        className="sticky top-12 z-20 ug-card rounded-2xl px-4 py-3 flex flex-wrap items-center justify-between gap-3 backdrop-blur-md"
      >
        <div className="flex flex-wrap items-center gap-3 min-w-0">
          <div className="space-y-0.5 min-w-0">
            <h1 className="text-base sm:text-lg font-semibold tracking-tight text-[var(--ug-text-primary)] truncate">
              Dashboard Executivo
            </h1>
          </div>

          {availableTenants.length > 0 ? (
            <select
              id="ug-dash-tenant-select"
              aria-label="Workspace ativo"
              value={activeTenantId || activeTenant?.id || ""}
              onChange={(e) => onSelectTenant(Number(e.target.value))}
              className="min-h-[34px] max-w-[220px] rounded-lg border border-[var(--ug-border)] bg-[var(--ug-bg)] px-2.5 py-1 text-xs font-medium text-[var(--ug-text-primary)] truncate"
            >
              {availableTenants.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.brand_name || t.name}
                </option>
              ))}
            </select>
          ) : (
            <span className="px-2.5 py-1 rounded-lg border border-[var(--ug-border)] bg-[var(--ug-bg)] text-xs font-medium text-[var(--ug-text-primary)] truncate max-w-[200px]">
              {activeTenant?.brand_name || activeTenant?.name || "Workspace"}
            </span>
          )}

          <button
            id="ug-dash-mode-badge"
            type="button"
            onClick={() => setLedgerMode((m) => (m === "PRODUCTION" ? "SIMULATION" : "PRODUCTION"))}
            title="Alternar leitura do razão financeiro (Real vs. Simulação)"
            className={`min-h-[30px] inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-medium transition ${
              ledgerMode === "SIMULATION"
                ? "bg-amber-500/15 border-amber-500/40 text-[var(--ug-warning-fg)]"
                : "bg-emerald-500/12 border-emerald-500/35 text-[var(--ug-success-fg)]"
            }`}
          >
            <span
              aria-hidden="true"
              className={`w-2 h-2 rounded-full ${ledgerMode === "SIMULATION" ? "bg-amber-400" : "bg-emerald-400"}`}
            />
            <span>{ledgerMode === "SIMULATION" ? "Modo Simulação" : "Modo Produção"}</span>
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {/* Filtro Temporal Global Único */}
          <div
            role="group"
            aria-label="Filtro temporal global"
            className="inline-flex items-center p-0.5 rounded-lg border border-[var(--ug-border)] bg-[var(--ug-bg)] text-xs"
          >
            {[
              { id: "TODAY", label: "Hoje" },
              { id: "7D", label: "7d" },
              { id: "30D", label: "30d" },
              { id: "90D", label: "90d" },
            ].map((opt) => (
              <button
                key={opt.id}
                type="button"
                aria-pressed={period === opt.id}
                onClick={() => setPeriod(opt.id as DashboardPeriod)}
                className={`min-h-[30px] px-2.5 py-1 rounded-md font-medium transition ${
                  period === opt.id
                    ? "bg-indigo-600 text-white font-semibold"
                    : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => onNavigate("settings")}
            aria-label="Abrir Configurações do Sistema"
            className="min-h-[34px] px-2.5 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)] hover:text-[var(--ug-text-primary)] inline-flex items-center gap-1.5 transition"
          >
            <Settings className="w-3.5 h-3.5" aria-hidden="true" />
            <span className="hidden sm:inline">Configurações</span>
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={themeMode === "dark" ? "Ativar Modo Claro" : "Ativar Modo Escuro"}
            className="min-h-[34px] min-w-[34px] px-2.5 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)] inline-flex items-center gap-1.5 transition"
          >
            {themeMode === "dark" ? (
              <Sun className="w-3.5 h-3.5 text-[var(--ug-warning-fg)]" aria-hidden="true" />
            ) : (
              <Moon className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
            )}
            <span className="hidden md:inline">{themeMode === "dark" ? "Claro" : "Escuro"}</span>
          </button>
        </div>
      </section>

      {/* 2. LINHA 1: 4 HERO KPI CARDS (VISÃO DE 5 SEGUNDOS) */}
      <section aria-label="Indicadores executivos principais" className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5 lg:gap-6">
        {isInitialLoading ? (
          <>
            <SkeletonCard lines={3} />
            <SkeletonCard lines={3} />
            <SkeletonCard lines={3} />
            <SkeletonCard lines={3} />
          </>
        ) : (
          <>
            {/* KPI 1: Receita Confirmada */}
            <div className="ug-card rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-[var(--ug-text-muted)]">Receita Confirmada</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold tabular-nums ${
                    metrics.revDeltaPct === null
                      ? "bg-[var(--ug-surface-2)] text-[var(--ug-text-muted)]"
                      : metrics.revDeltaPct >= 0
                        ? "bg-emerald-500/12 text-[var(--ug-success-fg)]"
                        : "bg-amber-500/12 text-[var(--ug-warning-fg)]"
                  }`}
                >
                  {metrics.revDeltaPct === null ? "Sem base ant." : `${metrics.revDeltaPct >= 0 ? "+" : ""}${metrics.revDeltaPct}%`}
                </span>
              </div>
              <div className="flex items-end justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-xl 2xl:text-2xl font-bold tracking-tight text-[var(--ug-text-primary)] tabular-nums whitespace-nowrap">
                    {formatBRL(metrics.confirmedRevenue)}
                  </div>
                  <div className="text-xs text-[var(--ug-text-muted)] mt-1">
                    {ledgerMode === "SIMULATION" ? "Cenário simulado" : "Lançamentos reais no período"}
                  </div>
                </div>
                <MiniSparkline
                  points={metrics.revBuckets.map((b) => b.realized)}
                  tone="emerald"
                  ariaLabel="Tendência de receita confirmada"
                />
              </div>
            </div>

            {/* KPI 2: Pipeline Ativo */}
            <div className="ug-card rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-[var(--ug-text-muted)]">Pipeline Ativo</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold tabular-nums ${
                    metrics.pipeDeltaPct === null
                      ? "bg-indigo-500/12 text-[var(--ug-accent-fg)]"
                      : metrics.pipeDeltaPct >= 0
                        ? "bg-emerald-500/12 text-[var(--ug-success-fg)]"
                        : "bg-amber-500/12 text-[var(--ug-warning-fg)]"
                  }`}
                >
                  {metrics.pipeDeltaPct === null
                    ? `${metrics.activeOpenDealsCount} oport.`
                    : `${metrics.pipeDeltaPct >= 0 ? "+" : ""}${metrics.pipeDeltaPct}%`}
                </span>
              </div>
              <div className="flex items-end justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-xl 2xl:text-2xl font-bold tracking-tight text-[var(--ug-text-primary)] tabular-nums whitespace-nowrap">
                    {formatBRL(metrics.activePipelineVal)}
                  </div>
                  <div className="text-xs text-[var(--ug-text-muted)] mt-1 tabular-nums">
                    {metrics.activeOpenDealsCount}{" "}
                    {metrics.activeOpenDealsCount === 1 ? "oportunidade em aberto" : "oportunidades em aberto"}
                  </div>
                </div>
                <MiniSparkline
                  points={metrics.dealSparkPoints}
                  tone="indigo"
                  ariaLabel="Tendência do pipeline comercial"
                />
              </div>
            </div>

            {/* KPI 3: Tráfego Orgânico */}
            <div className="ug-card rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-[var(--ug-text-muted)]">Tráfego Orgânico</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold tabular-nums ${
                    metrics.connectedGscOrGa && (metrics.organicDeltaPct ?? 0) >= 0
                      ? "bg-emerald-500/12 text-[var(--ug-success-fg)]"
                      : "bg-[var(--ug-surface-2)] text-[var(--ug-text-muted)]"
                  }`}
                >
                  {metrics.organicDeltaPct !== null
                    ? `${metrics.organicDeltaPct >= 0 ? "+" : ""}${metrics.organicDeltaPct}%`
                    : metrics.connectedGscOrGa
                      ? "Estável"
                      : "GA4/GSC pendente"}
                </span>
              </div>
              <div className="flex items-end justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-xl 2xl:text-2xl font-bold tracking-tight text-[var(--ug-text-primary)] tabular-nums whitespace-nowrap">
                    {metrics.connectedGscOrGa
                      ? `${Number(analyticsAttrData?.organic_sessions || metrics.organicLeadsCount || 0)} ${
                          Number(analyticsAttrData?.organic_sessions || metrics.organicLeadsCount || 0) === 1
                            ? "sessão"
                            : "sessões"
                        }`
                      : `${metrics.organicLeadsCount} ${metrics.organicLeadsCount === 1 ? "lead" : "leads"}`}
                  </div>
                  <div className="text-xs text-[var(--ug-text-muted)] mt-1 truncate">
                    {metrics.connectedGscOrGa
                      ? "Sessões orgânicas verificadas"
                      : "Capturas orgânicas • Conecte GA4/GSC"}
                  </div>
                </div>
                <MiniSparkline
                  points={metrics.curSeoAudits.slice(0, 6).map((a: any) => Number(a.overall_score || 0))}
                  tone="indigo"
                  ariaLabel="Tendência orgânica"
                />
              </div>
            </div>

            {/* KPI 4: Pulso da IA */}
            <div className="ug-card rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-[var(--ug-text-muted)]">Pulso da IA</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                    aiPulse.freeOnly
                      ? "bg-emerald-500/12 text-[var(--ug-success-fg)]"
                      : "bg-amber-500/15 text-[var(--ug-warning-fg)]"
                  }`}
                >
                  {aiPulse.freeOnly ? "Trava Gratuita" : "Aprovação Ativa"}
                </span>
              </div>
              <div className="flex items-end justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-xl 2xl:text-2xl font-bold tracking-tight text-[var(--ug-text-primary)] tabular-nums whitespace-nowrap">
                    {aiPulse.active}/{aiPulse.total} ativos
                  </div>
                  <div className="text-xs text-[var(--ug-text-muted)] mt-1 tabular-nums">
                    Gasto est.: {formatBRL(aiPulse.dailyCostBrl)}/dia
                  </div>
                </div>
                <MiniSparkline
                  points={aiPulse.execSpark}
                  tone={aiPulse.freeOnly ? "emerald" : "amber"}
                  ariaLabel="Atividade dos agentes de IA"
                />
              </div>
            </div>
          </>
        )}
      </section>

      {/* 3. LINHA 2: MOTOR DE RECEITA & PIPELINE (8 COL) + ATENÇÃO EXECUTIVA (4 COL) */}
      <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-12 gap-5 lg:gap-6">
        {/* Esquerda (8 colunas) */}
        <div className="md:col-span-2 xl:col-span-8 ug-card rounded-2xl p-5 sm:p-6 space-y-5 flex flex-col justify-between">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
                <TrendingUp className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Motor de Receita &amp; Pipeline</span>
              </h2>
              <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
                Desempenho realizado contra metas do período e conversão entre etapas comerciais.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("crm")}
              className="min-h-[32px] px-2.5 py-1 rounded-lg hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-accent-fg)] inline-flex items-center gap-1 transition"
            >
              <span>Abrir CRM</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>

          {!crmData && !financeData && loading ? (
            <SkeletonTable rows={3} cols={4} />
          ) : metrics.confirmedRevenue === 0 &&
            metrics.activePipelineVal === 0 &&
            metrics.funnel.every((f) => f.count === 0) ? (
            <EmptyState
              icon={<TrendingUp className="w-5 h-5" />}
              title="Nenhum movimento comercial neste período"
              description="Cadastre leads no CRM ou registre receitas no financeiro para acompanhar metas e conversões em tempo real."
              actionLabel="Cadastrar Lead no CRM"
              onAction={() => onNavigate("crm")}
            />
          ) : (
            <div className="space-y-5">
              <RevenueVsGoalChart buckets={metrics.revBuckets} />

              {/* Mini-funil horizontal: Lead -> Qualificado -> Proposta PDF -> Fechado */}
              <div className="pt-4 border-t border-[var(--ug-border-subtle)] space-y-2.5">
                <div className="text-xs font-medium text-[var(--ug-text-secondary)]">
                  Funil Comercial &amp; Conversão entre Etapas
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  {metrics.funnel.map((st) => (
                    <div
                      key={st.key}
                      className="p-3 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="text-[11px] font-medium text-[var(--ug-text-muted)] truncate">
                          {st.label}
                        </div>
                        <div className="text-lg font-bold text-[var(--ug-text-primary)] tabular-nums">
                          {st.count}
                        </div>
                      </div>
                      {st.convToNext !== null && (
                        <span className="px-2 py-0.5 rounded-md bg-[var(--ug-accent-soft)] text-[11px] font-semibold text-[var(--ug-accent-fg)] tabular-nums shrink-0">
                          {st.convToNext} →
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Direita (4 colunas) — Atenção Executiva Human-in-the-Loop */}
        <div className="md:col-span-2 xl:col-span-4 ug-card rounded-2xl p-5 sm:p-6 space-y-4 flex flex-col">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                Atenção Executiva
              </h2>
              <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
                Decisões humanas prioritárias (Human-in-the-Loop)
              </p>
            </div>
            {hitlQueue.length > 0 && (
              <span className="px-2 py-0.5 rounded-full bg-amber-500/15 text-xs font-semibold text-[var(--ug-warning-fg)] tabular-nums">
                {hitlQueue.length}
              </span>
            )}
          </div>

          {!approvalsData && loading ? (
            <SkeletonTable rows={3} cols={2} />
          ) : hitlQueue.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center p-6 rounded-xl border border-dashed border-[var(--ug-border-subtle)] bg-[var(--ug-bg)] space-y-2">
              <div className="w-10 h-10 rounded-full bg-emerald-500/12 flex items-center justify-center text-[var(--ug-success-fg)]">
                <CheckCircle2 className="w-5 h-5" aria-hidden="true" />
              </div>
              <p className="text-xs font-medium text-[var(--ug-text-primary)]">
                Operação autônoma em dia. Nenhuma aprovação pendente.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5 flex-1">
              {hitlQueue.map((item) => {
                const isBusy = busyActionId === item.uid;
                return (
                  <div
                    key={item.uid}
                    className="p-3 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-2"
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-[var(--ug-text-primary)] truncate">
                        {item.title}
                      </div>
                      <div className="text-[11px] text-[var(--ug-text-muted)] truncate mt-0.5">
                        {item.meta}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {item.kind === "APPROVAL" && item.rawId ? (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => void handleQuickApprove(item.rawId!)}
                          className="min-h-[30px] px-2.5 py-1 rounded-md bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white text-[11px] font-semibold inline-flex items-center gap-1 transition"
                        >
                          {isBusy && <Loader2 className="w-3 h-3 animate-spin" aria-hidden="true" />}
                          <span>Aprovar</span>
                        </button>
                      ) : null}
                      <button
                        type="button"
                        onClick={() => onNavigate(item.targetMenu)}
                        className="min-h-[30px] px-2.5 py-1 rounded-md border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] text-[11px] font-medium transition"
                      >
                        Revisar
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>

      {/* 4. LINHA 3: TRAÇÃO ORGÂNICA & SEO (6 COL) + 12 AGENTES POR SQUAD (6 COL) */}
      <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-12 gap-5 lg:gap-6">
        {/* Esquerda (6 colunas) — Tração Orgânica & Calendário Editorial */}
        <div className="md:col-span-1 xl:col-span-6 ug-card rounded-2xl p-5 sm:p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
                <Globe className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Tração Orgânica &amp; Calendário Editorial</span>
              </h2>
              <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
                Saúde técnica de busca, clusters prioritários e próximas entregas editoriais.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("seo")}
              className="min-h-[32px] px-2.5 py-1 rounded-lg hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-accent-fg)] inline-flex items-center gap-1 transition"
            >
              <span>Abrir Estúdio SEO</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>

          {!seoData && loading ? (
            <SkeletonTable rows={3} cols={3} />
          ) : (
            <div className="space-y-4">
              {/* 3 Mini-indicadores no topo */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="p-3 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)]">
                  <div className="text-[11px] text-[var(--ug-text-muted)]">Score Técnico SEO</div>
                  <div className="text-lg font-bold text-[var(--ug-text-primary)] tabular-nums mt-0.5">
                    {seoAndEditorial.seoScore !== null ? `${seoAndEditorial.seoScore}/100` : "—"}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)]">
                  <div className="text-[11px] text-[var(--ug-text-muted)]">Keywords no Top 3</div>
                  <div className="text-lg font-bold text-[var(--ug-text-primary)] tabular-nums mt-0.5">
                    {metrics.connectedGscOrGa ? Number(seoData?.top3_keywords_count || 0) : "GSC pendente"}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)]">
                  <div className="text-[11px] text-[var(--ug-text-muted)]">Publicados no mês</div>
                  <div className="text-lg font-bold text-[var(--ug-success-fg)] tabular-nums mt-0.5">
                    {seoAndEditorial.publishedThisMonth}
                  </div>
                </div>
              </div>

              {/* 3 Clusters & 2 Entregas Agendadas */}
              {seoAndEditorial.topClusters.length === 0 && seoAndEditorial.upcomingCalendar.length === 0 ? (
                <EmptyState
                  icon={<Globe className="w-5 h-5" />}
                  title="Nenhuma auditoria ou cluster de SEO mapeado"
                  description="Execute a auditoria técnica do seu site ou descubra clusters de busca para alimentar o calendário editorial."
                  actionLabel="Executar Primeira Auditoria SEO"
                  onAction={() => onNavigate("seo")}
                />
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div className="space-y-2">
                    <div className="font-semibold text-[var(--ug-text-secondary)]">
                      Top 3 Clusters em Crescimento
                    </div>
                    {seoAndEditorial.topClusters.length === 0 ? (
                      <div className="p-3 rounded-xl border border-dashed border-[var(--ug-border-subtle)] text-[var(--ug-text-muted)]">
                        Sem clusters cadastrados.{" "}
                        <button type="button" onClick={() => onNavigate("seo")} className="text-[var(--ug-accent-fg)] hover:underline">
                          Descobrir →
                        </button>
                      </div>
                    ) : (
                      seoAndEditorial.topClusters.map((kc: any) => (
                        <div
                          key={kc.id}
                          className="p-2.5 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-0.5"
                        >
                          <div className="font-semibold text-[var(--ug-text-primary)] truncate">
                            {kc.seed_keyword}
                          </div>
                          <div className="text-[11px] text-[var(--ug-text-muted)] flex items-center justify-between gap-2">
                            <span>{translateEnumLabel(kc.search_intent)}</span>
                            <span className="tabular-nums">
                              {(kc.long_tail_keywords || []).length} variações
                            </span>
                          </div>
                        </div>
                      ))
                    )}
                  </div>

                  <div className="space-y-2">
                    <div className="font-semibold text-[var(--ug-text-secondary)]">
                      Próximas 2 Entregas Editoriais
                    </div>
                    {seoAndEditorial.upcomingCalendar.length === 0 ? (
                      <div className="p-3 rounded-xl border border-dashed border-[var(--ug-border-subtle)] text-[var(--ug-text-muted)]">
                        Nenhuma entrega agendada.{" "}
                        <button type="button" onClick={() => onNavigate("social")} className="text-[var(--ug-accent-fg)] hover:underline">
                          Agendar →
                        </button>
                      </div>
                    ) : (
                      seoAndEditorial.upcomingCalendar.map((item: any) => (
                        <div
                          key={item.id}
                          className="p-2.5 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-0.5"
                        >
                          <div className="font-semibold text-[var(--ug-text-primary)] truncate">
                            {item.title || "Conteúdo editorial"}
                          </div>
                          <div className="text-[11px] text-[var(--ug-text-muted)] flex items-center justify-between gap-2">
                            <span>{translateEnumLabel(item.platform || "BLOG_SEO")}</span>
                            <span className="inline-flex items-center gap-1 tabular-nums">
                              <CalendarClock className="w-3 h-3" aria-hidden="true" />
                              {item.scheduled_for ? formatDateBR(item.scheduled_for) : "A definir"}
                            </span>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Direita (6 colunas) — Orquestração dos 12 Agentes em 3 Squads */}
        <div className="md:col-span-1 xl:col-span-6 ug-card rounded-2xl p-5 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
                <Bot className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Orquestração dos 12 Agentes</span>
              </h2>
              <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
                Agrupamento em 3 Squads especializados. Clique em Gerenciar para controlar ou executar.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("settings")}
              className="text-xs font-medium text-[var(--ug-accent-fg)] hover:underline"
            >
              Governança completa →
            </button>
          </div>

          {!agentsData && loading ? (
            <SkeletonTable rows={3} cols={3} />
          ) : (
            <div className="space-y-3">
              {SQUAD_DEFINITIONS.map((squad) => {
                const tasks24h = squadStats24h[squad.id] || 0;
                return (
                  <div
                    key={squad.id}
                    className="p-4 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] hover:border-[var(--ug-border)] flex flex-col sm:flex-row sm:items-center justify-between gap-3 transition"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-semibold text-[var(--ug-text-primary)]">
                          {squad.name}
                        </span>
                        {/* 4 Bolinhas de Status por Squad */}
                        <div className="inline-flex items-center gap-1.5" aria-label={`Status dos 4 agentes do ${squad.name}`}>
                          {squad.agentIds.map((aid) => {
                            const ag = normalizedAgents[aid];
                            const mode = String(ag?.autonomy_mode || "APPROVAL").toUpperCase();
                            const enabled = ag?.enabled !== false && mode !== "PAUSED";
                            const dotClass = !enabled
                              ? "bg-[var(--ug-text-muted)] opacity-50"
                              : mode === "AUTO"
                                ? "bg-emerald-500"
                                : "bg-amber-400";
                            const stateWord = !enabled
                              ? "Pausado"
                              : mode === "AUTO"
                                ? "Ativo (Automático)"
                                : "Aprovação Humana";
                            return (
                              <span
                                key={aid}
                                title={`${translateAgentLabel(aid)}: ${stateWord}`}
                                aria-label={`${translateAgentLabel(aid)}: ${stateWord}`}
                                className={`w-2.5 h-2.5 rounded-full ${dotClass}`}
                              />
                            );
                          })}
                        </div>
                      </div>
                      <p className="text-xs text-[var(--ug-text-muted)] line-clamp-1">{squad.subtitle}</p>
                    </div>

                    <div className="flex items-center justify-between sm:justify-end gap-3 shrink-0">
                      <span className="text-xs text-[var(--ug-text-secondary)] tabular-nums">
                        <strong>{tasks24h}</strong> tarefas / 24h
                      </span>
                      <button
                        type="button"
                        onClick={() => void handleOpenSquadDrawer(squad.id)}
                        className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-semibold text-[var(--ug-text-primary)] inline-flex items-center gap-1.5 transition"
                      >
                        <Cpu className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                        <span>Gerenciar</span>
                      </button>
                    </div>
                  </div>
                );
              })}

              <div className="flex flex-wrap items-center gap-4 pt-1 text-[11px] text-[var(--ug-text-muted)]">
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-emerald-500" aria-hidden="true" />
                  Ativo (Automático)
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-amber-400" aria-hidden="true" />
                  Aguardando Aprovação / Supervisão
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-[var(--ug-text-muted)] opacity-50" aria-hidden="true" />
                  Pausado
                </span>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Drawer Lateral (Slide-over) do Squad Selecionado */}
      <Drawer
        open={Boolean(activeSquad)}
        onClose={() => setSelectedSquadId(null)}
        title={activeSquad ? `${activeSquad.name} — 4 Especialistas` : "Gerenciar Squad"}
        subtitle={activeSquad?.subtitle}
        widthClass="max-w-xl"
      >
        {activeSquad && (
          <div className="space-y-4">
            <div className="p-3 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] flex items-center justify-between text-xs">
              <span className="inline-flex items-center gap-1.5 text-[var(--ug-text-secondary)]">
                <ShieldCheck className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Alterações sincronizam diretamente com a governança do workspace.</span>
              </span>
              <Sparkles className="w-3.5 h-3.5 text-[var(--ug-accent-fg)] shrink-0" aria-hidden="true" />
            </div>

            {activeSquad.agentIds.map((aid) => {
              const ag = normalizedAgents[aid] || { agent_id: aid, role: "" };
              const enabled = ag.enabled !== false && ag.autonomy_mode !== "PAUSED";
              const mode = String(ag.autonomy_mode || "APPROVAL").toUpperCase();
              const logs = squadLogsByAgent[aid] || [];
              const toggleBusy = busyActionId === `toggle-${aid}`;
              const execBusy = busyActionId === `exec-${aid}`;

              return (
                <div
                  key={aid}
                  className="p-4 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border)] space-y-3 text-xs"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-sm text-[var(--ug-text-primary)]">
                          {translateAgentLabel(aid)}
                        </span>
                        <StatusPill
                          status={!enabled ? "BLOCKED" : mode === "AUTO" ? "EXECUTED" : "PENDING"}
                          label={!enabled ? "Pausado" : mode === "AUTO" ? "Automático" : "Supervisão"}
                        />
                      </div>
                      <p className="text-[var(--ug-text-muted)] leading-snug">{ag.role || "Especialista autônomo"}</p>
                    </div>

                    <button
                      type="button"
                      role="switch"
                      aria-checked={enabled}
                      disabled={toggleBusy}
                      aria-label={`${enabled ? "Pausar" : "Ativar"} agente ${translateAgentLabel(aid)}`}
                      onClick={() => void handleToggleAgent(aid, enabled)}
                      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors ${
                        enabled ? "bg-emerald-600" : "bg-[var(--ug-surface-hover)]"
                      }`}
                    >
                      <span
                        className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow transition ${
                          enabled ? "translate-x-4" : "translate-x-0"
                        }`}
                      />
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[var(--ug-border-subtle)]">
                    <button
                      type="button"
                      disabled={execBusy}
                      onClick={() => void handleExecuteAgentNow(aid)}
                      className="min-h-[32px] px-3 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold inline-flex items-center gap-1.5 transition"
                    >
                      {execBusy ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Play className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      <span>{execBusy ? "Executando..." : "Executar Agora"}</span>
                    </button>

                    <span className="text-[11px] text-[var(--ug-text-muted)] tabular-nums inline-flex items-center gap-1">
                      <Activity className="w-3 h-3" aria-hidden="true" />
                      {ag.executions_count || 0} execuções totais
                    </span>
                  </div>

                  {/* Últimos logs rápidos */}
                  <div className="p-2.5 rounded-lg bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-1">
                    <div className="text-[11px] font-medium text-[var(--ug-text-secondary)]">Últimos logs</div>
                    {drawerLoading && logs.length === 0 ? (
                      <div className="text-[11px] text-[var(--ug-text-muted)]">Carregando registros...</div>
                    ) : logs.length === 0 ? (
                      <div className="text-[11px] text-[var(--ug-text-muted)]">Nenhuma execução recente registrada.</div>
                    ) : (
                      logs.slice(0, 3).map((lg: any) => (
                        <div key={lg.id} className="flex items-center justify-between gap-2 text-[11px] text-[var(--ug-text-muted)]">
                          <span className="truncate text-[var(--ug-text-secondary)]">{lg.task_name}</span>
                          <span className="tabular-nums shrink-0">
                            {lg.duration_ms}ms • {translateEnumLabel(lg.status)}
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Drawer>
    </div>
  );
}
