/**
 * Utilitários centrais de formatação brasileira (pt-BR) e localização de estados técnicos
 * UNION GROWTH OS — Onda 3 Premium Polish (v2.7.2)
 */

const BRL_WITH_CENTS = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const BRL_WHOLE = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
});

const NUMBER_BR = new Intl.NumberFormat("pt-BR", {
  maximumFractionDigits: 2,
});

export function formatBRL(value: number | string | null | undefined, showCents = true): string {
  const num = Number(value ?? 0);
  if (!Number.isFinite(num)) return showCents ? "R$ 0,00" : "R$ 0";
  return (showCents ? BRL_WITH_CENTS : BRL_WHOLE).format(num);
}

export function formatNumberBR(value: number | string | null | undefined): string {
  const num = Number(value ?? 0);
  if (!Number.isFinite(num)) return "0";
  return NUMBER_BR.format(num);
}

export function formatPercentBR(value: number | string | null | undefined, decimals = 1): string {
  const num = Number(value ?? 0);
  if (!Number.isFinite(num)) return "0%";
  const formatted = new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 0,
    maximumFractionDigits: decimals,
  }).format(num);
  return `${formatted}%`;
}

export function formatDateBR(isoOrDate: string | null | undefined, withTime = false): string {
  if (!isoOrDate) return "—";
  const raw = String(isoOrDate).trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
    const [y, m, d] = raw.split("-");
    return `${d}/${m}/${y}`;
  }
  const dt = new Date(raw.replace(" ", "T"));
  if (Number.isNaN(dt.getTime())) return raw;
  return dt.toLocaleDateString("pt-BR", withTime
    ? { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "2-digit", month: "2-digit", year: "numeric" });
}

export function decodeLegacyHtml(value: string | null | undefined): string {
  if (!value) return "";
  let out = String(value);
  for (let i = 0; i < 3; i++) {
    out = out
      .replace(/&amp;/g, "&")
      .replace(/&#x27;/gi, "'")
      .replace(/&quot;/g, '"');
  }
  return out;
}
