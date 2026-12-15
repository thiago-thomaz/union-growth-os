"use client";

import React, { useEffect, useState } from "react";
import { Activity, CheckCircle2, Download, ExternalLink, KeyRound, Link2Off, Lock, ShieldCheck } from "lucide-react";
import { EmptyState, MetricStrip, OriginBadge, PaginationBar, PlainOrientationBar, SectionCard, StatusPill } from "@/components/DesignSystem";
import { ExecutiveBarChart, ExecutiveDonutChart } from "@/components/Charts";
import { AnalyticsAttributionPanel } from "@/components/ConversationalAutomationAndAnalytics";
import { AuditCenterWorkspace } from "@/components/AuditCenterWorkspace";
import { UnifiedSettingsWorkspace } from "@/components/UnifiedSettingsWorkspace";
import { formatBRL, formatDateBR, formatPercentBR } from "@/lib/formatters";
import { translateEnumLabel } from "@/lib/plainLanguage";

function FreeConnectorsAndMatrixSection({
  apiFetch,
  showNotice,
}: {
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  showNotice: (msg: string) => void;
}) {
  const [freeData, setFreeData] = useState<any>(null);
  const [matrixData, setMatrixData] = useState<any>(null);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [testingFree, setTestingFree] = useState(false);

  const loadAll = async () => {
    try {
      const [fc, mx, ev] = await Promise.all([
        apiFetch("/api/v1/integrations/free-connectors"),
        apiFetch("/api/v1/integrations/matrix"),
        apiFetch("/api/v1/integrations/audit-logs?limit=8"),
      ]);
      setFreeData(fc);
      setMatrixData(mx);
      setAuditLogs(ev?.events || []);
    } catch {
      // ignore if offline
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const summaryCounts = matrixData?.canonical_summary || matrixData?.summary_counts || {};

  return (
    <div className="space-y-4">
      <div className="ug-card rounded-xl p-4 space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-[var(--ug-success-fg)]" aria-hidden="true" />
              <span>5 Conectores Públicos Gratuitos Operacionais (Zero API Key)</span>
            </h2>
            <p className="text-xs text-[var(--ug-text-muted)]">
              SEO+SSL, Feeds RSS/Atom, WordPress REST Público, Webhooks HMAC-SHA256 e Google PageSpeed v5 (com contingência 429).
            </p>
          </div>
          <button
            type="button"
            disabled={testingFree}
            onClick={async () => {
              setTestingFree(true);
              try {
                const res = await apiFetch("/api/v1/integrations/free-connectors/test", { method: "POST", body: JSON.stringify({}) });
                await loadAll();
                showNotice(`Conectores gratuitos testados ao vivo: ${res.operational_count}/${res.total_tested} operacionais!`);
              } catch (err: any) {
                showNotice(err?.message || "Erro ao testar conectores públicos.");
              } finally {
                setTestingFree(false);
              }
            }}
            className="px-3.5 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-semibold"
          >
            {testingFree ? "Testando ao vivo..." : "Testar 5 Conectores Gratuitos Agora"}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
          {(freeData?.connectors || []).map((c: any) => (
            <div key={c.connector_key} className="p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-1">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[var(--ug-text-primary)] truncate">{c.name}</span>
                <StatusPill status={c.classification === "PARCIAL" ? "PENDING" : "EXECUTED"} label={translateEnumLabel(c.classification)} />
              </div>
              <div className="text-xs text-[var(--ug-text-muted)]">{c.last_message}</div>
            </div>
          ))}
        </div>

        {matrixData && (
          <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
            <span className="text-[var(--ug-text-secondary)] font-medium flex items-center gap-1">
              <Activity className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              Matriz Real ({matrixData.total_unique_connectors} conectores únicos):
            </span>
            {Object.entries(summaryCounts).map(([k, v]: [string, any]) => {
              const pretty = translateEnumLabel(k);
              const label = pretty.includes("_") ? pretty.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()) : pretty;
              return (
                <span key={k} className="px-2 py-0.5 rounded bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] text-[var(--ug-text-secondary)] tabular-nums">
                  {label}: <strong>{v}</strong>
                </span>
              );
            })}
          </div>
        )}
      </div>

      {auditLogs.length > 0 && (
        <div className="ug-card rounded-xl p-4 space-y-2 text-xs">
          <div className="font-semibold text-[var(--ug-text-primary)]">Últimos Eventos de Saúde de Integrações</div>
          <div className="divide-y divide-[var(--ug-border-subtle)]">
            {auditLogs.slice(0, 4).map((ev: any) => (
              <div key={ev.id} className="py-1.5 flex flex-wrap justify-between gap-2 text-xs">
                <span className="text-[var(--ug-text-secondary)]">
                  <strong>{translateEnumLabel(ev.connector_key).replace(/_/g, " ")}</strong> ({translateEnumLabel(ev.classification)}) — {ev.message}
                </span>
                <span className="text-[var(--ug-text-muted)] tabular-nums">
                  HTTP {ev.status_code} • {ev.latency_ms}ms
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export function FinanceAndReportsWorkspace({
  mode,
  financeData,
  finType,
  setFinType,
  finAmount,
  setFinAmount,
  finDesc,
  setFinDesc,
  finOrigin,
  setFinOrigin,
  reportsData,
  analyticsAttrData,
  apiFetch,
  onReload,
  showNotice,
}: any) {
  const [finShowTestRecords, setFinShowTestRecords] = useState(false);
  const [finPeriodFilter, setFinPeriodFilter] = useState<"ALL" | "MONTH" | "30D">("ALL");
  const [finBusy, setFinBusy] = useState(false);
  const [finPage, setFinPage] = useState(1);

  if (mode === "finance") {
    const allRecords: any[] = financeData?.records || [];
    const realRecords = allRecords.filter(
      (r: any) => !["TEST", "SANDBOX", "SIMULATION"].includes((r.data_origin || "REAL").toUpperCase())
    );
    const baseRecords = finShowTestRecords ? allRecords : realRecords;
    const now = new Date();
    const curMonthPrefix = now.toISOString().slice(0, 7);
    const cutoff30 = now.getTime() - 30 * 86400 * 1000;
    const filteredRecords = baseRecords.filter((r: any) => {
      if (finPeriodFilter === "ALL") return true;
      const dStr = String(r.period_date || r.created_at || "").slice(0, 10);
      if (!dStr) return true;
      if (finPeriodFilter === "MONTH") return dStr.startsWith(curMonthPrefix);
      const ts = new Date(dStr).getTime();
      return Number.isNaN(ts) || ts >= cutoff30;
    });
    const finPageSize = 15;
    const pagedRecords = filteredRecords.slice((finPage - 1) * finPageSize, finPage * finPageSize);
    const revBrl = Number(financeData?.kpis?.real_revenue || 0);
    const costBrl = Number(financeData?.kpis?.real_total_costs ?? Math.max(0, revBrl - Number(financeData?.kpis?.real_profit || 0)));
    const profitBrl = Number(financeData?.kpis?.real_profit || 0);

    return (
      <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-[var(--ug-text-primary)]">
              Financeiro, ROI &amp; Razão Contábil
            </h1>
            <p className="text-xs sm:text-sm text-[var(--ug-text-muted)]">
              Separação rigorosa entre lançamentos reais, estimativas, metas e simulações.
            </p>
          </div>
          <div className="flex items-center gap-1.5" role="group" aria-label="Filtrar período financeiro">
            {[
              { id: "ALL", label: "Todo período" },
              { id: "MONTH", label: "Mês atual" },
              { id: "30D", label: "Últimos 30 dias" },
            ].map((pf) => (
              <button
                key={pf.id}
                type="button"
                onClick={() => {
                  setFinPeriodFilter(pf.id as any);
                  setFinPage(1);
                }}
                className={`min-h-[34px] px-3 py-1 rounded-lg text-xs font-medium border transition ${
                  finPeriodFilter === pf.id
                    ? "bg-indigo-600 text-white border-indigo-500"
                    : "border-[var(--ug-border)] text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface-hover)]"
                }`}
              >
                {pf.label}
              </button>
            ))}
          </div>
        </div>

        <MetricStrip
          items={[
            {
              key: "rev",
              label: "Receita Real / Importada",
              value: formatBRL(revBrl),
              origin: "IMPORTED",
              source: "Razão Financeiro",
              period: finPeriodFilter === "MONTH" ? "Mês atual" : finPeriodFilter === "30D" ? "30 dias" : "Acumulado",
              calculationMethod: "Soma de receitas reais ou importadas (exclui simulações QA e estimativas)",
            },
            {
              key: "prof",
              label: "Lucro Líquido Real",
              value: formatBRL(profitBrl),
              delta: revBrl > 0 ? formatPercentBR(financeData.kpis.margin_pct || 0) + " margem" : undefined,
              deltaTone: profitBrl >= 0 ? "positive" : "negative",
              origin: "REAL",
              source: "PostgreSQL",
              period: "Líquido",
              calculationMethod: "Receita Real menos Custos Operacionais e Investimento em Mídia confirmados",
            },
            {
              key: "roi",
              label: "Margem / ROI / ROAS",
              value: `${formatPercentBR(financeData.kpis.margin_pct)} | ${financeData.kpis.roas_multiplier}x`,
              subtext: `ROI: ${formatPercentBR(financeData.kpis.roi_pct)}`,
              origin: "REAL",
              calculationMethod: "Margem = Lucro/Receita • ROAS = Receita/Mídia • ROI = (Receita-Custos)/Custos",
            },
            {
              key: "cac",
              label: "CAC / Ticket Médio",
              value: `${formatBRL(financeData.kpis.cac_brl)} / ${formatBRL(financeData.kpis.average_ticket_brl)}`,
              origin: "ESTIMATED",
              calculationMethod: "CAC = Investimento em Mídia / Clientes convertidos; Ticket = Receita / Negócios ganhos",
            },
          ]}
        />

        {/* Visualizações Executivas Financeiras */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <SectionCard
            title="Receita Real vs. Custos & Resultado"
            subtitle="Consolidado financeiro auditável sem registros QA"
            badge={<OriginBadge origin="REAL" />}
          >
            <ExecutiveBarChart
              unitLabel="BRL (R$)"
              data={[
                { key: "rev", label: "Receita Real", value: revBrl, displayValue: formatBRL(revBrl), color: "var(--ug-chart-2)" },
                { key: "cost", label: "Custos & Mídia", value: costBrl, displayValue: formatBRL(costBrl), color: "var(--ug-chart-4)" },
                { key: "profit", label: "Lucro Líquido", value: Math.max(0, profitBrl), displayValue: formatBRL(profitBrl), color: "var(--ug-chart-1)" },
              ]}
            />
          </SectionCard>

          <SectionCard
            title="Composição Financeira"
            subtitle="Distribuição proporcional de margem e custos"
            badge={<OriginBadge origin="REAL" />}
          >
            <ExecutiveDonutChart
              centerValue={formatPercentBR(financeData.kpis.margin_pct || 0)}
              centerLabel="Margem real"
              slices={[
                { key: "profit", label: "Lucro Líquido", value: Math.max(0, profitBrl), displayValue: formatBRL(profitBrl), color: "var(--ug-chart-2)" },
                { key: "cost", label: "Custos Totais", value: Math.max(0, costBrl), displayValue: formatBRL(costBrl), color: "var(--ug-chart-4)" },
              ]}
            />
          </SectionCard>
        </div>

        <div className="ug-card rounded-2xl p-5 space-y-4">
          <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
            Registrar / Importar Lançamento Financeiro (Sem Mistura de Simulações)
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs">
            <select value={finType} onChange={(e) => setFinType(e.target.value)} aria-label="Tipo financeiro" className="ug-input">
              <option value="REVENUE">Receita Confirmada</option>
              <option value="EXPENSE">Despesa Operacional</option>
              <option value="AD_SPEND">Investimento em Mídia</option>
            </select>
            <input type="number" value={finAmount} onChange={(e) => setFinAmount(e.target.value)} placeholder="Valor R$" aria-label="Valor financeiro" className="ug-input tabular-nums" />
            <select value={finOrigin} onChange={(e) => setFinOrigin(e.target.value)} aria-label="Origem do dado" className="ug-input">
              <option value="REAL">Dado Real</option>
              <option value="IMPORTED">Dado Importado</option>
              <option value="ESTIMATED">Estimativa</option>
              <option value="GOAL">Meta</option>
            </select>
            <input value={finDesc} onChange={(e) => setFinDesc(e.target.value)} placeholder="Descrição" aria-label="Descrição do lançamento" className="ug-input" />
            <button
              type="button"
              disabled={finBusy}
              onClick={async () => {
                if (finBusy) return;
                setFinBusy(true);
                try {
                  await apiFetch("/api/v1/finance/records", {
                    method: "POST",
                    body: JSON.stringify({
                      period_date: new Date().toISOString().slice(0, 10),
                      record_type: finType,
                      amount: Number(finAmount) || 0,
                      data_origin: finOrigin,
                      description: finDesc,
                    }),
                  });
                  await onReload();
                  showNotice("Lançamento registrado!");
                } catch (err: any) {
                  showNotice(err?.message || "Erro ao registrar lançamento.");
                } finally {
                  setFinBusy(false);
                }
              }}
              className="min-h-[38px] py-2 rounded-lg bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white font-semibold"
            >
              {finBusy ? "Registrando..." : "Registrar Lançamento"}
            </button>
          </div>
        </div>

        <SectionCard
          title="Razão de Lançamentos Financeiros"
          subtitle={finShowTestRecords ? "Exibindo todos os lançamentos, incluindo testes QA e simulações" : "Exibindo apenas lançamentos reais e metas cadastradas (padrão)"}
          action={
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                aria-label="Baixar snapshot completo do relatório executivo em JSON"
                onClick={() => {
                  setFinShowTestRecords(false);
                  setFinPage(1);
                }}
                className={`min-h-[34px] px-3 py-1 rounded-lg text-xs font-medium border transition ${
                  !finShowTestRecords
                    ? "bg-indigo-600 text-white border-indigo-500"
                    : "border-[var(--ug-border)] text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface-hover)]"
                }`}
              >
                Somente Reais ({realRecords.length})
              </button>
              <button
                type="button"
                aria-label="Baixar snapshot completo do relatório executivo em JSON"
                onClick={() => {
                  setFinShowTestRecords(true);
                  setFinPage(1);
                }}
                className={`min-h-[34px] px-3 py-1 rounded-lg text-xs font-medium border transition ${
                  finShowTestRecords
                    ? "bg-indigo-600 text-white border-indigo-500"
                    : "border-[var(--ug-border)] text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface-hover)]"
                }`}
              >
                Todos / Incluir Testes ({allRecords.length})
              </button>
            </div>
          }
        >
          {filteredRecords.length === 0 ? (
            <div className="text-xs text-[var(--ug-text-muted)] py-4">
              Nenhum lançamento real encontrado com este filtro. Alterne para &ldquo;Todos / Incluir Testes&rdquo; ou registre um novo lançamento acima.
            </div>
          ) : (
            <>
              <div className="ug-table-wrap">
                <table className="ug-table">
                  <thead>
                    <tr>
                      <th>Tipo</th>
                      <th>Descrição</th>
                      <th>Data</th>
                      <th>Valor</th>
                      <th>Origem</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pagedRecords.map((r: any) => (
                      <tr key={r.id}>
                        <td className="font-semibold text-[var(--ug-text-primary)]">{translateEnumLabel(r.record_type)}</td>
                        <td className="text-[var(--ug-text-secondary)]">{r.description}</td>
                        <td className="tabular-nums text-[var(--ug-text-muted)] whitespace-nowrap">{formatDateBR(r.period_date)}</td>
                        <td className="font-semibold text-[var(--ug-text-primary)] tabular-nums whitespace-nowrap">{formatBRL(r.amount)}</td>
                        <td><OriginBadge origin={r.data_origin} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <PaginationBar
                total={filteredRecords.length}
                pageSize={finPageSize}
                page={finPage}
                onPageChange={setFinPage}
                itemLabel="lançamentos"
              />
            </>
          )}
        </SectionCard>
      </div>
    );
  }

  const canonicalConnected =
    reportsData.integrations_summary?.canonical_summary?.CONNECTED ??
    (reportsData.integrations_summary?.connected || []).filter((k: string) => k !== "google_pagespeed_insights").length;
  const canonicalPending =
    reportsData.integrations_summary?.pending_credentials?.length ??
    reportsData.integrations_summary?.canonical_summary?.UNCONFIGURED ??
    0;

  return (
    <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
      <div>
        <h1 className="text-lg font-semibold tracking-tight text-[var(--ug-text-primary)]">
          Relatórios Executivos &amp; Atribuição
        </h1>
        <p className="text-xs text-[var(--ug-text-muted)]">
          Auditoria financeira consolidada, origem real de receita e exportação técnica segura.
        </p>
      </div>

      <AnalyticsAttributionPanel attribution={analyticsAttrData} />
      <section aria-label="Relatório Executivo Consolidado" className="ug-panel rounded-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-[var(--ug-border-subtle)] flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">Relatório Executivo Consolidado</h2>
            <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
              Empresa: {reportsData.tenant?.brand_name || reportsData.tenant?.name || "—"} • Plano: {translateEnumLabel(reportsData.tenant?.plan_tier, "—")}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={async () => {
                const bkp = await apiFetch("/api/v1/system/backup", { method: "POST" });
                showNotice(`Backup criado: ${bkp.backup_file} (${bkp.size_bytes} bytes)`);
              }}
              className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-medium"
            >
              Gerar Snapshot &amp; Backup Agora
            </button>
            <button
              type="button"
              onClick={async () => {
                const res = await apiFetch("/api/v1/system/backup/test-restore", { method: "POST" });
                showNotice(
                  res.status === "RESTORE_VERIFIED" || res.restore_test_passed
                    ? `Restauração isolada OK (${res.total_restored_records ?? res.records_checked ?? 0} registros, SHA-256 ${String(res.sha256 || "").slice(0, 10)})`
                    : `Teste de restauração: ${res.status || "verificar logs"}`
                );
              }}
              className="px-3.5 py-1.5 rounded-lg border border-emerald-500/35 bg-emerald-500/10 hover:bg-emerald-500/20 text-[var(--ug-success-fg)] text-xs font-medium"
            >
              Testar Restauração Isolada (SHA-256)
            </button>
          </div>
        </div>

        <MetricStrip
          items={[
            {
              key: "rec",
              label: "Receita Real Confirmada",
              value: formatBRL(reportsData.financial_performance?.real_revenue || 0),
              origin: "REAL",
              source: "Finance Engine",
            },
            {
              key: "prof",
              label: "Lucro Real / Margem",
              value: formatBRL(reportsData.financial_performance?.real_profit || 0),
              subtext: `${formatPercentBR(reportsData.financial_performance?.margin_pct || 0)} margem`,
              origin: "REAL",
            },
            {
              key: "ld",
              label: "Leads Reais & Conversão",
              value: `${reportsData.financial_performance?.leads_total ?? 0} leads`,
              subtext: `${formatPercentBR(reportsData.financial_performance?.conversion_rate_pct ?? 0)} conv.`,
              origin: "REAL",
            },
            {
              key: "int",
              label: "Conexões Externas",
              value: `${canonicalConnected} conectada(s)`,
              subtext: `${canonicalPending} opcional(is)`,
              origin: "REAL",
            },
          ]}
        />

        <details className="border-t border-[var(--ug-border-subtle)]">
          <summary className="px-5 py-3 text-xs font-semibold text-[var(--ug-text-secondary)] cursor-pointer hover:text-[var(--ug-text-primary)]">
            Ver Detalhes Executivos Consolidados &amp; Exportação JSON
          </summary>
          <div className="p-5 border-t border-[var(--ug-border-subtle)] bg-[var(--ug-surface-2)] space-y-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[var(--ug-text-secondary)] font-medium">
                Resumo estruturado auditável ({reportsData.tenant?.brand_name || "Workspace"})
              </span>
              <button
                type="button"
                aria-label="Baixar snapshot completo do relatório executivo em JSON"
                onClick={() => {
                  const blob = new Blob([JSON.stringify(reportsData, null, 2)], { type: "application/json" });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `union-growth-relatorio-executivo.json`;
                  a.click();
                  setTimeout(() => URL.revokeObjectURL(url), 10000);
                  showNotice("Relatório JSON exportado com sucesso!");
                }}
                className="px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] inline-flex items-center gap-1.5 font-medium"
              >
                <Download className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Baixar JSON Completo</span>
              </button>
            </div>
            <div className="overflow-x-auto rounded-xl border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)]">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[var(--ug-border-subtle)] text-[var(--ug-text-muted)]">
                    <th className="px-4 py-2 font-medium">Dimensão</th>
                    <th className="px-4 py-2 font-medium">Indicador</th>
                    <th className="px-4 py-2 font-medium">Valor / Estado</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--ug-border-subtle)] text-[var(--ug-text-secondary)]">
                  <tr>
                    <td className="px-4 py-2">Financeiro Real</td>
                    <td className="px-4 py-2">Receita / Custos Reais</td>
                    <td className="px-4 py-2 tabular-nums">
                      {formatBRL(reportsData.financial_performance?.real_revenue || 0)} / {formatBRL(reportsData.financial_performance?.real_total_costs || 0)}
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2">Comercial</td>
                    <td className="px-4 py-2">Leads Reais / Deals Abertos / Win Rate</td>
                    <td className="px-4 py-2 tabular-nums">
                      {reportsData.financial_performance?.leads_total ?? 0} leads • {reportsData.financial_performance?.open_deals_count ?? 0} abertos • {formatPercentBR(reportsData.financial_performance?.conversion_rate_pct ?? 0)}
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2">Integrações</td>
                    <td className="px-4 py-2">Conectadas Autenticadas vs Pendentes</td>
                    <td className="px-4 py-2 tabular-nums">
                      {canonicalConnected} conectada(s) • {canonicalPending} pendente(s)
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2">Escopo de Dados</td>
                    <td className="px-4 py-2">Origem Auditável</td>
                    <td className="px-4 py-2">Somente dados reais verificados (registros QA/Sandbox isolados)</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </details>
      </section>
    </div>
  );
}

export function IntegrationsAndSettingsWorkspace({
  mode,
  meData,
  integrationsData,
  intgStatusFilter,
  setIntgStatusFilter,
  credInputs,
  credFieldInputs,
  setCredFieldInputs,
  plansOverview,
  aiEnginesConfig,
  agentsData,
  auditData,
  apiFetch,
  onReload,
  onNavigate,
  onOpenWizard,
  settingsInitialTab,
  settingsFocusProvider,
  settingsFocusSeq,
  onOpenPasswordModal,
  showNotice,
}: any) {
  const [curPwd, setCurPwd] = useState("");
  const [newPwd, setNewPwd] = useState("");
  const [confPwd, setConfPwd] = useState("");
  const [secBusy, setSecBusy] = useState(false);
  const [intgCategoryFilter, setIntgCategoryFilter] = useState<string>("ALL");
  const [intgBusyKey, setIntgBusyKey] = useState<string>("");

  const getIntgCategory = (intg: any): string => {
    const k = String(intg?.provider_key || intg?.provider_name || "").toLowerCase();
    if (k.includes("ads") || k.includes("meta_ads") || k.includes("google_ads")) return "Anúncios & Performance";
    if (k.includes("ga4") || k.includes("analytics") || k.includes("search_console") || k.includes("pagespeed") || k.includes("semrush")) return "Analytics & SEO";
    if (k.includes("instagram") || k.includes("facebook") || k.includes("linkedin") || k.includes("tiktok") || k.includes("youtube") || k.includes("pinterest") || k.includes("wordpress") || k.includes("canva")) return "Redes Sociais & Conteúdo";
    return "CRM, Cobrança & Webhooks";
  };

  if (mode === "integrations") {
    const getCanonical = (intg: any) =>
      intg.unified_status || (intg.status === "CONNECTED" && intg.provider_key !== "google_pagespeed_insights" ? "CONNECTED" : "UNCONFIGURED");
    const connectedItems = (integrationsData || []).filter((i: any) => getCanonical(i) === "CONNECTED");
    const categories = ["Redes Sociais & Conteúdo", "Anúncios & Performance", "Analytics & SEO", "CRM, Cobrança & Webhooks"];
    const filtered = (integrationsData || []).filter((intg: any) => {
      const c = getCanonical(intg);
      if (intgStatusFilter === "CONNECTED" && c !== "CONNECTED") return false;
      if (intgStatusFilter === "PENDING" && c === "CONNECTED") return false;
      if (intgCategoryFilter !== "ALL" && getIntgCategory(intg) !== intgCategoryFilter) return false;
      return true;
    });

    return (
      <div className="space-y-5 max-w-6xl mx-auto ug-fade-in">
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-[var(--ug-text-primary)]">
            Integrações Oficiais &amp; Conectores Públicos
          </h1>
          <p className="text-xs text-[var(--ug-text-muted)]">
            Tokens criptografados em Fernet AES-128 e 5 conectores públicos operacionais sem chave.
          </p>
        </div>

        <PlainOrientationBar
          whatIsIt="Central de Conexões Oficiais & 5 Conectores Públicos Gratuitos (Sem Credenciais)"
          whyUseIt="Habilita SEO+SSL, RSS/Atom, WordPress público, Webhooks HMAC e PageSpeed imediatamente, além de OAuth 2.0 quando autorizado"
          nextStep="Teste os 5 conectores gratuitos abaixo em 1 clique ou insira tokens oficiais no catálogo"
        />

        <FreeConnectorsAndMatrixSection apiFetch={apiFetch} showNotice={showNotice} />

        <div className="space-y-3 pb-3 border-b border-[var(--ug-border)]">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-[var(--ug-text-primary)]">
                Conectar Ferramentas Externas (Status Real)
              </h2>
              <p className="text-xs text-[var(--ug-text-muted)]">
                Nenhuma conexão externa é simulada; provedores sem chave exibem estado real de configuração.
              </p>
            </div>
            <div className="flex items-center gap-1.5" role="group" aria-label="Filtrar status de integrações">
              {[
                { id: "ALL", label: `Todas (${integrationsData.length})` },
                { id: "CONNECTED", label: `Conectadas (${connectedItems.length})` },
                { id: "PENDING", label: `Pendentes (${integrationsData.length - connectedItems.length})` },
              ].map((f) => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setIntgStatusFilter(f.id as any)}
                  className={`px-3 py-1 rounded-lg text-xs font-medium border transition ${
                    intgStatusFilter === f.id
                      ? "bg-indigo-600 text-white border-indigo-500"
                      : "border-[var(--ug-border)] text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface-hover)]"
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filtrar categoria de integrações">
            <button
              type="button"
              onClick={() => setIntgCategoryFilter("ALL")}
              className={`px-2.5 py-1 rounded-full text-xs border transition ${
                intgCategoryFilter === "ALL"
                  ? "bg-indigo-600/15 border-indigo-500/40 text-[var(--ug-accent-fg)] font-semibold"
                  : "border-[var(--ug-border-subtle)] text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
              }`}
            >
              Todas as categorias ({integrationsData.length})
            </button>
            {categories.map((cat) => {
              const catItems = (integrationsData || []).filter((i: any) => getIntgCategory(i) === cat);
              const catConn = catItems.filter((i: any) => getCanonical(i) === "CONNECTED").length;
              return (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setIntgCategoryFilter(cat)}
                  className={`px-2.5 py-1 rounded-full text-xs border transition ${
                    intgCategoryFilter === cat
                      ? "bg-indigo-600/15 border-indigo-500/40 text-[var(--ug-accent-fg)] font-semibold"
                      : "border-[var(--ug-border-subtle)] text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                  }`}
                >
                  {cat} ({catConn}/{catItems.length})
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.map((intg: any) => {
            const reqFields: string[] = intg.setup_guide?.required_credentials || ["api_key"];
            const provMap = credFieldInputs[intg.provider_key] || {};
            const canonical = getCanonical(intg);
            const isConn = canonical === "CONNECTED";
            const isPartial = canonical === "PARTIAL" || canonical === "AUTHENTICATED" || canonical === "RATE_LIMITED";
            const pillStatus = isConn ? "EXECUTED" : canonical === "ERROR" ? "FAILED" : isPartial ? "PENDING" : "NEEDS_CREDENTIALS";
            const pillLabel = intg.unified_status_label || translateEnumLabel(canonical);
            const hasOAuth = Boolean(intg.setup_guide?.oauth_authorize_url);
            const intgCat = getIntgCategory(intg);
            return (
              <div key={intg.provider_key} className="ug-card rounded-xl p-4 space-y-2.5 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-semibold text-[var(--ug-text-primary)] text-sm">{intg.provider_name}</div>
                    <div className="text-xs text-[var(--ug-text-muted)]">
                      {intgCat} • {reqFields.length} credencial(is) necessária(s)
                    </div>
                  </div>
                  <StatusPill status={pillStatus} label={pillLabel} />
                </div>
                <div className="text-[var(--ug-text-secondary)]">
                  <strong>O que habilita:</strong> {intg.setup_guide.features_unlocked}
                </div>
                <div className="text-[var(--ug-text-muted)]">
                  <strong>Onde obter:</strong> {intg.setup_guide.where_to_obtain}
                </div>
                {intg.last_error && <div className="text-[var(--ug-warning-fg)] text-xs">{intg.last_error}</div>}
                <div className="grid grid-cols-1 gap-2 pt-1">
                  {reqFields.map((rk) => {
                    const inputId = `ug-intg-${intg.provider_key}-${rk}`;
                    return (
                      <div key={rk}>
                        <label htmlFor={inputId} className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-0.5 capitalize">
                          {rk.replace(/_/g, " ")}
                        </label>
                        <input
                          id={inputId}
                          type={rk.includes("secret") || rk.includes("token") || rk.includes("key") ? "password" : "text"}
                          value={provMap[rk] ?? ""}
                          onChange={(e) =>
                            setCredFieldInputs({
                              ...credFieldInputs,
                              [intg.provider_key]: { ...provMap, [rk]: e.target.value },
                            })
                          }
                          placeholder={`Ex.: cole ${rk}`}
                          className="w-full px-2.5 py-1.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
                        />
                      </div>
                    );
                  })}
                </div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <button
                    type="button"
                    disabled={intgBusyKey === intg.provider_key}
                    onClick={async () => {
                      const credsObj: Record<string, string> = {};
                      const missing: string[] = [];
                      for (const rk of reqFields) {
                        const v = (provMap[rk] || credInputs[intg.provider_key] || "").trim();
                        if (!v) missing.push(rk);
                        credsObj[rk] = v;
                      }
                      if (missing.length > 0) {
                        showNotice(`Preencha: ${missing.join(", ")}`);
                        return;
                      }
                      setIntgBusyKey(intg.provider_key);
                      try {
                        const r = await apiFetch("/api/v1/integrations/connect", {
                          method: "POST",
                          body: JSON.stringify({ provider_key: intg.provider_key, credentials: credsObj }),
                        });
                        await onReload();
                        showNotice(`${intg.provider_name}: ${r.message}`);
                      } catch (err: any) {
                        showNotice(err?.message || `Erro ao conectar ${intg.provider_name}.`);
                      } finally {
                        setIntgBusyKey("");
                      }
                    }}
                    className="flex-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-semibold"
                  >
                    {intgBusyKey === intg.provider_key ? "Salvando..." : "Salvar & Testar Conexão"}
                  </button>
                  <button
                    type="button"
                    disabled={intgBusyKey === intg.provider_key}
                    onClick={async () => {
                      setIntgBusyKey(intg.provider_key);
                      try {
                        const r = await apiFetch(`/api/v1/integrations/${intg.provider_key}/test`, { method: "POST" });
                        await onReload();
                        showNotice(`${intg.provider_name}: ${r.message}`);
                      } catch (err: any) {
                        showNotice(err?.message || `Erro ao testar ${intg.provider_name}.`);
                      } finally {
                        setIntgBusyKey("");
                      }
                    }}
                    className="px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] disabled:opacity-60 text-[var(--ug-text-primary)] font-medium"
                  >
                    Testar Conexão
                  </button>
                  {(intg.provider_key === "whatsapp_business" || intg.provider_key === "whatsapp_evolution") && onNavigate && (
                    <button
                      type="button"
                      onClick={() => onNavigate("whatsapp")}
                      className="px-3 py-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 text-[var(--ug-success-fg)] hover:bg-emerald-500/20 font-semibold"
                    >
                      Abrir Central WhatsApp →
                    </button>
                  )}
                  {hasOAuth && (
                    <button
                      type="button"
                      onClick={async () => {
                        const res = await apiFetch(`/api/v1/integrations/oauth/${intg.provider_key}/start`);
                        if (res.status === "READY" && res.authorize_url) {
                          window.open(res.authorize_url, "_blank", "noopener,noreferrer");
                        } else {
                          showNotice(res.message || "Cadastre client_id e client_secret primeiro.");
                        }
                      }}
                      className="px-3 py-1.5 rounded-lg border border-indigo-500/35 text-[var(--ug-accent-fg)] hover:bg-indigo-500/10 font-medium inline-flex items-center gap-1"
                    >
                      <ExternalLink className="w-3 h-3" aria-hidden="true" />
                      <span>OAuth 2.0</span>
                    </button>
                  )}
                  {isConn && intg.provider_key !== "google_pagespeed_insights" && (
                    <button
                      type="button"
                      onClick={async () => {
                        await apiFetch(`/api/v1/integrations/${intg.provider_key}/disconnect`, { method: "POST" });
                        await onReload();
                        showNotice(`${intg.provider_name} desconectada.`);
                      }}
                      className="px-2.5 py-1.5 rounded-lg border border-red-500/35 text-[var(--ug-danger-fg)] hover:bg-red-500/10 inline-flex items-center gap-1"
                      aria-label={`Desconectar ${intg.provider_name}`}
                    >
                      <Link2Off className="w-3 h-3" aria-hidden="true" />
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  if (mode === "audit" && auditData) {
    return (
      <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
        <AuditCenterWorkspace
          auditData={auditData}
          apiFetch={apiFetch}
          onReload={onReload}
          showNotice={showNotice}
        />

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="ug-card rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)]">
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">Logs de Execução dos Agentes de IA</h2>
            </div>
            <div className="divide-y divide-[var(--ug-border-subtle)] max-h-[520px] overflow-y-auto text-xs">
              {(auditData.agent_execution_logs || []).length === 0 ? (
                <div className="p-4">
                  <EmptyState
                    icon={<Activity className="w-5 h-5" />}
                    title="Nenhuma execução de agente registrada"
                    description="Execute qualquer especialista para visualizar o histórico técnico de execuções aqui."
                    actionLabel="Ir para Agentes"
                    onAction={() => onNavigate && onNavigate("ai_team_overview")}
                  />
                </div>
              ) : (
                auditData.agent_execution_logs.slice(0, 20).map((l: any) => (
                  <div key={l.id} className="px-5 py-3 space-y-1">
                    <div className="flex justify-between font-semibold text-[var(--ug-accent-fg)]">
                      <span>{l.agent_name}</span>
                      <span className="tabular-nums">{l.duration_ms}ms • {translateEnumLabel(l.status)}</span>
                    </div>
                    <div className="text-[var(--ug-text-secondary)]">Tarefa: {l.task_name} • {l.workflow_run_id}</div>
                    <div className="text-xs text-[var(--ug-text-muted)]">{formatDateBR(l.created_at, true)}</div>
                  </div>
                ))
              )}
            </div>
          </div>
          <div className="ug-card rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)]">
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">Trilha de Auditoria &amp; Segurança</h2>
            </div>
            <div className="divide-y divide-[var(--ug-border-subtle)] max-h-[520px] overflow-y-auto text-xs">
              {(auditData.audit_logs || []).length === 0 ? (
                <div className="p-4">
                  <EmptyState
                    icon={<ShieldCheck className="w-5 h-5" />}
                    title="Nenhum evento de auditoria registrado"
                    description="Alterações de configuração, acessos e aprovações aparecerão automaticamente nesta trilha."
                  />
                </div>
              ) : (
                auditData.audit_logs.slice(0, 20).map((a: any) => (
                  <div key={a.id} className="px-5 py-3 space-y-1">
                    <div className="flex justify-between font-semibold text-[var(--ug-success-fg)]">
                      <span>{a.action}</span>
                      <span className="tabular-nums">IP: {a.ip_address}</span>
                    </div>
                    <div className="text-[var(--ug-text-secondary)]">Ator: {a.actor} • {a.resource_type} #{a.resource_id}</div>
                    <div className="text-xs text-[var(--ug-text-muted)]">{formatDateBR(a.created_at, true)}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <UnifiedSettingsWorkspace
      meData={meData}
      integrationsData={integrationsData}
      aiEnginesConfig={aiEnginesConfig}
      agentsData={agentsData}
      plansOverview={plansOverview}
      auditData={auditData}
      apiFetch={apiFetch}
      onReload={onReload}
      onNavigate={onNavigate}
      onOpenWizard={onOpenWizard}
      initialTab={settingsInitialTab}
      focusProvider={settingsFocusProvider}
      focusSeq={settingsFocusSeq}
      onOpenPasswordModal={onOpenPasswordModal}
      showNotice={showNotice}
    />
  );
}

export function CustomerSuccessWorkspace({
  csData,
  csName,
  setCsName,
  csEmail,
  setCsEmail,
  csNps,
  setCsNps,
  csText,
  setCsText,
  apiFetch,
  onReload,
  showNotice,
}: any) {
  return (
    <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
      <div>
        <h1 className="text-lg font-semibold tracking-tight text-[var(--ug-text-primary)]">
          Customer Success, NPS &amp; Retenção
        </h1>
        <p className="text-xs text-[var(--ug-text-muted)]">
          Acompanhamento de satisfação, prevenção de churn e oportunidades reais de upsell.
        </p>
      </div>

      <MetricStrip
        items={[
          { key: "nps", label: "NPS Médio", value: `${csData.summary.average_nps} / 10`, origin: "REAL", source: "CS Engine" },
          { key: "csat", label: "CSAT Médio", value: `${csData.summary.average_csat} / 5`, origin: "REAL", source: "CS Engine" },
          { key: "churn", label: "Risco de Churn", value: csData.summary.high_churn_risk_count, origin: "REAL" },
          { key: "upsell", label: "Oportunidades Upsell", value: csData.summary.upsell_ready_count, origin: "ESTIMATED" },
        ]}
      />

      <div className="ug-card rounded-xl p-5 space-y-4">
        <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
          Registrar Pesquisa de Satisfação (NPS / CSAT) &amp; Detectar Risco ou Upsell
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3 items-end text-xs">
          <div>
            <label htmlFor="ug-cs-name" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Nome do Cliente *
            </label>
            <input id="ug-cs-name" value={csName} onChange={(e) => setCsName(e.target.value)} placeholder="Nome do Cliente" className="w-full px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]" />
          </div>
          <div>
            <label htmlFor="ug-cs-email" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              E-mail do Cliente
            </label>
            <input id="ug-cs-email" type="email" value={csEmail} onChange={(e) => setCsEmail(e.target.value)} placeholder="E-mail do Cliente" className="w-full px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]" />
          </div>
          <div>
            <label htmlFor="ug-cs-nps" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Nota NPS
            </label>
            <select id="ug-cs-nps" value={csNps} onChange={(e) => setCsNps(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]">
              {[10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0].map((n) => (
                <option key={n} value={n}>Nota NPS: {n}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="ug-cs-feedback" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Feedback do Cliente *
            </label>
            <input id="ug-cs-feedback" value={csText} onChange={(e) => setCsText(e.target.value)} placeholder="Feedback do cliente" className="w-full px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-[var(--ug-text-primary)]" />
          </div>
          <button
            type="button"
            onClick={async () => {
              if (!csName || !csText) return;
              await apiFetch("/api/v1/customer-success/feedbacks", {
                method: "POST",
                body: JSON.stringify({
                  customer_name: csName,
                  customer_email: csEmail,
                  nps_score: Number(csNps),
                  csat_score: Number(csNps) >= 8 ? 5 : 3,
                  feedback_text: csText,
                }),
              });
              setCsName("");
              setCsEmail("");
              setCsText("");
              await onReload();
              showNotice("Feedback analisado pelo AI Customer Success!");
            }}
            className="py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold h-[34px]"
          >
            Analisar Feedback
          </button>
        </div>
      </div>

      <div className="space-y-3">
        {csData.feedbacks.map((f: any) => (
          <div key={f.id} className="ug-card rounded-xl p-4 text-xs space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-[var(--ug-text-primary)]">{f.customer_name}</span>
              <StatusPill status={f.churn_risk === "HIGH" ? "FAILED" : "EXECUTED"} label={`NPS ${f.nps_score} • Risco: ${translateEnumLabel(f.churn_risk)}`} />
            </div>
            <p className="text-[var(--ug-text-secondary)]">&ldquo;{f.feedback_text}&rdquo;</p>
            <div className="text-[var(--ug-accent-fg)]"><strong>Ação de Retenção:</strong> {f.retention_suggestion}</div>
            <div className="text-[var(--ug-success-fg)]"><strong>Oportunidade Comercial (Upsell):</strong> {f.upsell_opportunity}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
