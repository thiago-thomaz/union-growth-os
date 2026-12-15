"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Compass,
  Cpu,
  Globe,
  KeyRound,
  Layers,
  Loader2,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { ProgressBar, StatusPill, ToastTone } from "@/components/DesignSystem";

export type CostPresetId = "ECONOMIC_FREE" | "BALANCED" | "HIGH_PERFORMANCE";

const OBJECTIVE_OPTIONS = [
  {
    id: "Gerar Leads",
    title: "Gerar Leads",
    desc: "Captação qualificada, prospecção local e entrada estruturada no CRM.",
  },
  {
    id: "Escalar SEO",
    title: "Escalar SEO",
    desc: "Auditoria técnica do site, clusters de busca e artigos otimizados.",
  },
  {
    id: "Automação Comercial",
    title: "Automação Comercial",
    desc: "Pipeline ativo, follow-up assistido e rotinas de atendimento.",
  },
];

const COST_PRESETS: Array<{
  id: CostPresetId;
  title: string;
  badge: string;
  desc: string;
}> = [
  {
    id: "ECONOMIC_FREE",
    title: "Econômico / Free-Tier",
    badge: "Recomendado • R$ 0",
    desc: "Prioriza cotas gratuitas (Gemini/Groq) com bloqueio automático de cobranças.",
  },
  {
    id: "BALANCED",
    title: "Equilibrado",
    badge: "Fallback inteligente",
    desc: "Alterna automaticamente entre motores gratuitos disponíveis conforme fila e limites.",
  },
  {
    id: "HIGH_PERFORMANCE",
    title: "Alta Performance",
    badge: "Capacidade ampliada",
    desc: "Libera o melhor modelo conectado respeitando tetos diários e aprovação de custos.",
  },
];

export function QuickOnboardingWizard({
  meData,
  aiEnginesConfig,
  apiFetch,
  onReload,
  onSkip,
  onComplete,
  showNotice,
}: {
  meData: any;
  aiEnginesConfig?: any;
  apiFetch: (path: string, options?: RequestInit) => Promise<any>;
  onReload: () => Promise<void>;
  onSkip: () => Promise<void> | void;
  onComplete: () => void;
  showNotice: (msg: string, tone?: ToastTone) => void;
}) {
  const tenant = meData?.active_tenant || {};
  const obState = tenant?.onboarding_state || {};

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [busy, setBusy] = useState(false);

  // Passo 1 — Perfil do Negócio
  const [domainUrl, setDomainUrl] = useState(tenant.domain || "");
  const [niche, setNiche] = useState(tenant.niche || "");
  const [objective, setObjective] = useState<string>(obState.primary_objective || "Gerar Leads");

  // Passo 2 — Motor de IA & Custos
  const [costPreset, setCostPreset] = useState<CostPresetId>(
    (tenant.cost_preset as CostPresetId) || "ECONOMIC_FREE"
  );
  const [keyProvider, setKeyProvider] = useState<"gemini" | "openai" | "groq">("gemini");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [validatingKey, setValidatingKey] = useState(false);
  const [keyValidationStatus, setKeyValidationStatus] = useState<{
    ok: boolean;
    text: string;
  } | null>(null);

  // Passo 3 — Ativação de Módulos
  const savedModules = tenant.enabled_modules || obState.enabled_modules || {};
  const [modCrm, setModCrm] = useState<boolean>(savedModules.crm !== false);
  const [modSeo, setModSeo] = useState<boolean>(savedModules.seo !== false);
  const [modEditorial, setModEditorial] = useState<boolean>(savedModules.editorial !== false);

  useEffect(() => {
    if (tenant?.domain && !domainUrl) setDomainUrl(tenant.domain);
    if (tenant?.niche && !niche) setNiche(tenant.niche);
    if (obState?.primary_objective) setObjective(obState.primary_objective);
    if (aiEnginesConfig?.configuration?.cost_preset) {
      setCostPreset(aiEnginesConfig.configuration.cost_preset as CostPresetId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenant?.id]);

  const handleValidateKey = async () => {
    if (!apiKeyInput.trim()) {
      setKeyValidationStatus({ ok: false, text: "Cole uma API Key para validar antes de testar." });
      showNotice("Informe uma chave de API para validar.", "warning");
      return;
    }
    setValidatingKey(true);
    setKeyValidationStatus(null);
    try {
      await apiFetch("/api/v1/ai-engine-hub/credentials", {
        method: "POST",
        body: JSON.stringify({
          provider_key: keyProvider,
          api_key: apiKeyInput.trim(),
          is_active: true,
        }),
      });
      const testRes = await apiFetch("/api/v1/ai-engine-hub/test-connection", {
        method: "POST",
        body: JSON.stringify({ provider_key: keyProvider }),
      });
      if (testRes?.ok) {
        setKeyValidationStatus({ ok: true, text: `Chave ${keyProvider.toUpperCase()} validada com sucesso!` });
        setApiKeyInput("");
        showNotice(`Chave ${keyProvider.toUpperCase()} validada e criptografada!`, "success");
      } else {
        const msg = testRes?.message || `Chave salva, mas a validação ${keyProvider.toUpperCase()} retornou erro.`;
        setKeyValidationStatus({ ok: false, text: msg });
        showNotice(msg, "warning");
      }
    } catch (err: any) {
      const msg = err?.message || "Não foi possível validar a chave agora.";
      setKeyValidationStatus({ ok: false, text: msg });
      showNotice(msg, "error");
    } finally {
      setValidatingKey(false);
    }
  };

  const handleNextFromStep1 = async () => {
    if (!niche.trim()) {
      showNotice("Informe o nicho ou segmento da sua empresa.", "warning");
      return;
    }
    setBusy(true);
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({
          domain: domainUrl.trim(),
          niche: niche.trim(),
          growth_goals: [objective],
          onboarding_step: 2,
          onboarding_state: { primary_objective: objective },
        }),
      });
      await apiFetch("/api/v1/growth-os/onboarding", {
        method: "POST",
        body: JSON.stringify({
          step: 1,
          save_only: true,
          data: { domain: domainUrl.trim(), niche: niche.trim() },
        }),
      }).catch(() => undefined);
      setStep(2);
    } catch (err: any) {
      showNotice(err?.message || "Erro ao salvar perfil do negócio.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleNextFromStep2 = async () => {
    setBusy(true);
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({
          cost_preset: costPreset,
          onboarding_step: 4,
        }),
      });
      setStep(3);
    } catch (err: any) {
      showNotice(err?.message || "Erro ao aplicar preset de IA.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleFinishWizard = async () => {
    setBusy(true);
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({
          enabled_modules: { crm: modCrm, seo: modSeo, editorial: modEditorial },
          cost_preset: costPreset,
          onboarding_step: 6,
          onboarding_state: {
            primary_objective: objective,
            cost_preset: costPreset,
            enabled_modules: { crm: modCrm, seo: modSeo, editorial: modEditorial },
            quick_wizard_completed: true,
            completed: true,
          },
        }),
      });
      await apiFetch("/api/v1/growth-os/onboarding", {
        method: "POST",
        body: JSON.stringify({ step: 4, save_only: false, data: { growth_goals: [objective] } }),
      }).catch(() => undefined);
      await onReload();
      showNotice("Workspace configurado! Bem-vindo à sua Central Executiva.", "success");
      onComplete();
    } catch (err: any) {
      showNotice(err?.message || "Erro ao finalizar configuração inicial.", "error");
    } finally {
      setBusy(false);
    }
  };

  const progressPct = Math.round((step / 3) * 100);

  return (
    <section
      id="ug-quick-onboarding-wizard"
      aria-label="Wizard de Onboarding Rápido"
      className="rounded-2xl border border-[var(--ug-accent-border)] bg-[var(--ug-surface)] shadow-xl p-5 sm:p-6 space-y-5 ug-fade-in"
    >
      {/* Header + Pular */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--ug-accent-fg)]">
            <Compass className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Configuração Inicial Guiada • Passo {step} de 3</span>
          </div>
          <h2 className="text-base sm:text-lg font-semibold text-[var(--ug-text-primary)] tracking-tight">
            {step === 1
              ? "Passo 1 — Perfil do Negócio"
              : step === 2
                ? "Passo 2 — Motor de IA & Custos"
                : "Passo 3 — Ativação de Módulos"}
          </h2>
        </div>
        <button
          type="button"
          onClick={onSkip}
          disabled={busy}
          className="min-h-[34px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)] inline-flex items-center gap-1.5 transition"
        >
          <X className="w-3.5 h-3.5" aria-hidden="true" />
          <span>Pular e configurar depois</span>
        </button>
      </div>

      {/* Barra de Progresso */}
      <div className="space-y-2">
        <ProgressBar value={progressPct} max={100} />
        <div className="grid grid-cols-3 gap-2 text-[11px] font-medium text-[var(--ug-text-muted)]">
          <span className={step === 1 ? "text-[var(--ug-accent-fg)] font-semibold" : step > 1 ? "text-[var(--ug-success-fg)]" : ""}>
            1. Perfil do Negócio
          </span>
          <span className={`text-center ${step === 2 ? "text-[var(--ug-accent-fg)] font-semibold" : step > 2 ? "text-[var(--ug-success-fg)]" : ""}`}>
            2. Motor de IA &amp; Custos
          </span>
          <span className={`text-right ${step === 3 ? "text-[var(--ug-accent-fg)] font-semibold" : ""}`}>
            3. Ativação de Módulos
          </span>
        </div>
      </div>

      {/* PASSO 1 */}
      {step === 1 && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 text-xs">
            <div>
              <label htmlFor="ug-qw-domain" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                URL do site principal
              </label>
              <div className="relative">
                <Globe className="w-3.5 h-3.5 text-[var(--ug-text-muted)] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                <input
                  id="ug-qw-domain"
                  type="url"
                  value={domainUrl}
                  onChange={(e) => setDomainUrl(e.target.value)}
                  placeholder="https://suaempresa.com.br"
                  className="ug-input"
                  style={{ paddingLeft: "2.25rem" }}
                />
              </div>
            </div>
            <div>
              <label htmlFor="ug-qw-niche" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1">
                Nicho / Segmento *
              </label>
              <input
                id="ug-qw-niche"
                type="text"
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
                placeholder="Ex.: Clínicas Odontológicas, SaaS B2B, Serviços Industriais"
                className="ug-input"
              />
            </div>
          </div>

          <div className="space-y-2">
            <div className="text-xs font-medium text-[var(--ug-text-secondary)]">Objetivo primário</div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {OBJECTIVE_OPTIONS.map((opt) => {
                const selected = objective === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => setObjective(opt.id)}
                    className={`p-3.5 rounded-xl border text-left transition space-y-1 ${
                      selected
                        ? "bg-[var(--ug-accent-soft)] border-[var(--ug-accent)] text-[var(--ug-text-primary)]"
                        : "bg-[var(--ug-bg)] border-[var(--ug-border)] hover:border-[var(--ug-border-strong)] text-[var(--ug-text-secondary)]"
                    }`}
                  >
                    <div className="text-xs font-semibold flex items-center justify-between gap-2">
                      <span>{opt.title}</span>
                      {selected && <CheckCircle2 className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />}
                    </div>
                    <p className="text-xs text-[var(--ug-text-muted)] leading-snug">{opt.desc}</p>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex justify-end pt-1">
            <button
              type="button"
              disabled={busy}
              onClick={handleNextFromStep1}
              className="min-h-[38px] px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-xs font-semibold inline-flex items-center gap-1.5 transition"
            >
              {busy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
              <span>Continuar para Motor de IA</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}

      {/* PASSO 2 */}
      {step === 2 && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {COST_PRESETS.map((p) => {
              const selected = costPreset === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => setCostPreset(p.id)}
                  className={`p-3.5 rounded-xl border text-left transition space-y-1.5 ${
                    selected
                      ? "bg-[var(--ug-accent-soft)] border-[var(--ug-accent)] text-[var(--ug-text-primary)]"
                      : "bg-[var(--ug-bg)] border-[var(--ug-border)] hover:border-[var(--ug-border-strong)] text-[var(--ug-text-secondary)]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold">{p.title}</span>
                    <span className="px-2 py-0.5 rounded-full bg-[var(--ug-surface-2)] text-[10px] font-medium text-[var(--ug-accent-fg)]">
                      {p.badge}
                    </span>
                  </div>
                  <p className="text-xs text-[var(--ug-text-muted)] leading-snug">{p.desc}</p>
                </button>
              );
            })}
          </div>

          <div className="p-4 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-semibold text-[var(--ug-text-primary)] inline-flex items-center gap-1.5">
                <KeyRound className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Chave de API Própria (Opcional)</span>
              </div>
              <span className="text-[var(--ug-text-muted)]">Você também pode configurar depois em /configuracoes</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-center">
              <select
                aria-label="Selecionar provedor de IA"
                value={keyProvider}
                onChange={(e) => setKeyProvider(e.target.value as any)}
                className="sm:col-span-3 min-h-[38px] px-3 rounded-lg bg-[var(--ug-bg)] border border-[var(--ug-border)] text-xs text-[var(--ug-text-primary)]"
              >
                <option value="gemini">Google Gemini</option>
                <option value="openai">OpenAI</option>
                <option value="groq">Groq</option>
              </select>
              <input
                type="password"
                autoComplete="new-password"
                data-lpignore="true"
                value={apiKeyInput}
                onChange={(e) => setApiKeyInput(e.target.value)}
                aria-label="API Key opcional do provedor"
                placeholder={`Cole sua API Key do ${keyProvider.toUpperCase()} (opcional)`}
                className="sm:col-span-6 ug-input"
              />
              <button
                type="button"
                disabled={validatingKey}
                onClick={handleValidateKey}
                className="sm:col-span-3 min-h-[38px] px-3 py-2 rounded-lg border border-[var(--ug-border)] bg-[var(--ug-surface)] hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-semibold inline-flex items-center justify-center gap-1.5 transition"
              >
                {validatingKey ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Sparkles className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                )}
                <span>{validatingKey ? "Validando..." : "Validar Chave"}</span>
              </button>
            </div>

            {keyValidationStatus && (
              <div
                role="status"
                className={`p-2.5 rounded-lg text-xs font-medium ${
                  keyValidationStatus.ok
                    ? "bg-[var(--ug-success-bg)] text-[var(--ug-success-fg)]"
                    : "bg-[var(--ug-warning-bg)] text-[var(--ug-warning-fg)]"
                }`}
              >
                {keyValidationStatus.text}
              </div>
            )}
          </div>

          <div className="flex items-center justify-between pt-1">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)] inline-flex items-center gap-1.5"
            >
              <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Voltar</span>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={handleNextFromStep2}
              className="min-h-[38px] px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-xs font-semibold inline-flex items-center gap-1.5 transition"
            >
              {busy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
              <span>Continuar para Módulos</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}

      {/* PASSO 3 */}
      {step === 3 && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {[
              {
                key: "crm",
                title: "CRM & Pipeline",
                desc: "Gestão de leads com LGPD, pontuação comercial e negociações.",
                checked: modCrm,
                toggle: () => setModCrm((v) => !v),
              },
              {
                key: "seo",
                title: "Auditoria SEO",
                desc: "Diagnóstico técnico de site, palavras-chave e oportunidades de busca.",
                checked: modSeo,
                toggle: () => setModSeo((v) => !v),
              },
              {
                key: "editorial",
                title: "Produção Editorial",
                desc: "Calendário de conteúdos, artigos otimizados e fábrica de postagens.",
                checked: modEditorial,
                toggle: () => setModEditorial((v) => !v),
              },
            ].map((mod) => (
              <div
                key={mod.key}
                className="p-4 rounded-xl bg-[var(--ug-bg)] border border-[var(--ug-border)] flex items-start justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="text-xs font-semibold text-[var(--ug-text-primary)] flex items-center gap-1.5">
                    <Layers className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                    <span>{mod.title}</span>
                  </div>
                  <p className="text-xs text-[var(--ug-text-muted)] leading-snug">{mod.desc}</p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={mod.checked}
                  aria-label={`Ativar módulo ${mod.title}`}
                  onClick={mod.toggle}
                  className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors ${
                    mod.checked ? "bg-indigo-600" : "bg-[var(--ug-surface-hover)]"
                  }`}
                >
                  <span
                    className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow transition ${
                      mod.checked ? "translate-x-5" : "translate-x-0"
                    }`}
                  />
                </button>
              </div>
            ))}
          </div>

          <div className="p-3 rounded-xl bg-[var(--ug-surface-2)] border border-[var(--ug-border-subtle)] flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="inline-flex items-center gap-1.5 text-[var(--ug-text-secondary)]">
              <ShieldCheck className="w-4 h-4 text-[var(--ug-success-fg)]" aria-hidden="true" />
              <span>Workspace isolado pronto com governança e rastreabilidade ativa.</span>
            </span>
            <StatusPill
              status="EXECUTED"
              label={
                COST_PRESETS.find((c) => c.id === costPreset)?.title || "Econômico / Free-Tier"
              }
            />
          </div>

          <div className="flex items-center justify-between pt-1">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)] inline-flex items-center gap-1.5"
            >
              <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Voltar</span>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={handleFinishWizard}
              className="min-h-[40px] px-5 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white text-xs font-semibold inline-flex items-center gap-1.5 shadow-sm transition"
            >
              {busy ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Cpu className="w-3.5 h-3.5" aria-hidden="true" />
              )}
              <span>{busy ? "Finalizando..." : "Acessar Central Executiva"}</span>
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
