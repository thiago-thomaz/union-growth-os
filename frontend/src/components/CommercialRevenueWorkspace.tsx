"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  FileText,
  Flame,
  Radar,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import { LegacyMenuId } from "@/lib/navigation";
import { EmptyState, FilterTabBar, MetricStrip, OriginBadge, SectionCard, StatusPill } from "@/components/DesignSystem";
import { ExecutiveFunnelChart } from "@/components/Charts";
import { formatBRL, formatDateBR, formatPercentBR } from "@/lib/formatters";
import { translateEnumLabel } from "@/lib/plainLanguage";

const PIPELINE_STAGES = [
  { id: "NEW_LEAD", label: "Novo Lead" },
  { id: "QUALIFICATION", label: "Qualificação" },
  { id: "PROPOSAL", label: "Proposta Enviada" },
  { id: "NEGOTIATION", label: "Em Negociação" },
  { id: "CLOSED_WON", label: "Venda Ganha" },
  { id: "CLOSED_LOST", label: "Perdida" },
];

export function CRMAndLeadsWorkspace({
  crmData,
  revenueIntel,
  crmLeadFilter,
  setCrmLeadFilter,
  leadName,
  setLeadName,
  leadEmail,
  setLeadEmail,
  leadPhone,
  setLeadPhone,
  leadCompany,
  setLeadCompany,
  leadValue,
  setLeadValue,
  leadLgpdConsent,
  setLeadLgpdConsent,
  apiFetch,
  onReload,
  onNavigate,
  onOpenWhatsAppForLead,
  showNotice,
}: {
  crmData: any;
  revenueIntel: any;
  crmLeadFilter: string;
  setCrmLeadFilter: (v: string) => void;
  leadName: string;
  setLeadName: (v: string) => void;
  leadEmail: string;
  setLeadEmail: (v: string) => void;
  leadPhone: string;
  setLeadPhone: (v: string) => void;
  leadCompany: string;
  setLeadCompany: (v: string) => void;
  leadValue: string;
  setLeadValue: (v: string) => void;
  leadLgpdConsent: boolean;
  setLeadLgpdConsent: (v: boolean) => void;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  onNavigate: (view: LegacyMenuId) => void;
  onOpenWhatsAppForLead?: (leadId: number) => void;
  showNotice: (msg: string) => void;
}) {
  const [followUpBusyId, setFollowUpBusyId] = useState<number | null>(null);
  const [waBusyLeadId, setWaBusyLeadId] = useState<number | null>(null);
  const [smartFollowupByLead, setSmartFollowupByLead] = useState<Record<number, any>>({});
  const [crmStageTab, setCrmStageTab] = useState<"ALL" | "NEW_LEAD" | "QUALIFICATION" | "NEGOTIATION" | "HOT">("ALL");
  const [leadBusy, setLeadBusy] = useState(false);
  const [creatingDealLeadId, setCreatingDealLeadId] = useState<number | null>(null);
  const revSum = revenueIntel?.summary;
  const hotLeads: any[] = revenueIntel?.hot_uncontacted_leads || [];
  const hotLeadIds = new Set(hotLeads.map((x) => x.lead_id));

  const matchesStageTab = (l: any, tab: string) => {
    if (tab === "ALL") return true;
    const st = String(l.pipeline_stage || "").toUpperCase();
    if (tab === "HOT") return hotLeadIds.has(l.id) || Number(l.lead_score || 0) >= 70;
    if (tab === "NEW_LEAD") return st === "NEW_LEAD" || st === "NEW";
    if (tab === "QUALIFICATION") return st === "QUALIFICATION" || st === "QUALIFIED";
    if (tab === "NEGOTIATION") return st === "NEGOTIATION" || st === "PROPOSAL";
    return true;
  };

  const visibleLeads = (crmData?.leads || []).filter((l: any) => {
    if (!matchesStageTab(l, crmStageTab)) return false;
    const q = crmLeadFilter.trim().toLowerCase();
    if (!q) return true;
    return `${l.full_name || ""} ${l.company_name || ""} ${l.email || ""} ${l.qualification_status || ""} ${l.pipeline_stage || ""}`
      .toLowerCase()
      .includes(q);
  });

  // Agrupa tarefas repetitivas idênticas (ex.: retornos gerados em lote) preservando contagem real
  const groupedActivities = Object.values(
    (crmData?.activities || []).reduce((acc: Record<string, any>, a: any) => {
      const k = `${a.subject || ""}::${a.description || ""}`;
      if (!acc[k]) acc[k] = { ...a, _groupCount: 1 };
      else acc[k]._groupCount += 1;
      return acc;
    }, {})
  ) as any[];

  return (
    <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-[var(--ug-text-primary)]">
            CRM, Leads &amp; Atendimento Comercial
          </h1>
          <p className="text-xs text-[var(--ug-text-muted)]">
            Qualificação com base legal LGPD, follow-ups inteligentes e conversão para o pipeline.
          </p>
        </div>
      </div>

      {revSum && (
        <MetricStrip
          items={[
            {
              key: "real_leads",
              label: "Leads Reais",
              value: revSum.real_leads_count,
              subtext: "Base LGPD validada",
              origin: "REAL",
            },
            {
              key: "hot_uncontacted",
              label: "Leads Quentes em Entrada",
              value: revSum.hot_uncontacted_count,
              subtext: revSum.hot_uncontacted_count > 0 ? "Priorizar 1º contato" : "Nenhum lead quente parado",
              origin: "REAL",
            },
            {
              key: "stalled_deals",
              label: "Negociações Paradas",
              value: revSum.stalled_deals_count,
              subtext: revSum.stalled_deals_count > 0 ? "Ação recomendada no funil" : "Fluxo em movimento",
              origin: "REAL",
              onClick: () => onNavigate("commercial"),
            },
            {
              key: "win_rate",
              label: "Taxa de Conversão",
              value: formatPercentBR(revSum.win_rate_pct),
              subtext:
                revSum.won_deals_count > 0
                  ? `${revSum.won_deals_count} ganha(s) • Ticket ${formatBRL(revSum.avg_ticket_brl)}`
                  : "Sem vendas ganhas reais (dados TEST excluídos)",
              origin: revSum.won_deals_count > 0 ? "REAL" : "ESTIMATED",
            },
          ]}
        />
      )}

      {/* Próxima Melhor Ação (CRM Revenue Intelligence) */}
      {(revenueIntel?.next_best_actions || []).length > 0 && (
        <section className="ug-card rounded-xl p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2.5 min-w-0">
            <Flame className="w-4 h-4 text-[var(--ug-warning-fg)] shrink-0" aria-hidden="true" />
            <div className="min-w-0">
              <span className="font-semibold text-[var(--ug-text-primary)]">
                Próxima Ação de Receita:{" "}
              </span>
              <span className="text-[var(--ug-text-secondary)]">
                {revenueIntel.next_best_actions[0].title} — {revenueIntel.next_best_actions[0].impact}
              </span>
            </div>
          </div>
          {revenueIntel.next_best_actions[0].type === "QUICK_FOLLOWUP" && (
            <button
              type="button"
              disabled={followUpBusyId === revenueIntel.next_best_actions[0].lead_id}
              onClick={async () => {
                const lid = revenueIntel.next_best_actions[0].lead_id;
                setFollowUpBusyId(lid);
                try {
                  const res = await apiFetch(`/api/v1/crm/leads/${lid}/quick-followup`, { method: "POST" });
                  await onReload();
                  showNotice(res?.message || "Follow-up registrado!");
                } catch (err: any) {
                  showNotice(err?.message || "Erro ao registrar follow-up.");
                } finally {
                  setFollowUpBusyId(null);
                }
              }}
              className="px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-medium shrink-0"
            >
              Registrar Follow-up (1 Clique)
            </button>
          )}
        </section>
      )}

      {/* Cadastro rápido LGPD */}
      <section className="ug-card rounded-xl p-5 space-y-4">
        <div>
          <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
            Capturar e Qualificar Novo Lead (CRM com IA &amp; LGPD)
          </h2>
          <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
            Ao registrar, a IA calcula a pontuação (0 a 100) e agenda o próximo passo comercial.
          </p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-6 gap-3 items-end text-xs">
          <div>
            <label htmlFor="ug-lead-name-input" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Nome do Contato *
            </label>
            <input
              id="ug-lead-name-input"
              value={leadName}
              onChange={(e) => setLeadName(e.target.value)}
              placeholder="Ex.: Maria Oliveira"
              className="ug-input"
            />
          </div>
          <div>
            <label htmlFor="ug-lead-email-input" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              E-mail Corporativo *
            </label>
            <input
              id="ug-lead-email-input"
              type="email"
              value={leadEmail}
              onChange={(e) => setLeadEmail(e.target.value)}
              placeholder="Ex.: maria@empresa.com.br"
              className="ug-input"
            />
          </div>
          <div>
            <label htmlFor="ug-lead-phone-input" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              WhatsApp / Telefone
            </label>
            <input
              id="ug-lead-phone-input"
              value={leadPhone}
              onChange={(e) => setLeadPhone(e.target.value)}
              placeholder="Ex.: +55 11 99999-0000"
              className="ug-input"
            />
          </div>
          <div>
            <label htmlFor="ug-lead-company-input" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Empresa
            </label>
            <input
              id="ug-lead-company-input"
              value={leadCompany}
              onChange={(e) => setLeadCompany(e.target.value)}
              placeholder="Ex.: Alpha Soluções"
              className="ug-input"
            />
          </div>
          <div>
            <label htmlFor="ug-lead-value-input" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Valor Estimado (R$)
            </label>
            <input
              id="ug-lead-value-input"
              type="number"
              value={leadValue}
              onChange={(e) => setLeadValue(e.target.value)}
              placeholder="Ex.: 15000"
              className="ug-input tabular-nums"
            />
          </div>
          <button
            type="button"
            disabled={leadBusy}
            onClick={async () => {
              if (leadBusy) return;
              if (!leadName.trim() || !leadEmail.trim()) {
                showNotice("Preencha o Nome do Contato e o E-mail Corporativo para registrar o lead.");
                return;
              }
              if (!leadLgpdConsent) {
                showNotice("Marque a confirmação de consentimento LGPD antes de cadastrar o lead.");
                return;
              }
              setLeadBusy(true);
              try {
                await apiFetch("/api/v1/crm/leads", {
                  method: "POST",
                  body: JSON.stringify({
                    full_name: leadName.trim(),
                    email: leadEmail.trim(),
                    phone: leadPhone.trim(),
                    company_name: leadCompany.trim(),
                    buy_intent: "URGENT",
                    estimated_value: Number(leadValue) || 0,
                    consent_lgpd: true,
                    data_origin: "REAL",
                  }),
                });
                setLeadName("");
                setLeadEmail("");
                setLeadPhone("");
                setLeadCompany("");
                await onReload();
                showNotice("Lead cadastrado, pontuado pelo AI Sales Director e follow-up criado!");
              } catch (err: any) {
                showNotice(err?.message || "Erro ao registrar lead.");
              } finally {
                setLeadBusy(false);
              }
            }}
            className="py-2 px-3 rounded-lg bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white text-xs font-semibold h-[34px]"
          >
            {leadBusy ? "Registrando..." : "Qualificar & Registrar"}
          </button>
        </div>
        <div className="flex items-center gap-2 pt-1">
          <input
            id="ug-lead-lgpd-checkbox"
            type="checkbox"
            checked={leadLgpdConsent}
            onChange={(e) => setLeadLgpdConsent(e.target.checked)}
            className="rounded border-[var(--ug-border)]"
          />
          <label htmlFor="ug-lead-lgpd-checkbox" className="text-xs text-[var(--ug-text-secondary)] cursor-pointer">
            Confirmo que o contato autorizou o tratamento comercial destes dados conforme a LGPD.
          </label>
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-7 ug-card rounded-xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                Base de Leads Qualificados ({crmData.leads.length})
              </h2>
              <input
                id="ug-crm-search-input"
                value={crmLeadFilter}
                onChange={(e) => setCrmLeadFilter(e.target.value)}
                placeholder="Buscar lead por nome, empresa ou status..."
                aria-label="Filtrar leads no CRM"
                className="w-full sm:w-64 bg-[var(--ug-bg)] border border-[var(--ug-border)] rounded-lg px-3 py-1.5 text-xs text-[var(--ug-text-primary)]"
              />
            </div>
            <FilterTabBar
              ariaLabel="Filtrar leads por estágio"
              activeId={crmStageTab}
              onChange={(id) => setCrmStageTab(id as any)}
              tabs={[
                { id: "ALL", label: "Todos", count: (crmData?.leads || []).length },
                { id: "NEW_LEAD", label: "Novos", count: (crmData?.leads || []).filter((x: any) => matchesStageTab(x, "NEW_LEAD")).length },
                { id: "QUALIFICATION", label: "Qualificação", count: (crmData?.leads || []).filter((x: any) => matchesStageTab(x, "QUALIFICATION")).length },
                { id: "NEGOTIATION", label: "Negociação", count: (crmData?.leads || []).filter((x: any) => matchesStageTab(x, "NEGOTIATION")).length },
                { id: "HOT", label: "Prioritários", count: (crmData?.leads || []).filter((x: any) => matchesStageTab(x, "HOT")).length },
              ]}
            />
          </div>
          {visibleLeads.length === 0 ? (
            <div className="p-4">
              <EmptyState
                headingLevel={3}
                title={crmData.leads.length === 0 ? "Nenhum lead cadastrado ainda" : "Nenhum lead corresponde à busca"}
                description={
                  crmData.leads.length === 0
                    ? "Use o formulário acima para registrar seu primeiro contato qualificado."
                    : "Tente outro nome, empresa ou limpe o campo de busca."
                }
                actionLabel={crmLeadFilter ? "Limpar busca" : undefined}
                onAction={crmLeadFilter ? () => setCrmLeadFilter("") : undefined}
              />
            </div>
          ) : (
            <div className="divide-y divide-[var(--ug-border-subtle)]">
              {visibleLeads.map((l: any) => (
                <div key={l.id} className="px-5 py-3.5 hover:bg-[var(--ug-surface-hover)] transition flex flex-wrap justify-between items-center gap-3 text-xs">
                  <div className="space-y-0.5 min-w-0">
                    <div className="font-semibold text-[var(--ug-text-primary)] flex items-center gap-2 flex-wrap">
                      <span>{l.full_name} ({l.company_name || "Direto"})</span>
                      {hotLeadIds.has(l.id) && (
                        <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-[var(--ug-warning-fg)] text-xs font-medium">
                          Prioritário
                        </span>
                      )}
                    </div>
                    <div className="text-[var(--ug-text-muted)]">
                      {l.email} {l.phone ? `• ${l.phone}` : ""} • Origem: {translateEnumLabel(l.source_channel)}
                    </div>
                    <div className="text-[var(--ug-accent-fg)] tabular-nums">
                      {translateEnumLabel(l.qualification_status)} • {translateEnumLabel(l.pipeline_stage)} • Est.: {formatBRL(l.estimated_value)}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-[var(--ug-success-fg)] font-semibold tabular-nums">
                      Score {l.lead_score}/100
                    </span>
                    <OriginBadge origin={l.data_origin} />
                    <button
                      type="button"
                      disabled={creatingDealLeadId === l.id}
                      onClick={async () => {
                        setCreatingDealLeadId(l.id);
                        try {
                          const res = await apiFetch("/api/v1/crm/deals", {
                            method: "POST",
                            body: JSON.stringify({
                              lead_id: l.id,
                              title: `${l.company_name || l.full_name} — Negociação`,
                              stage: "QUALIFICATION",
                              value: Number(l.estimated_value) || 0,
                              probability_pct: 50,
                              data_origin: "REAL",
                            }),
                          });
                          await onReload();
                          showNotice(res?.message || `Negociação criada para ${l.full_name} no Pipeline!`);
                          onNavigate("commercial");
                        } catch (err: any) {
                          showNotice(err?.message || "Erro ao criar negociação.");
                        } finally {
                          setCreatingDealLeadId(null);
                        }
                      }}
                      className="min-h-[34px] px-2.5 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white text-xs font-medium inline-flex items-center gap-1"
                    >
                      <span>{creatingDealLeadId === l.id ? "Criando..." : "Criar Negociação →"}</span>
                    </button>
                    <button
                      type="button"
                      disabled={followUpBusyId === l.id}
                      onClick={async () => {
                        setFollowUpBusyId(l.id);
                        try {
                          const res = await apiFetch(`/api/v1/crm/leads/${l.id}/smart-followup`, { method: "POST" });
                          setSmartFollowupByLead((prev) => ({ ...prev, [l.id]: res }));
                          await onReload();
                          showNotice(res?.message || "Sugestão de follow-up gerada!");
                        } catch (err: any) {
                          showNotice(err?.message || "Não foi possível preparar follow-up.");
                        } finally {
                          setFollowUpBusyId(null);
                        }
                      }}
                      className="min-h-[34px] px-2.5 py-1 rounded-lg bg-[var(--ug-accent-soft)] border border-[var(--ug-accent-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-accent-fg)] text-xs font-medium"
                    >
                      Follow-up IA
                    </button>
                    {!l.opt_out && l.phone && onOpenWhatsAppForLead && (
                      <button
                        type="button"
                        disabled={waBusyLeadId === l.id}
                        onClick={async () => {
                          setWaBusyLeadId(l.id);
                          try {
                            const res = await apiFetch(`/api/v1/local-leads/whatsapp/crm/${l.id}/prepare`, { method: "POST" });
                            if (res?.lead?.id) {
                              onOpenWhatsAppForLead(res.lead.id);
                            }
                          } catch (err: any) {
                            showNotice(err?.message || "Não foi possível abrir contato no WhatsApp.");
                          } finally {
                            setWaBusyLeadId(null);
                          }
                        }}
                        className="min-h-[34px] px-2.5 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-xs font-semibold"
                      >
                        {waBusyLeadId === l.id ? "Abrindo..." : "WhatsApp"}
                      </button>
                    )}
                    {hotLeadIds.has(l.id) && (
                      <button
                        type="button"
                        disabled={followUpBusyId === l.id}
                        onClick={async () => {
                          setFollowUpBusyId(l.id);
                          try {
                            const res = await apiFetch(`/api/v1/crm/leads/${l.id}/quick-followup`, { method: "POST" });
                            await onReload();
                            showNotice(res?.message || "Follow-up criado!");
                          } finally {
                            setFollowUpBusyId(null);
                          }
                        }}
                        className="min-h-[34px] px-2.5 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] text-xs font-medium"
                      >
                        Follow-up
                      </button>
                    )}
                  </div>
                  {smartFollowupByLead[l.id] && (
                    <div className="w-full mt-2 p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-accent-border)] text-xs space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--ug-accent-fg)]">
                          {smartFollowupByLead[l.id].channel_connected
                            ? "Canal conectado • Aguardando Aprovação"
                            : "Modo Manual Seguro (nenhum canal externo conectado)"}
                        </span>
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              await navigator.clipboard.writeText(smartFollowupByLead[l.id].draft_message || "");
                              showNotice("Mensagem copiada! Nenhuma mensagem foi enviada automaticamente.");
                            } catch {
                              showNotice("Copie o texto abaixo manualmente.");
                            }
                          }}
                          className="px-2 py-0.5 rounded border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)]"
                        >
                          Copiar Texto
                        </button>
                      </div>
                      <div className="text-[var(--ug-text-secondary)] whitespace-pre-line">
                        {smartFollowupByLead[l.id].draft_message}
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="lg:col-span-5 ug-card rounded-xl overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">Atividades &amp; Retorno Comercial</h2>
            <button
              type="button"
              onClick={() => onNavigate("commercial")}
              className="text-xs font-medium text-[var(--ug-accent-fg)] hover:underline inline-flex items-center gap-1"
            >
              <span>Avançar no Funil</span>
              <ArrowRight className="w-3 h-3" aria-hidden="true" />
            </button>
          </div>
          {groupedActivities.length === 0 ? (
            <div className="p-4">
              <EmptyState
                headingLevel={3}
                title="Nenhuma tarefa de retorno aberta"
                description="Ao registrar um lead ao lado, o AI Sales Director cria automaticamente o próximo passo de acompanhamento."
              />
            </div>
          ) : (
            <div className="divide-y divide-[var(--ug-border-subtle)]">
              {groupedActivities.slice(0, 12).map((a: any) => (
                <div key={a.id} className="px-5 py-3 text-xs space-y-1">
                  <div className="flex justify-between font-semibold text-[var(--ug-text-primary)] gap-2">
                    <span className="truncate flex items-center gap-1.5">
                      <span>{a.subject}</span>
                      {a._groupCount > 1 && (
                        <span className="px-1.5 py-0.5 rounded bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] text-xs font-medium text-[var(--ug-text-secondary)] tabular-nums">
                          ×{a._groupCount}
                        </span>
                      )}
                    </span>
                    <span className="text-xs text-[var(--ug-accent-fg)] tabular-nums shrink-0">{formatDateBR(a.due_date)}</span>
                  </div>
                  <div className="text-xs text-[var(--ug-text-muted)]">{a.description}</div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export function CommercialPipelineWorkspace({
  crmData,
  revenueIntel,
  dealTitle,
  setDealTitle,
  dealValue,
  setDealValue,
  dealStage,
  setDealStage,
  apiFetch,
  onReload,
  onNavigate,
  showNotice,
}: {
  crmData: any;
  revenueIntel: any;
  dealTitle: string;
  setDealTitle: (v: string) => void;
  dealValue: string;
  setDealValue: (v: string) => void;
  dealStage: string;
  setDealStage: (v: string) => void;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  onNavigate: (view: LegacyMenuId) => void;
  showNotice: (msg: string) => void;
}) {
  const [dealBusy, setDealBusy] = useState(false);
  const [movingDealId, setMovingDealId] = useState<number | null>(null);
  const stalledIds = new Set((revenueIntel?.stalled_deals || []).map((d: any) => d.deal_id));

  const NEXT_STAGE_MAP: Record<string, { id: string; label: string }> = {
    NEW_LEAD: { id: "QUALIFICATION", label: "Qualificação" },
    QUALIFICATION: { id: "PROPOSAL", label: "Proposta" },
    PROPOSAL: { id: "NEGOTIATION", label: "Negociação" },
    NEGOTIATION: { id: "CLOSED_WON", label: "Fechar Venda" },
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
      <div>
        <h1 className="text-lg font-semibold tracking-tight text-[var(--ug-text-primary)]">
          Pipeline Comercial &amp; Funil de Vendas
        </h1>
        <p className="text-xs text-[var(--ug-text-muted)]">
          Negociações em andamento, probabilidade real por etapa e movimentação rápida.
        </p>
      </div>

      <MetricStrip
        items={[
          {
            key: "open_deals",
            label: "Negociações Abertas",
            value: crmData.commercial_summary.open_deals_count,
            subtext: stalledIds.size > 0 ? `${stalledIds.size} parada(s) precisando de ação` : "Em ritmo saudável",
            origin: "REAL",
          },
          {
            key: "won_deals",
            label: "Vendas Fechadas",
            value: crmData.commercial_summary.won_deals_count,
            subtext: `Win Rate ${formatPercentBR(crmData.commercial_summary.win_rate_pct ?? revenueIntel?.summary?.win_rate_pct ?? 0)}`,
            origin: "REAL",
          },
          {
            key: "won_rev",
            label: "Receita Fechada",
            value: formatBRL(crmData.commercial_summary.won_revenue_brl || 0),
            subtext: "Contratos ganhos",
            origin: "REAL",
          },
          {
            key: "forecast",
            label: "Previsão Ponderada do Funil",
            value: formatBRL(crmData.commercial_summary.weighted_forecast_brl || 0),
            subtext: "Valor ajustado por etapa",
            origin: "ESTIMATED",
          },
        ]}
      />

      <section className="ug-card rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">Nova Negociação no Pipeline</h2>
            <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
              Cadastre oportunidades para acompanhar etapa por etapa até o fechamento.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("multibusiness")}
            className="text-xs font-medium text-[var(--ug-accent-fg)] hover:underline inline-flex items-center gap-1"
          >
            <FileText className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Gerar Proposta com PDF →</span>
          </button>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end text-xs">
          <div>
            <label htmlFor="ug-deal-title-input" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Título da Negociação *
            </label>
            <input
              id="ug-deal-title-input"
              value={dealTitle}
              onChange={(e) => setDealTitle(e.target.value)}
              placeholder="Ex.: Projeto Automação IA — Sul Logística"
              className="ug-input"
            />
          </div>
          <div>
            <label htmlFor="ug-deal-value-input" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Valor do Contrato (R$)
            </label>
            <input
              id="ug-deal-value-input"
              type="number"
              value={dealValue}
              onChange={(e) => setDealValue(e.target.value)}
              placeholder="Ex.: 25000"
              className="ug-input tabular-nums"
            />
          </div>
          <div>
            <label htmlFor="ug-deal-stage-select" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
              Etapa Atual
            </label>
            <select
              id="ug-deal-stage-select"
              value={dealStage}
              onChange={(e) => setDealStage(e.target.value)}
              className="ug-input"
            >
              {PIPELINE_STAGES.map((st) => (
                <option key={st.id} value={st.id}>
                  {st.label}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            disabled={dealBusy}
            onClick={async () => {
              if (dealBusy) return;
              if (!dealTitle.trim()) {
                showNotice("Informe o Título da Negociação antes de adicionar ao funil.");
                return;
              }
              setDealBusy(true);
              try {
                await apiFetch("/api/v1/crm/deals", {
                  method: "POST",
                  body: JSON.stringify({
                    title: dealTitle.trim(),
                    stage: dealStage,
                    value: Number(dealValue) || 0,
                    probability_pct: 70,
                    data_origin: "REAL",
                  }),
                });
                setDealTitle("");
                await onReload();
                showNotice("Negociação adicionada ao Pipeline Comercial!");
              } catch (err: any) {
                showNotice(err?.message || "Erro ao registrar negociação.");
              } finally {
                setDealBusy(false);
              }
            }}
            className="min-h-[38px] py-2 px-3 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-xs font-semibold"
          >
            {dealBusy ? "Adicionando..." : "Adicionar Negociação ao Funil"}
          </button>
        </div>
      </section>

      {/* Funil Visual Executivo acima do Kanban */}
      <SectionCard
        title="Distribuição por Etapa do Funil"
        subtitle="Contagem e valor contratual acumulado em cada estágio comercial"
        badge={<OriginBadge origin="REAL" />}
      >
        <ExecutiveFunnelChart
          ariaLabel="Distribuição visual das negociações por etapa"
          stages={PIPELINE_STAGES.slice(0, 5).map((st) => {
            const list = (crmData.deals || []).filter((d: any) => d.stage === st.id);
            const sumVal = list.reduce((acc: number, d: any) => acc + Number(d.value || d.value_brl || 0), 0);
            return {
              key: st.id,
              label: st.label,
              count: list.length,
              valueLabel: sumVal > 0 ? formatBRL(sumVal) : undefined,
            };
          })}
        />
      </SectionCard>

      {/* Kanban Onda 1 com rolagem horizontal fluida e cards espaçosos (264px+) */}
      {(crmData.deals || []).length === 0 ? (
        <SectionCard title="Pipeline Comercial">
          <EmptyState
            headingLevel={3}
            title="Nenhuma negociação ativa no funil"
            description="Cadastre sua primeira oportunidade comercial acima para acompanhar propostas, probabilidade e previsões."
            actionLabel="Criar primeira negociação"
            onAction={() => document.getElementById("ug-deal-title-input")?.focus()}
          />
        </SectionCard>
      ) : (
      <div className="overflow-x-auto pb-2">
        <div className="flex gap-3 min-w-max">
          {PIPELINE_STAGES.map((stageObj) => {
            const stageDeals = crmData.deals.filter((d: any) => d.stage === stageObj.id);
            const stageTotal = stageDeals.reduce((sum: number, d: any) => sum + Number(d.value || d.value_brl || 0), 0);
            return (
              <div key={stageObj.id} className="ug-card rounded-2xl p-3.5 space-y-3 w-[264px] shrink-0 flex flex-col">
                <div className="flex items-center justify-between gap-2 pb-2 border-b border-[var(--ug-border-subtle)]">
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-[var(--ug-text-primary)] truncate">{stageObj.label}</div>
                    {stageTotal > 0 && (
                      <div className="text-xs text-[var(--ug-success-fg)] font-medium tabular-nums">
                        {formatBRL(stageTotal)}
                      </div>
                    )}
                  </div>
                  <span className="px-2 py-0.5 rounded-full bg-[var(--ug-accent-soft)] text-xs font-semibold tabular-nums text-[var(--ug-accent-fg)] shrink-0">
                    {stageDeals.length}
                  </span>
                </div>
                {stageDeals.length === 0 ? (
                  <div className="py-8 text-center text-xs text-[var(--ug-text-muted)] border border-dashed border-[var(--ug-border-subtle)] rounded-xl">
                    Sem itens
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {stageDeals.map((d: any) => (
                      <div key={d.id} className="p-3 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] text-xs space-y-2">
                        <div className="font-semibold text-[var(--ug-text-primary)] flex items-start justify-between gap-1.5">
                          <span className="break-words min-w-0 leading-snug">{d.title}</span>
                          {stalledIds.has(d.id) && (
                            <AlertTriangle className="w-3.5 h-3.5 text-[var(--ug-warning-fg)] shrink-0" aria-label="Negociação parada" />
                          )}
                        </div>
                        <div className="space-y-1">
                          <div className="text-sm text-[var(--ug-success-fg)] font-semibold tabular-nums whitespace-nowrap">
                            {formatBRL(d.value || 0)}
                          </div>
                          <div className="text-xs text-[var(--ug-text-muted)] tabular-nums inline-flex items-center gap-1.5 flex-wrap">
                            <span>Prob.: {d.probability_pct ?? 50}%</span>
                            <OriginBadge origin="ESTIMATED" />
                          </div>
                          <div className="text-xs text-[var(--ug-accent-fg)] truncate">
                            {d.next_action || (NEXT_STAGE_MAP[d.stage] ? `Próxima ação: ${NEXT_STAGE_MAP[d.stage].label}` : "Negociação encerrada")}
                          </div>
                        </div>
                        {NEXT_STAGE_MAP[d.stage] && (
                          <button
                            type="button"
                            disabled={movingDealId === d.id}
                            onClick={async () => {
                              const nextObj = NEXT_STAGE_MAP[d.stage];
                              setMovingDealId(d.id);
                              try {
                                const mv = await apiFetch(`/api/v1/crm/deals/${d.id}/move-stage`, {
                                  method: "POST",
                                  body: JSON.stringify({ stage: nextObj.id }),
                                });
                                await onReload();
                                showNotice(`Avançado para ${translateEnumLabel(nextObj.id)} (Prob. ${mv?.probability_pct ?? "-"}%)!`);
                              } finally {
                                setMovingDealId(null);
                              }
                            }}
                            className="w-full min-h-[32px] px-2.5 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white text-xs font-medium flex items-center justify-center gap-1 transition"
                          >
                            <span>{movingDealId === d.id ? "Movendo..." : `Avançar: ${NEXT_STAGE_MAP[d.stage].label} →`}</span>
                          </button>
                        )}
                        <select
                          aria-label={`Mover etapa de ${d.title}`}
                          value={d.stage}
                          onChange={async (e) => {
                            const nextStage = e.target.value;
                            const mv = await apiFetch(`/api/v1/crm/deals/${d.id}/move-stage`, {
                              method: "POST",
                              body: JSON.stringify({ stage: nextStage }),
                            });
                            await onReload();
                            showNotice(`Negociação movida para ${translateEnumLabel(nextStage)} (Prob. ${mv?.probability_pct ?? "-"}%)!`);
                          }}
                          className="w-full min-h-[34px] px-2.5 py-1 rounded-lg bg-[var(--ug-surface)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-secondary)]"
                        >
                          {PIPELINE_STAGES.map((s) => (
                            <option key={s.id} value={s.id}>
                              Mover: {s.label}
                            </option>
                          ))}
                        </select>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
      )}
    </div>
  );
}

export function MultiBusinessAndProposalsWorkspace({
  mbDashboard,
  setMbDashboard,
  selectedUnit,
  setSelectedUnit,
  token,
  activeTenantId,
  propClientName,
  setPropClientName,
  propClientCompany,
  setPropClientCompany,
  propClientEmail,
  setPropClientEmail,
  propServiceCode,
  setPropServiceCode,
  propProblem,
  setPropProblem,
  agencyClientName,
  setAgencyClientName,
  agencyBrandName,
  setAgencyBrandName,
  agencyPlanTier,
  setAgencyPlanTier,
  agencyRetainer,
  apiFetch,
  onNavigate,
  showNotice,
}: {
  mbDashboard: any;
  setMbDashboard: (v: any) => void;
  selectedUnit: string;
  setSelectedUnit: (v: string) => void;
  token: string;
  activeTenantId: number | null;
  propClientName: string;
  setPropClientName: (v: string) => void;
  propClientCompany: string;
  setPropClientCompany: (v: string) => void;
  propClientEmail: string;
  setPropClientEmail: (v: string) => void;
  propServiceCode: string;
  setPropServiceCode: (v: string) => void;
  propProblem: string;
  setPropProblem: (v: string) => void;
  agencyClientName: string;
  setAgencyClientName: (v: string) => void;
  agencyBrandName: string;
  setAgencyBrandName: (v: string) => void;
  agencyPlanTier: string;
  setAgencyPlanTier: (v: string) => void;
  agencyRetainer: string;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onNavigate: (view: LegacyMenuId) => void;
  showNotice: (msg: string) => void;
}) {
  const [subSection, setSubSection] = useState<string>("propostas");
  const [showAllFunnelStages, setShowAllFunnelStages] = useState(false);
  const proposalHtmlCacheRef = useRef<Record<string, string>>({});

  useEffect(() => {
    const proposals: any[] = mbDashboard?.proposals || [];
    if (!proposals.length) return;
    let cancelled = false;
    const hdrs: Record<string, string> = {};
    if (token) hdrs["Authorization"] = `Bearer ${token}`;
    if (activeTenantId) hdrs["X-Tenant-Id"] = String(activeTenantId);
    for (const p of proposals.slice(0, 6)) {
      if (!p?.pdf_url || proposalHtmlCacheRef.current[p.pdf_url]) continue;
      fetch(p.pdf_url, { headers: hdrs })
        .then((r) => (r.ok ? r.text() : ""))
        .then((txt) => {
          if (!cancelled && txt) proposalHtmlCacheRef.current[p.pdf_url] = txt;
        })
        .catch(() => {});
    }
    return () => {
      cancelled = true;
    };
  }, [mbDashboard?.proposals, token, activeTenantId]);

  const fin = mbDashboard?.financial_summary?.consolidated;
  const panel18 = mbDashboard?.phase18_1_executive_panel;
  const funnelEntries = Object.entries(mbDashboard?.sales_funnel_10_stages || {});

  return (
    <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
      {/* Cabeçalho Enxuto + Filtro de Unidade */}
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-[var(--ug-text-primary)]">
            Propostas PDF, Contratos &amp; Operação Multinegócio
          </h1>
          <p className="text-xs text-[var(--ug-text-muted)]">
            Fonte: {mbDashboard.data_source} • Período: {mbDashboard.period_reference} • Separação estrita entre DADO REAL, PROJEÇÃO e META
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {[
            { code: "ALL", label: "Visão Consolidada (3 Unidades)" },
            { code: "UNION_TECH", label: "Unidade A: UNION TECH" },
            { code: "UNION_AGENCY", label: "Unidade B: UNION AGENCY" },
            { code: "UNION_PARTNERS", label: "Unidade C: UNION PARTNERS" },
          ].map((u) => (
            <button
              key={u.code}
              type="button"
              onClick={async () => {
                setSelectedUnit(u.code);
                const res = await apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${u.code}`);
                setMbDashboard(res);
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                selectedUnit === u.code
                  ? "bg-indigo-600 border-indigo-500 text-white"
                  : "border-[var(--ug-border)] text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface-hover)]"
              }`}
            >
              {u.label}
            </button>
          ))}
          <button
            type="button"
            onClick={async () => {
              await apiFetch("/api/v1/ceo/multibusiness-briefing", { method: "POST" });
              const res = await apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${selectedUnit}`);
              setMbDashboard(res);
              showNotice("Briefing Consolidado Multinegócio gerado pelo AI CEO!");
            }}
            className="px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-700 hover:bg-emerald-600 text-white"
          >
            Gerar Briefing CEO Multinegócio
          </button>
        </div>
      </section>

      {/* KPIs Consolidados em MetricStrip Único */}
      {fin && (
        <MetricStrip
          items={[
            {
              key: "rev",
              label: "Receita Confirmada",
              value: formatBRL(fin.dado_real.received_confirmed_revenue_brl || 0),
              subtext: `MRR Ativo: ${formatBRL(fin.dado_real.monthly_recurring_revenue_mrr_brl || 0)}`,
              origin: "REAL",
            },
            {
              key: "profit",
              label: "Lucro Líquido & Margem",
              value: formatBRL(fin.dado_real.net_profit_brl || 0),
              subtext: `Margem: ${formatPercentBR(fin.dado_real.margin_pct)} • Custos: ${formatBRL(fin.dado_real.expenses_and_costs_brl || 0)}`,
              origin: "REAL",
            },
            {
              key: "pipe",
              label: "Pipeline Ponderado",
              value: formatBRL(fin.projecao.weighted_pipeline_projection_brl || 0),
              subtext: `Negociações abertas: ${fin.projecao.open_deals_count}`,
              origin: "ESTIMATED",
            },
            {
              key: "goal",
              label: "Meta Mensal",
              value: formatBRL(fin.meta.monthly_revenue_goal_brl || 0),
              subtext: `Atingimento Real: ${formatPercentBR(fin.meta.goal_attainment_pct)}`,
              origin: "GOAL",
            },
          ]}
        />
      )}

      {/* Transparência Financeira + Toggle do Funil de 17 Etapas */}
      {panel18 && (
        <section className="ug-card rounded-xl overflow-hidden">
          <div className="px-5 py-3 border-b border-[var(--ug-border-subtle)] flex flex-wrap justify-between items-center gap-2 text-xs">
            <span className="font-semibold text-[var(--ug-text-primary)]">
              Transparência Financeira (Real • Estimativa • Projeção • Meta • Sandbox)
            </span>
            <div className="flex items-center gap-3">
              <span className="text-xs text-[var(--ug-success-fg)] font-medium">
                1º Pagamento Live: {panel18.REAL.first_real_paid_customer_verified ? "Confirmado" : `Aguardando (${formatBRL(0)})`}
              </span>
              {funnelEntries.length > 0 && (
                <button
                  type="button"
                  onClick={() => setShowAllFunnelStages((v) => !v)}
                  className="text-xs text-[var(--ug-accent-fg)] hover:underline inline-flex items-center gap-1"
                >
                  <span>{showAllFunnelStages ? "Ocultar etapas detalhadas" : `Ver funil (${funnelEntries.length} etapas)`}</span>
                  {showAllFunnelStages ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                </button>
              )}
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 divide-y sm:divide-y-0 sm:divide-x divide-[var(--ug-border-subtle)] text-xs">
            <div className="p-3.5 space-y-0.5">
              <div className="font-semibold text-[var(--ug-success-fg)]">Real</div>
              <div className="text-[var(--ug-text-primary)] tabular-nums">Receita Live: {formatBRL(panel18.REAL.receita_recebida_confirmada_brl)}</div>
              <div className="text-xs text-[var(--ug-text-muted)]">Leads: {panel18.REAL.leads_reais} • Contratos: {panel18.REAL.contratos_assinados_com_evidencia}</div>
            </div>
            <div className="p-3.5 space-y-0.5">
              <div className="font-semibold text-[var(--ug-warning-fg)]">Estimativa</div>
              <div className="text-[var(--ug-text-primary)] tabular-nums">Custo Médio: {formatBRL(panel18.ESTIMATIVA.custo_medio_servico_brl)}</div>
              <div className="text-xs text-[var(--ug-text-muted)]">Margem Catálogo: {formatPercentBR(panel18.ESTIMATIVA.margem_estimada_catalogo_pct)}</div>
            </div>
            <div className="p-3.5 space-y-0.5">
              <div className="font-semibold text-[var(--ug-info-fg)]">Projeção</div>
              <div className="text-[var(--ug-text-primary)] tabular-nums">Pipeline: {formatBRL(panel18.PROJECAO.pipeline_ponderado_aberto_brl)}</div>
              <div className="text-xs text-[var(--ug-text-muted)]">Abertas: {panel18.PROJECAO.negociacoes_abertas_count}</div>
            </div>
            <div className="p-3.5 space-y-0.5">
              <div className="font-semibold text-[var(--ug-accent-fg)]">Meta</div>
              <div className="text-[var(--ug-text-primary)] tabular-nums">Meta Mensal: {formatBRL(panel18.META.meta_mensal_total_brl)}</div>
            </div>
            <div className="p-3.5 space-y-0.5">
              <div className="font-semibold text-[var(--ug-text-secondary)]">Simulação / Sandbox</div>
              <div className="text-[var(--ug-text-primary)] tabular-nums">Sandbox: {panel18.SIMULACAO.cobrancas_sandbox_total} ({panel18.SIMULACAO.pagamentos_sandbox_aprovados} aprov.)</div>
              <div className="text-xs text-[var(--ug-text-muted)] tabular-nums">Volume Sandbox: {formatBRL(panel18.SIMULACAO.valor_transacionado_sandbox_brl)}</div>
            </div>
          </div>
          {showAllFunnelStages && funnelEntries.length > 0 && (
            <div className="border-t border-[var(--ug-border-subtle)] grid grid-cols-3 sm:grid-cols-6 lg:grid-cols-9 divide-x divide-y divide-[var(--ug-border-subtle)] bg-[var(--ug-surface-2)]">
              {funnelEntries.map(([stage, count]: [string, any]) => (
                <div key={stage} className="p-2.5 text-center">
                  <div className="text-xs text-[var(--ug-text-muted)] truncate">{translateEnumLabel(stage)}</div>
                  <div className="text-sm font-semibold text-[var(--ug-accent-fg)] tabular-nums">{count}</div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Abas Limpas por Fluxo (mantém Propostas PDF em foco por padrão!) */}
      <FilterTabBar
        activeId={subSection}
        onChange={setSubSection}
        tabs={[
          { id: "propostas", label: "Propostas PDF & Fechamento", count: (mbDashboard.proposals || []).length },
          { id: "servicos", label: "Catálogo & Preços", count: (mbDashboard.services_catalog || []).length },
          { id: "unidades", label: "Agência & Afiliados", count: (mbDashboard.agency_clients || []).length },
          { id: "pagamentos", label: "Pagamentos Sandbox & Entregas", count: (mbDashboard.payments || []).length },
        ]}
      />

      {subSection === "propostas" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <section className="lg:col-span-6 ug-card rounded-xl p-5 space-y-3.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">Gerador de Propostas Comerciais</h2>
                <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
                  1. Gere a proposta → 2. Abra o PDF seguro → 3. Aprovar &amp; Fechar → 4. Acompanhe no Pipeline.
                </p>
              </div>
              <button
                type="button"
                onClick={() => onNavigate("commercial")}
                className="text-xs font-medium text-[var(--ug-accent-fg)] hover:underline"
              >
                Ver Pipeline →
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <div>
                <label htmlFor="ug-prop-client-name" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                  Nome do Decisor *
                </label>
                <input
                  id="ug-prop-client-name"
                  value={propClientName}
                  onChange={(e) => setPropClientName(e.target.value)}
                  placeholder="Ex.: Carlos Eduardo Silva"
                  className="ug-input"
                />
              </div>
              <div>
                <label htmlFor="ug-prop-client-company" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                  Empresa Cliente *
                </label>
                <input
                  id="ug-prop-client-company"
                  value={propClientCompany}
                  onChange={(e) => setPropClientCompany(e.target.value)}
                  placeholder="Ex.: Sul Logística Ltda"
                  className="ug-input"
                />
              </div>
              <div>
                <label htmlFor="ug-prop-client-email" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                  E-mail Corporativo *
                </label>
                <input
                  id="ug-prop-client-email"
                  type="email"
                  value={propClientEmail}
                  onChange={(e) => setPropClientEmail(e.target.value)}
                  placeholder="Ex.: carlos@sullogistica.com.br"
                  className="ug-input"
                />
              </div>
              <div>
                <label htmlFor="ug-prop-service-select" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                  Serviço Ofertado
                </label>
                <select
                  id="ug-prop-service-select"
                  value={propServiceCode}
                  onChange={(e) => setPropServiceCode(e.target.value)}
                  className="ug-input"
                >
                  {(mbDashboard.services_catalog || []).map((s: any) => (
                    <option key={s.service_code} value={s.service_code}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label htmlFor="ug-prop-problem-input" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                Problema do cliente que esta proposta resolve
              </label>
              <textarea
                id="ug-prop-problem-input"
                value={propProblem}
                onChange={(e) => setPropProblem(e.target.value)}
                placeholder="Ex.: Leads demoram 4h para serem respondidos e planilhas atrasam o acompanhamento comercial."
                className="w-full px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)] h-16"
              />
            </div>
            <button
              type="button"
              onClick={async () => {
                if (!propClientName.trim() || !propClientCompany.trim() || !propClientEmail.trim()) {
                  showNotice("Preencha Nome do Decisor, Empresa Cliente e E-mail Corporativo para gerar a proposta.");
                  return;
                }
                try {
                  await apiFetch("/api/v1/commercial/proposals", {
                    method: "POST",
                    body: JSON.stringify({
                      business_unit_code: "UNION_TECH",
                      service_code: propServiceCode,
                      client_name: propClientName.trim(),
                      client_company: propClientCompany.trim(),
                      client_email: propClientEmail.trim(),
                      identified_problem: propProblem.trim() || "Gargalos manuais em atendimento e integração de dados.",
                    }),
                  });
                  setPropClientName("");
                  setPropClientCompany("");
                  setPropClientEmail("");
                  setPropProblem("");
                  const res = await apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${selectedUnit}`);
                  setMbDashboard(res);
                  showNotice("Proposta comercial gerada e enviada para aprovação humana!");
                } catch (err: any) {
                  showNotice(err?.message || "Erro ao gerar proposta comercial.");
                }
              }}
              className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
            >
              Gerar Proposta Comercial (Aguardará Sua Aprovação)
            </button>
          </section>

          <section className="lg:col-span-6 ug-card rounded-xl overflow-hidden text-xs">
            <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                Propostas Emitidas ({(mbDashboard.proposals || []).length})
              </h2>
              <span className="text-xs text-[var(--ug-text-muted)]">Abertura segura via Blob</span>
            </div>
            {(mbDashboard.proposals || []).length === 0 ? (
              <div className="p-4">
                <EmptyState
                  headingLevel={3}
                  title="Nenhuma proposta gerada ainda"
                  description="Preencha os campos ao lado para emitir sua primeira proposta em PDF."
                />
              </div>
            ) : (
              <div className="divide-y divide-[var(--ug-border-subtle)] max-h-[420px] overflow-y-auto">
                {(mbDashboard.proposals || []).map((p: any) => (
                  <div key={p.id} className="px-5 py-3.5 flex justify-between items-center gap-3">
                    <div className="min-w-0">
                      <div className="font-semibold text-[var(--ug-text-primary)] truncate">
                        {p.proposal_number} • {p.client_company}
                      </div>
                      <div className="text-[var(--ug-text-muted)] tabular-nums mt-0.5">
                        Setup: {formatBRL(p.setup_price_brl)} • MRR: {formatBRL(p.monthly_price_brl)}/mês •{" "}
                        <span className={p.status === "ACCEPTED" ? "text-[var(--ug-success-fg)] font-medium" : "text-[var(--ug-warning-fg)] font-medium"}>
                          {translateEnumLabel(p.status)}
                        </span>
                      </div>
                    </div>
                    <div className="flex gap-1.5 shrink-0">
                      <button
                        type="button"
                        onMouseEnter={() => {
                          if (!proposalHtmlCacheRef.current[p.pdf_url]) {
                            const hdrs: Record<string, string> = {};
                            if (token) hdrs["Authorization"] = `Bearer ${token}`;
                            if (activeTenantId) hdrs["X-Tenant-Id"] = String(activeTenantId);
                            fetch(p.pdf_url, { headers: hdrs })
                              .then((r) => (r.ok ? r.text() : ""))
                              .then((txt) => {
                                if (txt) proposalHtmlCacheRef.current[p.pdf_url] = txt;
                              })
                              .catch(() => {});
                          }
                        }}
                        onClick={async () => {
                          try {
                            const cachedHtml = proposalHtmlCacheRef.current[p.pdf_url];
                            if (cachedHtml) {
                              const blob = new Blob([cachedHtml], { type: "text/html;charset=utf-8" });
                              const blobUrl = URL.createObjectURL(blob);
                              window.open(blobUrl, "_blank", "noopener,noreferrer");
                              setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
                              return;
                            }
                            const hdrs: Record<string, string> = {};
                            if (token) hdrs["Authorization"] = `Bearer ${token}`;
                            if (activeTenantId) hdrs["X-Tenant-Id"] = String(activeTenantId);
                            const resp = await fetch(p.pdf_url, { headers: hdrs });
                            if (!resp.ok) {
                              showNotice(`Falha ao abrir PDF da proposta (HTTP ${resp.status}).`);
                              return;
                            }
                            const htmlText = await resp.text();
                            proposalHtmlCacheRef.current[p.pdf_url] = htmlText;
                            const blob = new Blob([htmlText], { type: "text/html;charset=utf-8" });
                            const blobUrl = URL.createObjectURL(blob);
                            window.open(blobUrl, "_blank", "noopener,noreferrer");
                            setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
                          } catch (err: any) {
                            showNotice(err?.message || "Erro ao carregar PDF da proposta.");
                          }
                        }}
                        className="min-h-[34px] px-2.5 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-accent-fg)] font-medium"
                      >
                        PDF
                      </button>
                      {p.status !== "ACCEPTED" && (
                        <button
                          type="button"
                          onClick={async () => {
                            try {
                              await apiFetch(`/api/v1/commercial/proposals/${p.id}/status`, {
                                method: "PUT",
                                body: JSON.stringify({ status: "ACCEPTED", owner_approve: true }),
                              });
                              const res = await apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${selectedUnit}`);
                              setMbDashboard(res);
                              showNotice(`Proposta ${p.proposal_number} aprovada e fechada!`);
                            } catch (err: any) {
                              showNotice(err?.message || "Erro ao aprovar proposta.");
                            }
                          }}
                          className="min-h-[34px] px-2.5 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-medium"
                        >
                          Aprovar &amp; Fechar
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      {subSection === "servicos" && (
        <section className="ug-card rounded-xl divide-y divide-[var(--ug-border-subtle)] text-xs">
          {(mbDashboard.services_catalog || []).map((svc: any) => (
            <div key={svc.id} className="p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-[var(--ug-text-primary)]">{svc.name}</span>
                  <span className="px-2 py-0.5 rounded bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] text-xs text-[var(--ug-text-muted)]">
                    {svc.business_unit_code}
                  </span>
                </div>
                <p className="text-xs text-[var(--ug-text-muted)]">{svc.problem_solved}</p>
              </div>
              <div className="flex flex-wrap items-center gap-4 shrink-0 tabular-nums">
                <div className="text-right">
                  <div className="text-xs text-[var(--ug-text-muted)]">Custo ({svc.pricing_calculator.dev_hours_estimated}h)</div>
                  <div className="text-[var(--ug-text-secondary)]">{formatBRL(svc.pricing_calculator.estimated_cost_brl)}</div>
                </div>
                <div className="text-right">
                  <div className="text-xs text-[var(--ug-text-muted)]">Setup • MRR</div>
                  <div className="font-semibold text-[var(--ug-success-fg)]">
                    {formatBRL(svc.pricing_calculator.configured_price_brl)} • {formatBRL(svc.pricing_calculator.recurring_monthly_brl)}/mês
                  </div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await apiFetch(`/api/v1/commercial/services/${svc.id}/pricing`, {
                      method: "PUT",
                      body: JSON.stringify({ owner_approve_pricing: true }),
                    });
                    const res = await apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${selectedUnit}`);
                    setMbDashboard(res);
                    showNotice(`Preço de ${svc.service_code} aprovado pelo proprietário!`);
                  }}
                  className="px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-indigo-600 hover:text-white text-[var(--ug-text-primary)] font-medium transition"
                >
                  {svc.pricing_calculator.pricing_approved_by_owner ? "Aprovado ✓" : "Aprovar Tabela"}
                </button>
              </div>
            </div>
          ))}
        </section>
      )}

      {subSection === "unidades" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
          <section className="ug-card rounded-xl p-5 space-y-3">
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
              UNION AGENCY — Contas de Clientes
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-2 items-end">
              <div>
                <label htmlFor="ug-agency-client-name" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                  Razão Social *
                </label>
                <input
                  id="ug-agency-client-name"
                  value={agencyClientName}
                  onChange={(e) => setAgencyClientName(e.target.value)}
                  placeholder="Razão Social Cliente"
                  className="w-full px-2.5 py-1.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
                />
              </div>
              <div>
                <label htmlFor="ug-agency-brand-name" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                  Marca *
                </label>
                <input
                  id="ug-agency-brand-name"
                  value={agencyBrandName}
                  onChange={(e) => setAgencyBrandName(e.target.value)}
                  placeholder="Marca"
                  className="w-full px-2.5 py-1.5 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
                />
              </div>
              <div>
                <label htmlFor="ug-agency-plan-tier" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                  Plano
                </label>
                <select
                  id="ug-agency-plan-tier"
                  value={agencyPlanTier}
                  onChange={(e) => setAgencyPlanTier(e.target.value)}
                  className="ug-input"
                >
                  <option value="STARTER">Starter</option>
                  <option value="PRO">Pro</option>
                  <option value="BUSINESS">Business</option>
                  <option value="ENTERPRISE">Enterprise</option>
                </select>
              </div>
              <button
                type="button"
                onClick={async () => {
                  if (!agencyClientName || !agencyBrandName) return;
                  await apiFetch("/api/v1/agency/clients", {
                    method: "POST",
                    body: JSON.stringify({
                      client_name: agencyClientName,
                      brand_name: agencyBrandName,
                      plan_tier: agencyPlanTier,
                      monthly_retainer_brl: Number(agencyRetainer) || 2900,
                      owner_approved_pricing: true,
                    }),
                  });
                  setAgencyClientName("");
                  setAgencyBrandName("");
                  const res = await apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${selectedUnit}`);
                  setMbDashboard(res);
                  showNotice("Conta isolada adicionada na UNION AGENCY!");
                }}
                className="min-h-[38px] px-3 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-medium"
              >
                + Cliente
              </button>
            </div>
            <div className="divide-y divide-[var(--ug-border-subtle)] max-h-48 overflow-y-auto">
              {(mbDashboard.agency_clients || []).map((c: any) => (
                <div key={c.id} className="py-2.5 flex justify-between gap-2">
                  <span className="text-[var(--ug-text-primary)]">
                    <strong>{c.brand_name}</strong> ({c.client_name}) • {translateEnumLabel(c.plan_tier)}
                  </span>
                  <span className="text-[var(--ug-success-fg)] font-semibold tabular-nums whitespace-nowrap">{formatBRL(c.monthly_retainer_brl)}/mês</span>
                </div>
              ))}
            </div>
          </section>

          <section className="ug-card rounded-xl p-5 space-y-3">
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
              UNION PARTNERS — Programas de Afiliados
            </h2>
            <div className="divide-y divide-[var(--ug-border-subtle)] max-h-56 overflow-y-auto">
              {(mbDashboard.affiliate_operation?.programs || []).map((prog: any) => (
                <div key={prog.id} className="py-2.5 flex justify-between items-center gap-2">
                  <div>
                    <div className="font-medium text-[var(--ug-text-primary)]">{prog.name}</div>
                    <div className="text-xs text-[var(--ug-text-muted)]">
                      Comissão Ref: {formatPercentBR(prog.default_commission_pct)} • Janela: {prog.attribution_window_days}d • {translateEnumLabel(prog.official_api_status)}
                    </div>
                  </div>
                  <StatusPill status={prog.approval_status === "ACTIVE" ? "EXECUTED" : "PENDING"} label={translateEnumLabel(prog.approval_status)} />
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {subSection === "pagamentos" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
          <section className="ug-card rounded-xl p-5 space-y-3">
            <div className="flex flex-wrap justify-between items-center gap-2">
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                Pagamentos (Sandbox Verificado / Webhook HMAC)
              </h2>
              <button
                type="button"
                onClick={async () => {
                  const created = await apiFetch("/api/v1/commercial/payments/charge", {
                    method: "POST",
                    body: JSON.stringify({
                      business_unit_code: "UNION_TECH",
                      client_name: "Cliente Sandbox Executivo",
                      client_company: "Empresa Homologação Ltda",
                      client_email: "financeiro@homologacao.com.br",
                      amount_brl: 4800.0,
                      payment_method: "PIX",
                      sandbox_mode: true,
                      owner_approved: true,
                      data_origin: "TEST",
                    }),
                  });
                  const res = await apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${selectedUnit}`);
                  setMbDashboard(res);
                  showNotice(`Cobrança ${created.external_reference} criada em modo ${translateEnumLabel(created.execution_mode)} (aguardando confirmação)!`);
                }}
                className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-medium"
              >
                + Emitir Cobrança Sandbox
              </button>
            </div>
            <p className="text-xs text-[var(--ug-text-muted)]">
              Cobrança pendente nunca entra como receita real; somente confirmação por Webhook HMAC-SHA256 concilia no Financeiro.
            </p>
            <div className="divide-y divide-[var(--ug-border-subtle)] max-h-56 overflow-y-auto">
              {(mbDashboard.payments || []).map((pt: any) => (
                <div key={pt.id} className="py-2.5 flex justify-between items-center gap-2">
                  <div>
                    <div className="font-medium text-[var(--ug-text-primary)]">
                      {pt.external_reference} • {pt.client_company || pt.client_name}
                    </div>
                    <div className="text-[var(--ug-text-muted)] tabular-nums">
                      {formatBRL(pt.amount_brl)} ({pt.payment_method} • {translateEnumLabel(pt.execution_mode)}) • {translateEnumLabel(pt.status)}
                    </div>
                  </div>
                  <OriginBadge origin={pt.execution_mode === "SANDBOX" ? "SANDBOX" : "REAL"} />
                </div>
              ))}
            </div>
          </section>

          <section className="ug-card rounded-xl p-5 space-y-3">
            <div className="flex justify-between items-center">
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">
                Projetos &amp; Entregas ({(mbDashboard.delivery_projects || []).length})
              </h2>
            </div>
            <div className="divide-y divide-[var(--ug-border-subtle)] max-h-64 overflow-y-auto">
              {(mbDashboard.delivery_projects || []).map((dp: any) => (
                <div key={dp.id} className="py-2.5 space-y-1.5">
                  <div className="flex justify-between items-center gap-2">
                    <span className="font-medium text-[var(--ug-text-primary)]">
                      {dp.project_code} • {dp.client_company} ({dp.service_code})
                    </span>
                    <StatusPill status={dp.status === "COMPLETED" ? "EXECUTED" : "PENDING"} label={`${translateEnumLabel(dp.status)} (${dp.progress_pct}%)`} />
                  </div>
                  <div className="flex justify-between items-center text-xs text-[var(--ug-text-muted)]">
                    <span>Prazo: {formatDateBR(dp.due_date)} • Validação: {translateEnumLabel(dp.client_validation_status)}</span>
                    {dp.status !== "COMPLETED" && (
                      <button
                        type="button"
                        onClick={async () => {
                          await apiFetch(`/api/v1/commercial/delivery-projects/${dp.id}`, {
                            method: "PUT",
                            body: JSON.stringify({
                              status: "COMPLETED",
                              client_validation_status: "APPROVED_BY_CLIENT",
                              client_validation_notes: "Homologado pela diretoria do cliente.",
                            }),
                          });
                          const res = await apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${selectedUnit}`);
                          setMbDashboard(res);
                          showNotice(`Projeto ${dp.project_code} concluído e validado!`);
                        }}
                        className="px-2.5 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-600 text-white font-medium"
                      >
                        Concluir Entrega
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

export function CompetitorsIntelligenceWorkspace({
  competitorsData,
  compName,
  setCompName,
  compUrl,
  setCompUrl,
  apiFetch,
  onReload,
  showNotice,
}: {
  competitorsData: any[];
  compName: string;
  setCompName: (v: string) => void;
  compUrl: string;
  setCompUrl: (v: string) => void;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  showNotice: (msg: string) => void;
}) {
  return (
    <div className="space-y-6 max-w-7xl mx-auto ug-fade-in">
      <section className="ug-card rounded-xl p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h1 className="text-base font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
              <Radar className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />
              <span>Inteligência Competitiva — Análise Ética de Sites Públicos</span>
            </h1>
            <p className="text-xs text-[var(--ug-text-muted)]">
              Respeita robots.txt, bloqueia SSRF e extrai títulos, propostas, headings e sinais públicos reais de preço.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <OriginBadge origin="MIXED" />
            <span className="text-xs text-[var(--ug-text-muted)]">Fato HTML + Hipóteses IA</span>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <input
            value={compName}
            onChange={(e) => setCompName(e.target.value)}
            placeholder="Nome do Concorrente"
            aria-label="Nome do concorrente"
            className="px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
          />
          <input
            value={compUrl}
            onChange={(e) => setCompUrl(e.target.value)}
            placeholder="https://concorrente.com.br"
            aria-label="Site do concorrente"
            className="px-3 py-2 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
          />
          <button
            type="button"
            onClick={async () => {
              if (!compName) return;
              try {
                await apiFetch("/api/v1/competitors", {
                  method: "POST",
                  body: JSON.stringify({ name: compName, website_url: compUrl }),
                });
                setCompName("");
                await onReload();
                showNotice("Concorrente analisado respeitando robots.txt!");
              } catch (err: any) {
                showNotice(err?.message || "Erro ao analisar concorrente.");
              }
            }}
            className="py-2 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
          >
            Analisar Concorrente
          </button>
        </div>
      </section>

      {competitorsData.length === 0 ? (
        <EmptyState
          headingLevel={2}
          title="Nenhum concorrente monitorado ainda"
          description="Adicione o domínio público de um concorrente acima para extrair posicionamento e diferenciais."
        />
      ) : (
        <div className="ug-card rounded-xl divide-y divide-[var(--ug-border-subtle)] text-xs">
          {competitorsData.map((c: any) => (
            <div key={c.id} className="p-5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm text-[var(--ug-text-primary)]">{c.name}</span>
                  <span className="text-[var(--ug-accent-fg)]">{c.website_url}</span>
                </div>
                <StatusPill status="EXECUTED" label="robots.txt respeitado" />
              </div>
              <div className="p-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] space-y-1">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-[var(--ug-accent-fg)]">
                  Fatos Extraídos do HTML Público
                </div>
                <p className="text-[var(--ug-text-secondary)]">{c.positioning_summary}</p>
                <p className="text-[var(--ug-text-muted)]">
                  <strong>Sinais Públicos de Preço:</strong> {c.public_pricing_summary}
                </p>
              </div>
              <div className="pt-2 border-t border-[var(--ug-border-subtle)] space-y-1">
                <div className="font-medium text-[var(--ug-warning-fg)]">
                  Recomendações Estratégicas / Hipóteses de Diferenciação (IA — Não Factual):
                </div>
                {(c.differentiation_opportunities || []).map((op: string, idx: number) => (
                  <div key={idx} className="text-[var(--ug-text-secondary)]">
                    • {op}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
