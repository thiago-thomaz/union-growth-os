"use client";

import React, { useEffect, useRef } from "react";
import {
  X,
  CheckCircle2,
  AlertTriangle,
  Info,
  ShieldAlert,
  Clock,
  Ban,
  Sparkles,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

export { ProgressBar } from "@/components/Charts";

/**
 * Design System — Semantic Origin Indicator (WCAG 2.2 AA tokens for Dark & Light)
 */
export function OriginBadge({ origin }: { origin?: string }) {
  const o = (origin || "REAL").toUpperCase();
  const cfg: Record<string, { dot: string; text: string; bg: string; label: string }> = {
    REAL: { dot: "bg-emerald-500", text: "text-[var(--ug-success-fg)]", bg: "bg-[var(--ug-success-bg)]", label: "Dado Real" },
    IMPORTED: { dot: "bg-sky-500", text: "text-[var(--ug-info-fg)]", bg: "bg-[var(--ug-info-bg)]", label: "Importado" },
    ESTIMATED: { dot: "bg-amber-500", text: "text-[var(--ug-warning-fg)]", bg: "bg-[var(--ug-warning-bg)]", label: "Estimativa" },
    GOAL: { dot: "bg-indigo-500", text: "text-[var(--ug-accent-fg)]", bg: "bg-[var(--ug-accent-soft)]", label: "Meta" },
    SANDBOX: { dot: "bg-orange-500", text: "text-[var(--ug-orange-fg)]", bg: "bg-[var(--ug-orange-bg)]", label: "Sandbox" },
    SIMULATION: { dot: "bg-orange-500", text: "text-[var(--ug-orange-fg)]", bg: "bg-[var(--ug-orange-bg)]", label: "Simulação" },
    NAO_DISPONIVEL: { dot: "bg-slate-400", text: "text-[var(--ug-text-muted)]", bg: "bg-[var(--ug-surface-2)]", label: "Não disponível" },
    UNAVAILABLE: { dot: "bg-slate-400", text: "text-[var(--ug-text-muted)]", bg: "bg-[var(--ug-surface-2)]", label: "Não disponível" },
    TEST: { dot: "bg-slate-400", text: "text-[var(--ug-text-secondary)]", bg: "bg-[var(--ug-surface-2)]", label: "Teste QA" },
  };
  const item = cfg[o] || cfg.REAL;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium whitespace-nowrap shrink-0 ${item.bg} ${item.text}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${item.dot}`} aria-hidden="true" />
      <span>{item.label}</span>
    </span>
  );
}

/**
 * Design System — StatusPill acessível em Light e Dark mode (WCAG 2.2 AA).
 */
export function StatusPill({
  status,
  label,
}: {
  status:
  | "EXECUTED"
  | "PENDING"
  | "BLOCKED"
  | "FAILED"
  | "SIMULATED"
  | "SANDBOX"
  | "NEEDS_CREDENTIALS"
  | "RUNNING";
  label?: string;
}) {
  const cfg: Record<string, { cls: string; text: string; icon: React.ReactNode }> = {
    EXECUTED: {
      cls: "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]",
      text: "Executado",
      icon: <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />,
    },
    RUNNING: {
      cls: "bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)]",
      text: "IA Executando",
      icon: <Sparkles className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />,
    },
    PENDING: {
      cls: "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]",
      text: "Aguardando Aprovação",
      icon: <Clock className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />,
    },
    BLOCKED: {
      cls: "bg-[var(--ug-surface-2)] text-[var(--ug-text-secondary)]",
      text: "Bloqueado",
      icon: <Ban className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />,
    },
    FAILED: {
      cls: "bg-[var(--ug-danger-bg)] text-[var(--ug-danger-fg)]",
      text: "Falhou",
      icon: <AlertTriangle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />,
    },
    SIMULATED: {
      cls: "bg-[var(--ug-orange-bg)] text-[var(--ug-orange-fg)]",
      text: "Simulado",
      icon: <Info className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />,
    },
    SANDBOX: {
      cls: "bg-[var(--ug-orange-bg)] text-[var(--ug-orange-fg)]",
      text: "Sandbox",
      icon: <ShieldAlert className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />,
    },
    NEEDS_CREDENTIALS: {
      cls: "bg-[var(--ug-info-bg)] text-[var(--ug-info-fg)]",
      text: "Conectar ferramenta",
      icon: <Info className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />,
    },
  };
  const item = cfg[status] || cfg.PENDING;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium whitespace-nowrap shrink-0 ${item.cls}`}
    >
      {item.icon}
      <span>{label || item.text}</span>
    </span>
  );
}

/**
 * Standardized Workspace Page Header (single <h1> per view, consistent rhythm & actions)
 */
export function PageHeaderShell({
  kicker,
  title,
  subtitle,
  badges,
  actions,
}: {
  kicker?: string;
  title: string;
  subtitle?: string;
  badges?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-4 border-b border-[var(--ug-border)]">
      <div className="space-y-1.5 min-w-0">
        {kicker && (
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold tracking-wide text-[var(--ug-accent-fg)]">
            <span>{kicker}</span>
          </div>
        )}
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-[var(--ug-text-primary)] leading-tight">
            {title}
          </h1>
          {badges}
        </div>
        {subtitle && (
          <p className="text-xs sm:text-sm text-[var(--ug-text-muted)] leading-relaxed max-w-3xl">
            {subtitle}
          </p>
        )}
      </div>
      {actions && (
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {actions}
        </div>
      )}
    </div>
  );
}

/**
 * Standardized SectionCard container
 */
export function SectionCard({
  title,
  subtitle,
  icon,
  action,
  badge,
  children,
  className = "",
  noPadding = false,
  headingLevel = 2,
}: {
  title?: string;
  subtitle?: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  badge?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  noPadding?: boolean;
  headingLevel?: 2 | 3;
}) {
  const Heading = headingLevel === 3 ? "h3" : "h2";
  return (
    <section className={`ug-card rounded-2xl overflow-hidden ${className}`}>
      {(title || action || badge) && (
        <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 space-y-0.5">
            {title && (
              <Heading className="text-sm font-semibold text-[var(--ug-text-primary)] flex items-center gap-2">
                {icon && <span className="shrink-0 text-[var(--ug-accent-fg)]">{icon}</span>}
                <span className="truncate">{title}</span>
              </Heading>
            )}
            {subtitle && (
              <p className="text-xs text-[var(--ug-text-muted)] leading-snug">{subtitle}</p>
            )}
          </div>
          {(badge || action) && (
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {badge}
              {action}
            </div>
          )}
        </div>
      )}
      <div className={noPadding ? "" : "p-5"}>{children}</div>
    </section>
  );
}

/**
 * Adaptive MetricStrip (Wave 1 Executive Intelligence):
 * - Prevents horizontal text collision (min-w-0 + break-words)
 * - Clean 4-column desktop alignment without orphan rows
 * - Tabular numerals and subtle interactive focus elevation
 */
export interface MetricStripItem {
  key: string;
  label: string;
  value: string | number;
  subtext?: string;
  delta?: string;
  deltaTone?: "positive" | "negative" | "neutral";
  origin?: string;
  source?: string;
  period?: string;
  updatedAt?: string;
  statusLabel?: string;
  calculationMethod?: string;
  icon?: React.ReactNode;
  onClick?: () => void;
}

export function MetricStrip({ items }: { items: MetricStripItem[] }) {
  if (!items || items.length === 0) return null;
  const count = items.length;
  const gridColsClass =
    count <= 2
      ? "grid-cols-1 sm:grid-cols-2"
      : count === 3
        ? "grid-cols-1 md:grid-cols-3"
        : "grid-cols-1 sm:grid-cols-2 xl:grid-cols-4";

  return (
    <div
      className={`ug-card rounded-2xl grid ${gridColsClass} divide-y sm:divide-y-0 sm:divide-x divide-[var(--ug-border-subtle)] overflow-hidden`}
    >
      {items.map((item, idx) => {
        const Wrapper: any = item.onClick ? "button" : "div";
        const spanLastOdd =
          count >= 5 && count % 2 === 1 && idx === count - 1
            ? "sm:col-span-2 xl:col-span-4 border-t border-[var(--ug-border-subtle)] xl:border-l-0"
            : count === 4 && idx >= 2
              ? "sm:border-t xl:border-t-0 border-[var(--ug-border-subtle)]"
              : "";
        const deltaColor =
          item.deltaTone === "positive"
            ? "text-[var(--ug-success-fg)] bg-[var(--ug-success-bg)]"
            : item.deltaTone === "negative"
              ? "text-[var(--ug-danger-fg)] bg-[var(--ug-danger-bg)]"
              : "text-[var(--ug-text-secondary)] bg-[var(--ug-surface-2)]";

        return (
          <Wrapper
            key={item.key}
            {...(item.onClick ? { type: "button", onClick: item.onClick } : {})}
            title={item.calculationMethod || undefined}
            aria-label={item.calculationMethod ? `${item.label}: ${item.value}. ${item.calculationMethod}` : undefined}
            className={`min-w-0 px-5 py-4 text-left space-y-2 transition ${spanLastOdd} ${item.onClick ? "hover:bg-[var(--ug-surface-hover)] cursor-pointer" : ""
              }`}
          >
            <div className="flex items-start justify-between gap-2 min-w-0">
              <span className="text-xs font-medium text-[var(--ug-text-muted)] leading-snug break-words min-w-0 inline-flex items-center gap-1.5">
                {item.icon}
                <span>{item.label}</span>
                {item.calculationMethod && (
                  <Info className="w-3 h-3 text-[var(--ug-text-muted)] shrink-0 opacity-75" aria-hidden="true" />
                )}
              </span>
              {item.origin && <OriginBadge origin={item.origin} />}
            </div>
            <div className="flex flex-wrap items-baseline gap-2">
              <span className="text-2xl font-semibold tracking-tight text-[var(--ug-text-primary)] tabular-nums break-words">
                {item.value}
              </span>
              {item.delta && (
                <span className={`px-2 py-0.5 rounded-full text-xs font-medium tabular-nums shrink-0 ${deltaColor}`}>
                  {item.delta}
                </span>
              )}
            </div>
            {item.subtext && (
              <div className="text-xs font-medium text-[var(--ug-text-secondary)] leading-snug break-words">
                {item.subtext}
              </div>
            )}
            {(item.source || item.period || item.updatedAt || item.statusLabel) && (
              <div className="text-xs text-[var(--ug-text-muted)] pt-0.5 leading-snug break-words">
                {[item.source, item.period, item.updatedAt, item.statusLabel].filter(Boolean).join(" • ")}
              </div>
            )}
          </Wrapper>
        );
      })}
    </div>
  );
}

/**
 * PlainOrientationBar — Discrete plain-language guidance header.
 */
export function PlainOrientationBar({
  whatIsIt,
  whyUseIt,
  nextStep,
  actionLabel,
  onAction,
}: {
  whatIsIt: string;
  whyUseIt: string;
  nextStep: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <div className="ug-card rounded-2xl px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
      <div className="space-y-0.5 min-w-0 flex-1">
        <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">{whatIsIt}</h2>
        <div className="text-xs text-[var(--ug-text-muted)] leading-relaxed">
          {whyUseIt} • <span className="text-[var(--ug-accent-fg)] font-semibold">Próximo passo:</span> {nextStep}
        </div>
      </div>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="px-3.5 py-2 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold shrink-0 transition"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

/**
 * FilterTabBar — Clean underline tabs with invisible scrollbar and >= 36px touch height.
 */
export interface FilterTabOption {
  id: string;
  label: string;
  count?: number;
  icon?: React.ReactNode;
}

export function FilterTabBar({
  tabs,
  activeId,
  onChange,
  ariaLabel = "Filtros",
}: {
  tabs: FilterTabOption[];
  activeId: string;
  onChange: (id: string) => void;
  ariaLabel?: string;
}) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className="flex items-center gap-4 border-b border-[var(--ug-border)] overflow-x-auto ug-no-scrollbar"
    >
      {tabs.map((t) => {
        const active = t.id === activeId;
        return (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(t.id)}
            className={`relative min-h-[38px] pb-2 pt-1.5 px-1 text-xs font-medium whitespace-nowrap inline-flex items-center gap-1.5 transition border-b-2 -mb-[1px] shrink-0 ${active
                ? "border-[var(--ug-accent)] text-[var(--ug-text-primary)] font-semibold"
                : "border-transparent text-[var(--ug-text-muted)] hover:text-[var(--ug-text-secondary)]"
              }`}
          >
            {t.icon}
            <span>{t.label}</span>
            {typeof t.count === "number" && (
              <span
                className={`px-2 py-0.5 rounded-full text-xs tabular-nums ${active
                    ? "bg-[var(--ug-accent-soft)] text-[var(--ug-accent-fg)]"
                    : "bg-[var(--ug-surface-2)] text-[var(--ug-text-muted)]"
                  }`}
              >
                {t.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function PaginationBar({
  total,
  pageSize,
  page,
  onPageChange,
  itemLabel = "registros",
}: {
  total: number;
  pageSize: number;
  page: number;
  onPageChange: (nextPage: number) => void;
  itemLabel?: string;
}) {
  if (total <= pageSize) return null;
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.max(1, Math.min(page, totalPages));
  const start = (safePage - 1) * pageSize + 1;
  const end = Math.min(total, safePage * pageSize);

  return (
    <div className="pt-3 mt-3 border-t border-[var(--ug-border-subtle)] flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--ug-text-muted)]">
      <span className="tabular-nums">
        Mostrando <strong className="text-[var(--ug-text-primary)]">{start}–{end}</strong> de{" "}
        <strong className="text-[var(--ug-text-primary)]">{total}</strong> {itemLabel}
      </span>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={safePage <= 1}
          onClick={() => onPageChange(safePage - 1)}
          aria-label="Página anterior"
          className="min-h-[34px] px-2.5 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] inline-flex items-center gap-1 transition"
        >
          <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
          <span>Anterior</span>
        </button>
        <span className="px-2 tabular-nums text-[var(--ug-text-secondary)]">
          {safePage} / {totalPages}
        </span>
        <button
          type="button"
          disabled={safePage >= totalPages}
          onClick={() => onPageChange(safePage + 1)}
          aria-label="Próxima página"
          className="min-h-[34px] px-2.5 py-1 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] inline-flex items-center gap-1 transition"
        >
          <span>Próxima</span>
          <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  actionLabel,
  onAction,
  headingLevel = 3,
}: {
  icon?: React.ReactNode;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  headingLevel?: 2 | 3;
}) {
  const HeadingTag = headingLevel === 2 ? "h2" : "h3";
  return (
    <div className="ug-card rounded-2xl border-dashed p-8 text-center flex flex-col items-center justify-center gap-3">
      {icon && (
        <div className="w-11 h-11 rounded-full bg-[var(--ug-accent-soft)] flex items-center justify-center text-[var(--ug-accent-fg)]">
          {icon}
        </div>
      )}
      <div className="space-y-1 max-w-md">
        <HeadingTag className="text-sm font-semibold text-[var(--ug-text-primary)]">{title}</HeadingTag>
        <p className="text-xs text-[var(--ug-text-muted)] leading-relaxed">{description}</p>
      </div>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mt-1 px-4 py-2 min-h-[36px] rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold transition"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

export function SkeletonCard({ lines = 3 }: { lines?: number }) {
  return (
    <div
      className="ug-card rounded-2xl p-5 space-y-3 animate-pulse"
      aria-busy="true"
      aria-label="Carregando conteúdo"
    >
      <div className="h-3 w-1/3 bg-[var(--ug-skeleton)] rounded" />
      <div className="h-6 w-1/2 bg-[var(--ug-skeleton-strong)] rounded" />
      {Array.from({ length: Math.max(1, lines - 2) }).map((_, i) => (
        <div key={i} className="h-2.5 w-4/5 bg-[var(--ug-skeleton)] rounded" />
      ))}
    </div>
  );
}

export function SkeletonTable({ rows = 4, cols = 4 }: { rows?: number; cols?: number }) {
  return (
    <div
      className="ug-card rounded-2xl overflow-hidden animate-pulse"
      aria-busy="true"
      aria-label="Carregando tabela"
    >
      <div className="px-5 py-3.5 border-b border-[var(--ug-border-subtle)] flex items-center justify-between">
        <div className="h-3.5 w-40 bg-[var(--ug-skeleton-strong)] rounded" />
        <div className="h-3 w-20 bg-[var(--ug-skeleton)] rounded" />
      </div>
      <div className="divide-y divide-[var(--ug-border-subtle)] p-4 space-y-3">
        {Array.from({ length: rows }).map((_, rIdx) => (
          <div key={rIdx} className="grid gap-3 pt-2 first:pt-0" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
            {Array.from({ length: cols }).map((__, cIdx) => (
              <div
                key={cIdx}
                className={`h-3 rounded ${cIdx === 0 ? "bg-[var(--ug-skeleton-strong)] w-4/5" : "bg-[var(--ug-skeleton)] w-3/4"}`}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export function SkeletonMetrics({ count = 4 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
      {Array.from({ length: count }).map((_, idx) => (
        <SkeletonCard key={idx} lines={3} />
      ))}
    </div>
  );
}

export function useAccessibleDialog(
  open: boolean,
  containerRef: React.RefObject<HTMLElement | null>,
  onClose: () => void
) {
  useEffect(() => {
    if (!open || typeof document === "undefined") return;
    const prevFocus = document.activeElement as HTMLElement | null;
    const appShell = document.getElementById("ug-app-root");
    if (appShell) {
      appShell.setAttribute("inert", "");
      appShell.setAttribute("aria-hidden", "true");
    }

    const focusFirst = () => {
      const el = containerRef.current;
      if (!el) return;
      const focusable = el.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
      );
      if (focusable.length > 0) {
        focusable[0].focus();
      } else {
        el.focus();
      }
    };
    const raf = window.requestAnimationFrame(focusFirst);

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "Tab" && containerRef.current) {
        const focusable = Array.from(
          containerRef.current.querySelectorAll<HTMLElement>(
            'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        ).filter((node) => node.offsetParent !== null || node.getAttribute("tabindex") !== null);
        if (focusable.length === 0) {
          e.preventDefault();
          return;
        }
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    const onCloseOverlays = () => onClose();
    window.addEventListener("keydown", onKey);
    window.addEventListener("ug:close-overlays", onCloseOverlays);
    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("ug:close-overlays", onCloseOverlays);
      if (appShell) {
        appShell.removeAttribute("inert");
        appShell.removeAttribute("aria-hidden");
      }
      if (prevFocus && typeof prevFocus.focus === "function" && document.contains(prevFocus)) {
        window.requestAnimationFrame(() => prevFocus.focus());
      }
    };
  }, [open, containerRef, onClose]);
}

export function ModalShell({
  open,
  onClose,
  title,
  subtitle,
  icon,
  children,
  maxWidthClass = "max-w-lg",
  closeLabel = "Fechar janela",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  children: React.ReactNode;
  maxWidthClass?: string;
  closeLabel?: string;
}) {
  const panelRef = useRef<HTMLDivElement | null>(null);
  useAccessibleDialog(open, panelRef, onClose);

  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 bg-black/65 backdrop-blur-sm flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={onClose}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className={`w-full ${maxWidthClass} max-h-[90dvh] ug-surface border border-[var(--ug-border)] rounded-2xl flex flex-col shadow-2xl ug-fade-in overflow-hidden focus:outline-none`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-5 py-4 border-b border-[var(--ug-border)] flex items-start justify-between gap-3 shrink-0">
          <div className="min-w-0 flex items-center gap-2.5">
            {icon && <span className="shrink-0">{icon}</span>}
            <div className="min-w-0">
              <h2 className="text-sm font-semibold text-[var(--ug-text-primary)] truncate">{title}</h2>
              {subtitle && (
                <p className="text-xs text-[var(--ug-text-muted)] mt-0.5 truncate">{subtitle}</p>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={closeLabel}
            className="min-w-[36px] min-h-[36px] p-1.5 rounded-lg text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] hover:bg-[var(--ug-surface-hover)] flex items-center justify-center transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  children,
  widthClass = "max-w-lg",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  widthClass?: string;
}) {
  const panelRef = useRef<HTMLDivElement | null>(null);
  useAccessibleDialog(open, panelRef, onClose);

  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/55 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={onClose}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className={`relative w-full ${widthClass} h-full ug-surface border-l border-[var(--ug-border)] flex flex-col shadow-2xl ug-fade-in focus:outline-none`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-5 py-4 border-b border-[var(--ug-border)] flex items-start justify-between gap-3 shrink-0">
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-[var(--ug-text-primary)] truncate">{title}</h2>
            {subtitle && (
              <p className="text-xs text-[var(--ug-text-muted)] mt-0.5 truncate">{subtitle}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar painel"
            className="min-w-[36px] min-h-[36px] p-1.5 rounded-lg text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] hover:bg-[var(--ug-surface-hover)] flex items-center justify-center transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5 space-y-4">{children}</div>
      </div>
    </div>
  );
}

export type ToastTone = "success" | "warning" | "error" | "info";

export function ToastBanner({
  message,
  tone = "success",
  onClose,
}: {
  message: string;
  tone?: ToastTone;
  onClose: () => void;
}) {
  if (!message) return null;
  const resolvedTone: ToastTone =
    tone !== "success"
      ? tone
      : /erro|falha|inválid|bloquead|não foi possível/i.test(message)
        ? "error"
        : /aviso|pendente|atenção|aguard/i.test(message)
          ? "warning"
          : "success";
  const palette: Record<ToastTone, { border: string; icon: React.ReactNode }> = {
    success: {
      border: "border-emerald-500/40",
      icon: <CheckCircle2 className="w-4 h-4 shrink-0 text-[var(--ug-success-fg)]" aria-hidden="true" />,
    },
    warning: {
      border: "border-amber-500/40",
      icon: <AlertTriangle className="w-4 h-4 shrink-0 text-[var(--ug-warning-fg)]" aria-hidden="true" />,
    },
    error: {
      border: "border-red-500/45",
      icon: <ShieldAlert className="w-4 h-4 shrink-0 text-[var(--ug-danger-fg)]" aria-hidden="true" />,
    },
    info: {
      border: "border-sky-500/40",
      icon: <Info className="w-4 h-4 shrink-0 text-[var(--ug-info-fg)]" aria-hidden="true" />,
    },
  };
  const cfg = palette[resolvedTone] || palette.success;
  return (
    <div
      role={resolvedTone === "error" ? "alert" : "status"}
      aria-live={resolvedTone === "error" ? "assertive" : "polite"}
      className={`fixed bottom-5 right-5 z-50 max-w-md px-4 py-2.5 rounded-xl ug-surface-elevated border ${cfg.border} text-[var(--ug-text-primary)] flex items-center gap-2.5 text-xs font-medium ug-fade-in`}
    >
      {cfg.icon}
      <span className="flex-1 leading-snug">{message}</span>
      <button
        type="button"
        onClick={onClose}
        aria-label="Fechar notificação"
        className="min-w-[34px] min-h-[34px] p-1 rounded-md hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] flex items-center justify-center transition"
      >
        <X className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}
