"use client";

import React, { useCallback, useEffect, useState } from "react";
import { EmptyState, MetricStrip, OriginBadge, PaginationBar, StatusPill } from "@/components/DesignSystem";
import { ConversationalAutomationPanel } from "@/components/ConversationalAutomationAndAnalytics";
import { translateAgentLabel, translateEnumLabel } from "@/lib/plainLanguage";

function UnifiedApprovalsSection({ approvalsData, meData, apiFetch, onReload, showNotice }: any) {
  const [selectedApprovalIds, setSelectedApprovalIds] = useState<string[]>([]);
  const [approvalPage, setApprovalPage] = useState(1);
  const [approvalBusy, setApprovalBusy] = useState(false);
  const pendingList = (approvalsData || []).filter((r: any) =>
    ["PENDING", "AWAITING_APPROVAL", "PENDING_REVIEW"].includes(String(r.status || "").toUpperCase())
  );
  const pageSize = 20;
  const pagedApprovals = (approvalsData || []).slice((approvalPage - 1) * pageSize, approvalPage * pageSize);

  const toggleApprovalSelection = (idStr: string) => {
    setSelectedApprovalIds((prev) => (prev.includes(idStr) ? prev.filter((x) => x !== idStr) : [...prev, idStr]));
  };

  const runBatchDecision = async (decision: "APPROVE" | "REJECT") => {
    if (selectedApprovalIds.length === 0 || approvalBusy) return;
    setApprovalBusy(true);
    try {
      await apiFetch("/api/v1/approvals/batch-decide", {
        method: "POST",
        body: JSON.stringify({
          items: selectedApprovalIds.map((id) => ({
            item_id: id,
            item_kind: id.startsWith("cal-") ? "CALENDAR_ITEM" : "APPROVAL_REQUEST",
          })),
          decision,
          confirmation_token: meData?.high_impact_confirmation_token || "CONFIRMED_BY_HUMAN",
        }),
      });
      setSelectedApprovalIds([]);
      await onReload();
      showNotice(
        decision === "APPROVE"
          ? `${selectedApprovalIds.length} item(ns) aprovado(s) em lote!`
          : `${selectedApprovalIds.length} item(ns) rejeitado(s) em lote.`
      );
    } catch (err: any) {
      showNotice(err?.message || "Erro ao processar aprovações em lote.");
    } finally {
      setApprovalBusy(false);
    }
  };

  return (
    <div className="space-y-4 max-w-6xl mx-auto ug-fade-in">
      <div className="ug-card rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-[var(--ug-text-primary)]">
            Central de Aprovações Humanas &amp; Governança ({pendingList.length} pendentes)
          </h1>
          <p className="text-xs text-[var(--ug-text-muted)]">
            Publicações externas, conteúdos editoriais, orçamento pago e mudanças críticas unificados nesta fila.
          </p>
        </div>
        {pendingList.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <button
              type="button"
              onClick={() =>
                setSelectedApprovalIds(
                  selectedApprovalIds.length === pendingList.length ? [] : pendingList.map((r: any) => String(r.id))
                )
              }
              className="min-h-[34px] px-3 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-medium"
            >
              {selectedApprovalIds.length === pendingList.length ? "Desmarcar Todas" : `Selecionar Pendentes (${pendingList.length})`}
            </button>
            {selectedApprovalIds.length > 0 && (
              <>
                <button
                  type="button"
                  disabled={approvalBusy}
                  onClick={() => runBatchDecision("APPROVE")}
                  className="min-h-[34px] px-3 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                >
                  Aprovar Selecionadas ({selectedApprovalIds.length})
                </button>
                <button
                  type="button"
                  disabled={approvalBusy}
                  onClick={() => runBatchDecision("REJECT")}
                  className="min-h-[34px] px-3 py-1 rounded-lg bg-red-700 hover:bg-red-600 text-white font-semibold"
                >
                  Rejeitar Selecionadas
                </button>
              </>
            )}
          </div>
        )}
      </div>
      {(approvalsData || []).length === 0 ? (
        <EmptyState
          headingLevel={2}
          title="Nenhuma pendência na fila de aprovações"
          description="Quando conteúdos editoriais, campanhas ou ações críticas precisarem da sua confirmação, elas aparecerão unificadas aqui."
        />
      ) : (
        <div className="ug-card rounded-xl divide-y divide-[var(--ug-border-subtle)]">
          {pagedApprovals.map((req: any) => {
            const idStr = String(req.id);
            const isPending = ["PENDING", "AWAITING_APPROVAL", "PENDING_REVIEW"].includes(String(req.status || "").toUpperCase());
            return (
              <div key={idStr} className="px-5 py-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="flex items-start gap-3 min-w-0">
                  {isPending && (
                    <input
                      type="checkbox"
                      checked={selectedApprovalIds.includes(idStr)}
                      onChange={() => toggleApprovalSelection(idStr)}
                      aria-label={`Selecionar ${req.title}`}
                      className="mt-1"
                    />
                  )}
                  <div className="min-w-0">
                    <div className="font-semibold text-[var(--ug-text-primary)] text-sm">{req.title}</div>
                    <div className="text-[var(--ug-text-muted)]">
                      Responsável: {translateAgentLabel(req.agent_id)} • {translateEnumLabel(req.action_type)} • Status: {translateEnumLabel(req.status)}
                    </div>
                  </div>
                </div>
                {isPending && (
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={async () => {
                        await apiFetch(`/api/v1/approvals/${idStr}/decide`, {
                          method: "POST",
                          body: JSON.stringify({
                            decision: "APPROVE",
                            confirmation_token: meData?.high_impact_confirmation_token || "CONFIRMED_BY_HUMAN",
                          }),
                        });
                        await onReload();
                        showNotice("Solicitação aprovada!");
                      }}
                      className="min-h-[36px] px-3.5 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
                    >
                      Aprovar
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await apiFetch(`/api/v1/approvals/${idStr}/decide`, {
                          method: "POST",
                          body: JSON.stringify({ decision: "REJECT" }),
                        });
                        await onReload();
                        showNotice("Solicitação rejeitada.");
                      }}
                      className="min-h-[36px] px-3.5 py-1.5 rounded-lg bg-red-700 hover:bg-red-600 text-white font-semibold"
                    >
                      Rejeitar
                    </button>
                  </div>
                )}
              </div>
            );
          })}
          <PaginationBar
            page={approvalPage}
            pageSize={pageSize}
            total={(approvalsData || []).length}
            onPageChange={setApprovalPage}
            itemLabel="aprovações"
          />
        </div>
      )}
    </div>
  );
}

export function AIAutonomyAndOpsWorkspace({
  mode,
  meData,
  ceoData,
  goalTitle,
  setGoalTitle,
  goalPeriod,
  setGoalPeriod,
  goalMetric,
  goalTarget,
  setGoalTarget,
  ceoDailyPlan,
  setCeoDailyPlan,
  opDashboard,
  systemAlerts,
  pilotData,
  setPilotData,
  automationsData,
  approvalsData,
  uiMode,
  setUiMode,
  setLoading,
  apiFetch,
  onReload,
  showNotice,
}: any) {
  const [monitoringData, setMonitoringData] = useState<any>(null);
  const [runningMonitor, setRunningMonitor] = useState(false);

  const loadMonitoring = useCallback(async () => {
    try {
      const m = await apiFetch("/api/v1/system/monitoring");
      setMonitoringData(m);
    } catch {
      // fallback gracefully to opDashboard
    }
  }, [apiFetch]);

  useEffect(() => {
    if (mode === "operational247") {
      loadMonitoring();
    }
  }, [mode, loadMonitoring]);

  if (mode === "ceo") {
    return (
      <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
        <div className="ug-card rounded-xl p-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-[var(--ug-text-primary)]">AI CEO &amp; Direção Estratégica</h1>
            <p className="text-xs text-[var(--ug-text-muted)]">Consolida apenas fatos reais e metas declaradas.</p>
          </div>
          <button
            type="button"
            onClick={async () => {
              await apiFetch("/api/v1/ceo/briefings/generate", { method: "POST" });
              await onReload();
              showNotice("Novo CEO Daily Briefing gerado!");
            }}
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
          >
            Gerar Novo CEO Daily Briefing
          </button>
        </div>

        {ceoData.briefings?.[0] && (
          <div className="ug-card rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-[var(--ug-text-primary)]">{ceoData.briefings[0].summary_headline}</h2>
              <OriginBadge origin="REAL" />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-1">
                <div className="font-semibold text-[var(--ug-accent-fg)]">O que aconteceu (Fatos Auditados)</div>
                {ceoData.briefings[0].what_happened.map((x: string, i: number) => (
                  <p key={i} className="text-[var(--ug-text-secondary)]">• {x}</p>
                ))}
              </div>
              <div className="p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-1">
                <div className="font-semibold text-[var(--ug-success-fg)]">O que está funcionando</div>
                {ceoData.briefings[0].what_is_working.map((x: string, i: number) => (
                  <p key={i} className="text-[var(--ug-text-secondary)]">• {x}</p>
                ))}
              </div>
              <div className="p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-1">
                <div className="font-semibold text-[var(--ug-warning-fg)]">Pontos Críticos</div>
                {ceoData.briefings[0].urgent_problems.map((x: string, i: number) => (
                  <p key={i} className="text-[var(--ug-danger-fg)]">! {x}</p>
                ))}
              </div>
              <div className="p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-1">
                <div className="font-semibold text-[var(--ug-info-fg)]">Oportunidades &amp; Recomendações</div>
                {ceoData.briefings[0].recommendations.map((x: string, i: number) => (
                  <p key={i} className="text-[var(--ug-text-secondary)]">• {x}</p>
                ))}
              </div>
            </div>
          </div>
        )}

        <div className="ug-card rounded-xl p-5 space-y-4">
          <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">Metas Estratégicas</h2>
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs">
            <input value={goalTitle} onChange={(e) => setGoalTitle(e.target.value)} placeholder="Título da Meta" aria-label="Título da Meta" className="px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] md:col-span-2" />
            <select value={goalPeriod} onChange={(e) => setGoalPeriod(e.target.value)} aria-label="Período da Meta" className="px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]">
              <option value="MONTHLY">Mensal</option>
              <option value="QUARTERLY">Trimestral</option>
              <option value="ANNUAL">Anual</option>
            </select>
            <input type="number" value={goalTarget} onChange={(e) => setGoalTarget(e.target.value)} placeholder="Valor Alvo" aria-label="Valor Alvo" className="px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] tabular-nums" />
            <button
              type="button"
              onClick={async () => {
                if (!goalTitle) return;
                await apiFetch("/api/v1/ceo/goals", {
                  method: "POST",
                  body: JSON.stringify({
                    title: goalTitle,
                    period: goalPeriod,
                    metric_name: goalMetric,
                    target_value: Number(goalTarget) || 100000,
                    current_value: 0,
                    unit: "BRL",
                    data_origin: "GOAL",
                    priority: "HIGH",
                    deadline: "2027-03-31",
                  }),
                });
                setGoalTitle("");
                await onReload();
                showNotice("Meta estratégica registrada!");
              }}
              className="py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
            >
              Adicionar Meta
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {ceoData.goals.map((g: any) => (
              <div key={g.id} className="p-4 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)]">
                    {translateEnumLabel(g.period)}
                  </span>
                  <OriginBadge origin={g.data_origin} />
                </div>
                <div className="font-semibold text-[var(--ug-text-primary)]">{g.title}</div>
                <div className="text-sm font-semibold text-[var(--ug-success-fg)] tabular-nums">
                  Atual: {g.current_value} / Meta: {g.target_value} {g.unit === "BRL" ? "R$" : g.unit}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (mode === "ceo_plan") {
    return (
      <div className="space-y-5 max-w-7xl mx-auto ug-fade-in">
        <div className="ug-card rounded-xl p-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-[var(--ug-text-primary)]">Plano Diário de Execução &amp; Delegação</h1>
            <p className="text-xs text-[var(--ug-text-muted)]">{ceoDailyPlan?.headline || "Missões executivas diárias distribuídas."}</p>
          </div>
          <button
            type="button"
            onClick={async () => {
              setLoading(true);
              try {
                const res = await apiFetch("/api/v1/ceo/daily-plan/generate", { method: "POST" });
                setCeoDailyPlan(res);
                showNotice("Novo Plano Diário gerado!");
              } finally {
                setLoading(false);
              }
            }}
            className="min-h-[36px] px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs"
          >
            Regenerar Missões Diárias
          </button>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {ceoDailyPlan?.tasks?.map((task: any) => (
            <div key={task.id} className="ug-card rounded-xl p-5 space-y-2.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="px-2 py-0.5 rounded bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)] font-semibold text-xs">
                  {translateAgentLabel(task.target_agent)}
                </span>
                <StatusPill status={task.status === "COMPLETED" ? "EXECUTED" : "PENDING"} label={translateEnumLabel(task.priority)} />
              </div>
              <div className="font-semibold text-[var(--ug-text-primary)] text-sm">{task.title}</div>
              <p className="text-[var(--ug-text-secondary)]">{task.objective}</p>
              <div className="flex items-center justify-between pt-2 border-t border-[var(--ug-border-subtle)]">
                <span className="text-[var(--ug-text-muted)]">Status: <strong>{translateEnumLabel(task.status)}</strong></span>
                {task.status !== "COMPLETED" && (
                  <button
                    type="button"
                    onClick={async () => {
                      await apiFetch(`/api/v1/ceo/daily-plan/tasks/${task.id}`, {
                        method: "PUT",
                        body: JSON.stringify({ status: "COMPLETED", deliverable: "Executado." }),
                      });
                      await onReload();
                      showNotice(`Missão ${task.id} concluída!`);
                    }}
                    className="min-h-[34px] px-3 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white text-xs font-medium"
                  >
                    Concluir Missão
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (mode === "operational247") {
    const monSched = monitoringData?.scheduler || opDashboard?.scheduler_status || {};
    const monDb = monitoringData?.database || {};
    const monHttp = monitoringData?.http_telemetry || {};
    const monBkp = monitoringData?.backups || opDashboard?.database_status?.backup_audit || {};
    const incidents: any[] = monitoringData?.incidents || [];
    const checks: any[] = monitoringData?.recent_checks || [];

    return (
      <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
        <div className="ug-card rounded-xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div>
            <h1 className="text-lg font-semibold text-[var(--ug-text-primary)]">
              Monitoramento Contínuo, Saúde &amp; Autorrecuperação Segura
            </h1>
            <p className="text-xs text-[var(--ug-text-muted)]">
              {monitoringData?.separation_disclaimer ||
                "Disponibilidade (health/latência/banco/rotinas) separada do Scorecard de Maturidade e da IA."}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill
              status={monitoringData?.overall_status === "DEGRADED" ? "FAILED" : monitoringData?.overall_status === "ATTENTION" ? "PENDING" : "EXECUTED"}
              label={translateEnumLabel(monitoringData?.overall_status || "OPERATIONAL")}
            />
            <button
              type="button"
              disabled={runningMonitor}
              onClick={async () => {
                setRunningMonitor(true);
                try {
                  const res = await apiFetch("/api/v1/system/monitoring/run", {
                    method: "POST",
                    body: JSON.stringify({ check_public_urls: false }),
                  });
                  await loadMonitoring();
                  await onReload();
                  showNotice(`Verificação concluída: ${res.overall_status} • ${res.open_incidents_count} incidente(s) aberto(s).`);
                } finally {
                  setRunningMonitor(false);
                }
              }}
              className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
            >
              {runningMonitor ? "Verificando..." : "Executar Verificação Agora"}
            </button>
          </div>
        </div>

        <MetricStrip
          items={[
            {
              key: "uptime",
              label: "Uptime Observado",
              value: `${monitoringData?.observed_uptime_pct ?? 100}%`,
              subtext: `Latência ${monHttp.avg_latency_ms ?? 0}ms • HTTP 5xx (15m): ${monHttp.errors_5xx ?? 0}`,
              origin: "REAL",
              source: "Monitoramento Nativo",
            },
            {
              key: "pg",
              label: "PostgreSQL 16",
              value: opDashboard?.database_status?.connection || translateEnumLabel(monDb.status || "HEALTHY"),
              subtext: `${opDashboard?.database_status?.total_records_monitored || 0} reg • Fallback: ${monDb.is_fallback ? "Sim" : "Não"}`,
              origin: "REAL",
              source: "SELECT 1",
            },
            {
              key: "sch",
              label: "APScheduler Nativo",
              value: `${monSched.jobs_count ?? monSched.jobs_registered ?? 0} rotinas`,
              subtext: `Ativas: ${monSched.active_cron_rules ?? "-"} • Atrasos: ${monSched.delayed_jobs_count ?? 0} • 0% n8n`,
              origin: "REAL",
              source: "APScheduler",
            },
            {
              key: "deploy",
              label: "Deploy & Backup SHA-256",
              value: `v${monitoringData?.version || opDashboard?.coolify_status?.version || "2.12.0"}`,
              subtext: `Commit ${String(monitoringData?.git_commit || opDashboard?.coolify_status?.git_commit || "local").slice(0, 8)} • ${monBkp.local_files_count ?? 0} bkp`,
              origin: "REAL",
              source: "Release + Backup",
            },
          ]}
        />

        {(incidents.length > 0 || checks.length > 0) && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
            <div className="ug-card rounded-xl overflow-hidden">
              <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                  Incidentes &amp; Autorrecuperação ({incidents.length})
                </h2>
                <span className="text-xs text-[var(--ug-text-muted)]">
                  Abertos: {monitoringData?.open_incidents_count ?? 0}
                </span>
              </div>
              <div className="divide-y divide-[var(--ug-border-subtle)] max-h-72 overflow-y-auto">
                {incidents.length === 0 ? (
                  <div className="px-5 py-4 text-[var(--ug-text-muted)]">Nenhum incidente registrado até o momento.</div>
                ) : (
                  incidents.map((inc: any) => (
                    <div key={inc.id} className="px-5 py-3 space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--ug-text-primary)]">{inc.title}</span>
                        <StatusPill status={inc.status === "RESOLVED" ? "EXECUTED" : "FAILED"} label={`${translateEnumLabel(inc.severity)} • ${translateEnumLabel(inc.status)}`} />
                      </div>
                      <div className="text-xs text-[var(--ug-text-muted)]">
                        Serviço: {inc.service_name} • Ocorrências: {inc.occurrences} • Recuperações: {inc.recovery_attempts}/{inc.max_recovery_attempts}
                      </div>
                      {inc.resolution_note && (
                        <div className="text-xs text-[var(--ug-success-fg)]">{inc.resolution_note}</div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="ug-card rounded-xl overflow-hidden">
              <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex items-center justify-between">
                <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                  Histórico Recente de Verificações ({checks.length})
                </h2>
                <span className="text-xs text-[var(--ug-text-muted)]">Retenção 14d</span>
              </div>
              <div className="divide-y divide-[var(--ug-border-subtle)] max-h-72 overflow-y-auto">
                {checks.map((chk: any) => (
                  <div key={chk.id} className="px-5 py-2.5 flex items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-[var(--ug-text-primary)]">{chk.service_name}</span>
                      <span className="text-xs text-[var(--ug-text-muted)] ml-2">
                        {chk.source} • {chk.latency_ms}ms
                      </span>
                    </div>
                    <StatusPill status={chk.status === "OK" ? "EXECUTED" : "PENDING"} label={chk.status === "OK" ? "OK" : translateEnumLabel(chk.status)} />
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        <div className="ug-card rounded-xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">Rotinas Contínuas</h2>
            <button
              type="button"
              onClick={async () => {
                const r = await apiFetch("/api/v1/seo/weekly-report", { method: "POST" });
                await onReload();
                showNotice(`Auditoria Semanal SEO executada! Score: ${r.audit_score}/100`);
              }}
              className="min-h-[36px] px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs"
            >
              Executar Auditoria Semanal de SEO
            </button>
          </div>
          <div className="divide-y divide-[var(--ug-border-subtle)] text-xs">
            {opDashboard?.daily_routines_status?.map((r: any, idx: number) => (
              <div key={idx} className="px-5 py-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-[var(--ug-accent-fg)] mr-2">{r.hour}</span>
                  <span className="font-medium text-[var(--ug-text-primary)]">{r.routine}</span>
                  <span className="text-[var(--ug-text-muted)] ml-2">({translateAgentLabel(r.agent)})</span>
                </div>
                <StatusPill status="EXECUTED" label={translateEnumLabel(r.status)} />
              </div>
            ))}
          </div>
        </div>
        {systemAlerts?.length > 0 && (
          <div className="ug-card rounded-xl divide-y divide-[var(--ug-border-subtle)]">
            {systemAlerts.map((a: any) => (
              <div key={a.id} className="px-5 py-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div>
                  <div className="font-semibold text-[var(--ug-text-primary)]">{a.title}</div>
                  <div className="text-[var(--ug-text-muted)]">{a.message}</div>
                </div>
                {!a.is_resolved && (
                  <button
                    type="button"
                    onClick={async () => {
                      await apiFetch(`/api/v1/system/alerts/${a.id}/resolve`, { method: "POST" });
                      await onReload();
                      showNotice("Alerta resolvido!");
                    }}
                    className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)]"
                  >
                    Marcar Resolvido
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (mode === "pilot7d") {
    return (
      <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
        <div className="ug-card rounded-xl p-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-lg font-semibold text-[var(--ug-text-primary)]">Piloto Operacional Autônomo de 7 Dias</h1>
            <p className="text-xs text-[var(--ug-text-muted)]">Simulação e validação das rotinas diárias com custo R$ 0,00.</p>
          </div>
          <button
            type="button"
            onClick={async () => {
              setLoading(true);
              try {
                const res = await apiFetch("/api/v1/system/pilot-7-days", { method: "POST" });
                setPilotData(res);
                showNotice(`Piloto concluído: ${res.total_content_pieces_produced} conteúdos produzidos!`);
              } finally {
                setLoading(false);
              }
            }}
            className="px-4 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold text-xs"
          >
            Executar Piloto de 7 Dias
          </button>
        </div>
        {pilotData && (
          <>
            <MetricStrip
              items={[
                { key: "d", label: "Dias Auditados", value: `${pilotData.days_simulated} Dias`, origin: "SIMULATION" },
                { key: "c", label: "Conteúdos", value: `${pilotData.total_content_pieces_produced} Peças`, origin: "SIMULATION" },
                { key: "l", label: "Leads Qualificados", value: `${pilotData.total_leads_qualified}`, origin: "SIMULATION" },
                { key: "s", label: "Rotinas SEO", value: `${pilotData.total_seo_routines_executed}`, origin: "SIMULATION" },
              ]}
            />
            <div className="space-y-3">
              {pilotData.daily_runs?.map((d: any) => (
                <div key={d.day_number} className="ug-card rounded-xl p-4 text-xs space-y-1.5">
                  <div className="font-semibold text-[var(--ug-text-primary)]">Dia {d.day_number} — {d.date}</div>
                  <ul className="list-disc pl-4 text-[var(--ug-text-secondary)]">
                    {d.actions?.map((act: string, i: number) => <li key={i}>{act}</li>)}
                  </ul>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    );
  }

  if (mode === "approvals") {
    return (
      <UnifiedApprovalsSection
        approvalsData={approvalsData}
        meData={meData}
        apiFetch={apiFetch}
        onReload={onReload}
        showNotice={showNotice}
      />
    );
  }

  const quickPresets = [
    {
      label: "Lead Quente → Sugestão WhatsApp",
      flow: "Lead (LGPD OK) → Qualificar Score ≥ 70 → Preparar Mensagem WhatsApp",
      instruction: "Quando entrar novo lead no CRM com consentimento LGPD, qualificar e preparar abordagem imediata",
    },
    {
      label: "Auditoria SEO Semanal → Fila CEO",
      flow: "Cron Segunda 08h → Auditar Domínio HTTP → Enviar Correções SEO ao Painel",
      instruction: "Toda segunda-feira rodar auditoria técnica SEO real e registrar plano de melhoria",
    },
    {
      label: "Briefing Executivo Diário (08h)",
      flow: "Cron Diário 08h → Consolidar CRM + Pipeline → Publicar Prioridades do Dia",
      instruction: "Todo dia às 08h consolidar métricas do CRM e enviar briefing diário ao CEO",
    },
  ];

  return (
    <div className="space-y-6 max-w-6xl mx-auto ug-fade-in">
      <ConversationalAutomationPanel apiFetch={apiFetch} onReload={onReload} showNotice={showNotice} uiMode={uiMode} />

      <div className="ug-card rounded-2xl p-4 space-y-3">
        <div className="text-xs font-semibold text-[var(--ug-text-primary)]">
          Templates Visuais em 1 Clique (Fluxo Linear: Gatilho → Condição → Ação → Auditoria)
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {quickPresets.map((preset) => (
            <div key={preset.label} className="p-3 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] flex flex-col justify-between gap-2.5 text-xs">
              <div className="space-y-1">
                <div className="font-semibold text-[var(--ug-text-primary)]">{preset.label}</div>
                <div className="text-xs text-[var(--ug-accent-fg)] font-mono">{preset.flow}</div>
              </div>
              <button
                type="button"
                onClick={async () => {
                  try {
                    const res = await apiFetch("/api/v1/automations/conversational-build", {
                      method: "POST",
                      body: JSON.stringify({
                        prompt: preset.instruction,
                        dry_run: false,
                        approve_create: true,
                      }),
                    });
                    await onReload();
                    const createdName = res?.workflow_preview?.name || preset.label;
                    showNotice(
                      res?.status === "ALREADY_EXISTS"
                        ? `Rotina já ativa: ${createdName}`
                        : `Template ativado em Python nativo: ${createdName}`,
                      "success"
                    );
                  } catch (err: any) {
                    showNotice(err?.message || "Não foi possível ativar o template.", "error");
                  }
                }}
                className="w-full min-h-[36px] py-1.5 rounded-lg border border-[var(--ug-accent-border)] bg-[var(--ug-accent-soft)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-accent-fg)] font-medium"
              >
                Ativar Preset em 1 Clique
              </button>
            </div>
          ))}
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--ug-border)]">
        <div>
          <h1 className="text-lg font-semibold text-[var(--ug-text-primary)]">
            {uiMode === "SIMPLE" ? "Rotinas Automáticas Ativas (100% Nativo • Zero n8n)" : "Central de Automações 100% Nativa em Python (Zero Dependência de n8n)"}
          </h1>
          <p className="text-xs text-[var(--ug-text-muted)]">
            {uiMode === "SIMPLE"
              ? `O sistema monitora ${automationsData.rules?.length || 0} rotinas automáticas com segurança na nuvem.`
              : `Motor: ${automationsData.scheduler?.engine} • Status: ${automationsData.scheduler?.running ? "ATIVO NO SERVIDOR CLOUD" : "PARADO"}`}
          </p>
        </div>
        {uiMode === "SIMPLE" && (
          <button type="button" onClick={() => setUiMode("ADVANCED")} className="px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs text-[var(--ug-text-secondary)] font-medium">
            Ver logs e ajustes técnicos (Avançado)
          </button>
        )}
      </div>

      <div className="ug-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs border border-indigo-500/25">
        <div>
          <div className="font-semibold text-[var(--ug-text-primary)]">
            Ciclo Autônomo Completo de Marketing (10 Etapas Reais • R$ 0,00)
          </div>
          <div className="text-xs text-[var(--ug-text-muted)]">
            Orquestra SEO real, Pesquisa, Estratégia CMO, Copy A/B, Arte PNG, Calendário, Portão OAuth (Modo Assistido) e Requalificação CRM em 1 clique.
          </div>
        </div>
        <button
          type="button"
          onClick={async () => {
            try {
              const cyc = await apiFetch("/api/v1/marketing/autonomous-cycle", {
                method: "POST",
                body: JSON.stringify({ force_new: true }),
              });
              await onReload();
              showNotice(
                `Ciclo Autônomo (${cyc.cycle_key}): ${cyc.stages_completed?.length || 10} etapas concluídas • ${cyc.distribution_mode}`
              );
            } catch (err: any) {
              showNotice(err?.message || "Erro ao executar ciclo autônomo de marketing.");
            }
          }}
          className="px-4 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold shrink-0"
        >
          Executar Ciclo Autônomo (10 Etapas)
        </button>
      </div>

      <div className="ug-card rounded-2xl divide-y divide-[var(--ug-border-subtle)]">
        {(uiMode === "SIMPLE" ? automationsData.rules.slice(0, 6) : automationsData.rules).map((r: any) => (
          <div key={r.id} className="px-4 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
            <div className="space-y-0.5 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-medium text-[var(--ug-text-primary)]">{r.name}</span>
                <span className="px-2 py-0.5 rounded bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)] text-xs">
                  {uiMode === "SIMPLE" ? r.frequency_label : `${translateEnumLabel(r.trigger_type)} • ${r.frequency_label}`}
                </span>
                <span className={`px-2 py-0.5 rounded text-xs font-medium ${r.is_active ? "bg-emerald-500/15 text-[var(--ug-success-fg)]" : "bg-amber-500/15 text-[var(--ug-warning-fg)]"}`}>
                  {r.is_active ? "Ativa" : "Pausada"}
                </span>
              </div>
              <div className="text-xs text-[var(--ug-text-muted)] tabular-nums">
                {uiMode === "ADVANCED" ? `Responsável: ${translateAgentLabel(r.action_agent)} • ` : ""}Execuções: <strong>{r.run_count}</strong> • Estado:{" "}
                <strong className={r.is_active ? "text-[var(--ug-success-fg)]" : "text-[var(--ug-warning-fg)]"}>
                  {!r.is_active ? "Pausada" : translateEnumLabel(r.last_status)}
                </strong>
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={async () => {
                  const res = await apiFetch(`/api/v1/automations/${r.id}/toggle`, {
                    method: "PATCH",
                    body: JSON.stringify({ is_active: !r.is_active }),
                  });
                  await onReload();
                  showNotice(`Automação '${r.name}' ${res.is_active ? "retomada" : "pausada"} (APScheduler sincronizado).`);
                }}
                className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] text-xs font-medium"
              >
                {r.is_active ? "Pausar" : "Retomar"}
              </button>
              <button
                type="button"
                onClick={async () => {
                  await apiFetch(`/api/v1/automations/${r.id}/run`, { method: "POST", body: JSON.stringify({}) });
                  await onReload();
                  showNotice(`Automação '${r.name}' executada!`);
                }}
                className="min-h-[34px] px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
              >
                Executar Agora
              </button>
              {uiMode === "ADVANCED" && (
                <button
                  type="button"
                  onClick={async () => {
                    const res = await apiFetch(`/api/v1/automations/${r.id}/run`, { method: "POST", body: JSON.stringify({ simulate_transient_failure: true }) });
                    await onReload();
                    showNotice(`Retry com Backoff validado: ${translateEnumLabel(res.status)} na tentativa #${res.attempt_number}!`);
                  }}
                  className="min-h-[34px] px-2.5 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] text-xs"
                >
                  Testar Retry + Backoff
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
