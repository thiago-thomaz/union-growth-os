"use client";

import React, { useEffect } from "react";
import { X, CheckCircle2, AlertTriangle, Info, ShieldAlert, Clock, Ban, Sparkles } from "lucide-react";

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
    TEST: { dot: "bg-zinc-400", text: "text-[var(--ug-text-secondary)]", bg: "bg-[var(--ug-surface-2)]", label: "Teste QA" },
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
 * Adaptive MetricStrip (Onda 0):
 * - Prevents horizontal text collision (min-w-0 + break-words)
 * - Prevents tablet orphan cell when 5 items render on sm/md breakpoints
 * - Removes aggressive 10px micro-typography and avoids unnecessary title clipping
 */
export interface MetricStripItem {
  key: string;
  label: string;
  value: string | number;
  subtext?: string;
  origin?: string;
  source?: string;
  period?: string;
  updatedAt?: string;
  statusLabel?: string;
  calculationMethod?: string;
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
        : count === 4
          ? "grid-cols-1 sm:grid-cols-2 xl:grid-cols-4"
          : "grid-cols-1 sm:grid-cols-2 xl:grid-cols-4";

  return (
    <div
      className={`ug-card rounded-xl grid ${gridColsClass} divide-y sm:divide-y-0 sm:divide-x divide-[var(--ug-border-subtle)] overflow-hidden`}
    >
      {items.map((item, idx) => {
        const Wrapper: any = item.onClick ? "button" : "div";
        const spanLastOdd =
          count >= 5 && count % 2 === 1 && idx === count - 1
            ? "sm:col-span-2 xl:col-span-4 border-t border-[var(--ug-border-subtle)] xl:border-t xl:border-l-0"
            : count === 4 && idx >= 2
              ? "sm:border-t xl:border-t-0 border-[var(--ug-border-subtle)]"
              : "";

        return (
          <Wrapper
            key={item.key}
            {...(item.onClick ? { type: "button", onClick: item.onClick } : {})}
            title={item.calculationMethod || undefined}
            className={`min-w-0 px-4 py-3.5 text-left space-y-1.5 transition ${spanLastOdd} ${
              item.onClick ? "hover:bg-[var(--ug-surface-hover)] cursor-pointer" : ""
            }`}
          >
            <div className="flex items-start justify-between gap-2 min-w-0">
              <span className="text-xs font-medium text-[var(--ug-text-muted)] leading-snug break-words min-w-0">
                {item.label}
              </span>
              {item.origin && <OriginBadge origin={item.origin} />}
            </div>
            <div className="text-xl font-semibold tracking-tight text-[var(--ug-text-primary)] tabular-nums break-words">
              {item.value}
            </div>
            {item.subtext && (
              <div className="text-xs text-[var(--ug-text-muted)] leading-snug break-words">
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
    <div className="ug-card rounded-xl px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
      <div className="space-y-0.5 min-w-0 flex-1">
        <h2 className="text-sm font-semibold text-[var(--ug-text-primary)]">{whatIsIt}</h2>
        <div className="text-xs text-[var(--ug-text-muted)] leading-relaxed">
          {whyUseIt} • <span className="text-[var(--ug-accent-fg)] font-medium">Próximo passo:</span> {nextStep}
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
            className={`relative min-h-[36px] pb-2 pt-1.5 px-1 text-xs font-medium whitespace-nowrap inline-flex items-center gap-1.5 transition border-b-2 -mb-[1px] shrink-0 ${
              active
                ? "border-[var(--ug-accent)] text-[var(--ug-text-primary)] font-semibold"
                : "border-transparent text-[var(--ug-text-muted)] hover:text-[var(--ug-text-secondary)]"
            }`}
          >
            {t.icon}
            <span>{t.label}</span>
            {typeof t.count === "number" && (
              <span
                className={`px-2 py-0.5 rounded-full text-xs tabular-nums ${
                  active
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
    <div className="ug-card rounded-xl border-dashed p-8 text-center flex flex-col items-center justify-center gap-3">
      {icon && (
        <div className="w-10 h-10 rounded-full bg-[var(--ug-accent-soft)] flex items-center justify-center text-[var(--ug-accent-fg)]">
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
      className="ug-card rounded-xl p-5 space-y-3 animate-pulse"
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
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    const onCloseOverlays = () => onClose();
    window.addEventListener("keydown", onKey);
    window.addEventListener("ug:close-overlays", onCloseOverlays);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("ug:close-overlays", onCloseOverlays);
    };
  }, [open, onClose]);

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
        className={`relative w-full ${widthClass} h-full ug-surface border-l border-[var(--ug-border)] flex flex-col shadow-2xl ug-fade-in`}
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

export function ToastBanner({ message, onClose }: { message: string; onClose: () => void }) {
  if (!message) return null;
  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-5 right-5 z-50 max-w-md px-4 py-2.5 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border)] text-[var(--ug-text-primary)] shadow-2xl flex items-center gap-2.5 text-xs font-medium ug-fade-in"
    >
      <CheckCircle2 className="w-4 h-4 shrink-0 text-[var(--ug-success-fg)]" aria-hidden="true" />
      <span className="flex-1 leading-snug">{message}</span>
      <button
        type="button"
        onClick={onClose}
        aria-label="Fechar notificação"
        className="min-w-[32px] min-h-[32px] p-1 rounded-md hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] flex items-center justify-center transition"
      >
        <X className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}
