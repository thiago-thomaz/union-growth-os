"use client";

import React from "react";

/**
 * Gráficos Executivos Leves em SVG Nativo (Zero dependências externas pesadas).
 * - Sempre baseados 100% nos dados reais do backend (sem invenção ou preenchimento fictício).
 * - Compatíveis com Dark & Light via tokens `--ug-*` e leitores de tela.
 */

export function ProgressBar({
  value,
  max = 100,
  label,
  valueLabel,
  tone = "accent",
}: {
  value: number;
  max?: number;
  label?: string;
  valueLabel?: string;
  tone?: "accent" | "success" | "warning" | "danger" | "auto";
}) {
  const safeMax = max > 0 ? max : 100;
  const pct = Math.max(0, Math.min(100, Math.round((Number(value || 0) / safeMax) * 100)));
  const resolvedTone =
    tone === "auto"
      ? pct >= 80
        ? "success"
        : pct >= 55
          ? "accent"
          : pct >= 35
            ? "warning"
            : "danger"
      : tone;

  const barColors: Record<string, string> = {
    accent: "bg-indigo-500",
    success: "bg-emerald-500",
    warning: "bg-amber-500",
    danger: "bg-red-500",
  };

  return (
    <div className="space-y-1.5 w-full">
      {(label || valueLabel) && (
        <div className="flex items-center justify-between gap-2 text-xs">
          {label && <span className="text-[var(--ug-text-secondary)] font-medium truncate">{label}</span>}
          <span className="text-[var(--ug-text-primary)] font-semibold tabular-nums shrink-0">
            {valueLabel ?? `${pct}%`}
          </span>
        </div>
      )}
      <div
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={label || "Progresso"}
        className="w-full h-2 rounded-full bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] overflow-hidden"
      >
        <div
          className={`h-full rounded-full transition-all duration-300 ${barColors[resolvedTone]}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export interface ChartDatum {
  key: string;
  label: string;
  value: number;
  displayValue?: string;
  sublabel?: string;
  color?: string;
}

export function ExecutiveBarChart({
  title,
  subtitle,
  data,
  unitLabel,
  emptyMessage = "Sem registros suficientes para exibir este gráfico.",
  ariaLabel,
}: {
  title?: string;
  subtitle?: string;
  data: ChartDatum[];
  unitLabel?: string;
  emptyMessage?: string;
  ariaLabel?: string;
}) {
  const valid = (data || []).filter((d) => Number.isFinite(Number(d.value)));
  const maxVal = Math.max(1, ...valid.map((d) => Math.abs(Number(d.value || 0))));
  const allZero = valid.length === 0 || valid.every((d) => Number(d.value || 0) === 0);

  if (valid.length === 0) {
    return (
      <div className="p-4 rounded-xl bg-[var(--ug-bg-subtle)] border border-[var(--ug-border-subtle)] text-xs text-[var(--ug-text-muted)]">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="space-y-3" role="region" aria-label={ariaLabel || title || "Gráfico de barras executivo"}>
      {(title || unitLabel) && (
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            {title && <div className="text-xs font-semibold text-[var(--ug-text-primary)] truncate">{title}</div>}
            {subtitle && <div className="text-xs text-[var(--ug-text-muted)] truncate">{subtitle}</div>}
          </div>
          {unitLabel && <span className="text-xs text-[var(--ug-text-muted)] shrink-0">{unitLabel}</span>}
        </div>
      )}

      {/* Visual SVG Axis Header for crisp executive read */}
      <svg
        viewBox={`0 0 360 ${Math.max(110, valid.length * 36 + 10)}`}
        className="w-full h-auto overflow-visible"
        role="img"
        aria-label={ariaLabel || title || "Distribuição por categoria"}
      >
        {/* Subtle vertical gridlines */}
        {[0.25, 0.5, 0.75, 1].map((tick) => {
          const x = 118 + tick * 172;
          return (
            <line
              key={tick}
              x1={x}
              y1={4}
              x2={x}
              y2={valid.length * 36 + 4}
              stroke="var(--ug-border-subtle)"
              strokeDasharray="2 3"
              strokeWidth={1}
            />
          );
        })}
        {valid.map((d, i) => {
          const v = Math.max(0, Number(d.value || 0));
          const ratio = allZero ? 0 : v / maxVal;
          const barW = Math.max(v > 0 ? 6 : 2, Math.round(ratio * 172));
          const y = i * 36 + 10;
          const palette = [
            "var(--ug-chart-1)",
            "var(--ug-chart-2)",
            "var(--ug-chart-3)",
            "var(--ug-chart-4)",
            "var(--ug-chart-5)",
          ];
          const fill = d.color || palette[i % palette.length];
          return (
            <g key={d.key}>
              <text
                x={0}
                y={y + 13}
                fill="var(--ug-text-secondary)"
                fontSize="11"
                fontWeight="500"
              >
                {d.label.length > 18 ? `${d.label.slice(0, 17)}…` : d.label}
              </text>
              <rect
                x={118}
                y={y + 2}
                width={172}
                height={14}
                rx={7}
                fill="var(--ug-surface-2)"
              />
              <rect
                x={118}
                y={y + 2}
                width={barW}
                height={14}
                rx={7}
                fill={fill}
              >
                <title>{`${d.label}: ${d.displayValue ?? v}`}</title>
              </rect>
              <text
                x={298}
                y={y + 13}
                fill="var(--ug-text-primary)"
                fontSize="11"
                fontWeight="600"
                style={{ fontVariantNumeric: "tabular-nums" }}
              >
                {d.displayValue ?? v}
              </text>
            </g>
          );
        })}
      </svg>
      {allZero && (
        <div className="text-xs text-[var(--ug-text-muted)]">
          Valores atualmente zerados neste tenant — barras serão preenchidas automaticamente com movimentação real.
        </div>
      )}
    </div>
  );
}

export interface FunnelStageDatum {
  key: string;
  label: string;
  count: number;
  valueLabel?: string;
  color?: string;
}

export function ExecutiveFunnelChart({
  stages,
  ariaLabel = "Funil de conversão comercial",
}: {
  stages: FunnelStageDatum[];
  ariaLabel?: string;
}) {
  const list = stages || [];
  if (list.length === 0) return null;
  const topCount = Math.max(1, ...list.map((s) => Number(s.count || 0)));

  return (
    <div className="space-y-2.5" role="region" aria-label={ariaLabel}>
      {list.map((st, idx) => {
        const pct = Math.round((Number(st.count || 0) / topCount) * 100);
        const widthPct = Number(st.count || 0) > 0 ? Math.max(14, pct) : 6;
        const barColors = [
          "var(--ug-chart-1)",
          "var(--ug-chart-3)",
          "var(--ug-chart-4)",
          "var(--ug-chart-2)",
        ];
        const fill = st.color || barColors[idx % barColors.length];
        return (
          <div key={st.key} className="space-y-1">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="font-medium text-[var(--ug-text-secondary)] truncate">{st.label}</span>
              <span className="font-semibold text-[var(--ug-text-primary)] tabular-nums shrink-0">
                {st.count}
                {st.valueLabel ? ` • ${st.valueLabel}` : ""}
              </span>
            </div>
            <div className="w-full h-3 rounded-full bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-300"
                style={{ width: `${widthPct}%`, backgroundColor: fill }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export interface DonutSliceDatum {
  key: string;
  label: string;
  value: number;
  displayValue?: string;
  color?: string;
}

export function ExecutiveDonutChart({
  slices,
  centerValue,
  centerLabel,
  ariaLabel = "Distribuição proporcional",
}: {
  slices: DonutSliceDatum[];
  centerValue: string;
  centerLabel: string;
  ariaLabel?: string;
}) {
  const valid = (slices || []).filter((s) => Number(s.value || 0) > 0);
  const total = valid.reduce((sum, s) => sum + Number(s.value || 0), 0);
  const palette = [
    "var(--ug-chart-1)",
    "var(--ug-chart-2)",
    "var(--ug-chart-3)",
    "var(--ug-chart-4)",
    "var(--ug-chart-5)",
  ];
  const r = 42;
  const circ = 2 * Math.PI * r;
  let accOffset = 0;

  return (
    <div className="flex flex-col sm:flex-row items-center gap-5" role="region" aria-label={ariaLabel}>
      <div className="relative w-32 h-32 shrink-0 flex items-center justify-center">
        <svg viewBox="0 0 110 110" className="w-32 h-32 -rotate-90" role="img" aria-label={ariaLabel}>
          <circle
            cx="55"
            cy="55"
            r={r}
            fill="none"
            stroke="var(--ug-surface-2)"
            strokeWidth="12"
          />
          {total > 0 &&
            valid.map((slice, idx) => {
              const frac = Number(slice.value) / total;
              const segLen = frac * circ;
              const dashArray = `${segLen} ${circ - segLen}`;
              const dashOffset = -accOffset;
              accOffset += segLen;
              return (
                <circle
                  key={slice.key}
                  cx="55"
                  cy="55"
                  r={r}
                  fill="none"
                  stroke={slice.color || palette[idx % palette.length]}
                  strokeWidth="12"
                  strokeDasharray={dashArray}
                  strokeDashoffset={dashOffset}
                  strokeLinecap="butt"
                >
                  <title>{`${slice.label}: ${slice.displayValue ?? slice.value}`}</title>
                </circle>
              );
            })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none px-2">
          <span className="text-sm font-bold text-[var(--ug-text-primary)] tabular-nums leading-tight">
            {centerValue}
          </span>
          <span className="text-xs text-[var(--ug-text-muted)] leading-tight">{centerLabel}</span>
        </div>
      </div>

      <div className="flex-1 w-full space-y-2 min-w-0">
        {(slices || []).map((slice, idx) => {
          const pct = total > 0 ? Math.round((Number(slice.value || 0) / total) * 100) : 0;
          return (
            <div key={slice.key} className="flex items-center justify-between gap-2 text-xs min-w-0">
              <div className="flex items-center gap-2 min-w-0">
                <span
                  className="w-2.5 h-2.5 rounded-full shrink-0"
                  style={{ backgroundColor: slice.color || palette[idx % palette.length] }}
                  aria-hidden="true"
                />
                <span className="text-[var(--ug-text-secondary)] truncate">{slice.label}</span>
              </div>
              <span className="font-semibold text-[var(--ug-text-primary)] tabular-nums shrink-0">
                {slice.displayValue ?? slice.value}{" "}
                <span className="text-[var(--ug-text-muted)] font-normal">({pct}%)</span>
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
