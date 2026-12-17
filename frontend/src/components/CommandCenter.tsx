"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { Search, ArrowRight, Command, Sparkles, Users, Megaphone, FileText, ShieldCheck, Plug, X } from "lucide-react";
import { useAccessibleDialog } from "@/components/DesignSystem";
import { LegacyMenuId, RESOURCE_CATALOG } from "@/lib/navigation";
import { formatBRL } from "@/lib/formatters";
import { translateAgentLabel, translateEnumLabel } from "@/lib/plainLanguage";

interface SearchResultItem {
  id: string;
  group: string;
  title: string;
  subtitle: string;
  targetMenu: LegacyMenuId;
  badge?: string;
}

export function CommandCenter({
  open,
  onClose,
  onNavigate,
  crmData,
  marketingData,
  mbDashboard,
  approvalsData,
  integrationsData,
  contentFactoryItems,
  dailyPlan,
  systemAlerts,
}: {
  open: boolean;
  onClose: () => void;
  onNavigate: (viewId: LegacyMenuId) => void;
  crmData: any;
  marketingData: any;
  mbDashboard: any;
  approvalsData: any[];
  integrationsData: any[];
  contentFactoryItems: any[];
  dailyPlan?: any;
  systemAlerts?: any[];
}) {
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setActiveIndex(0);
      setTimeout(() => inputRef.current?.focus(), 40);
    }
  }, [open]);

  const norm = (s: string) =>
    s
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[&/\\|,.;:()[\]{}_-]+/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase();

  const matchesQuery = (haystack: string, qNorm: string) => {
    if (!qNorm) return true;
    const h = norm(haystack);
    const tokens = qNorm.split(" ").filter(Boolean);
    return tokens.every((tok) => h.includes(tok));
  };

  const results = useMemo<SearchResultItem[]>(() => {
    const q = norm(query);
    const out: SearchResultItem[] = [];

    const quickActions: SearchResultItem[] = [
      { id: "act-lead", group: "Ações Rápidas", title: "Cadastrar Novo Lead no CRM", subtitle: "Comercial → Leads & CRM", targetMenu: "crm", badge: "Ação" },
      { id: "act-camp", group: "Ações Rápidas", title: "Criar Nova Campanha de Marketing", subtitle: "Marketing → Campanhas", targetMenu: "marketing", badge: "Ação" },
      { id: "act-seo", group: "Ações Rápidas", title: "Executar Auditoria Técnica SEO", subtitle: "Marketing → SEO & Artigos", targetMenu: "seo", badge: "Ação" },
      { id: "act-gemini", group: "Ações Rápidas", title: "Configurar ou Testar Motor Google Gemini", subtitle: "IA → Provedores de IA", targetMenu: "ai_engines", badge: "IA" },
      { id: "act-prop", group: "Ações Rápidas", title: "Gerar Proposta Comercial ou Ver PDF", subtitle: "Comercial → Propostas & Contratos", targetMenu: "multibusiness", badge: "Comercial" },
      { id: "act-fin", group: "Ações Rápidas", title: "Consultar Caixa, Receita & Pagamentos", subtitle: "Gestão → Financeiro", targetMenu: "finance", badge: "Financeiro" },
      { id: "act-auto", group: "Ações Rápidas", title: "Ver Automações & Regras Ativas", subtitle: "IA → Automações", targetMenu: "automations", badge: "Rotina" },
      { id: "act-rep", group: "Ações Rápidas", title: "Ver Relatório Executivo & Backup", subtitle: "Gestão → Relatórios", targetMenu: "reports", badge: "Gestão" },
    ];
    for (const act of quickActions) {
      if (matchesQuery(`${act.title} ${act.subtitle}`, q)) {
        out.push(act);
      }
    }

    for (const mod of RESOURCE_CATALOG) {
      const hay = `${mod.name} ${mod.description} ${mod.category} ${mod.keywords.join(" ")}`;
      if (matchesQuery(hay, q)) {
        out.push({
          id: `mod-${mod.id}`,
          group: "Recursos",
          title: mod.name,
          subtitle: `${mod.category} • ${mod.description}`,
          targetMenu: mod.id,
          badge: mod.category.split(" ")[0],
        });
      }
    }

    for (const l of (crmData?.leads || []).slice(0, 40)) {
      const hay = `${l.full_name} ${l.company_name || ""} ${l.email || ""}`;
      if (q && matchesQuery(hay, q)) {
        out.push({
          id: `lead-${l.id}`,
          group: "Leads no CRM",
          title: `${l.full_name} (${l.company_name || "Contato Direto"})`,
          subtitle: `${l.email} • Estágio: ${translateEnumLabel(l.pipeline_stage)} • Score ${l.lead_score}/100`,
          targetMenu: "crm",
          badge: l.data_origin === "TEST" ? "Teste QA" : "Lead",
        });
      }
    }

    for (const c of (marketingData?.campaigns || []).slice(0, 40)) {
      const hay = `${c.name} ${c.channel || ""} ${c.campaign_type || ""}`;
      if (q && matchesQuery(hay, q)) {
        out.push({
          id: `camp-${c.id}`,
          group: "Campanhas",
          title: c.name,
          subtitle: `Canal: ${translateEnumLabel(c.channel)} • Tipo: ${translateEnumLabel(c.campaign_type)}`,
          targetMenu: "marketing",
          badge: "Campanha",
        });
      }
    }

    for (const p of (mbDashboard?.proposals || []).slice(0, 25)) {
      const hay = `${p.proposal_number} ${p.client_company} ${p.client_name} ${p.status}`;
      if (q && matchesQuery(hay, q)) {
        out.push({
          id: `prop-${p.id}`,
          group: "Propostas Comerciais",
          title: `${p.proposal_number} — ${p.client_company}`,
          subtitle: `Setup ${formatBRL(p.setup_price_brl)} • Status: ${translateEnumLabel(p.status)}`,
          targetMenu: "multibusiness",
          badge: "Proposta",
        });
      }
    }

    for (const cf of (contentFactoryItems || []).slice(0, 30)) {
      const hay = `${cf.title || ""} ${cf.channel || ""} ${cf.theme || ""}`;
      if (q && matchesQuery(hay, q)) {
        out.push({
          id: `cf-${cf.id}`,
          group: "Conteúdos",
          title: cf.title || cf.theme || `Peça #${cf.id}`,
          subtitle: `Canal: ${translateEnumLabel(cf.channel || "Multi")} • Status: ${translateEnumLabel(cf.status || "READY")}`,
          targetMenu: "content_factory",
          badge: "Conteúdo",
        });
      }
    }

    for (const ap of (approvalsData || []).slice(0, 20)) {
      if (q && matchesQuery(`${ap.title} ${ap.action_type}`, q)) {
        out.push({
          id: `ap-${ap.id}`,
          group: "Aprovações",
          title: ap.title,
          subtitle: `Responsável: ${translateAgentLabel(ap.agent_id)} • Status: ${translateEnumLabel(ap.status)}`,
          targetMenu: "approvals",
          badge: translateEnumLabel(ap.status),
        });
      }
    }

    for (const intg of integrationsData || []) {
      if (q && matchesQuery(`${intg.provider_name} ${intg.provider_key}`, q)) {
        const canonical = intg.unified_status || (intg.status === "CONNECTED" ? "CONNECTED" : "UNCONFIGURED");
        out.push({
          id: `intg-${intg.provider_key}`,
          group: "Integrações",
          title: intg.provider_name,
          subtitle: `Estado: ${intg.unified_status_label || (canonical === "CONNECTED" ? "Conectada" : "Configuração pendente")}`,
          targetMenu: "integrations",
          badge: intg.unified_status_label || (canonical === "CONNECTED" ? "Conectada" : "Configurar"),
        });
      }
    }

    for (const d of (crmData?.deals || []).slice(0, 40)) {
      const hay = `${d.title || ""} ${d.stage || ""} ${d.next_action || ""}`;
      if (q && matchesQuery(hay, q)) {
        out.push({
          id: `deal-${d.id}`,
          group: "Pipeline & Negociações",
          title: d.title || `Negócio #${d.id}`,
          subtitle: `Etapa: ${translateEnumLabel(d.stage)} • Valor: ${formatBRL(d.value_brl || d.value || 0)}`,
          targetMenu: "commercial",
          badge: "Pipeline",
        });
      }
    }

    for (const t of (dailyPlan?.tasks || []).slice(0, 15)) {
      const hay = norm(`${t.title || ""} ${t.reason || ""} ${t.agent || ""}`);
      if (q && hay.includes(q)) {
        out.push({
          id: `task-${t.id || t.title}`,
          group: "Plano Diário",
          title: t.title || "Tarefa prioritária",
          subtitle: `${t.reason || "Prioridade executiva do dia"} • Responsável: ${translateAgentLabel(t.agent || "CEO")}`,
          targetMenu: "ceo_plan",
          badge: translateEnumLabel(t.priority || "NORMAL"),
        });
      }
    }

    for (const al of (systemAlerts || []).slice(0, 15)) {
      const hay = norm(`${al.title || ""} ${al.description || ""} ${al.severity || ""}`);
      if (q && hay.includes(q)) {
        out.push({
          id: `alert-${al.id || al.title}`,
          group: "Alertas Operacionais",
          title: al.title || "Alerta operacional",
          subtitle: al.description || "Verificar pendência na caixa de trabalho",
          targetMenu: "my_work",
          badge: translateEnumLabel(al.severity || "INFO"),
        });
      }
    }

    return out.slice(0, q ? 28 : 14);
  }, [query, crmData, marketingData, mbDashboard, contentFactoryItems, approvalsData, integrationsData, dailyPlan, systemAlerts]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  const panelRef = useRef<HTMLDivElement>(null);
  useAccessibleDialog(open, panelRef, onClose);

  if (!open) return null;

  const grouped = results.reduce<Record<string, SearchResultItem[]>>((acc, item) => {
    acc[item.group] = acc[item.group] || [];
    acc[item.group].push(item);
    return acc;
  }, {});

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      e.preventDefault();
      onClose();
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => Math.min(results.length - 1, prev + 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) => Math.max(0, prev - 1));
    } else if (e.key === "Enter" && results[activeIndex]) {
      e.preventDefault();
      onNavigate(results[activeIndex].targetMenu);
      onClose();
    }
  };

  const groupIcon = (grp: string) => {
    if (grp.includes("Leads") || grp.includes("Pipeline")) return <Users className="w-3.5 h-3.5 text-[var(--ug-success-fg)]" />;
    if (grp.includes("Campanha")) return <Megaphone className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" />;
    if (grp.includes("Proposta") || grp.includes("Conteúdo") || grp.includes("Plano")) return <FileText className="w-3.5 h-3.5 text-[var(--ug-info-fg)]" />;
    if (grp.includes("Aprova") || grp.includes("Alerta")) return <ShieldCheck className="w-3.5 h-3.5 text-[var(--ug-warning-fg)]" />;
    if (grp.includes("Integra")) return <Plug className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" />;
    return <Sparkles className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" />;
  };

  let flatCursor = -1;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-[10vh] px-4 bg-black/65 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-label="Busca Global e Central de Comandos"
      onClick={onClose}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className="w-full max-w-2xl ug-surface border border-[var(--ug-border)] rounded-2xl shadow-2xl overflow-hidden ug-fade-in focus:outline-none"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={handleKeyDown}
      >
        <div className="flex items-center gap-3 px-4 py-3 border-b border-[var(--ug-border)]">
          <Search className="w-4 h-4 text-[var(--ug-accent-fg)] shrink-0" aria-hidden="true" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Buscar recursos, ações, leads, campanhas ou configurações..."
            aria-label="Campo de busca global"
            className="flex-1 bg-transparent text-sm text-[var(--ug-text-primary)] placeholder:text-[var(--ug-text-muted)] focus:outline-none border-none"
          />
          <kbd className="hidden sm:inline-flex items-center px-2 py-0.5 rounded bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] text-xs font-mono text-[var(--ug-text-muted)]">
            ESC
          </kbd>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar busca global"
            className="min-w-[36px] min-h-[36px] p-1 rounded-lg text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] hover:bg-[var(--ug-surface-hover)] flex items-center justify-center"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-[60vh] overflow-y-auto p-3 space-y-4">
          {results.length === 0 ? (
            <div className="py-10 text-center space-y-1">
              <p className="text-sm font-medium text-[var(--ug-text-primary)]">
                Nenhum resultado para &ldquo;{query}&rdquo;
              </p>
              <p className="text-xs text-[var(--ug-text-muted)]">
                Tente buscar por &ldquo;Campanha&rdquo;, &ldquo;Lead&rdquo;, &ldquo;Gemini&rdquo;, &ldquo;SEO&rdquo; ou &ldquo;Financeiro&rdquo;.
              </p>
            </div>
          ) : (
            Object.entries(grouped).map(([grp, items]) => (
              <div key={grp} className="space-y-1">
                <div className="px-2 flex items-center gap-1.5 text-xs font-medium text-[var(--ug-text-muted)]">
                  {groupIcon(grp)}
                  <span>{grp}</span>
                </div>
                {items.map((item) => {
                  flatCursor += 1;
                  const idx = flatCursor;
                  const selected = idx === activeIndex;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onMouseEnter={() => setActiveIndex(idx)}
                      onClick={() => {
                        onNavigate(item.targetMenu);
                        onClose();
                      }}
                      className={`w-full flex items-center justify-between gap-3 px-3 py-2 rounded-lg text-left transition ${
                        selected ? "bg-indigo-600/15" : "hover:bg-[var(--ug-surface-hover)]"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-medium text-[var(--ug-text-primary)] truncate">{item.title}</div>
                        <div className="text-xs text-[var(--ug-text-muted)] truncate">{item.subtitle}</div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        {item.badge && (
                          <span className="px-2 py-0.5 rounded bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] text-xs text-[var(--ug-text-secondary)]">
                            {item.badge}
                          </span>
                        )}
                        <ArrowRight className="w-3.5 h-3.5 text-[var(--ug-text-muted)]" aria-hidden="true" />
                      </div>
                    </button>
                  );
                })}
              </div>
            ))
          )}
        </div>

        <div className="px-4 py-2.5 border-t border-[var(--ug-border)] flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--ug-text-muted)]">
          <div className="flex flex-wrap items-center gap-2">
            <Command className="w-3.5 h-3.5" aria-hidden="true" />
            <span>↑ ↓ navegar • Enter abrir • Atalhos: Ctrl+K / • ? Ajuda • g+i Início</span>
          </div>
          <button
            type="button"
            onClick={() => {
              onNavigate("all_resources");
              onClose();
            }}
            className="text-[var(--ug-accent-fg)] hover:underline font-medium"
          >
            Todos os recursos →
          </button>
        </div>
      </div>
    </div>
  );
}
