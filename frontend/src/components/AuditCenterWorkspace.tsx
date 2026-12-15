"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, DatabaseBackup, Play, ShieldCheck, Wrench } from "lucide-react";
import { EmptyState, FilterTabBar, MetricStrip, OriginBadge, PlainOrientationBar, SectionCard, SkeletonMetrics, SkeletonTable, StatusPill } from "@/components/DesignSystem";
import { ExecutiveBarChart } from "@/components/Charts";
import { formatDateBR } from "@/lib/formatters";
import { translateEnumLabel } from "@/lib/plainLanguage";

export function AuditCenterWorkspace({
  auditData,
  apiFetch,
  onReload,
  showNotice,
}: {
  auditData: any;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  showNotice: (msg: string) => void;
}) {
  const [historyData, setHistoryData] = useState<any>(null);
  const [maturityData, setMaturityData] = useState<any>(null);
  const [pendenciesData, setPendenciesData] = useState<any>(null);
  const [activeTab, setActiveTab] = useState("maturity31");
  const [runningAudit, setRunningAudit] = useState(false);
  const [resolvingPend, setResolvingPend] = useState<string | null>(null);
  const [restoreResult, setRestoreResult] = useState<any>(null);
  const [testingRestore, setTestingRestore] = useState(false);

  const loadHistory = async () => {
    try {
      const [h, mat, pend] = await Promise.all([
        apiFetch("/api/v1/system/audit/history"),
        apiFetch("/api/v1/system/maturity").catch(() => null),
        apiFetch("/api/v1/system/pendencies").catch(() => null),
      ]);
      setHistoryData(h);
      if (mat) setMaturityData(mat);
      if (pend) setPendenciesData(pend);
    } catch {
      // ignore initial error
    }
  };

  useEffect(() => {
    loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const latest = historyData?.latest;
  const categories = latest?.categories || [];
  const matrix = latest?.traceability_matrix || [];
  const blockers = latest?.external_blockers || [];
  const runs = historyData?.history || [];
  const pillars31: any[] = maturityData?.pillars_31 || [];
  const dimensions7 = maturityData?.dimensions_7 || {};
  const pendencies: any[] = pendenciesData?.pendencies || [];

  const runCompleteAudit = async () => {
    setRunningAudit(true);
    try {
      const res = await apiFetch("/api/v1/system/audit/run", { method: "POST" });
      await loadHistory();
      await onReload();
      showNotice(`Auditoria concluída: ${res.global_score}/100 (31 Pilares: ${res.overall_maturity_score ?? "-"}/100)`);
    } catch (err: any) {
      showNotice(err?.message || "Erro ao executar auditoria completa.");
    } finally {
      setRunningAudit(false);
    }
  };

  const runRestoreCheck = async () => {
    setTestingRestore(true);
    try {
      const res = await apiFetch("/api/v1/system/backup/test-restore", { method: "POST" });
      setRestoreResult(res);
      showNotice(`Restauração isolada validada (SHA-256 ${String(res.sha256 || "").slice(0, 10)})!`);
    } catch (err: any) {
      showNotice(err?.message || "Erro no teste de restauração.");
    } finally {
      setTestingRestore(false);
    }
  };

  const resolveAutoPendencies = async () => {
    setResolvingPend("__ALL__");
    try {
      const res = await apiFetch("/api/v1/system/pendencies/auto-resolve", { method: "POST" });
      await loadHistory();
      await onReload();
      showNotice(
        `${res.executed_count} pendência(s) autoexecutável(is) validada(s) no PostgreSQL! ${res.external_remaining_count} dependência(s) externa(s) preservada(s).`
      );
    } catch (err: any) {
      showNotice(err?.message || "Erro ao resolver pendências.");
    } finally {
      setResolvingPend(null);
    }
  };

  const executeSinglePendency = async (key: string) => {
    setResolvingPend(key);
    try {
      const res = await apiFetch(`/api/v1/system/pendencies/${key}/execute`, { method: "POST" });
      await loadHistory();
      await onReload();
      if (res.executed) {
        showNotice(`Pendência '${key}' executada e validada!`);
      } else {
        showNotice(res.message || "Bloqueio externo real mantido.");
      }
    } catch (err: any) {
      showNotice(err?.message || "Erro ao executar pendência.");
    } finally {
      setResolvingPend(null);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
      <div>
        <h1 className="text-lg font-semibold tracking-tight text-[var(--ug-text-primary)]">
          Central de Auditoria, Maturidade &amp; Logs
        </h1>
        <p className="text-xs text-[var(--ug-text-muted)]">
          Scorecard de 31 pilares reais, resolução de pendências técnicas e histórico de execuções.
        </p>
      </div>

      <PlainOrientationBar
        whatIsIt="Central Executiva de Maturidade (31 Pilares A..AE) & Eliminação Acionável de Pendências"
        whyUseIt="Separa maturidade técnica real de bloqueios externos sem inflar notas e executa auto-checagens reais com 1 clique"
        nextStep="Use 'Resolver Autoexecutáveis (1-Clique)' para validar backup, conectores gratuitos, IA e automações"
      />

      {!historyData && !maturityData ? (
        <div className="space-y-4" aria-busy="true" aria-label="Carregando auditoria">
          <SkeletonMetrics count={4} />
          <SkeletonTable rows={5} cols={4} />
        </div>
      ) : (
      <MetricStrip
        items={[
          {
            key: "mat31",
            label: "Score Maturidade (31 Pilares)",
            value: maturityData ? `${maturityData.overall_maturity_score}/100` : "Carregando...",
            subtext: `${pillars31.length || 31} pilares em 7 dimensões`,
            origin: "REAL",
            source: "Fase 28 Engine",
            period: maturityData ? `v${maturityData.version}` : "Tempo real",
          },
          {
            key: "score25",
            label: "Score Histórico (25 Cat.)",
            value: latest ? `${latest.global_score}/100` : "Aguardando",
            subtext: latest?.readiness_status || "Sem snapshot salvo",
            origin: "REAL",
            source: "SystemAuditSnapshot",
            period: runs.length ? `${runs.length} runs` : "On-demand",
          },
          {
            key: "pend_auto",
            label: "Autoexecutáveis Abertas",
            value: pendenciesData ? pendenciesData.autoexecutable_pending : "-",
            subtext: pendenciesData ? `${pendenciesData.validated_count} já validadas` : "PostgreSQL",
            origin: "REAL",
            source: "PendencyCenter",
            period: "Tempo real",
          },
          {
            key: "blockers",
            label: "Bloqueios Externos Reais",
            value: pendenciesData ? pendenciesData.external_blocked_count : blockers.length,
            subtext: "OAuth / Chaves / Billing / Escala",
            origin: "REAL",
            source: "Gatekeeper Honesto",
            period: "Tempo real",
          },
        ]}
      />
      )}

      <div className="ug-card rounded-xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
        <FilterTabBar
          ariaLabel="Visões da Central de Auditoria"
          activeId={activeTab}
          onChange={setActiveTab}
          tabs={[
            { id: "maturity31", label: "31 Pilares & 7 Dimensões", count: pillars31.length },
            { id: "pendencies", label: "Central de Pendências", count: pendencies.length },
            { id: "categories", label: "25 Categorias Históricas", count: categories.length },
            { id: "matrix", label: "Matriz de Rastreabilidade", count: matrix.length },
            { id: "backup", label: "Backup & Recuperação", count: runs.length },
            { id: "logs", label: "Logs Brutos" },
          ]}
        />
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={resolvingPend !== null}
            onClick={resolveAutoPendencies}
            className="px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold inline-flex items-center gap-1.5"
          >
            <Wrench className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{resolvingPend === "__ALL__" ? "Validando..." : "Resolver Autoexecutáveis (1-Clique)"}</span>
          </button>
          <button
            type="button"
            disabled={testingRestore}
            onClick={runRestoreCheck}
            className="px-3 py-1.5 rounded-lg border border-emerald-500/35 text-[var(--ug-success-fg)] hover:bg-emerald-500/10 font-medium inline-flex items-center gap-1.5"
          >
            <DatabaseBackup className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{testingRestore ? "Testando Restore..." : "Testar Restauração Isolada"}</span>
          </button>
          <button
            type="button"
            disabled={runningAudit}
            onClick={runCompleteAudit}
            className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold inline-flex items-center gap-1.5"
          >
            <Play className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{runningAudit ? "Executando..." : "Executar Auditoria Completa"}</span>
          </button>
        </div>
      </div>

      {restoreResult && (
        <div className="ug-card rounded-xl p-4 border border-emerald-500/30 text-xs space-y-1">
          <div className="font-semibold text-[var(--ug-success-fg)] flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
            <span>Teste de Recuperação Isolada Concluído (Produção Preservada)</span>
          </div>
          <div className="text-[var(--ug-text-secondary)]">
            Arquivo: <strong>{restoreResult.backup_tested}</strong> • SHA-256: <code className="font-mono">{restoreResult.sha256}</code> •
            Registros verificados: <strong className="tabular-nums">{restoreResult.total_restored_records ?? restoreResult.restore_report?.total_restored_records ?? 0}</strong> (
            {restoreResult.restored_tables && typeof restoreResult.restored_tables === "object"
              ? Object.keys(restoreResult.restored_tables).length
              : restoreResult.restored_tables ?? "-"}{" "}
            tabelas)
          </div>
        </div>
      )}

      {activeTab === "maturity31" && maturityData && (
        <div className="space-y-5 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {Object.entries(dimensions7).map(([k, d]: [string, any]) => (
              <div key={k} className="ug-card rounded-xl p-4 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[var(--ug-text-primary)]">{translateEnumLabel(d.dimension)}</span>
                  <span className="font-bold text-[var(--ug-accent-fg)] tabular-nums">{d.score}/100</span>
                </div>
                <div className="text-xs text-[var(--ug-text-muted)]">
                  {d.pillars_count} pilares ({(d.pillars || []).join(", ")})
                </div>
              </div>
            ))}
          </div>

          <SectionCard
            title="Comparativo das 7 Dimensões de Maturidade"
            subtitle="Consolidado real dos 31 pilares sem inflar notas"
            badge={<OriginBadge origin="REAL" />}
          >
            <ExecutiveBarChart
              unitLabel="Nota (0–100)"
              data={Object.entries(dimensions7).map(([k, d]: [string, any]) => ({
                key: k,
                label: translateEnumLabel(d.dimension),
                value: Number(d.score || 0),
                displayValue: `${d.score}/100`,
              }))}
            />
          </SectionCard>

          <div className="ug-card rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex flex-wrap justify-between items-center gap-2">
              <div>
                <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                  Scorecard Oficial de 31 Pilares (A..AE) — Média {maturityData.overall_maturity_score}/100
                </h2>
                <p className="text-xs text-[var(--ug-text-muted)]">{maturityData.honesty_disclaimer}</p>
              </div>
              <OriginBadge origin="REAL" />
            </div>
            <div className="divide-y divide-[var(--ug-border-subtle)]">
              {pillars31.map((p: any) => (
                <div key={p.code} className="px-5 py-3 flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-[var(--ug-text-primary)]">{p.pillar}</span>
                      <span className="px-2 py-0.5 rounded bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] text-xs text-[var(--ug-text-secondary)]">
                        {p.dimension}
                      </span>
                      <StatusPill
                        status={p.status === "SANDBOX" ? "PENDING" : p.status === "REAL_PARTIAL" ? "NEEDS_CREDENTIALS" : "EXECUTED"}
                        label={p.status}
                      />
                    </div>
                    <div className="text-xs text-[var(--ug-text-muted)]">
                      {p.evidence} {p.external_blocker !== "Nenhuma" ? `• Bloqueio: ${p.external_blocker}` : ""}
                    </div>
                  </div>
                  <span className="font-semibold text-[var(--ug-accent-fg)] tabular-nums">{p.score}/100</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === "pendencies" && (
        <div className="ug-card rounded-xl overflow-hidden text-xs">
          <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex flex-wrap justify-between items-center gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                Central Acionável de Pendências ({pendencies.length})
              </h2>
              <p className="text-xs text-[var(--ug-text-muted)]">
                Executa itens técnicos reais no servidor e separa com honestidade bloqueios de OAuth, chaves externas e decisões do proprietário.
              </p>
            </div>
            <button
              type="button"
              disabled={resolvingPend !== null}
              onClick={resolveAutoPendencies}
              className="px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
            >
              {resolvingPend === "__ALL__" ? "Resolvendo..." : "Resolver Todas Autoexecutáveis"}
            </button>
          </div>
          <div className="divide-y divide-[var(--ug-border-subtle)]">
            {pendencies.map((pd: any) => (
              <div key={pd.pendency_key} className="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-[var(--ug-text-primary)]">{pd.title}</span>
                    <StatusPill
                      status={pd.classification === "VALIDADO" ? "EXECUTED" : pd.classification === "AUTOEXECUTAVEL" ? "PENDING" : "NEEDS_CREDENTIALS"}
                      label={pd.classification}
                    />
                  </div>
                  <div className="text-xs text-[var(--ug-text-secondary)]">{pd.description}</div>
                  {pd.blocker_reason && (
                    <div className="text-xs text-[var(--ug-warning-fg)]">
                      <strong>Bloqueio real:</strong> {pd.blocker_reason} • <strong>Requerido:</strong> {pd.required_for_owner}
                    </div>
                  )}
                  {pd.validated_at && (
                    <div className="text-xs text-[var(--ug-success-fg)]">
                      Validado em {String(pd.validated_at).slice(0, 19).replace("T", " ")} por {pd.resolved_by}
                    </div>
                  )}
                </div>
                {pd.can_auto_execute && (
                  <button
                    type="button"
                    disabled={resolvingPend !== null}
                    onClick={() => executeSinglePendency(pd.pendency_key)}
                    className="px-3 py-1.5 rounded-lg border border-indigo-500/40 text-[var(--ug-accent-fg)] hover:bg-indigo-500/15 font-medium shrink-0"
                  >
                    {resolvingPend === pd.pendency_key ? "Executando..." : pd.classification === "VALIDADO" ? "Revalidar Agora" : "Executar Agora"}
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {!latest && activeTab === "categories" && (
        <div className="ug-card rounded-xl p-6 text-center space-y-3 text-xs">
          <ShieldCheck className="w-6 h-6 text-[var(--ug-accent-fg)] mx-auto" aria-hidden="true" />
          <div className="font-semibold text-[var(--ug-text-primary)]">Nenhuma auditoria histórica salva neste workspace ainda</div>
          <p className="text-[var(--ug-text-muted)]">
            Clique em <strong>Executar Auditoria Completa</strong> para persistir um snapshot histórico no PostgreSQL.
          </p>
        </div>
      )}

      {latest && activeTab === "categories" && (
        <div className="ug-card rounded-xl overflow-hidden text-xs">
          <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                Scorecard Histórico das 25 Categorias — {latest.global_score}/100 ({latest.readiness_status})
              </h2>
              <p className="text-xs text-[var(--ug-text-muted)]">{latest.honesty_disclaimer}</p>
            </div>
            <OriginBadge origin="REAL" />
          </div>
          <div className="divide-y divide-[var(--ug-border-subtle)]">
            {categories.map((cat: any) => (
              <div key={cat.category} className="px-5 py-3.5 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-[var(--ug-text-primary)]">{cat.category}</span>
                    <StatusPill
                      status={cat.status === "BLOCKED" ? "NEEDS_CREDENTIALS" : cat.status === "SANDBOX" ? "PENDING" : "EXECUTED"}
                      label={cat.status}
                    />
                  </div>
                  <span className="font-semibold text-[var(--ug-accent-fg)] tabular-nums">
                    {cat.score}/100 (peso {cat.weight_pct}%)
                  </span>
                </div>
                <div className="text-xs text-[var(--ug-text-secondary)]">
                  <strong>Evidência:</strong> {cat.evidence} • <strong>Teste:</strong> {cat.test}
                </div>
                <div className="text-xs text-[var(--ug-text-muted)]">
                  <strong>Gap / Bloqueio:</strong> {cat.failure_or_gap} •{" "}
                  <strong>Dependência:</strong> {cat.external_dependency} •{" "}
                  <strong>Próxima ação:</strong> {cat.next_action}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {latest && activeTab === "matrix" && (
        <div className="ug-card rounded-xl overflow-x-auto text-xs">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[var(--ug-border)] text-xs text-[var(--ug-text-muted)]">
                <th className="py-3 px-4">Funcionalidade</th>
                <th className="py-3 px-4">Frontend</th>
                <th className="py-3 px-4">API / Banco</th>
                <th className="py-3 px-4">Status Real</th>
                <th className="py-3 px-4">Problema / Correção</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--ug-border-subtle)]">
              {matrix.map((row: any, i: number) => (
                <tr key={i} className="hover:bg-[var(--ug-surface-hover)]">
                  <td className="py-3 px-4 font-semibold text-[var(--ug-text-primary)]">{row.functionality}</td>
                  <td className="py-3 px-4 text-[var(--ug-text-secondary)]">{row.frontend}</td>
                  <td className="py-3 px-4 text-[var(--ug-text-muted)]">
                    <div>{row.api}</div>
                    <div className="text-xs">{row.database}</div>
                  </td>
                  <td className="py-3 px-4">
                    <StatusPill
                      status={row.status === "BLOCKED" ? "NEEDS_CREDENTIALS" : row.status === "SANDBOX" ? "PENDING" : "EXECUTED"}
                      label={row.status}
                    />
                  </td>
                  <td className="py-3 px-4 text-xs text-[var(--ug-text-muted)]">
                    <div><strong>Gap:</strong> {row.issue}</div>
                    <div className="text-[var(--ug-success-fg)]"><strong>Ação:</strong> {row.fix}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {activeTab === "backup" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
          <div className="ug-card rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] text-sm font-semibold text-[var(--ug-text-primary)]">
              Histórico de Auditorias Executadas ({runs.length})
            </div>
            <div className="divide-y divide-[var(--ug-border-subtle)]">
              {runs.length === 0 ? (
                <div className="p-5">
                  <EmptyState
                    headingLevel={3}
                    title="Nenhuma auditoria registrada"
                    description="Execute a auditoria completa para gerar o primeiro snapshot de conformidade e prontidão."
                    actionLabel="Rodar primeira auditoria"
                    onAction={runCompleteAudit}
                  />
                </div>
              ) : (
                runs.map((r: any) => (
                <div key={r.audit_id} className="px-5 py-3 flex items-center justify-between gap-2">
                  <div>
                    <div className="font-semibold text-[var(--ug-text-primary)]">
                      Auditoria #{r.audit_id} • v{r.version} ({r.readiness_status})
                    </div>
                    <div className="text-xs text-[var(--ug-text-muted)]">
                      Por: {r.triggered_by} • {formatDateBR(r.created_at, true)}
                    </div>
                  </div>
                  <span className="font-semibold text-[var(--ug-accent-fg)] tabular-nums">{r.global_score}/100</span>
                </div>
                ))
              )}
            </div>
          </div>

          <div className="ug-card rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] text-sm font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-[var(--ug-warning-fg)]" aria-hidden="true" />
              <span>Bloqueios Externos Que Impedem 100/100 ({blockers.length})</span>
            </div>
            <div className="divide-y divide-[var(--ug-border-subtle)]">
              {blockers.map((b: any, i: number) => (
                <div key={i} className="px-5 py-3 space-y-1">
                  <div className="flex justify-between font-semibold text-[var(--ug-text-primary)]">
                    <span>{b.category}</span>
                    <span className="text-[var(--ug-warning-fg)] tabular-nums">{b.score}/100</span>
                  </div>
                  <div className="text-[var(--ug-text-secondary)]">{b.gap}</div>
                  <div className="text-xs text-[var(--ug-text-muted)]">
                    <strong>Requisito:</strong> {b.external_dependency}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === "logs" && auditData && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
          <div className="ug-card rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] text-sm font-semibold text-[var(--ug-text-primary)]">
              Logs de Execução dos Agentes de IA
            </div>
            {(auditData.agent_execution_logs || []).length === 0 ? (
              <div className="p-5">
                <EmptyState
                  headingLevel={3}
                  title="Nenhuma execução registrada"
                  description="Os registros aparecem automaticamente conforme os agentes operam ou quando você aciona uma auditoria."
                />
              </div>
            ) : (
            <div className="divide-y divide-[var(--ug-border-subtle)] max-h-[520px] overflow-y-auto">
              {(auditData.agent_execution_logs || []).slice(0, 30).map((l: any) => (
                <div key={l.id} className="px-5 py-3 space-y-1">
                  <div className="flex justify-between font-semibold text-[var(--ug-accent-fg)]">
                    <span>{l.agent_name}</span>
                    <span className="tabular-nums">{l.duration_ms}ms • {translateEnumLabel(l.status)}</span>
                  </div>
                  <div className="text-[var(--ug-text-secondary)]">Tarefa: {l.task_name} • {l.workflow_run_id}</div>
                  <div className="text-xs text-[var(--ug-text-muted)]">{formatDateBR(l.created_at, true)}</div>
                </div>
              ))}
            </div>
            )}
          </div>
          <div className="ug-card rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] text-sm font-semibold text-[var(--ug-text-primary)]">
              Trilha de Auditoria &amp; Segurança
            </div>
            {(auditData.audit_logs || []).length === 0 ? (
              <div className="p-5">
                <EmptyState
                  headingLevel={3}
                  title="Sem eventos recentes de auditoria"
                  description="Alterações de segurança, acessos e governança são registrados aqui em tempo real."
                />
              </div>
            ) : (
            <div className="divide-y divide-[var(--ug-border-subtle)] max-h-[520px] overflow-y-auto">
              {(auditData.audit_logs || []).slice(0, 30).map((a: any) => (
                <div key={a.id} className="px-5 py-3 space-y-1">
                  <div className="flex justify-between font-semibold text-[var(--ug-success-fg)]">
                    <span>{a.action}</span>
                    <span className="tabular-nums">IP: {a.ip_address}</span>
                  </div>
                  <div className="text-[var(--ug-text-secondary)]">Ator: {a.actor} • {a.resource_type} #{a.resource_id}</div>
                  <div className="text-xs text-[var(--ug-text-muted)]">{formatDateBR(a.created_at, true)}</div>
                </div>
              ))}
            </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
