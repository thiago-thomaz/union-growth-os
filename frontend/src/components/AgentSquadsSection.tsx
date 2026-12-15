"use client";

import React, { useMemo, useState } from "react";
import { Activity, Cpu, Loader2, Play, ShieldCheck, Sparkles } from "lucide-react";
import { Drawer, StatusPill, ToastTone } from "@/components/DesignSystem";
import { translateAgentLabel, translateEnumLabel } from "@/lib/plainLanguage";

export interface SquadDefinition {
  id: "revenue" | "growth" | "ops";
  name: string;
  shortLabels: string;
  subtitle: string;
  agentIds: [string, string, string, string];
}

export const SQUAD_DEFINITIONS: SquadDefinition[] = [
  {
    id: "revenue",
    name: "Squad Receita",
    shortLabels: "Prospecção, Qualificação, Propostas PDF, Follow-up",
    subtitle: "Prospecção, Qualificação, Propostas PDF e Follow-up",
    agentIds: ["AGENT_08_SALES", "AGENT_07_GROWTH", "AGENT_06_COPYWRITER", "AGENT_11_CS"],
  },
  {
    id: "growth",
    name: "Squad Crescimento",
    shortLabels: "Auditoria SEO, Clusters, Redação Editorial, Estúdio Criativo",
    subtitle: "Auditoria SEO, Clusters, Redação Editorial e Estúdio Criativo",
    agentIds: ["AGENT_03_SEO", "AGENT_09_COMPETITIVE", "AGENT_04_SOCIAL", "AGENT_05_CREATIVE"],
  },
  {
    id: "ops",
    name: "Squad Operações",
    shortLabels: "Razão Financeiro, Governança LGPD, Curadoria, Orquestrador 24/7",
    subtitle: "Razão Financeiro, Governança LGPD, Curadoria e Orquestrador 24/7",
    agentIds: ["AGENT_10_FINANCE", "AGENT_12_DATA_ANALYST", "AGENT_02_CMO", "AGENT_01_CEO"],
  },
];

export function buildNormalizedAgentsMap(agentsData: any): Record<string, any> {
  const list: any[] = Array.isArray(agentsData)
    ? agentsData
    : Array.isArray(agentsData?.agents)
      ? agentsData.agents
      : [];
  const map: Record<string, any> = {};
  for (const ag of list) {
    const id = ag?.agent_id || ag?.id;
    if (id) map[id] = ag;
  }
  return map;
}

export function resolveAgentDotState(
  ag: any,
  pendingApprovalAgents: Set<string>,
  agentId: string
): {
  dotClass: string;
  label: string;
  stateKey: "ACTIVE" | "APPROVAL" | "PAUSED";
} {
  const mode = String(ag?.autonomy_mode || "APPROVAL").toUpperCase();
  const enabled = ag?.enabled !== false && mode !== "PAUSED";
  if (!enabled) {
    return { dotClass: "bg-[var(--ug-text-muted)] opacity-50", label: "Pausado", stateKey: "PAUSED" };
  }
  if (pendingApprovalAgents.has(agentId)) {
    return { dotClass: "bg-amber-400", label: "Aguardando aprovação", stateKey: "APPROVAL" };
  }
  return {
    dotClass: "bg-emerald-500",
    label: mode === "AUTO" ? "Ativo (Automático)" : "Ativo (Supervisionado)",
    stateKey: "ACTIVE",
  };
}

export function SquadManagementDrawer({
  squad,
  normalizedAgents,
  pendingApprovalAgents,
  logsByAgent,
  loadingLogs,
  busyActionId,
  onClose,
  onToggleAgent,
  onExecuteAgent,
}: {
  squad: SquadDefinition | null;
  normalizedAgents: Record<string, any>;
  pendingApprovalAgents: Set<string>;
  logsByAgent: Record<string, any[]>;
  loadingLogs: boolean;
  busyActionId: string;
  onClose: () => void;
  onToggleAgent: (agentId: string, currentlyEnabled: boolean) => Promise<void>;
  onExecuteAgent: (agentId: string) => Promise<void>;
}) {
  return (
    <Drawer
      open={Boolean(squad)}
      onClose={onClose}
      title={squad ? `${squad.name} — 4 Especialistas` : "Gerenciar Squad"}
      subtitle={squad?.subtitle}
      widthClass="max-w-xl"
    >
      {squad && (
        <div className="space-y-4">
          <div className="p-3 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] flex items-center justify-between text-xs">
            <span className="inline-flex items-center gap-1.5 text-[var(--ug-text-secondary)]">
              <ShieldCheck className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Alterações sincronizam diretamente com a governança do workspace.</span>
            </span>
            <Sparkles className="w-3.5 h-3.5 text-[var(--ug-accent-fg)] shrink-0" aria-hidden="true" />
          </div>

          {squad.agentIds.map((aid) => {
            const ag = normalizedAgents[aid] || { agent_id: aid, role: "" };
            const enabled = ag.enabled !== false && ag.autonomy_mode !== "PAUSED";
            const dotState = resolveAgentDotState(ag, pendingApprovalAgents, aid);
            const logs = logsByAgent[aid] || [];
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
                        status={
                          dotState.stateKey === "PAUSED"
                            ? "BLOCKED"
                            : dotState.stateKey === "APPROVAL"
                              ? "PENDING"
                              : "EXECUTED"
                        }
                        label={dotState.label}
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
                    onClick={() => void onToggleAgent(aid, enabled)}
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
                    onClick={() => void onExecuteAgent(aid)}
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
                    {ag.executions_today || 0} hoje • {ag.executions_count || 0} totais
                  </span>
                </div>

                <div className="p-2.5 rounded-lg bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-1">
                  <div className="text-[11px] font-medium text-[var(--ug-text-secondary)]">Últimos logs</div>
                  {loadingLogs && logs.length === 0 ? (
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
  );
}

/** Bloco horizontal compacto dos 3 Squads de Agentes para a Visão geral. */
export function AgentSquadsCompactPanel({
  agentsData,
  approvalsData,
  apiFetch,
  onReload,
  showNotice,
}: {
  agentsData: any;
  approvalsData?: any[];
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  showNotice: (msg: string, tone?: ToastTone) => void;
}) {
  const [selectedSquadId, setSelectedSquadId] = useState<SquadDefinition["id"] | null>(null);
  const [logsByAgent, setLogsByAgent] = useState<Record<string, any[]>>({});
  const [loadingLogs, setLoadingLogs] = useState(false);
  const [busyActionId, setBusyActionId] = useState("");

  const normalizedAgents = useMemo(() => buildNormalizedAgentsMap(agentsData), [agentsData]);

  const pendingApprovalAgents = useMemo(() => {
    const s = new Set<string>();
    for (const ap of approvalsData || []) {
      if (String(ap?.status || "").toUpperCase() === "PENDING" && ap?.agent_id) {
        s.add(String(ap.agent_id));
      }
    }
    return s;
  }, [approvalsData]);

  const activeTotal = useMemo(() => {
    const keys = Object.keys(normalizedAgents);
    if (keys.length === 0) return { active: 12, total: 12 };
    const active = keys.filter(
      (k) => normalizedAgents[k]?.enabled !== false && String(normalizedAgents[k]?.autonomy_mode || "").toUpperCase() !== "PAUSED"
    ).length;
    return { active, total: keys.length };
  }, [normalizedAgents]);

  const openSquadDrawer = async (sqId: SquadDefinition["id"]) => {
    setSelectedSquadId(sqId);
    const sq = SQUAD_DEFINITIONS.find((s) => s.id === sqId);
    if (!sq) return;
    setLoadingLogs(true);
    try {
      const entries = await Promise.all(
        sq.agentIds.map((aid) =>
          apiFetch(`/api/v1/agents/execution-logs?agent_id=${encodeURIComponent(aid)}&limit=3`)
            .then((r) => [aid, r?.logs || []] as const)
            .catch(() => [aid, []] as const)
        )
      );
      setLogsByAgent((prev) => ({ ...prev, ...Object.fromEntries(entries) }));
    } finally {
      setLoadingLogs(false);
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
      showNotice(`${translateAgentLabel(agentId)} ${!currentlyEnabled ? "ativado" : "pausado"}.`, "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao alterar estado do agente.", "error");
    } finally {
      setBusyActionId("");
    }
  };

  const handleExecuteAgent = async (agentId: string) => {
    setBusyActionId(`exec-${agentId}`);
    try {
      await apiFetch(`/api/v1/agents/${agentId}/execute`, {
        method: "POST",
        body: JSON.stringify({ task_name: "execute_primary_mission" }),
      });
      if (selectedSquadId) await openSquadDrawer(selectedSquadId);
      await onReload();
      showNotice(`${translateAgentLabel(agentId)} executado com sucesso.`, "success");
    } catch (err: any) {
      showNotice(err?.message || "Erro ao executar agente.", "error");
    } finally {
      setBusyActionId("");
    }
  };

  const activeSquad = SQUAD_DEFINITIONS.find((s) => s.id === selectedSquadId) || null;

  return (
    <section aria-label="Operação Autônoma (12 Agentes)" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
            Operação Autônoma (12 Agentes)
          </h2>
          <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] text-[var(--ug-text-secondary)] tabular-nums">
            {activeTotal.active}/{activeTotal.total} ativos
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--ug-text-muted)]">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-500" aria-hidden="true" />
            Ativo
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-amber-400" aria-hidden="true" />
            Aguardando aprovação
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-[var(--ug-text-muted)] opacity-50" aria-hidden="true" />
            Pausado
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {SQUAD_DEFINITIONS.map((squad) => {
          const execToday = squad.agentIds.reduce(
            (sum, aid) => sum + Number(normalizedAgents[aid]?.executions_today || 0),
            0
          );
          return (
            <button
              key={squad.id}
              type="button"
              onClick={() => void openSquadDrawer(squad.id)}
              aria-label={`Gerenciar ${squad.name}`}
              className="group text-left rounded-xl border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)] hover:bg-[var(--ug-surface-hover)] hover:border-[var(--ug-border)] px-4 py-3.5 transition space-y-2.5 cursor-pointer"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-[var(--ug-text-primary)] truncate">
                  {squad.name}
                </span>
                <div className="inline-flex items-center gap-1.5 shrink-0" aria-label={`Status dos 4 agentes do ${squad.name}`}>
                  {squad.agentIds.map((aid) => {
                    const ag = normalizedAgents[aid];
                    const dot = resolveAgentDotState(ag, pendingApprovalAgents, aid);
                    return (
                      <span
                        key={aid}
                        title={`${translateAgentLabel(aid)}: ${dot.label}`}
                        aria-label={`${translateAgentLabel(aid)}: ${dot.label}`}
                        className={`w-2.5 h-2.5 rounded-full ${dot.dotClass}`}
                      />
                    );
                  })}
                </div>
              </div>

              <div className="flex items-center justify-between gap-2 text-[11px] text-[var(--ug-text-muted)]">
                <span className="tabular-nums">
                  <strong className="text-[var(--ug-text-secondary)] font-semibold">{execToday}</strong>{" "}
                  {execToday === 1 ? "execução hoje" : "execuções hoje"}
                </span>
                <span className="inline-flex items-center gap-1 text-[var(--ug-accent-fg)] font-medium opacity-85 group-hover:opacity-100 transition">
                  <Cpu className="w-3 h-3" aria-hidden="true" />
                  <span>Gerenciar</span>
                </span>
              </div>
            </button>
          );
        })}
      </div>

      <SquadManagementDrawer
        squad={activeSquad}
        normalizedAgents={normalizedAgents}
        pendingApprovalAgents={pendingApprovalAgents}
        logsByAgent={logsByAgent}
        loadingLogs={loadingLogs}
        busyActionId={busyActionId}
        onClose={() => setSelectedSquadId(null)}
        onToggleAgent={handleToggleAgent}
        onExecuteAgent={handleExecuteAgent}
      />
    </section>
  );
}
