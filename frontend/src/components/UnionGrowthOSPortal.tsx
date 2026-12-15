"use client";

import React, { useEffect, useState, useCallback, useMemo, useRef } from "react";
import dynamic from "next/dynamic";
import {
  Home,
  CheckSquare,
  Briefcase,
  Megaphone,
  BrainCircuit,
  BarChart3,
  Grid,
  Search,
  HelpCircle,
  Bell,
  Sun,
  Moon,
  Menu,
  X,
  PanelLeftClose,
  PanelLeftOpen,
  ChevronDown,
  ChevronRight,
  LogOut,
  Sparkles,
  RefreshCw,
  Star,
  KeyRound,
  ShieldAlert,
  Settings,
  History,
  Check,
  Eye,
  EyeOff,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import {
  AreaId,
  LegacyMenuId,
  PRIMARY_AREAS,
  getAreaForView,
  getResourceMeta,
} from "@/lib/navigation";
import {
  ModalShell,
  SkeletonMetrics,
  SkeletonTable,
  ToastBanner,
  ToastTone,
} from "@/components/DesignSystem";
import { translateEnumLabel } from "@/lib/plainLanguage";
import { HomeWorkspace } from "@/components/HomeWorkspace";

const PortalChunkFallback = () => (
  <div className="max-w-7xl mx-auto space-y-5 py-2" aria-busy="true" aria-label="Carregando módulo">
    <SkeletonMetrics count={3} />
    <SkeletonTable rows={4} cols={4} />
  </div>
);

const CommandCenter = dynamic(
  () => import("@/components/CommandCenter").then((m) => m.CommandCenter),
  { loading: () => null }
);
const HelpCenterDrawer = dynamic(
  () => import("@/components/ResourceCenterAndHelp").then((m) => m.HelpCenterDrawer),
  { loading: () => null }
);
const AllResourcesHub = dynamic(
  () => import("@/components/ResourceCenterAndHelp").then((m) => m.AllResourcesHub),
  { loading: () => <PortalChunkFallback /> }
);
const ReleaseHistoryDrawer = dynamic(
  () => import("@/components/ReleaseHistoryDrawer").then((m) => m.ReleaseHistoryDrawer),
  { loading: () => null }
);
const AreaContextGuide = dynamic(
  () => import("@/components/AreaContextGuide").then((m) => m.AreaContextGuide),
  { loading: () => null }
);
const MyWorkHub = dynamic(
  () => import("@/components/MyWorkHub").then((m) => m.MyWorkHub),
  { loading: () => <PortalChunkFallback /> }
);
const AITeamAndGovernanceView = dynamic(
  () => import("@/components/AITeamAndGovernanceView").then((m) => m.AITeamAndGovernanceView),
  { loading: () => <PortalChunkFallback /> }
);
const CommercialPipelineWorkspace = dynamic(
  () => import("@/components/CommercialRevenueWorkspace").then((m) => m.CommercialPipelineWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const CompetitorsIntelligenceWorkspace = dynamic(
  () => import("@/components/CommercialRevenueWorkspace").then((m) => m.CompetitorsIntelligenceWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const CRMAndLeadsWorkspace = dynamic(
  () => import("@/components/CommercialRevenueWorkspace").then((m) => m.CRMAndLeadsWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const LocalLeadsAIWorkspace = dynamic(
  () => import("@/components/LocalLeadsAIWorkspace").then((m) => m.LocalLeadsAIWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const WhatsAppCentralWorkspace = dynamic(
  () => import("@/components/WhatsAppCentralWorkspace").then((m) => m.WhatsAppCentralWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const MultiBusinessAndProposalsWorkspace = dynamic(
  () => import("@/components/CommercialRevenueWorkspace").then((m) => m.MultiBusinessAndProposalsWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const AIEnginesHubWorkspace = dynamic(
  () => import("@/components/AIEnginesHubWorkspace").then((m) => m.AIEnginesHubWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const AIAutonomyAndOpsWorkspace = dynamic(
  () => import("@/components/AIAutonomyAndOpsWorkspace").then((m) => m.AIAutonomyAndOpsWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const CreativeCopyAndGrowthLabWorkspace = dynamic(
  () => import("@/components/MarketingAndSEOWorkspace").then((m) => m.CreativeCopyAndGrowthLabWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const MarketingCampaignsWorkspace = dynamic(
  () => import("@/components/MarketingAndSEOWorkspace").then((m) => m.MarketingCampaignsWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const SEOWorkspace = dynamic(
  () => import("@/components/MarketingAndSEOWorkspace").then((m) => m.SEOWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const SocialAndContentWorkspace = dynamic(
  () => import("@/components/MarketingAndSEOWorkspace").then((m) => m.SocialAndContentWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const CustomerSuccessWorkspace = dynamic(
  () => import("@/components/ManagementAndIntegrationsWorkspace").then((m) => m.CustomerSuccessWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const FinanceAndReportsWorkspace = dynamic(
  () => import("@/components/ManagementAndIntegrationsWorkspace").then((m) => m.FinanceAndReportsWorkspace),
  { loading: () => <PortalChunkFallback /> }
);
const IntegrationsAndSettingsWorkspace = dynamic(
  () => import("@/components/ManagementAndIntegrationsWorkspace").then((m) => m.IntegrationsAndSettingsWorkspace),
  { loading: () => <PortalChunkFallback /> }
);

type MenuId = LegacyMenuId;

function AreaIcon({ areaId, className = "w-4 h-4" }: { areaId: AreaId; className?: string }) {
  switch (areaId) {
    case "inicio":
      return <Home className={className} aria-hidden="true" />;
    case "meu_trabalho":
      return <CheckSquare className={className} aria-hidden="true" />;
    case "comercial":
      return <Briefcase className={className} aria-hidden="true" />;
    case "marketing":
      return <Megaphone className={className} aria-hidden="true" />;
    case "ia":
      return <BrainCircuit className={className} aria-hidden="true" />;
    case "gestao":
      return <BarChart3 className={className} aria-hidden="true" />;
    default:
      return <Grid className={className} aria-hidden="true" />;
  }
}

export default function UnionGrowthOSPortal({ initialView }: { initialView?: MenuId } = {}) {
  const [token, setToken] = useState<string>("");
  const [activeTenantId, setActiveTenantId] = useState<number | null>(null);
  const loadSeqRef = useRef(0);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);
  const [registerLgpdAccepted, setRegisterLgpdAccepted] = useState(false);
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotBusy, setForgotBusy] = useState(false);
  const [forgotFeedback, setForgotFeedback] = useState("");
  const [fullName, setFullName] = useState("");
  const [passwordModalOpen, setPasswordModalOpen] = useState(false);
  const [currentPwdInput, setCurrentPwdInput] = useState("");
  const [newPwdInput, setNewPwdInput] = useState("");
  const [confirmPwdInput, setConfirmPwdInput] = useState("");
  const [showModalNewPwd, setShowModalNewPwd] = useState(false);
  const [pwdSaving, setPwdSaving] = useState(false);
  const [pwdError, setPwdError] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [authError, setAuthError] = useState("");

  const normalizedInitialView: MenuId =
    initialView === "dashboard" ? "overview" : initialView || "overview";
  const [activeMenu, setActiveMenu] = useState<MenuId>(normalizedInitialView);
  const [loading, setLoading] = useState(false);
  const [toastState, setToastState] = useState<{ message: string; tone: ToastTone }>({
    message: "",
    tone: "success",
  });
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // FASE 22 — UX/UI Navigation, Theme, Command Center, Onboarding, Help & Table Filters
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [expandedArea, setExpandedArea] = useState<AreaId | null>(normalizedInitialView === "settings" ? "gestao" : "inicio");
  const [themeMode, setThemeMode] = useState<"dark" | "light">("dark");
  const [themeReady, setThemeReady] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [helpInitialTab, setHelpInitialTab] = useState<"contextual" | "glossary" | "shortcuts">("contextual");
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const profilePopoverRef = useRef<HTMLDivElement | null>(null);
  const notifPopoverRef = useRef<HTMLDivElement | null>(null);
  const lastGoKeyAtRef = useRef<number>(0);
  const [onboardingDismissed, setOnboardingDismissed] = useState(false);
  const [favoriteIds, setFavoriteIds] = useState<LegacyMenuId[]>([]);
  const [recentIds, setRecentIds] = useState<LegacyMenuId[]>(["overview"]);
  const [crmLeadFilter, setCrmLeadFilter] = useState("");
  const [campFilter, setCampFilter] = useState("");
  const [intgStatusFilter, setIntgStatusFilter] = useState<"ALL" | "CONNECTED" | "PENDING">("ALL");

  // State Stores
  const [meData, setMeData] = useState<any>(null);
  const [overviewData, setOverviewData] = useState<any>(null);
  const [agentsData, setAgentsData] = useState<any>(null);
  const [ceoData, setCeoData] = useState<any>(null);
  const [marketingData, setMarketingData] = useState<any>(null);
  const [seoData, setSeoData] = useState<any>(null);
  const [calendarData, setCalendarData] = useState<any[]>([]);
  const [creativeData, setCreativeData] = useState<any[]>([]);
  const [copyData, setCopyData] = useState<any[]>([]);
  const [growthData, setGrowthData] = useState<any[]>([]);
  const [crmData, setCrmData] = useState<any>(null);
  const [competitorsData, setCompetitorsData] = useState<any[]>([]);
  const [financeData, setFinanceData] = useState<any>(null);
  const [csData, setCsData] = useState<any>(null);
  const [automationsData, setAutomationsData] = useState<any>(null);
  const [approvalsData, setApprovalsData] = useState<any[]>([]);
  const [reportsData, setReportsData] = useState<any>(null);
  const [integrationsData, setIntegrationsData] = useState<any[]>([]);
  const [auditData, setAuditData] = useState<any>(null);
  const [diagResult, setDiagResult] = useState<any>(null);

  // FASE 14 State Stores
  const [contentFactoryItems, setContentFactoryItems] = useState<any[]>([]);
  const [cfFilter, setCfFilter] = useState<string>("ALL");
  const [cfFocusTheme, setCfFocusTheme] = useState<string>("");
  const [cfReplaceDrafts, setCfReplaceDrafts] = useState<boolean>(true);
  const [lastSyncedTenantId, setLastSyncedTenantId] = useState<number | null>(null);
  const [assistedPackage, setAssistedPackage] = useState<any>(null);
  const [ceoDailyPlan, setCeoDailyPlan] = useState<any>(null);
  const [opDashboard, setOpDashboard] = useState<any>(null);
  const [systemAlerts, setSystemAlerts] = useState<any[]>([]);
  const [pilotData, setPilotData] = useState<any>(null);
  const [resourceCosts, setResourceCosts] = useState<any>(null);
  const [whatsappComposeLeadId, setWhatsappComposeLeadId] = useState<number | null>(null);

  // FASE 23 — AI Growth Command Center, Modo Simples/Avançado, Onboarding 6 Etapas & Analytics
  const [commandCenterData, setCommandCenterData] = useState<any>(null);
  const [analyticsAttrData, setAnalyticsAttrData] = useState<any>(null);
  const [uiMode, setUiMode] = useState<"SIMPLE" | "ADVANCED">("SIMPLE");
  const [showOnboardingWizard, setShowOnboardingWizard] = useState<boolean>(false);

  // FASE 25 — PLG Plans & Usage, CRM Revenue Intelligence & Retention Activation
  const [plansOverview, setPlansOverview] = useState<any>(null);
  const [revenueIntel, setRevenueIntel] = useState<any>(null);
  const [activationData, setActivationData] = useState<any>(null);

  // FASE 27 — Versionamento SemVer & Drawer de Releases
  const [versionInfo, setVersionInfo] = useState<any>(null);
  const [releaseDrawerOpen, setReleaseDrawerOpen] = useState<boolean>(false);

  // FASE 29 — Controles Globais Reais (Modo Produção vs Simulação, Período Backend, Deep-Link Configurações)
  const [dataMode, setDataMode] = useState<"PRODUCTION" | "SIMULATION">("PRODUCTION");
  const [homePeriod, setHomePeriod] = useState<"7D" | "30D" | "ALL">("ALL");
  const [settingsInitialTab, setSettingsInitialTab] = useState<"workspace" | "connections" | "ai_costs" | "team_security">("workspace");
  const [settingsFocusProvider, setSettingsFocusProvider] = useState<string>("");
  const [settingsFocusSeq, setSettingsFocusSeq] = useState<number>(0);

  // FASE 17 Multi-Business State Stores
  const [mbDashboard, setMbDashboard] = useState<any>(null);
  const [selectedUnit, setSelectedUnit] = useState<string>("ALL");
  const [propClientName, setPropClientName] = useState("");
  const [propClientCompany, setPropClientCompany] = useState("");
  const [propClientEmail, setPropClientEmail] = useState("");
  const [propServiceCode, setPropServiceCode] = useState("SRV_01_DIAGNOSTICO");
  const [propProblem, setPropProblem] = useState("");
  const [agencyClientName, setAgencyClientName] = useState("");
  const [agencyBrandName, setAgencyBrandName] = useState("");
  const [agencyPlanTier, setAgencyPlanTier] = useState("PRO");
  const [agencyRetainer, setAgencyRetainer] = useState("2900");

  // CEO Goal Form
  const [goalTitle, setGoalTitle] = useState("");
  const [goalPeriod, setGoalPeriod] = useState("MONTHLY");
  const [goalMetric, setGoalMetric] = useState("MRR");
  const [goalTarget, setGoalTarget] = useState("200000");

  // Marketing Forms
  const [personaName, setPersonaName] = useState("");
  const [personaRole, setPersonaRole] = useState("CEO / Diretor");
  const [personaVP, setPersonaVP] = useState("");
  const [campName, setCampName] = useState("");
  const [campType, setCampType] = useState("ACQUISITION");
  const [campChannel, setCampChannel] = useState("Organic SEO + LinkedIn");
  const [campBudget, setCampBudget] = useState("5000");

  // SEO Forms
  const [seoUrlInput, setSeoUrlInput] = useState("https://example.com");
  const [seoKwInput, setSeoKwInput] = useState("automação de marketing com inteligência artificial");
  const [seoTopicInput, setSeoTopicInput] = useState("Como Escalar Vendas B2B com IA e SEO");

  // Creative Form
  const [creativeTitle, setCreativeTitle] = useState("Campanha Executiva Q4");
  const [creativeType, setCreativeType] = useState("CAROUSEL");
  const [creativeHeadline, setCreativeHeadline] = useState("Cresça com 12 Agentes de IA Trabalhando 24/7");
  const [creativeCta, setCreativeCta] = useState("Solicitar Diagnóstico");

  // Copywriter Form
  const [copyTitle, setCopyTitle] = useState("Oferta Principal SaaS");
  const [copyType, setCopyType] = useState("LANDING_PAGE");
  const [copyFramework, setCopyFramework] = useState("AIDA");
  const [copyOffer, setCopyOffer] = useState("Union Growth OS Enterprise");
  const [copyBenefit, setCopyBenefit] = useState("reduzir custos manuais e dobrar a geração de leads qualificados");

  // Growth Experiment Form
  const [expTitle, setExpTitle] = useState("");
  const [expChannel, setExpChannel] = useState("Landing Page");
  const [expHyp, setExpHyp] = useState("");
  const [expObj, setExpObj] = useState("Aumentar conversão de leads");

  // CRM & Commercial Forms
  const [leadName, setLeadName] = useState("");
  const [leadEmail, setLeadEmail] = useState("");
  const [leadPhone, setLeadPhone] = useState("");
  const [leadCompany, setLeadCompany] = useState("");
  const [leadValue, setLeadValue] = useState("15000");

  const [dealTitle, setDealTitle] = useState("");
  const [dealValue, setDealValue] = useState("25000");
  const [dealStage, setDealStage] = useState("PROPOSAL");

  // Finance Form
  const [finType, setFinType] = useState("REVENUE");
  const [finAmount, setFinAmount] = useState("12000");
  const [finDesc, setFinDesc] = useState("Novo contrato mensal fechado");
  const [finOrigin, setFinOrigin] = useState("REAL");

  // CS Form
  const [csName, setCsName] = useState("");
  const [csEmail, setCsEmail] = useState("");
  const [csNps, setCsNps] = useState("9");
  const [csText, setCsText] = useState("");

  // Competitor Form
  const [compName, setCompName] = useState("");
  const [compUrl, setCompUrl] = useState("https://example.org");

  // Calendar Form
  const [calTitle, setCalTitle] = useState("");
  const [calPlatform, setCalPlatform] = useState("instagram");
  const [calFormat, setCalFormat] = useState("CAROUSEL");
  const [calDate, setCalDate] = useState("2026-11-20 12:30");

  // Integration Credentials Input per provider (suporte multi-campo real)
  const [credInputs, setCredInputs] = useState<Record<string, string>>({});
  const [credFieldInputs, setCredFieldInputs] = useState<Record<string, Record<string, string>>>({});
  const [leadLgpdConsent, setLeadLgpdConsent] = useState(true);

  // Settings & Tenant Form
  const [newTenantName, setNewTenantName] = useState("");
  const [editCompanyName, setEditCompanyName] = useState("");
  const [editBrandName, setEditBrandName] = useState("");
  const [editDomain, setEditDomain] = useState("");
  const [editNiche, setEditNiche] = useState("");
  const [editAudience, setEditAudience] = useState("");
  const [brandColorPrimary, setBrandColorPrimary] = useState("#6366F1");
  const [brandColorSecondary, setBrandColorSecondary] = useState("#10B981");

  // MENU 25 — UNION AI ENGINE HUB (FASE 19)
  const [aiEnginesConfig, setAiEnginesConfig] = useState<any>(null);
  const [aiHubSubmenu, setAiHubSubmenu] = useState<string>("dashboard_ai");
  const [aiKeyInputs, setAiKeyInputs] = useState<Record<string, string>>({});
  const [aiEndpointInputs, setAiEndpointInputs] = useState<Record<string, string>>({});
  const [aiGenTopic, setAiGenTopic] = useState("Campanha de Agentes de IA e Automação Comercial B2B");
  const [aiGenPlatform, setAiGenPlatform] = useState("Multi-Channel (LinkedIn, Instagram & SEO)");
  const [aiGenMode, setAiGenMode] = useState("FULL_CAMPAIGN");
  const [aiPieceType, setAiPieceType] = useState("ALL");
  const [aiImgPrompt, setAiImgPrompt] = useState("Dashboard executivo futurista de Inteligência Artificial B2B");
  const [aiImgMode, setAiImgMode] = useState("PROMPT_ONLY");
  const [aiVidPrompt, setAiVidPrompt] = useState("Como automatizar o funil comercial da sua empresa com IA");
  const [aiVidStage, setAiVidStage] = useState("SCRIPT_AND_STORYBOARD");
  const [aiGenLoading, setAiGenLoading] = useState(false);
  const [aiGenResult, setAiGenResult] = useState<any>(null);

  const showNotice = useCallback((msg: string, tone: ToastTone = "success") => {
    setToastState({ message: msg, tone });
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => {
      setToastState((prev) => (prev.message === msg ? { message: "", tone: "success" } : prev));
    }, 5500);
  }, []);

  const apiFetch = useCallback(
    async (path: string, options: RequestInit = {}) => {
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
        ...(options.headers as Record<string, string>),
      };
      const effectiveToken =
        (typeof window !== "undefined" ? localStorage.getItem("ug_token") : null) || token;
      if (effectiveToken && !headers["Authorization"]) {
        headers["Authorization"] = `Bearer ${effectiveToken}`;
      }
      if (activeTenantId) headers["X-Tenant-Id"] = String(activeTenantId);
      const res = await fetch(path, { ...options, headers });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({ detail: res.statusText }));
        if (res.status === 401) {
          if (typeof window !== "undefined") {
            localStorage.removeItem("ug_token");
          }
          setToken("");
          setMeData(null);
          setActiveTenantId(null);
          setAuthError("Sua sessão expirou ou foi encerrada. Faça login novamente para continuar.");
        }
        throw new Error(errBody.detail || `Erro HTTP ${res.status}`);
      }
      return res.json();
    },
    [token, activeTenantId]
  );

  const clearTenantScopedState = useCallback(() => {
    setLastSyncedTenantId(null);
    setMeData((prev: any) => (prev ? { ...prev, active_tenant: null } : null));
    setOverviewData(null);
    setCeoDailyPlan(null);
    setCommandCenterData(null);
    setActivationData(null);
    setAgentsData([]);
    setCeoData(null);
    setMarketingData(null);
    setSeoData(null);
    setCalendarData([]);
    setCreativeData([]);
    setCopyData([]);
    setGrowthData([]);
    setCrmData(null);
    setCompetitorsData([]);
    setFinanceData(null);
    setCsData(null);
    setAutomationsData(null);
    setApprovalsData([]);
    setReportsData(null);
    setIntegrationsData([]);
    setAuditData(null);
    setContentFactoryItems([]);
    setOpDashboard(null);
    setSystemAlerts([]);
    setResourceCosts(null);
    setMbDashboard(null);
    setPilotData(null);
    setAnalyticsAttrData(null);
    setPlansOverview(null);
    setRevenueIntel(null);
    setPersonaName("");
    setPersonaRole("Decisor");
    setPersonaVP("");
    setCampName("");
    setSeoUrlInput("");
    setSeoKwInput("");
    setSeoTopicInput("");
    setCreativeTitle("");
    setCreativeHeadline("");
    setCreativeCta("Saiba mais");
    setCopyTitle("");
    setCopyOffer("");
    setCopyBenefit("");
    setCfFocusTheme("");
    setDealTitle("");
    setLeadName("");
    setLeadEmail("");
    setLeadPhone("");
    setLeadCompany("");
    setCsName("");
    setCsEmail("");
    setCsText("");
    setPropClientName("");
    setPropClientCompany("");
    setPropClientEmail("");
    setPropProblem("");
  }, []);

  const loadAllActiveData = useCallback(async () => {
    if (!token) return;
    const seq = ++loadSeqRef.current;
    setLoading(true);
    try {
      // Fase 26: Carrega Bootstrap Executivo Consolidado em 1 única chamada rápida (< 1s)
      const qp = `period=${encodeURIComponent(homePeriod)}&data_mode=${encodeURIComponent(dataMode)}`;
      const boot = await apiFetch(`/api/v1/growth-os/bootstrap?${qp}`).catch(() => null);
      const me = boot?.me ?? (await apiFetch("/api/v1/auth/me"));
      const ov = boot?.overview ?? (await apiFetch(`/api/v1/dashboard/overview?${qp}`));
      const cPlan = boot?.ceo_daily_plan ?? (await apiFetch("/api/v1/ceo/daily-plan").catch(() => null));
      const cmdRes = boot?.command_center ?? (await apiFetch("/api/v1/growth-os/command-center").catch(() => null));
      const actRes = boot?.activation_retention ?? (await apiFetch("/api/v1/growth-os/activation-retention").catch(() => null));
      const verRes = boot?.version_info ?? (await apiFetch("/api/v1/system/version").catch(() => null));
      if (loadSeqRef.current !== seq) return;
      if (verRes) setVersionInfo(verRes);
      setMeData(me);
      setEditCompanyName(me?.active_tenant?.name || "");
      setEditBrandName(me?.active_tenant?.brand_name || "");
      setEditDomain(me?.active_tenant?.domain || "");
      setEditNiche(me?.active_tenant?.niche || "");
      setEditAudience(me?.active_tenant?.target_audience || "");
      setBrandColorPrimary(me?.active_tenant?.primary_color || "#6366F1");
      setBrandColorSecondary(me?.active_tenant?.secondary_color || "#10B981");
      if (me?.active_tenant?.ui_mode === "SIMPLE" || me?.active_tenant?.ui_mode === "ADVANCED") {
        setUiMode(me.active_tenant.ui_mode);
      }
      const obState = me?.active_tenant?.onboarding_state || {};
      const wizStorageKey = me?.active_tenant?.id ? `ug_wizard_done_${me.active_tenant.id}` : "";
      const wizDoneLocally =
        typeof window !== "undefined" && wizStorageKey ? localStorage.getItem(wizStorageKey) === "1" : false;
      const rawObStep = Number(me?.active_tenant?.raw_onboarding_step ?? 1);
      const needsQuickWizard =
        Boolean(me?.active_tenant?.id) &&
        !obState.quick_wizard_completed &&
        !obState.quick_wizard_skipped &&
        !wizDoneLocally &&
        rawObStep <= 1 &&
        !String(me?.active_tenant?.domain || "").trim();
      setShowOnboardingWizard(needsQuickWizard);
      setOverviewData(ov);
      setCeoDailyPlan(cPlan);
      if (cmdRes) setCommandCenterData(cmdRes);
      if (actRes) setActivationData(actRes);

      const results = await Promise.allSettled([
        apiFetch("/api/v1/agents"),
        apiFetch("/api/v1/ceo/briefings"),
        apiFetch("/api/v1/marketing/overview"),
        apiFetch("/api/v1/seo/overview"),
        apiFetch("/api/v1/social/calendar"),
        apiFetch("/api/v1/creative/assets"),
        apiFetch("/api/v1/copywriter/items"),
        apiFetch("/api/v1/growth/experiments"),
        apiFetch(`/api/v1/crm/overview?${qp}`),
        apiFetch("/api/v1/competitors"),
        apiFetch(`/api/v1/finance/overview?${qp}`),
        apiFetch("/api/v1/customer-success/overview"),
        apiFetch("/api/v1/automations"),
        apiFetch("/api/v1/approvals"),
        apiFetch("/api/v1/reports/executive"),
        apiFetch("/api/v1/integrations"),
        apiFetch(`/api/v1/audit-logs?data_mode=${encodeURIComponent(dataMode)}`),
        apiFetch("/api/v1/content-factory/items"),
        apiFetch("/api/v1/system/operational-dashboard"),
        apiFetch("/api/v1/system/alerts"),
        apiFetch("/api/v1/system/resource-costs"),
        apiFetch(`/api/v1/commercial/multibusiness-dashboard?unit=${selectedUnit}`),
        apiFetch("/api/v1/ai-engines/config"),
        apiFetch("/api/v1/system/pilot-7-days"),
        apiFetch("/api/v1/growth-os/analytics-attribution"),
        apiFetch("/api/v1/plans/overview"),
        apiFetch("/api/v1/growth-os/revenue-intelligence"),
      ]);
      if (loadSeqRef.current !== seq) return;
      const val = (idx: number, fallback?: any) =>
        results[idx]?.status === "fulfilled" ? (results[idx] as PromiseFulfilledResult<any>).value : fallback;
      const [
        ag,
        ceo,
        mkt,
        seo,
        cal,
        cre,
        cp,
        gr,
        crm,
        comp,
        fin,
        cs,
        auto,
        app,
        rep,
        intg,
        aud,
        cfItems,
        opDash,
        sAlerts,
        rCosts,
        mbDash,
        aiCfg,
        pilotRes,
        attrRes,
        plRes,
        revRes,
      ] = results.map((_, idx) => val(idx, undefined));

      if (ag !== undefined) setAgentsData(ag);
      if (ceo !== undefined) setCeoData(ceo);
      if (mkt !== undefined) setMarketingData(mkt);
      if (seo !== undefined) setSeoData(seo);
      if (cal !== undefined) setCalendarData(cal);
      if (cre !== undefined) setCreativeData(cre);
      if (cp !== undefined) setCopyData(cp);
      if (gr !== undefined) setGrowthData(gr);
      if (crm !== undefined) setCrmData(crm);
      if (comp !== undefined) setCompetitorsData(comp);
      if (fin !== undefined) setFinanceData(fin);
      if (cs !== undefined) setCsData(cs);
      if (auto !== undefined) setAutomationsData(auto);
      if (app !== undefined) setApprovalsData(app);
      if (rep !== undefined) setReportsData(rep);
      if (intg !== undefined) setIntegrationsData(intg);
      if (aud !== undefined) setAuditData(aud);
      if (cfItems !== undefined) setContentFactoryItems(cfItems || []);
      if (opDash !== undefined) setOpDashboard(opDash);
      if (sAlerts !== undefined) setSystemAlerts(sAlerts || []);
      if (rCosts !== undefined) setResourceCosts(rCosts);
      if (mbDash !== undefined) setMbDashboard(mbDash);
      if (aiCfg !== undefined) setAiEnginesConfig(aiCfg);
      if (pilotRes) setPilotData(pilotRes);
      if (attrRes) setAnalyticsAttrData(attrRes);
      if (plRes) setPlansOverview(plRes);
      if (revRes) setRevenueIntel(revRes);

      const coreFailures = results.slice(0, 17).filter((r) => r.status === "rejected").length;
      if (coreFailures > 0) {
        showNotice(`Sincronização parcial (${coreFailures} módulo(s) em retry no próximo refresh).`);
      }
    } catch (err: any) {
      if (loadSeqRef.current === seq) {
        showNotice(err.message || "Falha ao carregar dados");
      }
    } finally {
      if (loadSeqRef.current === seq) {
        setLoading(false);
      }
    }
  }, [token, apiFetch, selectedUnit, homePeriod, dataMode]);

  const reloadDomains = useCallback(
    async (domains: string[]) => {
      if (!token) return;
      if (!domains || domains.length === 0) {
        await loadAllActiveData();
        return;
      }
      const wanted = new Set(domains);
      const tasks: Array<Promise<void>> = [];
      const qp = `period=${encodeURIComponent(homePeriod)}&data_mode=${encodeURIComponent(dataMode)}`;
      const queue = (key: string, fn: () => Promise<void>) => {
        if (wanted.has(key)) tasks.push(fn());
      };
      tasks.push(
        apiFetch(`/api/v1/growth-os/bootstrap?${qp}`)
          .then((boot) => {
            if (boot?.me) setMeData(boot.me);
            if (boot?.overview) setOverviewData(boot.overview);
            if (boot?.ceo_daily_plan) setCeoDailyPlan(boot.ceo_daily_plan);
            if (boot?.command_center) setCommandCenterData(boot.command_center);
            if (boot?.activation_retention) setActivationData(boot.activation_retention);
            if (boot?.version_info) setVersionInfo(boot.version_info);
          })
          .catch(() => undefined)
      );
      queue("crm", async () => setCrmData(await apiFetch(`/api/v1/crm/overview?${qp}`)));
      queue("revenue", async () => setRevenueIntel(await apiFetch("/api/v1/growth-os/revenue-intelligence")));
      queue("marketing", async () => setMarketingData(await apiFetch("/api/v1/marketing/overview")));
      queue("seo", async () => setSeoData(await apiFetch("/api/v1/seo/overview")));
      queue("social", async () => setCalendarData(await apiFetch("/api/v1/social/calendar")));
      queue("content_factory", async () => setContentFactoryItems((await apiFetch("/api/v1/content-factory/items")) || []));
      queue("creative", async () => setCreativeData(await apiFetch("/api/v1/creative/assets")));
      queue("copywriter", async () => setCopyData(await apiFetch("/api/v1/copywriter/items")));
      queue("growth", async () => setGrowthData(await apiFetch("/api/v1/growth/experiments")));
      queue("finance", async () => setFinanceData(await apiFetch(`/api/v1/finance/overview?${qp}`)));
      queue("reports", async () => setReportsData(await apiFetch("/api/v1/reports/executive")));
      queue("integrations", async () => setIntegrationsData(await apiFetch("/api/v1/integrations")));
      queue("audit", async () => setAuditData(await apiFetch(`/api/v1/audit-logs?data_mode=${encodeURIComponent(dataMode)}`)));
      queue("approvals", async () => setApprovalsData(await apiFetch("/api/v1/approvals")));
      queue("automations", async () => setAutomationsData(await apiFetch("/api/v1/automations")));
      queue("ceo", async () => setCeoData(await apiFetch("/api/v1/ceo/briefings")));
      queue("plans", async () => setPlansOverview(await apiFetch("/api/v1/plans/overview")));
      await Promise.allSettled(tasks);
    },
    [token, apiFetch, loadAllActiveData, homePeriod, dataMode]
  );

  const closeAllOverlays = useCallback(
    (except?: "command" | "help" | "release" | "password" | "assisted" | "profile" | "notifications") => {
      if (except !== "command") setCommandOpen(false);
      if (except !== "help") setHelpOpen(false);
      if (except !== "release") setReleaseDrawerOpen(false);
      if (except !== "password") setPasswordModalOpen(false);
      if (except !== "assisted") setAssistedPackage(null);
      if (except !== "profile") setProfileMenuOpen(false);
      if (except !== "notifications") setNotificationsOpen(false);
      setMobileMenuOpen(false);
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("ug:close-overlays"));
      }
    },
    []
  );

  useEffect(() => {
    if (!profileMenuOpen && !notificationsOpen) return;
    const onPointerDown = (e: MouseEvent) => {
      const target = e.target as Node;
      if (profileMenuOpen && profilePopoverRef.current && !profilePopoverRef.current.contains(target)) {
        setProfileMenuOpen(false);
      }
      if (notificationsOpen && notifPopoverRef.current && !notifPopoverRef.current.contains(target)) {
        setNotificationsOpen(false);
      }
    };
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setProfileMenuOpen(false);
        setNotificationsOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onEsc);
    };
  }, [profileMenuOpen, notificationsOpen]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const saved = localStorage.getItem("ug_token");
    if (saved) setToken(saved);
    const savedCollapsed = localStorage.getItem("ug_sidebar_collapsed");
    if (savedCollapsed === "1") setSidebarCollapsed(true);
    const savedTheme = localStorage.getItem("ug_theme_mode") as "dark" | "light" | null;
    if (savedTheme === "light" || savedTheme === "dark") setThemeMode(savedTheme);
    setThemeReady(true);
    const savedOb = localStorage.getItem("ug_onboarding_dismissed");
    if (savedOb === "1") setOnboardingDismissed(true);
    const savedDataMode = localStorage.getItem("ug_data_mode");
    if (savedDataMode === "SIMULATION" || savedDataMode === "PRODUCTION") {
      setDataMode(savedDataMode);
    }
    const curPath = window.location.pathname.replace(/\/+$/, "") || "/";
    if (!initialView && curPath === "/configuracoes") {
      setActiveMenu("settings");
      setExpandedArea("gestao");
    } else if (curPath === "/dashboard" || curPath === "/dashboard-executivo") {
      setActiveMenu("overview");
      setExpandedArea("inicio");
      window.history.replaceState(null, "", "/visao-geral");
    } else if (!initialView && curPath === "/visao-geral") {
      setActiveMenu("overview");
      setExpandedArea("inicio");
    }
    try {
      const fav = JSON.parse(localStorage.getItem("ug_favorites") || "null");
      if (Array.isArray(fav)) setFavoriteIds(fav);
      const rec = JSON.parse(localStorage.getItem("ug_recents") || "null");
      if (Array.isArray(rec)) setRecentIds(rec);
    } catch {
      // ignore corrupted local preferences
    }
  }, []);

  useEffect(() => {
    if (typeof document === "undefined" || !themeReady) return;
    const root = document.documentElement;
    if (themeMode === "light") {
      root.classList.remove("dark");
      root.classList.add("light");
    } else {
      root.classList.remove("light");
      root.classList.add("dark");
    }
    localStorage.setItem("ug_theme_mode", themeMode);
  }, [themeMode, themeReady]);

  useEffect(() => {
    const onTokenUpdated = (e: Event) => {
      const nextToken = (e as CustomEvent<string>).detail;
      if (nextToken) setToken(nextToken);
    };
    window.addEventListener("ug:token-updated", onTokenUpdated);
    return () => {
      window.removeEventListener("ug:token-updated", onTokenUpdated);
    };
  }, []);

  useEffect(() => {
    if (token) {
      loadAllActiveData();
    }
  }, [token, activeTenantId, loadAllActiveData]);

  // Sincroniza automaticamente campos de Marketing (SEO, Criativos, Copy A/B e Fábrica) ao trocar de empresa sem vazar dados entre tenants
  useEffect(() => {
    const activeT = meData?.active_tenant;
    if (!activeT?.id) return;
    if (activeTenantId && activeT.id !== activeTenantId) return;
    const brand = activeT.brand_name || activeT.name || "Sua Marca";
    const domain = activeT.domain || "";
    const niche = activeT.niche || "";
    const personas = marketingData?.personas || [];
    const latestPersona = personas.length > 0 ? personas[personas.length - 1] : null;
    const aud = latestPersona?.name || activeT.target_audience || "Público-Alvo";
    const offer = latestPersona?.value_proposition || niche || brand;

    if (lastSyncedTenantId !== activeT.id) {
      setLastSyncedTenantId(activeT.id);
      setPersonaName("");
      setPersonaRole("Decisor");
      setPersonaVP("");
      setSeoUrlInput(domain || "");
      setSeoKwInput(niche || "");
      setSeoTopicInput(niche ? `Guia Completo: ${niche} — ${brand}` : "");
      setCreativeTitle(`Divulgação ${brand}`);
      setCreativeHeadline(`${brand} para ${aud}`);
      setCreativeCta(domain ? `Acesse ${domain}` : `Conhecer ${brand}`);
      setCopyTitle(`Convite Principal — ${brand}`);
      setCopyOffer(brand);
      setCopyBenefit(offer);
      setCfFocusTheme(latestPersona?.value_proposition || "");
    } else if (latestPersona?.value_proposition && !cfFocusTheme) {
      setCfFocusTheme(latestPersona.value_proposition);
    }
  }, [meData?.active_tenant, marketingData?.personas, activeTenantId, lastSyncedTenantId, cfFocusTheme]);

  const navigateTo = useCallback((viewId: LegacyMenuId) => {
    const normalized: LegacyMenuId =
      viewId === "calendar" ? "social" : viewId === "dashboard" ? "overview" : viewId;
    setActiveMenu(normalized);
    setMobileMenuOpen(false);
    setProfileMenuOpen(false);
    setNotificationsOpen(false);
    const area = getAreaForView(normalized);
    setExpandedArea(area);
    if (typeof window !== "undefined") {
      const currentPath = window.location.pathname.replace(/\/+$/, "") || "/";
      if (normalized === "settings" && currentPath !== "/configuracoes") {
        window.history.replaceState(null, "", "/configuracoes");
      } else if (
        normalized === "overview" &&
        currentPath !== "/" &&
        currentPath !== "/visao-geral"
      ) {
        window.history.replaceState(null, "", "/visao-geral");
      } else if (
        normalized !== "settings" &&
        normalized !== "overview" &&
        (currentPath === "/configuracoes" ||
          currentPath === "/visao-geral" ||
          currentPath === "/dashboard" ||
          currentPath === "/dashboard-executivo")
      ) {
        window.history.replaceState(null, "", "/");
      }
    }
    setRecentIds((prev) => {
      const next = [normalized, ...prev.filter((x) => x !== normalized)].slice(0, 8);
      if (typeof window !== "undefined") localStorage.setItem("ug_recents", JSON.stringify(next));
      return next;
    });
  }, []);

  const openSettingsAt = useCallback(
    (tab: "workspace" | "connections" | "ai_costs" | "team_security", focusProvider = "") => {
      setSettingsInitialTab(tab);
      setSettingsFocusProvider(focusProvider);
      setSettingsFocusSeq((s) => s + 1);
      navigateTo("settings");
    },
    [navigateTo]
  );

  const toggleFavorite = useCallback((id: LegacyMenuId) => {
    setFavoriteIds((prev) => {
      const next = prev.includes(id) ? prev.filter((x) => x !== id) : [id, ...prev];
      if (typeof window !== "undefined") localStorage.setItem("ug_favorites", JSON.stringify(next));
      return next;
    });
  }, []);

  useEffect(() => {
    const goTargets: Record<string, LegacyMenuId> = {
      i: "overview",
      t: "my_work",
      l: "crm",
      p: "commercial",
      m: "marketing",
      s: "seo",
      a: "ai_team_overview",
      f: "finance",
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        closeAllOverlays("command");
        setCommandOpen((prev) => !prev);
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName?.toUpperCase() || "";
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target?.isContentEditable) {
        return;
      }
      if (e.key === "/") {
        e.preventDefault();
        closeAllOverlays("command");
        setCommandOpen(true);
        return;
      }
      if (e.key === "?") {
        e.preventDefault();
        closeAllOverlays("help");
        setHelpInitialTab("shortcuts");
        setHelpOpen(true);
        return;
      }
      const lower = e.key.toLowerCase();
      if (lower === "g" && !e.shiftKey) {
        lastGoKeyAtRef.current = Date.now();
        return;
      }
      if (Date.now() - lastGoKeyAtRef.current < 1000 && goTargets[lower]) {
        e.preventDefault();
        lastGoKeyAtRef.current = 0;
        closeAllOverlays();
        navigateTo(goTargets[lower]);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [closeAllOverlays, navigateTo]);

  const currentAreaId = getAreaForView(activeMenu);
  const currentAreaConfig = PRIMARY_AREAS.find((a) => a.id === currentAreaId);
  const currentResourceMeta = getResourceMeta(activeMenu);
  const pendingWorkCount = useMemo(
    () =>
      (approvalsData || []).filter((a: any) => a.status === "PENDING").length +
      (systemAlerts || []).filter((a: any) => !a.is_resolved && a.status !== "RESOLVED").length,
    [approvalsData, systemAlerts]
  );

  const cleanFullName = useMemo(
    () => String(meData?.user?.full_name || "Executivo").split(/\s+[—–]\s+/)[0].trim(),
    [meData?.user?.full_name]
  );

  const userInitials = useMemo(() => {
    const parts = cleanFullName.replace(/[^\p{L}\s]/gu, " ").trim().split(/\s+/).filter(Boolean);
    if (parts.length === 0) return "UG";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  }, [cleanFullName]);

  const { activeAgentsCount, totalAgentsCount } = useMemo(() => {
    const rawList: any[] = Array.isArray(agentsData)
      ? agentsData
      : Array.isArray(agentsData?.agents)
        ? agentsData.agents
        : [];
    const total = rawList.length || 12;
    if (rawList.length === 0) return { activeAgentsCount: 12, totalAgentsCount: 12 };
    const active = rawList.filter(
      (ag: any) => ag?.enabled !== false && String(ag?.autonomy_mode || "").toUpperCase() !== "PAUSED"
    ).length;
    return { activeAgentsCount: active, totalAgentsCount: total };
  }, [agentsData]);

  const handleToggleUiMode = async () => {
    const nextMode = uiMode === "SIMPLE" ? "ADVANCED" : "SIMPLE";
    setUiMode(nextMode);
    if (typeof window !== "undefined") localStorage.setItem("ug_ui_mode", nextMode);
    try {
      await apiFetch("/api/v1/tenants/current", {
        method: "PUT",
        body: JSON.stringify({ ui_mode: nextMode }),
      });
      showNotice(
        nextMode === "SIMPLE"
          ? "Modo Executivo ativado: foco em decisões essenciais."
          : "Modo Avançado ativado: todos os controles técnicos visíveis."
      );
    } catch {
      // mantém preferência local
    }
  };

  const formatFriendlyAuthError = (rawMessage: unknown): string => {
    const raw = String(rawMessage || "").trim();
    if (!raw || /failed to fetch|networkerror|unexpected token|json/i.test(raw)) {
      return "Não foi possível conectar ao servidor agora. Tente novamente em alguns segundos.";
    }
    if (/http 5\d\d|traceback|sqlalchemy|exception/i.test(raw)) {
      return "Ocorreu uma instabilidade temporária ao validar seu acesso. Tente novamente.";
    }
    return raw;
  };

  const passwordStrength = useMemo(() => {
    if (!password) return { score: 0, label: "", barClass: "bg-[var(--ug-border-subtle)]" };
    let score = 0;
    if (password.length >= 10) score += 1;
    if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score += 1;
    if (/\d/.test(password)) score += 1;
    if (/[^A-Za-z0-9]/.test(password)) score += 1;
    const labels = ["Muito fraca", "Fraca", "Razoável", "Boa", "Forte"];
    const bars = [
      "bg-red-500/70",
      "bg-red-500",
      "bg-amber-500",
      "bg-sky-500",
      "bg-emerald-500",
    ];
    return { score, label: labels[score], barClass: bars[score] };
  }, [password]);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (authBusy) return;
    setAuthError("");
    if (authMode === "register" && !registerLgpdAccepted) {
      setAuthError("Aceite os termos de privacidade e tratamento de dados (LGPD) para criar seu workspace.");
      return;
    }
    setAuthBusy(true);
    try {
      const endpoint = authMode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body =
        authMode === "login"
          ? { email, password }
          : {
            email,
            password,
            full_name: fullName,
            company_name: companyName,
            lgpd_consent: registerLgpdAccepted,
          };
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.detail || "E-mail ou senha inválidos.");
      localStorage.setItem("ug_token", data.access_token);
      setToken(data.access_token);
      setActiveTenantId(data.tenant?.id || null);
      setPassword("");
      setShowPassword(false);
    } catch (err: any) {
      setAuthError(formatFriendlyAuthError(err?.message));
    } finally {
      setAuthBusy(false);
    }
  };

  const handleForgotPasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (forgotBusy) return;
    setForgotBusy(true);
    setForgotFeedback("");
    try {
      const res = await fetch("/api/v1/auth/forgot-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: (forgotEmail || email).trim() }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data?.detail || "Informe um e-mail válido.");
      setForgotFeedback(
        data?.message ||
        "Se o e-mail estiver cadastrado em nossa base, as instruções de redefinição foram encaminhadas com segurança."
      );
    } catch (err: any) {
      setForgotFeedback(formatFriendlyAuthError(err?.message));
    } finally {
      setForgotBusy(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("ug_token");
    clearTenantScopedState();
    setActiveTenantId(null);
    setToken("");
    setMeData(null);
    setPassword("");
    setShowPassword(false);
  };

  const handlePasswordRotateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwdError("");
    if (newPwdInput.length < 10) {
      setPwdError("A nova senha deve ter pelo menos 10 caracteres (com letras, número e símbolo).");
      return;
    }
    if (newPwdInput !== confirmPwdInput) {
      setPwdError("A confirmação da nova senha não confere.");
      return;
    }
    setPwdSaving(true);
    try {
      const res = await apiFetch("/api/v1/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPwdInput,
          new_password: newPwdInput,
        }),
      });
      setMeData((prev: any) =>
        prev?.user ? { ...prev, user: { ...prev.user, must_change_password: false } } : prev
      );
      setCurrentPwdInput("");
      setNewPwdInput("");
      setConfirmPwdInput("");
      setShowModalNewPwd(false);
      setPasswordModalOpen(false);
      if (res?.new_access_token) {
        if (typeof window !== "undefined") {
          localStorage.setItem("ug_token", res.new_access_token);
        }
        setToken(res.new_access_token);
      } else {
        await loadAllActiveData();
      }
      showNotice(
        res?.message || "Senha administrativa atualizada e Pendência de Segurança P0 resolvida com sucesso.",
        "success"
      );
    } catch (err: any) {
      setPwdError(err?.message || "Não foi possível alterar a senha.");
    } finally {
      setPwdSaving(false);
    }
  };

  if (!token) {
    return (
      <div className="min-h-screen ug-bg text-[var(--ug-text-primary)] relative flex flex-col justify-between p-4 sm:p-8">
        {/* Discreet top bar on login with Theme toggle */}
        <div className="w-full max-w-6xl mx-auto flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="ug-contrast-lock h-9 w-9 rounded-xl bg-indigo-600 flex items-center justify-center font-bold text-sm text-white shadow-sm">
              UG
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-[var(--ug-text-primary)]">
                UNION GROWTH OS
              </div>
              <div className="text-xs text-[var(--ug-text-muted)]">v{versionInfo?.version || "2.14.0"} • Central Executiva</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setThemeMode((prev) => (prev === "dark" ? "light" : "dark"))}
            aria-label={themeMode === "dark" ? "Ativar Modo Claro" : "Ativar Modo Escuro"}
            className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] hover:bg-[var(--ug-surface-hover)] text-xs font-medium text-[var(--ug-text-secondary)] inline-flex items-center gap-1.5 transition"
          >
            {themeMode === "dark" ? (
              <>
                <Sun className="w-3.5 h-3.5 text-[var(--ug-warning-fg)]" aria-hidden="true" />
                <span>Modo Claro</span>
              </>
            ) : (
              <>
                <Moon className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" aria-hidden="true" />
                <span>Modo Escuro</span>
              </>
            )}
          </button>
        </div>

        <div className="w-full max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8 items-center my-6">
          {/* Executive positioning showcase */}
          <div className="hidden lg:block lg:col-span-6 space-y-6 pr-4">
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[var(--ug-accent-soft)] border border-[var(--ug-accent-border)] text-xs font-semibold text-[var(--ug-accent-fg)]">
              <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
              Plataforma Executiva de Crescimento
            </span>
            <div className="space-y-3">
              <h1 className="text-3xl xl:text-4xl font-bold tracking-tight text-[var(--ug-text-primary)] leading-tight">
                Central Executiva para Escalar Receita e Operação
              </h1>
              <p className="text-sm text-[var(--ug-text-secondary)] leading-relaxed max-w-lg">
                Unifique geração de demanda, funil comercial, SEO estratégico e governança de inteligência artificial em um workspace empresarial seguro.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-3 pt-1">
              {[
                {
                  label: "Receita & Pipeline",
                  desc: "Funil comercial, propostas e acompanhamento financeiro com clareza sobre cada operação.",
                },
                {
                  label: "Marketing & SEO Inteligente",
                  desc: "Auditoria de presença digital, planejamento editorial e ativos orientados à conversão.",
                },
                {
                  label: "Agentes Autônomos & Governança",
                  desc: "Equipe digital coordenada sob sua supervisão, com aprovações e controle de custos.",
                },
              ].map((item) => (
                <div key={item.label} className="ug-card rounded-xl p-4 space-y-1">
                  <div className="text-xs font-semibold text-[var(--ug-text-primary)]">{item.label}</div>
                  <p className="text-xs text-[var(--ug-text-muted)] leading-snug">{item.desc}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Auth Card */}
          <div className="lg:col-span-6 flex justify-center lg:justify-end">
            <div className="w-full max-w-md ug-card rounded-2xl p-6 sm:p-8 shadow-2xl">
              <div className="lg:hidden flex items-center gap-3 mb-5">
                <div className="ug-contrast-lock h-10 w-10 rounded-xl bg-indigo-600 flex items-center justify-center font-bold text-base text-white shrink-0">
                  UG
                </div>
                <div>
                  <h2 className="text-lg font-bold text-[var(--ug-text-primary)] tracking-tight">Central Executiva</h2>
                  <p className="text-xs text-[var(--ug-text-muted)]">Acesse ou crie o workspace da sua empresa</p>
                </div>
              </div>

              <div className="mb-5 hidden lg:block">
                <h2 className="text-lg font-semibold text-[var(--ug-text-primary)]">
                  {authMode === "login" ? "Acessar sua Central Executiva" : "Criar Nova Empresa (Multi-Tenant)"}
                </h2>
                <p className="text-xs text-[var(--ug-text-muted)] mt-0.5">
                  {authMode === "login"
                    ? "Entre com suas credenciais corporativas para abrir seu workspace."
                    : "Provisione um workspace exclusivo para sua equipe e agentes."}
                </p>
              </div>

              <div className="flex gap-1.5 mb-5 bg-[var(--ug-bg)] border border-[var(--ug-border-subtle)] p-1 rounded-xl">
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode("login");
                    setAuthError("");
                  }}
                  className={`flex-1 min-h-[36px] py-2 text-xs font-semibold rounded-lg transition ${authMode === "login" ? "bg-indigo-600 text-white shadow-sm" : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                    }`}
                >
                  Entrar no Sistema
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode("register");
                    setAuthError("");
                  }}
                  className={`flex-1 min-h-[36px] py-2 text-xs font-semibold rounded-lg transition ${authMode === "register" ? "bg-indigo-600 text-white shadow-sm" : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                    }`}
                >
                  Nova Empresa (Multi-Tenant)
                </button>
              </div>

              {authError && (
                <div role="alert" className="mb-4 p-3 rounded-xl bg-red-500/15 border border-red-500/40 text-[var(--ug-danger-fg)] text-xs font-medium">
                  {authError}
                </div>
              )}

              <form onSubmit={handleAuthSubmit} className="space-y-4">
                {authMode === "register" && (
                  <>
                    <div>
                      <label htmlFor="ug-company" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1.5">Nome da Empresa</label>
                      <input
                        id="ug-company"
                        autoComplete="organization"
                        required
                        value={companyName}
                        onChange={(e) => setCompanyName(e.target.value)}
                        className="ug-input"
                        placeholder="Ex.: Union Digital Ltda"
                      />
                    </div>
                    <div>
                      <label htmlFor="ug-fullname" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1.5">Nome do Responsável</label>
                      <input
                        id="ug-fullname"
                        autoComplete="name"
                        required
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        className="ug-input"
                        placeholder="Ex.: Thiago Thomaz"
                      />
                    </div>
                  </>
                )}
                <div>
                  <label htmlFor="ug-email" className="block text-xs font-medium text-[var(--ug-text-secondary)] mb-1.5">E-mail Corporativo</label>
                  <input
                    id="ug-email"
                    type="email"
                    autoComplete="email"
                    required
                    placeholder="nome@suaempresa.com.br"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="ug-input"
                  />
                </div>
                <div>
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <label htmlFor="ug-password" className="block text-xs font-medium text-[var(--ug-text-secondary)]">
                      {authMode === "register" ? "Senha Forte" : "Senha de Acesso"}
                    </label>
                    {authMode === "login" && (
                      <button
                        type="button"
                        onClick={() => {
                          setForgotEmail(email);
                          setForgotFeedback("");
                          setForgotOpen(true);
                        }}
                        className="text-xs font-medium text-[var(--ug-accent-fg)] hover:underline"
                      >
                        Esqueci minha senha
                      </button>
                    )}
                  </div>
                  <div className="relative">
                    <input
                      id="ug-password"
                      type={showPassword ? "text" : "password"}
                      autoComplete={authMode === "login" ? "current-password" : "new-password"}
                      required
                      placeholder={authMode === "register" ? "Mínimo 10 caracteres" : "Digite sua senha"}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="ug-input"
                      style={{ paddingRight: "2.5rem" }}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                      aria-label={showPassword ? "Ocultar senha" : "Visualizar senha"}
                      className="absolute right-1.5 top-1/2 -translate-y-1/2 min-w-[32px] min-h-[32px] rounded-md text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] flex items-center justify-center transition"
                    >
                      {showPassword ? <EyeOff className="w-4 h-4" aria-hidden="true" /> : <Eye className="w-4 h-4" aria-hidden="true" />}
                    </button>
                  </div>
                  {authMode === "register" && password.length > 0 && (
                    <div className="mt-2 space-y-1">
                      <div className="flex gap-1">
                        {[1, 2, 3, 4].map((step) => (
                          <div
                            key={step}
                            className={`h-1.5 flex-1 rounded-full transition-colors ${passwordStrength.score >= step ? passwordStrength.barClass : "bg-[var(--ug-surface-2)]"
                              }`}
                          />
                        ))}
                      </div>
                      <div className="flex items-center justify-between text-xs text-[var(--ug-text-muted)]">
                        <span>Força: <strong className="text-[var(--ug-text-secondary)]">{passwordStrength.label}</strong></span>
                        <span>Letras, números e símbolos</span>
                      </div>
                    </div>
                  )}
                </div>
                {authMode === "register" && (
                  <label className="flex items-start gap-2.5 text-xs text-[var(--ug-text-secondary)] cursor-pointer select-none">
                    <input
                      id="ug-register-lgpd"
                      type="checkbox"
                      checked={registerLgpdAccepted}
                      onChange={(e) => setRegisterLgpdAccepted(e.target.checked)}
                      className="mt-0.5 rounded border-[var(--ug-border)] accent-indigo-600"
                    />
                    <span className="leading-snug">
                      Concordo com a política de privacidade e o tratamento de dados corporativos em conformidade com a LGPD.
                    </span>
                  </label>
                )}
                <button
                  type="submit"
                  disabled={authBusy}
                  className="w-full min-h-[42px] py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-65 text-white font-semibold text-sm inline-flex items-center justify-center gap-2 transition shadow-sm"
                >
                  {authBusy && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                  <span>
                    {authBusy
                      ? authMode === "login"
                        ? "Validando acesso..."
                        : "Provisionando workspace..."
                      : authMode === "login"
                        ? "Acessar Central Executiva"
                        : "Criar Workspace Empresarial"}
                  </span>
                </button>
              </form>

              <div className="mt-5 pt-4 border-t border-[var(--ug-border-subtle)] text-xs text-[var(--ug-text-muted)] flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-[var(--ug-accent-fg)] shrink-0" aria-hidden="true" />
                <span>Ambiente multi-tenant isolado com criptografia ponta a ponta.</span>
              </div>
            </div>
          </div>
        </div>

        <div className="w-full max-w-6xl mx-auto text-center lg:text-left text-xs text-[var(--ug-text-muted)]">
          Plataforma Empresarial Multi-Tenant • Conformidade LGPD &amp; Controle Executivo
        </div>

        <ModalShell
          open={forgotOpen}
          onClose={() => setForgotOpen(false)}
          title="Recuperar Senha de Acesso"
          subtitle="Informe seu e-mail corporativo para receber orientações de redefinição"
          icon={<KeyRound className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />}
          maxWidthClass="max-w-md"
          closeLabel="Fechar recuperação de senha"
        >
          <form onSubmit={handleForgotPasswordSubmit} className="space-y-4 text-xs">
            <div>
              <label htmlFor="ug-forgot-email" className="block text-[var(--ug-text-secondary)] font-medium mb-1">
                E-mail Corporativo
              </label>
              <input
                id="ug-forgot-email"
                type="email"
                required
                value={forgotEmail}
                onChange={(e) => setForgotEmail(e.target.value)}
                placeholder="nome@suaempresa.com.br"
                className="ug-input"
              />
            </div>
            {forgotFeedback && (
              <div
                role="status"
                className="p-3 rounded-lg bg-emerald-500/12 border border-emerald-500/35 text-[var(--ug-text-primary)] leading-snug"
              >
                {forgotFeedback}
              </div>
            )}
            <div className="flex justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={() => setForgotOpen(false)}
                className="min-h-[36px] px-3 py-1.5 rounded-lg border border-[var(--ug-border)] text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface-hover)]"
              >
                Fechar
              </button>
              <button
                type="submit"
                disabled={forgotBusy}
                className="min-h-[36px] px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-65 text-white font-semibold inline-flex items-center gap-1.5"
              >
                {forgotBusy && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                <span>{forgotBusy ? "Enviando..." : "Solicitar Redefinição"}</span>
              </button>
            </div>
          </form>
        </ModalShell>
      </div>
    );
  }

  const isSimulationEnv = dataMode === "SIMULATION";

  const handleToggleDataMode = () => {
    const next: "PRODUCTION" | "SIMULATION" = dataMode === "SIMULATION" ? "PRODUCTION" : "SIMULATION";
    setDataMode(next);
    if (typeof window !== "undefined") {
      localStorage.setItem("ug_data_mode", next);
    }
    showNotice(
      next === "SIMULATION"
        ? "Modo Simulação ativo: filtrando apenas dados de teste/simulação no backend."
        : "Modo Produção ativo: exibindo apenas registros reais e auditados.",
      next === "SIMULATION" ? "warning" : "success"
    );
  };

  return (
    <div className="min-h-screen flex ug-bg text-[var(--ug-text-primary)]">
      {/* MOBILE OVERLAY BACKDROP */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* SIDEBAR EXECUTIVE INTELLIGENCE (Linear / Vercel minimal) */}
      <aside
        aria-label="Navegação principal"
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen ug-sidebar border-r border-[var(--ug-border-subtle)] flex flex-col shrink-0 transition-all duration-200 ${sidebarCollapsed ? "w-16" : "w-60"
          } ${mobileMenuOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"}`}
      >
        <div className="px-3 py-3 border-b border-[var(--ug-border-subtle)] space-y-2">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="ug-contrast-lock h-7 w-7 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-xs text-white shrink-0">
                UG
              </div>
              {!sidebarCollapsed && (
                <div className="min-w-0 font-semibold text-xs tracking-tight text-[var(--ug-text-primary)] truncate">
                  Union Growth
                </div>
              )}
            </div>
            <button
              type="button"
              onClick={() => {
                const next = !sidebarCollapsed;
                setSidebarCollapsed(next);
                if (typeof window !== "undefined") localStorage.setItem("ug_sidebar_collapsed", next ? "1" : "0");
              }}
              aria-label={sidebarCollapsed ? "Expandir barra lateral" : "Recolher barra lateral"}
              className="hidden lg:inline-flex min-w-[30px] min-h-[30px] p-1 rounded-md text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] hover:bg-[var(--ug-surface-hover)] items-center justify-center transition"
            >
              {sidebarCollapsed ? <PanelLeftOpen className="w-3.5 h-3.5" /> : <PanelLeftClose className="w-3.5 h-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => setMobileMenuOpen(false)}
              aria-label="Fechar menu móvel"
              className="lg:hidden min-w-[34px] min-h-[34px] p-1.5 rounded-lg text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] flex items-center justify-center"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {!sidebarCollapsed && meData?.available_tenants && (
            <select
              id="ug-tenant-select"
              aria-label="Empresa ativa"
              value={activeTenantId || meData?.active_tenant?.id || ""}
              onChange={(e) => {
                const nextId = Number(e.target.value);
                if (nextId !== activeTenantId) {
                  clearTenantScopedState();
                  setActiveTenantId(nextId);
                }
              }}
              className="w-full min-h-[32px] bg-[var(--ug-surface)] border border-transparent hover:border-[var(--ug-border-subtle)] focus:border-[var(--ug-border)] rounded-lg px-2 py-1 text-xs font-medium text-[var(--ug-text-secondary)] focus:outline-none transition"
            >
              {meData.available_tenants.map((t: any) => (
                <option key={t.id} value={t.id}>
                  {t.brand_name} ({translateEnumLabel(t.plan_tier)})
                </option>
              ))}
            </select>
          )}
        </div>

        <nav aria-label="Navegação principal" className="flex-1 overflow-y-auto px-2.5 py-3 space-y-1.5">
          {PRIMARY_AREAS.map((area) => {
            const isAreaActive = currentAreaId === area.id;
            const isExpanded = expandedArea === area.id && !sidebarCollapsed && area.subtabs.length > 0;
            const visibleSubs = area.subtabs.filter(
              (sub) => uiMode === "ADVANCED" || !sub.advancedOnly || activeMenu === sub.id
            );
            return (
              <div key={area.id} className="space-y-0.5">
                <div className="flex items-center gap-0.5">
                  <button
                    type="button"
                    aria-current={isAreaActive ? "page" : undefined}
                    title={sidebarCollapsed ? area.label : undefined}
                    onClick={() => {
                      navigateTo(area.defaultView);
                      if (area.subtabs.length > 0 && !sidebarCollapsed) {
                        setExpandedArea(area.id);
                      }
                    }}
                    className={`relative flex-1 flex items-center ${sidebarCollapsed ? "justify-center px-2" : "justify-between px-2.5"
                      } py-2 rounded-lg text-xs transition ${isAreaActive
                        ? "bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-semibold"
                        : "text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface)] hover:text-[var(--ug-text-primary)] font-medium"
                      }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <AreaIcon
                        areaId={area.id}
                        className={`w-4 h-4 shrink-0 ${isAreaActive ? "text-[var(--ug-accent-fg)]" : "text-[var(--ug-text-muted)]"}`}
                      />
                      {!sidebarCollapsed && <span className="truncate">{area.label}</span>}
                    </div>
                    {!sidebarCollapsed && area.id === "meu_trabalho" && pendingWorkCount > 0 && (
                      <span className="px-1.5 py-0.5 rounded-full text-xs font-semibold bg-amber-500/15 text-[var(--ug-warning-fg)] tabular-nums">
                        {pendingWorkCount}
                      </span>
                    )}
                    {!sidebarCollapsed && area.id === "ia" && (
                      <span
                        title={`${activeAgentsCount} de ${totalAgentsCount} agentes ativos`}
                        className="px-1.5 py-0.5 rounded-full text-[11px] font-semibold bg-indigo-500/15 text-[var(--ug-accent-fg)] tabular-nums"
                      >
                        {activeAgentsCount}/{totalAgentsCount}
                      </span>
                    )}
                  </button>

                  {!sidebarCollapsed && visibleSubs.length > 0 && (
                    <button
                      type="button"
                      aria-expanded={isExpanded}
                      onClick={() => setExpandedArea((prev) => (prev === area.id ? null : area.id))}
                      aria-label={`${isExpanded ? "Recolher" : "Expandir"} submenu de ${area.label}`}
                      className="p-1.5 rounded-md text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] hover:bg-[var(--ug-surface-hover)] transition"
                    >
                      {isExpanded ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                    </button>
                  )}
                </div>

                {isExpanded && visibleSubs.length > 0 && (
                  <div className="ml-4 pl-2.5 border-l border-[var(--ug-border-subtle)] space-y-0.5 py-1">
                    {visibleSubs.map((sub) => {
                      const isSubActive = activeMenu === sub.id || (sub.id === "social" && activeMenu === "calendar");
                      return (
                        <button
                          key={sub.id}
                          type="button"
                          aria-current={isSubActive ? "page" : undefined}
                          onClick={() => navigateTo(sub.id)}
                          className={`w-full text-left px-2 py-1.5 rounded-md text-xs transition ${isSubActive
                            ? "text-[var(--ug-text-primary)] font-semibold bg-[var(--ug-surface)]"
                            : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] hover:bg-[var(--ug-surface-hover)]"
                            }`}
                        >
                          {sub.label}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}

          {!sidebarCollapsed && favoriteIds.length > 0 && (
            <div className="pt-4 mt-3 border-t border-[var(--ug-border-subtle)] space-y-1">
              <div className="px-2.5 flex items-center justify-between text-xs font-medium text-[var(--ug-text-muted)]">
                <span>Favoritos</span>
                <button
                  type="button"
                  onClick={() => toggleFavorite(activeMenu)}
                  className="text-xs text-[var(--ug-accent-fg)] hover:underline"
                >
                  {favoriteIds.includes(activeMenu) ? "Remover" : "+ Fixar"}
                </button>
              </div>
              {favoriteIds.slice(0, 4).map((rid) => {
                const meta = getResourceMeta(rid);
                if (!meta) return null;
                const isFavActive = activeMenu === rid;
                return (
                  <div key={rid} className="group flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => navigateTo(rid)}
                      className={`flex-1 text-left px-2.5 py-1.5 rounded-md text-xs truncate transition ${isFavActive
                        ? "text-[var(--ug-text-primary)] font-medium bg-[var(--ug-surface-hover)]"
                        : "text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] hover:bg-[var(--ug-surface-hover)]"
                        }`}
                    >
                      {meta.name.split(" — ")[0]}
                    </button>
                    <button
                      type="button"
                      onClick={() => toggleFavorite(rid)}
                      aria-label={`Remover ${meta.name.split(" — ")[0]} dos favoritos`}
                      className="opacity-0 group-hover:opacity-100 focus:opacity-100 p-1 rounded text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] transition"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          <div className="pt-3 mt-2 border-t border-[var(--ug-border-subtle)]">
            <button
              type="button"
              title={sidebarCollapsed ? "Todos os recursos" : undefined}
              aria-current={activeMenu === "all_resources" ? "page" : undefined}
              onClick={() => navigateTo("all_resources")}
              className={`w-full flex items-center ${sidebarCollapsed ? "justify-center px-2" : "gap-2.5 px-2.5"
                } py-1.5 rounded-lg text-xs font-medium transition ${activeMenu === "all_resources"
                  ? "bg-[var(--ug-surface-hover)] text-[var(--ug-text-primary)] font-semibold"
                  : "text-[var(--ug-text-muted)] hover:bg-[var(--ug-surface-hover)] hover:text-[var(--ug-text-primary)]"
                }`}
            >
              <Grid className="w-4 h-4 shrink-0" aria-hidden="true" />
              {!sidebarCollapsed && <span>Todos os recursos</span>}
            </button>
          </div>
        </nav>

        <div className="px-2.5 py-2.5 border-t border-[var(--ug-border-subtle)] text-xs">
          <button
            id="ug-sidebar-profile-card"
            type="button"
            onClick={() => navigateTo("settings")}
            title="Abrir Configurações do Workspace"
            aria-label={`Configurações do workspace — ${cleanFullName} • v${versionInfo?.version || "2.14.0"}`}
            className={`w-full rounded-lg hover:bg-[var(--ug-surface-hover)] text-left transition flex items-center ${sidebarCollapsed ? "justify-center p-1.5" : "justify-between gap-2 px-2.5 py-2"
              }`}
          >
            {sidebarCollapsed ? (
              <span className="h-7 w-7 rounded-full bg-indigo-600/20 text-[var(--ug-accent-fg)] font-semibold text-xs flex items-center justify-center">
                {userInitials}
              </span>
            ) : (
              <>
                <div className="min-w-0 space-y-0.5">
                  <div className="text-xs font-medium text-[var(--ug-text-primary)] truncate">
                    {cleanFullName}
                  </div>
                  <div className="text-[11px] text-[var(--ug-text-muted)] truncate">
                    {translateEnumLabel(
                      meData?.user?.role,
                      meData?.user?.role === "owner" ? "Proprietário" : meData?.user?.role
                    )}{" "}
                    • <span className="font-mono">v{versionInfo?.version || "2.14.0"}</span>
                  </div>
                </div>
                <Settings className="w-3.5 h-3.5 text-[var(--ug-text-muted)] shrink-0" aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* TOP HEADER EXECUTIVO MINIMALISTA (Busca + Notificações + Perfil/Configurações) */}
        <header className="sticky top-0 z-30 ug-bg/90 border-b border-[var(--ug-border-subtle)] backdrop-blur-md">
          <div className="px-4 lg:px-8 h-12 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 min-w-0 flex-1">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Abrir menu de navegação"
                className="lg:hidden min-w-[32px] min-h-[32px] p-1.5 rounded-lg text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface-hover)] flex items-center justify-center shrink-0 transition"
              >
                <Menu className="w-4 h-4" />
              </button>
              {activeMenu === "overview" ? (
                <div
                  id="ug-header-view-title"
                  className="text-xs font-medium text-[var(--ug-text-muted)] truncate"
                >
                  Início
                </div>
              ) : (
                <div className="min-w-0 flex items-center gap-2">
                  <span className="text-xs font-medium text-[var(--ug-text-muted)] hidden md:inline shrink-0">
                    {currentAreaConfig?.label || (activeMenu === "all_resources" ? "Central" : "Workspace")}
                  </span>
                  <span className="text-[var(--ug-text-muted)] hidden md:inline shrink-0">/</span>
                  <div
                    id="ug-header-view-title"
                    className="text-xs font-semibold tracking-tight text-[var(--ug-text-primary)] truncate"
                  >
                    {currentAreaConfig?.subtabs?.find(
                      (s) => s.id === activeMenu || (s.id === "social" && activeMenu === "calendar")
                    )?.label || (currentResourceMeta?.name || "Recursos").split(" — ")[0]}
                  </div>
                </div>
              )}
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              {/* Toggle interativo real de Modo Produção vs. Modo Simulação */}
              <button
                id="ug-env-mode-badge"
                type="button"
                aria-pressed={isSimulationEnv}
                onClick={handleToggleDataMode}
                title={
                  isSimulationEnv
                    ? "Clique para voltar ao Modo Produção (dados reais)"
                    : "Clique para alternar para Modo Simulação (filtrar apenas testes/simulações)"
                }
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] sm:text-xs font-medium whitespace-nowrap transition cursor-pointer ${isSimulationEnv
                  ? "bg-amber-500/12 border-amber-500/35 hover:bg-amber-500/20 text-[var(--ug-warning-fg)]"
                  : "bg-emerald-500/10 border-emerald-500/30 hover:bg-emerald-500/20 text-[var(--ug-success-fg)]"
                  }`}
              >
                <span
                  aria-hidden="true"
                  className={`w-1.5 h-1.5 rounded-full ${isSimulationEnv ? "bg-amber-400" : "bg-emerald-400"}`}
                />
                <span>{isSimulationEnv ? "Modo Simulação" : "Modo Produção"}</span>
              </button>

              {/* 1. Busca Global (Ctrl+K) */}
              <button
                type="button"
                onClick={() => {
                  closeAllOverlays("command");
                  setCommandOpen(true);
                }}
                aria-label="Abrir busca global (Ctrl+K)"
                className="h-8 min-w-[32px] sm:w-48 px-2 sm:px-2.5 rounded-lg border border-[var(--ug-border-subtle)] bg-[var(--ug-surface)] hover:bg-[var(--ug-surface-hover)] hover:border-[var(--ug-border)] text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] text-xs flex items-center justify-center sm:justify-between gap-2 transition"
              >
                <span className="inline-flex items-center gap-2 min-w-0">
                  <Search className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span className="hidden sm:inline truncate">Buscar...</span>
                </span>
                <span className="hidden md:inline font-mono text-xs text-[var(--ug-text-muted)]">
                  Ctrl K
                </span>
              </button>

              {/* 2. Notificações */}
              <div className="relative" ref={notifPopoverRef}>
                <button
                  type="button"
                  onClick={() => {
                    const next = !notificationsOpen;
                    closeAllOverlays(next ? "notifications" : undefined);
                    setNotificationsOpen(next);
                  }}
                  aria-expanded={notificationsOpen}
                  aria-label={`Notificações e pendências (${pendingWorkCount})`}
                  className="relative h-8 w-8 rounded-lg hover:bg-[var(--ug-surface-hover)] text-[var(--ug-text-secondary)] hover:text-[var(--ug-text-primary)] flex items-center justify-center transition"
                >
                  <Bell className="w-4 h-4 shrink-0" aria-hidden="true" />
                  {pendingWorkCount > 0 && (
                    <span
                      aria-hidden="true"
                      className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-amber-500 ring-2 ring-[var(--ug-bg)]"
                    />
                  )}
                </button>

                {notificationsOpen && (
                  <div
                    role="dialog"
                    aria-label="Central de notificações"
                    className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] ug-surface-elevated border border-[var(--ug-border)] rounded-xl shadow-2xl p-3 space-y-2.5 z-50 ug-fade-in"
                  >
                    <div className="flex items-center justify-between pb-2 border-b border-[var(--ug-border-subtle)]">
                      <span className="text-xs font-semibold text-[var(--ug-text-primary)]">
                        Notificações ({pendingWorkCount})
                      </span>
                      <button
                        type="button"
                        onClick={() => navigateTo("my_work")}
                        className="text-xs font-medium text-[var(--ug-accent-fg)] hover:underline"
                      >
                        Abrir Trabalho →
                      </button>
                    </div>
                    {pendingWorkCount === 0 ? (
                      <p className="text-xs text-[var(--ug-text-muted)] py-3 text-center">
                        Nenhuma pendência urgente no momento.
                      </p>
                    ) : (
                      <div className="space-y-1.5 max-h-64 overflow-y-auto">
                        {(approvalsData || [])
                          .filter((a: any) => a.status === "PENDING")
                          .slice(0, 3)
                          .map((a: any) => (
                            <button
                              key={`ap-${a.id}`}
                              type="button"
                              onClick={() => navigateTo("approvals")}
                              className="w-full text-left px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] transition space-y-0.5"
                            >
                              <div className="text-xs font-medium text-[var(--ug-text-primary)] truncate">
                                Aprovação pendente: {a.action_type || a.title || "Solicitação"}
                              </div>
                              <div className="text-xs text-[var(--ug-text-muted)] truncate">
                                Clique para revisar em Aprovações
                              </div>
                            </button>
                          ))}
                        {(systemAlerts || [])
                          .filter((a: any) => !a.is_resolved && a.status !== "RESOLVED")
                          .slice(0, 3)
                          .map((al: any) => (
                            <button
                              key={`al-${al.id}`}
                              type="button"
                              onClick={() => navigateTo("my_work")}
                              className="w-full text-left px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] transition space-y-0.5"
                            >
                              <div className="text-xs font-medium text-[var(--ug-text-primary)] truncate">
                                {al.title || "Alerta operacional"}
                              </div>
                              <div className="text-xs text-[var(--ug-text-muted)] truncate">
                                Em monitoramento • Clique para verificar
                              </div>
                            </button>
                          ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* 3. Perfil & Configurações (Tema, Modo Executivo/Avançado, Favoritos, Ajuda, Conta) */}
              <div className="relative" ref={profilePopoverRef}>
                <button
                  id="ug-profile-menu-btn"
                  type="button"
                  onClick={() => {
                    const next = !profileMenuOpen;
                    closeAllOverlays(next ? "profile" : undefined);
                    setProfileMenuOpen(next);
                  }}
                  aria-expanded={profileMenuOpen}
                  aria-label="Abrir menu de perfil e configurações"
                  className="h-8 px-1.5 rounded-lg hover:bg-[var(--ug-surface-hover)] text-xs flex items-center gap-2 transition"
                >
                  <span className="h-6 w-6 rounded-full bg-indigo-600/20 text-[var(--ug-accent-fg)] font-semibold text-xs flex items-center justify-center shrink-0">
                    {userInitials}
                  </span>
                  <span className="hidden sm:inline font-medium text-[var(--ug-text-primary)] max-w-[110px] truncate">
                    {cleanFullName.split(/\s+/)[0] || "Conta"}
                  </span>
                  <ChevronDown className="w-3.5 h-3.5 text-[var(--ug-text-muted)]" aria-hidden="true" />
                </button>

                {profileMenuOpen && (
                  <div
                    role="dialog"
                    aria-label="Menu de perfil e preferências"
                    className="absolute right-0 mt-2 w-72 max-w-[calc(100vw-2rem)] ug-surface-elevated border border-[var(--ug-border)] rounded-xl shadow-2xl p-2 space-y-1 z-50 ug-fade-in text-xs"
                  >
                    <div className="px-2.5 py-2 border-b border-[var(--ug-border-subtle)] space-y-0.5">
                      <div className="font-semibold text-[var(--ug-text-primary)] truncate">
                        {cleanFullName}
                      </div>
                      <div className="text-xs text-[var(--ug-text-muted)] truncate">
                        {meData?.active_tenant?.brand_name || "Workspace"} • v{versionInfo?.version || "2.14.0"}
                      </div>
                    </div>

                    <button
                      id="ug-ui-mode-toggle"
                      type="button"
                      aria-pressed={uiMode === "ADVANCED"}
                      onClick={handleToggleUiMode}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] flex items-center justify-between gap-2 text-left transition"
                    >
                      <span className="text-[var(--ug-text-secondary)] font-medium">
                        {uiMode === "SIMPLE" ? "Modo Executivo" : "Modo Avançado"}
                      </span>
                      <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${uiMode === "ADVANCED"
                        ? "bg-indigo-500/15 text-[var(--ug-accent-fg)]"
                        : "bg-[var(--ug-surface)] border border-[var(--ug-border-subtle)] text-[var(--ug-text-muted)]"
                        }`}>
                        {uiMode === "SIMPLE" ? "Alternar" : "Ativo"}
                      </span>
                    </button>

                    <button
                      type="button"
                      onClick={() => setThemeMode((prev) => (prev === "dark" ? "light" : "dark"))}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] flex items-center justify-between gap-2 text-left text-[var(--ug-text-secondary)] transition"
                    >
                      <span className="inline-flex items-center gap-2">
                        {themeMode === "dark" ? <Sun className="w-3.5 h-3.5 text-[var(--ug-warning-fg)]" /> : <Moon className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" />}
                        <span>{themeMode === "dark" ? "Tema Claro" : "Tema Escuro"}</span>
                      </span>
                      <span className="text-xs text-[var(--ug-text-muted)]">
                        {themeMode === "dark" ? "Escuro" : "Claro"}
                      </span>
                    </button>

                    <button
                      id="ug-header-pin-btn"
                      type="button"
                      onClick={() => toggleFavorite(activeMenu)}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] flex items-center justify-between gap-2 text-left text-[var(--ug-text-secondary)] transition"
                    >
                      <span className="inline-flex items-center gap-2">
                        <Star className={`w-3.5 h-3.5 ${favoriteIds.includes(activeMenu) ? "text-[var(--ug-warning-fg)] fill-amber-400" : "text-[var(--ug-text-muted)]"}`} />
                        <span>{favoriteIds.includes(activeMenu) ? "Remover dos favoritos" : "Fixar tela nos favoritos"}</span>
                      </span>
                      {favoriteIds.includes(activeMenu) && <Check className="w-3.5 h-3.5 text-[var(--ug-accent-fg)]" />}
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setProfileMenuOpen(false);
                        loadAllActiveData();
                      }}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] flex items-center gap-2 text-left text-[var(--ug-text-secondary)] transition"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 text-[var(--ug-text-muted)] ${loading ? "animate-spin" : ""}`} />
                      <span>{loading ? "Atualizando dados..." : "Atualizar dados agora"}</span>
                    </button>

                    <div className="my-1 border-t border-[var(--ug-border-subtle)]" />

                    <button
                      type="button"
                      onClick={() => navigateTo("settings")}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] flex items-center gap-2 text-left text-[var(--ug-text-secondary)] transition"
                    >
                      <Settings className="w-3.5 h-3.5 text-[var(--ug-text-muted)]" />
                      <span>Configurações &amp; Empresas</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        closeAllOverlays("password");
                        setPasswordModalOpen(true);
                      }}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] flex items-center gap-2 text-left text-[var(--ug-text-secondary)] transition"
                    >
                      <KeyRound className="w-3.5 h-3.5 text-[var(--ug-text-muted)]" />
                      <span>Atualizar senha</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        closeAllOverlays("help");
                        setHelpInitialTab("contextual");
                        setHelpOpen(true);
                      }}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] flex items-center gap-2 text-left text-[var(--ug-text-secondary)] transition"
                    >
                      <HelpCircle className="w-3.5 h-3.5 text-[var(--ug-text-muted)]" />
                      <span>Ajuda &amp; Atalhos (?)</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        closeAllOverlays("release");
                        setReleaseDrawerOpen(true);
                      }}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-[var(--ug-surface-hover)] flex items-center justify-between gap-2 text-left text-[var(--ug-text-secondary)] transition"
                    >
                      <span className="inline-flex items-center gap-2">
                        <History className="w-3.5 h-3.5 text-[var(--ug-text-muted)]" />
                        <span>Notas de versão</span>
                      </span>
                      <span className="font-mono text-xs text-[var(--ug-text-muted)]">v{versionInfo?.version || "2.14.0"}</span>
                    </button>

                    <div className="my-1 border-t border-[var(--ug-border-subtle)]" />

                    <button
                      type="button"
                      onClick={handleLogout}
                      className="w-full px-2.5 py-2 rounded-lg hover:bg-red-500/10 flex items-center gap-2 text-left text-[var(--ug-danger-fg)] transition"
                    >
                      <LogOut className="w-3.5 h-3.5" />
                      <span>Sair da Conta</span>
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Subtabs contextuais no topo somente quando a barra lateral estiver recolhida (elimina links duplicados) */}
          {sidebarCollapsed && currentAreaConfig && currentAreaConfig.subtabs.length > 0 && (() => {
            const visibleSubtabs = currentAreaConfig.subtabs.filter(
              (sub) => uiMode === "ADVANCED" || !sub.advancedOnly || activeMenu === sub.id
            );
            return (
              <nav
                className="px-4 lg:px-8 flex items-center gap-4 border-t border-[var(--ug-border-subtle)] overflow-x-auto ug-no-scrollbar"
                aria-label={`Submenus de ${currentAreaConfig.label}`}
              >
                {visibleSubtabs.map((sub) => {
                  const isSubActive = activeMenu === sub.id || (sub.id === "social" && activeMenu === "calendar");
                  return (
                    <button
                      key={sub.id}
                      type="button"
                      onClick={() => navigateTo(sub.id)}
                      title={sub.shortDesc}
                      className={`min-h-[34px] py-1.5 text-xs whitespace-nowrap shrink-0 transition border-b-2 -mb-[1px] ${isSubActive
                        ? "border-[var(--ug-accent)] text-[var(--ug-text-primary)] font-semibold"
                        : "border-transparent text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)] font-medium"
                        }`}
                    >
                      {sub.label}
                    </button>
                  );
                })}
              </nav>
            );
          })()}
        </header>

        <main className="flex-1 overflow-y-auto px-4 py-5 lg:px-8 lg:py-6 space-y-5">
          {meData?.user?.must_change_password && (
            <div
              role="status"
              className="max-w-5xl mx-auto px-3 py-1.5 rounded-lg bg-[var(--ug-surface)] border border-[var(--ug-border-subtle)] flex items-center justify-between gap-3 text-xs"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-500 shrink-0" aria-hidden="true" />
                <ShieldAlert className="w-3.5 h-3.5 text-[var(--ug-text-muted)] shrink-0 hidden sm:inline" aria-hidden="true" />
                <span className="text-[var(--ug-text-secondary)]">
                  Pendência de Segurança P0: atualize sua senha administrativa.
                </span>
              </div>
              <button
                type="button"
                onClick={() => {
                  closeAllOverlays("password");
                  setPasswordModalOpen(true);
                }}
                className="font-medium text-[var(--ug-accent-fg)] hover:underline whitespace-nowrap shrink-0 transition"
              >
                Atualizar senha →
              </button>
            </div>
          )}

          {loading && !overviewData && <PortalChunkFallback />}

          {/* Gatilho discreto sob demanda "Como funciona esta área" */}
          {currentAreaConfig && activeMenu !== "all_resources" && activeMenu !== "overview" && (
            <AreaContextGuide
              areaId={currentAreaConfig.id}
              integrationsData={integrationsData}
              onNavigate={navigateTo}
            />
          )}

          {/* ÁREA 1 — INÍCIO UNIFICADO (FASE 24 EXECUTIVE WORKSPACE) */}
          {activeMenu === "overview" && overviewData && (
            <div className="space-y-5">
              <HomeWorkspace
                meData={meData}
                overviewData={overviewData}
                commandCenterData={commandCenterData}
                activationData={activationData}
                agentsData={agentsData}
                crmData={crmData}
                financeData={financeData}
                marketingData={marketingData}
                approvalsData={approvalsData}
                integrationsData={integrationsData}
                systemAlerts={systemAlerts}
                contentFactoryItems={contentFactoryItems}
                automationsData={automationsData}
                aiEnginesConfig={aiEnginesConfig}
                uiMode={uiMode}
                dataMode={dataMode}
                period={homePeriod}
                onPeriodChange={setHomePeriod}
                showOnboardingWizard={showOnboardingWizard}
                setShowOnboardingWizard={setShowOnboardingWizard}
                favoriteIds={favoriteIds}
                recentIds={recentIds}
                onboardingDismissed={onboardingDismissed}
                onDismissOnboarding={() => {
                  setOnboardingDismissed(true);
                  if (typeof window !== "undefined") localStorage.setItem("ug_onboarding_dismissed", "1");
                }}
                onRestoreOnboarding={() => {
                  setOnboardingDismissed(false);
                  if (typeof window !== "undefined") localStorage.removeItem("ug_onboarding_dismissed");
                }}
                onNavigate={navigateTo}
                onOpenSettingsTab={openSettingsAt}
                onOpenPasswordModal={() => {
                  closeAllOverlays("password");
                  setPasswordModalOpen(true);
                }}
                onRunOrchestrator={async () => {
                  showNotice("Executando análise coordenada...");
                  const res = await apiFetch("/api/v1/orchestrator/diagnose", {
                    method: "POST",
                    body: JSON.stringify({ reason: "Acionamento Executivo Manual" }),
                  });
                  setDiagResult(res);
                  await reloadDomains(["ceo", "crm", "approvals", "audit"]);
                  showNotice("Análise multiagente concluída!");
                }}
                apiFetch={apiFetch}
                onReload={loadAllActiveData}
                showNotice={showNotice}
              />

              {diagResult && (
                <div className="max-w-7xl mx-auto ug-card rounded-xl p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <h2 className="text-xs font-semibold text-[var(--ug-success-fg)]">
                      Diagnóstico Coordenado ({diagResult.workflow_run_id})
                    </h2>
                    <button
                      type="button"
                      onClick={() => setDiagResult(null)}
                      className="text-xs text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                    >
                      Dispensar
                    </button>
                  </div>
                  <p className="text-xs text-[var(--ug-text-secondary)]">{diagResult.ceo_consolidation?.summary}</p>
                </div>
              )}
            </div>
          )}

          {/* ÁREA 2 — MEU TRABALHO (TRIAGEM LINEAR-STYLE) */}
          {activeMenu === "my_work" && (
            <MyWorkHub
              approvalsData={approvalsData}
              systemAlerts={systemAlerts}
              ceoDailyPlan={ceoDailyPlan}
              crmData={crmData}
              aiEnginesConfig={aiEnginesConfig}
              integrationsData={integrationsData}
              meData={meData}
              uiMode={uiMode}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              onNavigate={navigateTo}
              showNotice={showNotice}
            />
          )}

          {/* ÁREA 5 — EQUIPE DE AGENTES & AUTONOMIA */}
          {activeMenu === "ai_team_overview" && (
            <AITeamAndGovernanceView
              meData={meData}
              agentsData={agentsData}
              aiEnginesConfig={aiEnginesConfig}
              integrationsData={integrationsData}
              uiMode={uiMode}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              onNavigate={navigateTo}
              showNotice={showNotice}
            />
          )}

          {/* TODOS OS RECURSOS (CATÁLOGO PESQUISÁVEL COM FAVORITOS E RECENTES) */}
          {activeMenu === "all_resources" && (
            <AllResourcesHub
              favoriteIds={favoriteIds}
              recentIds={recentIds}
              onToggleFavorite={toggleFavorite}
              onOpenResource={navigateTo}
            />
          )}

          {/* ÁREAS MODULARES DS 4.0 — IA, CEO, MARKETING, SEO, SOCIAL & GROWTH CENTER */}
          {(activeMenu === "ceo" || activeMenu === "ceo_plan" || activeMenu === "operational247" || activeMenu === "pilot7d") && (
            <AIAutonomyAndOpsWorkspace
              mode={activeMenu}
              meData={meData}
              ceoData={ceoData || { briefings: [], goals: [] }}
              goalTitle={goalTitle}
              setGoalTitle={setGoalTitle}
              goalPeriod={goalPeriod}
              setGoalPeriod={setGoalPeriod}
              goalMetric={goalMetric}
              goalTarget={goalTarget}
              setGoalTarget={setGoalTarget}
              ceoDailyPlan={ceoDailyPlan}
              setCeoDailyPlan={setCeoDailyPlan}
              opDashboard={opDashboard}
              systemAlerts={systemAlerts}
              pilotData={pilotData}
              setPilotData={setPilotData}
              automationsData={automationsData}
              approvalsData={approvalsData}
              uiMode={uiMode}
              setUiMode={setUiMode}
              setLoading={setLoading}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              showNotice={showNotice}
            />
          )}

          {activeMenu === "marketing" && marketingData && (
            <MarketingCampaignsWorkspace
              marketingData={marketingData}
              personaName={personaName}
              setPersonaName={setPersonaName}
              personaRole={personaRole}
              personaVP={personaVP}
              setPersonaVP={setPersonaVP}
              campName={campName}
              setCampName={setCampName}
              campType={campType}
              setCampType={setCampType}
              campChannel={campChannel}
              setCampChannel={setCampChannel}
              campBudget={campBudget}
              setCampBudget={setCampBudget}
              campFilter={campFilter}
              setCampFilter={setCampFilter}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              showNotice={showNotice}
            />
          )}

          {activeMenu === "seo" && seoData && (
            <SEOWorkspace
              seoData={seoData}
              seoUrlInput={seoUrlInput}
              setSeoUrlInput={setSeoUrlInput}
              seoKwInput={seoKwInput}
              setSeoKwInput={setSeoKwInput}
              seoTopicInput={seoTopicInput}
              setSeoTopicInput={setSeoTopicInput}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              showNotice={showNotice}
            />
          )}

          {(activeMenu === "social" || activeMenu === "calendar" || activeMenu === "content_factory") && (
            <SocialAndContentWorkspace
              mode={activeMenu === "content_factory" ? "content_factory" : "social"}
              meData={meData}
              marketingData={marketingData}
              calendarData={calendarData}
              contentFactoryItems={contentFactoryItems}
              cfFilter={cfFilter}
              setCfFilter={setCfFilter}
              cfFocusTheme={cfFocusTheme}
              setCfFocusTheme={setCfFocusTheme}
              cfReplaceDrafts={cfReplaceDrafts}
              setCfReplaceDrafts={setCfReplaceDrafts}
              setAssistedPackage={setAssistedPackage}
              calTitle={calTitle}
              setCalTitle={setCalTitle}
              calPlatform={calPlatform}
              setCalPlatform={setCalPlatform}
              calFormat={calFormat}
              setCalFormat={setCalFormat}
              calDate={calDate}
              setCalDate={setCalDate}
              setLoading={setLoading}
              navigateTo={navigateTo}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              showNotice={showNotice}
            />
          )}

          {(activeMenu === "creative" || activeMenu === "copywriter" || activeMenu === "growth") && (
            <CreativeCopyAndGrowthLabWorkspace
              mode={activeMenu}
              meData={meData}
              creativeData={creativeData}
              creativeTitle={creativeTitle}
              setCreativeTitle={setCreativeTitle}
              creativeType={creativeType}
              setCreativeType={setCreativeType}
              creativeHeadline={creativeHeadline}
              setCreativeHeadline={setCreativeHeadline}
              creativeCta={creativeCta}
              copyData={copyData}
              copyTitle={copyTitle}
              setCopyTitle={setCopyTitle}
              copyType={copyType}
              setCopyType={setCopyType}
              copyFramework={copyFramework}
              setCopyFramework={setCopyFramework}
              copyOffer={copyOffer}
              setCopyOffer={setCopyOffer}
              copyBenefit={copyBenefit}
              setCopyBenefit={setCopyBenefit}
              growthData={growthData}
              expTitle={expTitle}
              setExpTitle={setExpTitle}
              expChannel={expChannel}
              setExpChannel={setExpChannel}
              expHyp={expHyp}
              setExpHyp={setExpHyp}
              expObj={expObj}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              onNavigate={navigateTo}
              showNotice={showNotice}
            />
          )}

          {/* 09. CRM & LEADS */}
          {activeMenu === "crm" && crmData && (
            <CRMAndLeadsWorkspace
              crmData={crmData}
              revenueIntel={revenueIntel}
              crmLeadFilter={crmLeadFilter}
              setCrmLeadFilter={setCrmLeadFilter}
              leadName={leadName}
              setLeadName={setLeadName}
              leadEmail={leadEmail}
              setLeadEmail={setLeadEmail}
              leadPhone={leadPhone}
              setLeadPhone={setLeadPhone}
              leadCompany={leadCompany}
              setLeadCompany={setLeadCompany}
              leadValue={leadValue}
              setLeadValue={setLeadValue}
              leadLgpdConsent={leadLgpdConsent}
              setLeadLgpdConsent={setLeadLgpdConsent}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              onNavigate={navigateTo}
              onOpenWhatsAppForLead={(leadId: number) => {
                setWhatsappComposeLeadId(leadId);
                navigateTo("whatsapp");
              }}
              showNotice={showNotice}
            />
          )}

          {/* 09L. PROSPECÇÃO INTELIGENTE (v2.9.0) */}
          {activeMenu === "local_leads" && (
            <LocalLeadsAIWorkspace
              apiFetch={apiFetch}
              token={token}
              activeTenantId={activeTenantId}
              meData={meData}
              showNotice={showNotice}
              onReload={loadAllActiveData}
              onNavigate={navigateTo}
              onOpenWhatsAppForLead={(leadId: number) => {
                setWhatsappComposeLeadId(leadId);
                navigateTo("whatsapp");
              }}
            />
          )}

          {/* 09W. CENTRAL DE WHATSAPP 2.0 (v2.9.0) */}
          {activeMenu === "whatsapp" && (
            <WhatsAppCentralWorkspace
              apiFetch={apiFetch}
              activeTenantId={activeTenantId}
              meData={meData}
              showNotice={showNotice}
              onNavigate={navigateTo}
              preselectedLeadId={whatsappComposeLeadId}
              onClearPreselectedLead={() => setWhatsappComposeLeadId(null)}
            />
          )}

          {/* 10. COMERCIAL & PIPELINE VISUAL */}
          {activeMenu === "commercial" && crmData && (
            <CommercialPipelineWorkspace
              crmData={crmData}
              revenueIntel={revenueIntel}
              dealTitle={dealTitle}
              setDealTitle={setDealTitle}
              dealValue={dealValue}
              setDealValue={setDealValue}
              dealStage={dealStage}
              setDealStage={setDealStage}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              onNavigate={navigateTo}
              showNotice={showNotice}
            />
          )}

          {/* 11. CONCORRENTES */}
          {activeMenu === "competitors" && (
            <CompetitorsIntelligenceWorkspace
              competitorsData={competitorsData}
              compName={compName}
              setCompName={setCompName}
              compUrl={compUrl}
              setCompUrl={setCompUrl}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              showNotice={showNotice}
            />
          )}

          {/* ÁREAS MODULARES DS 4.0 — FINANCEIRO, CS, AUTOMAÇÕES, RELATÓRIOS, INTEGRAÇÕES, CONFIG & MULTI-BUSINESS */}
          {((activeMenu === "finance" && financeData) || (activeMenu === "reports" && reportsData)) && (
            <FinanceAndReportsWorkspace
              mode={activeMenu}
              financeData={financeData}
              finType={finType}
              setFinType={setFinType}
              finAmount={finAmount}
              setFinAmount={setFinAmount}
              finDesc={finDesc}
              setFinDesc={setFinDesc}
              finOrigin={finOrigin}
              setFinOrigin={setFinOrigin}
              reportsData={reportsData}
              analyticsAttrData={analyticsAttrData}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              showNotice={showNotice}
            />
          )}

          {activeMenu === "cs" && csData && (
            <CustomerSuccessWorkspace
              csData={csData}
              csName={csName}
              setCsName={setCsName}
              csEmail={csEmail}
              setCsEmail={setCsEmail}
              csNps={csNps}
              setCsNps={setCsNps}
              csText={csText}
              setCsText={setCsText}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              showNotice={showNotice}
            />
          )}

          {((activeMenu === "automations" && automationsData) || activeMenu === "approvals") && (
            <AIAutonomyAndOpsWorkspace
              mode={activeMenu}
              meData={meData}
              ceoData={ceoData}
              goalTitle={goalTitle}
              setGoalTitle={setGoalTitle}
              goalPeriod={goalPeriod}
              setGoalPeriod={setGoalPeriod}
              goalMetric={goalMetric}
              goalTarget={goalTarget}
              setGoalTarget={setGoalTarget}
              ceoDailyPlan={ceoDailyPlan}
              setCeoDailyPlan={setCeoDailyPlan}
              opDashboard={opDashboard}
              systemAlerts={systemAlerts}
              pilotData={pilotData}
              setPilotData={setPilotData}
              automationsData={automationsData}
              approvalsData={approvalsData}
              uiMode={uiMode}
              setUiMode={setUiMode}
              setLoading={setLoading}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              showNotice={showNotice}
            />
          )}

          {((activeMenu === "integrations") || (activeMenu === "settings" && meData) || (activeMenu === "audit" && auditData)) && (
            <IntegrationsAndSettingsWorkspace
              mode={activeMenu}
              meData={meData}
              integrationsData={integrationsData}
              aiEnginesConfig={aiEnginesConfig}
              agentsData={agentsData}
              intgStatusFilter={intgStatusFilter}
              setIntgStatusFilter={setIntgStatusFilter}
              credInputs={credInputs}
              credFieldInputs={credFieldInputs}
              setCredFieldInputs={setCredFieldInputs}
              plansOverview={plansOverview}
              editCompanyName={editCompanyName}
              setEditCompanyName={setEditCompanyName}
              editBrandName={editBrandName}
              setEditBrandName={setEditBrandName}
              editDomain={editDomain}
              setEditDomain={setEditDomain}
              editNiche={editNiche}
              setEditNiche={setEditNiche}
              editAudience={editAudience}
              setEditAudience={setEditAudience}
              newTenantName={newTenantName}
              setNewTenantName={setNewTenantName}
              auditData={auditData}
              apiFetch={apiFetch}
              onReload={loadAllActiveData}
              onNavigate={navigateTo}
              onOpenWizard={() => {
                setShowOnboardingWizard(true);
                navigateTo("overview");
              }}
              settingsInitialTab={settingsInitialTab}
              settingsFocusProvider={settingsFocusProvider}
              settingsFocusSeq={settingsFocusSeq}
              onOpenPasswordModal={() => {
                closeAllOverlays("password");
                setPasswordModalOpen(true);
              }}
              showNotice={showNotice}
            />
          )}

          {activeMenu === "multibusiness" && mbDashboard && (
            <MultiBusinessAndProposalsWorkspace
              mbDashboard={mbDashboard}
              setMbDashboard={setMbDashboard}
              selectedUnit={selectedUnit}
              setSelectedUnit={setSelectedUnit}
              token={token}
              activeTenantId={activeTenantId}
              propClientName={propClientName}
              setPropClientName={setPropClientName}
              propClientCompany={propClientCompany}
              setPropClientCompany={setPropClientCompany}
              propClientEmail={propClientEmail}
              setPropClientEmail={setPropClientEmail}
              propServiceCode={propServiceCode}
              setPropServiceCode={setPropServiceCode}
              propProblem={propProblem}
              setPropProblem={setPropProblem}
              agencyClientName={agencyClientName}
              setAgencyClientName={setAgencyClientName}
              agencyBrandName={agencyBrandName}
              setAgencyBrandName={setAgencyBrandName}
              agencyPlanTier={agencyPlanTier}
              setAgencyPlanTier={setAgencyPlanTier}
              agencyRetainer={agencyRetainer}
              apiFetch={apiFetch}
              onNavigate={navigateTo}
              showNotice={showNotice}
            />
          )}

          {/* 25. FASE 19 — UNION AI ENGINE HUB */}
          {activeMenu === "ai_engines" && aiEnginesConfig && (
            <AIEnginesHubWorkspace
              aiEnginesConfig={aiEnginesConfig}
              setAiEnginesConfig={setAiEnginesConfig}
              aiHubSubmenu={aiHubSubmenu}
              setAiHubSubmenu={setAiHubSubmenu}
              aiKeyInputs={aiKeyInputs}
              setAiKeyInputs={setAiKeyInputs}
              aiEndpointInputs={aiEndpointInputs}
              setAiEndpointInputs={setAiEndpointInputs}
              aiGenTopic={aiGenTopic}
              setAiGenTopic={setAiGenTopic}
              aiGenPlatform={aiGenPlatform}
              aiGenMode={aiGenMode}
              setAiGenMode={setAiGenMode}
              aiPieceType={aiPieceType}
              setAiPieceType={setAiPieceType}
              aiImgPrompt={aiImgPrompt}
              setAiImgPrompt={setAiImgPrompt}
              aiImgMode={aiImgMode}
              setAiImgMode={setAiImgMode}
              aiVidPrompt={aiVidPrompt}
              setAiVidPrompt={setAiVidPrompt}
              aiVidStage={aiVidStage}
              setAiVidStage={setAiVidStage}
              aiGenLoading={aiGenLoading}
              setAiGenLoading={setAiGenLoading}
              aiGenResult={aiGenResult}
              setAiGenResult={setAiGenResult}
              apiFetch={apiFetch}
              showNotice={showNotice}
            />
          )}
          {((activeMenu === "marketing" && !marketingData) ||
            (activeMenu === "seo" && !seoData) ||
            (activeMenu === "crm" && !crmData) ||
            (activeMenu === "commercial" && !crmData) ||
            (activeMenu === "finance" && !financeData) ||
            (activeMenu === "reports" && !reportsData) ||
            (activeMenu === "cs" && !csData) ||
            (activeMenu === "automations" && !automationsData) ||
            (activeMenu === "settings" && !meData) ||
            (activeMenu === "audit" && !auditData) ||
            (activeMenu === "multibusiness" && !mbDashboard) ||
            (activeMenu === "ai_engines" && !aiEnginesConfig)) && <PortalChunkFallback />}
        </main>
      </div>

      <ModalShell
        open={passwordModalOpen}
        onClose={() => setPasswordModalOpen(false)}
        title="Atualizar Senha & Revogar Sessões"
        subtitle="Acesso seguro sem interrupção do seu trabalho atual"
        icon={<KeyRound className="w-4 h-4 text-[var(--ug-accent-fg)]" aria-hidden="true" />}
        maxWidthClass="max-w-md"
        closeLabel="Fechar modal de alteração de senha"
      >
        <div className="space-y-4">
          {pwdError && (
            <div role="alert" className="p-2.5 rounded-lg bg-red-500/15 border border-red-500/40 text-[var(--ug-danger-fg)] text-xs">
              {pwdError}
            </div>
          )}
          <form onSubmit={handlePasswordRotateSubmit} className="space-y-3 text-xs">
            <div>
              <label htmlFor="ug-modal-cur-pwd" className="block text-[var(--ug-text-secondary)] font-medium mb-1">
                Senha Atual
              </label>
              <input
                id="ug-modal-cur-pwd"
                type="password"
                autoComplete="current-password"
                required
                value={currentPwdInput}
                onChange={(e) => setCurrentPwdInput(e.target.value)}
                className="ug-input"
              />
            </div>
            <div>
              <label htmlFor="ug-modal-new-pwd" className="block text-[var(--ug-text-secondary)] font-medium mb-1">
                Nova Senha Forte (mín. 10 caracteres)
              </label>
              <div className="relative">
                <input
                  id="ug-modal-new-pwd"
                  type={showModalNewPwd ? "text" : "password"}
                  autoComplete="new-password"
                  required
                  value={newPwdInput}
                  onChange={(e) => setNewPwdInput(e.target.value)}
                  className="ug-input pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowModalNewPwd((v) => !v)}
                  aria-label={showModalNewPwd ? "Ocultar nova senha" : "Mostrar nova senha"}
                  className="absolute right-2 top-1/2 -translate-y-1/2 p-1 text-[var(--ug-text-muted)] hover:text-[var(--ug-text-primary)]"
                >
                  {showModalNewPwd ? <EyeOff className="w-3.5 h-3.5" aria-hidden="true" /> : <Eye className="w-3.5 h-3.5" aria-hidden="true" />}
                </button>
              </div>
              {newPwdInput.length > 0 && (
                <div className="mt-1.5 flex items-center gap-2 text-[11px] text-[var(--ug-text-muted)]">
                  <div className="flex-1 h-1 rounded-full bg-[var(--ug-surface-2)] overflow-hidden">
                    <div
                      className={`h-full transition-all ${newPwdInput.length >= 12 && /[A-Z]/.test(newPwdInput) && /\d/.test(newPwdInput) && /[^A-Za-z0-9]/.test(newPwdInput)
                        ? "w-full bg-emerald-500"
                        : newPwdInput.length >= 10
                          ? "w-2/3 bg-sky-500"
                          : "w-1/3 bg-amber-500"
                        }`}
                    />
                  </div>
                  <span>{newPwdInput.length >= 10 ? "Segura" : "Mín. 10 caract."}</span>
                </div>
              )}
            </div>
            <div>
              <label htmlFor="ug-modal-confirm-pwd" className="block text-[var(--ug-text-secondary)] font-medium mb-1">
                Confirmar Nova Senha
              </label>
              <input
                id="ug-modal-confirm-pwd"
                type="password"
                autoComplete="new-password"
                required
                value={confirmPwdInput}
                onChange={(e) => setConfirmPwdInput(e.target.value)}
                className="ug-input"
              />
            </div>
            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setPasswordModalOpen(false)}
                className="min-h-[36px] px-3 py-2 rounded-lg border border-[var(--ug-border)] text-[var(--ug-text-secondary)] hover:bg-[var(--ug-surface-hover)]"
              >
                Cancelar
              </button>
              <button
                type="submit"
                disabled={pwdSaving}
                className="min-h-[36px] px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
              >
                {pwdSaving ? "Salvando..." : "Salvar & Revogar Sessões"}
              </button>
            </div>
          </form>
        </div>
      </ModalShell>

      <ModalShell
        open={Boolean(assistedPackage)}
        onClose={() => setAssistedPackage(null)}
        title={`Pacote de Publicação Assistida (1 Clique) — ${translateEnumLabel(assistedPackage?.channel || "")}`}
        maxWidthClass="max-w-2xl"
        closeLabel="Fechar pacote assistido"
      >
        {assistedPackage && (
          <div className="space-y-4 text-xs">
            <div className="space-y-2">
              <label htmlFor="ug-assisted-copy" className="text-[var(--ug-text-secondary)] font-semibold block">Legenda Formatada com Hashtags:</label>
              <textarea id="ug-assisted-copy" readOnly rows={6} value={assistedPackage.formatted_copy_for_clipboard || ""} className="ug-input font-mono" />
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard.writeText(assistedPackage.formatted_copy_for_clipboard || "");
                  showNotice("Texto copiado para a área de transferência com sucesso!");
                }}
                className="w-full min-h-[38px] py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs"
              >
                Copiar Texto Completo para o Clipboard
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
              {assistedPackage.media_download_url && (
                <a href={assistedPackage.media_download_url} target="_blank" rel="noopener noreferrer" className="min-h-[38px] flex items-center justify-center py-2 px-3 rounded-lg border border-[var(--ug-border)] text-center text-[var(--ug-text-primary)] hover:bg-[var(--ug-surface-hover)] font-medium">
                  Baixar Mídia / Arte PNG
                </a>
              )}
              {assistedPackage.platform_upload_url && (
                <a href={assistedPackage.platform_upload_url} target="_blank" rel="noopener noreferrer" className="min-h-[38px] flex items-center justify-center py-2 px-3 rounded-lg border border-indigo-500/30 text-center text-[var(--ug-accent-fg)] hover:bg-indigo-500/10 font-medium">
                  Abrir Canal para Publicar →
                </a>
              )}
            </div>
            {Array.isArray(assistedPackage.checklist) && assistedPackage.checklist.length > 0 && (
              <ul className="space-y-1 text-xs text-[var(--ug-text-muted)] list-disc pl-4">
                {assistedPackage.checklist.map((c: string, i: number) => <li key={i}>{c}</li>)}
              </ul>
            )}
          </div>
        )}
      </ModalShell>

      {commandOpen && (
        <CommandCenter
          open={commandOpen}
          onClose={() => setCommandOpen(false)}
          onNavigate={(view) => navigateTo(view)}
          crmData={crmData}
          marketingData={marketingData}
          mbDashboard={mbDashboard}
          approvalsData={approvalsData}
          integrationsData={integrationsData}
          contentFactoryItems={contentFactoryItems}
          dailyPlan={ceoDailyPlan}
          systemAlerts={systemAlerts}
        />
      )}

      {helpOpen && (
        <HelpCenterDrawer
          open={helpOpen}
          onClose={() => setHelpOpen(false)}
          currentView={activeMenu}
          initialTab={helpInitialTab}
          onRestoreOnboarding={() => {
            setOnboardingDismissed(false);
            if (typeof window !== "undefined") {
              localStorage.removeItem("ug_onboarding_dismissed");
            }
            navigateTo("ceo");
            setHelpOpen(false);
          }}
          onOpenCommandCenter={() => {
            closeAllOverlays("command");
            setCommandOpen(true);
          }}
        />
      )}

      {releaseDrawerOpen && (
        <ReleaseHistoryDrawer
          open={releaseDrawerOpen}
          onClose={() => setReleaseDrawerOpen(false)}
          versionInfo={versionInfo}
          apiFetch={apiFetch}
          onNavigate={(view) => {
            setReleaseDrawerOpen(false);
            navigateTo(view);
          }}
        />
      )}

      <ToastBanner
        message={toastState.message}
        tone={toastState.tone}
        onClose={() => setToastState({ message: "", tone: "success" })}
      />
    </div>
  );
}
