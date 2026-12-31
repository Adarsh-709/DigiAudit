import { useRef, useState } from "react";
import {
  AlertTriangle,
  Bot,
  Check,
  CheckCircle2,
  Code2,
  Compass,
  Copy,
  Cpu,
  CreditCard,
  Download,
  ExternalLink,
  Eye,
  FileText,
  Globe,
  Instagram,
  Layers,
  Loader2,
  Mail,
  MapPin,
  Mic,
  MicOff,
  Phone,
  Printer,
  Search,
  Share2,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Sparkles,
  TrendingUp,
  Wrench,
} from "lucide-react";

function formatJsonLd(raw) {
  if (!raw) return "{}";
  try {
    const parsed = typeof raw === "string" ? JSON.parse(raw) : raw;
    return JSON.stringify(parsed, null, 2);
  } catch {
    return typeof raw === "string" ? raw : JSON.stringify(raw, null, 2);
  }
}

function generateMarkdownReport(audit) {
  if (!audit) return "";
  const s = audit.scores || {};
  const ux = audit.website_ux_and_booking || {};
  const vis = audit.social_visibility_diagnosis || {};
  const v = audit.visual_inspection || {};
  const scraped = audit.scraped_intelligence || audit.raw_telemetry?.website?.deep_scrape || {};
  const caps = scraped.capabilities || {};
  const perf = scraped.performance_and_mobile || {};
  const nap = audit.nap_consistency || {};
  const sec = audit.security_and_dns || {};
  const rt = audit.runtime_diagnostics || {};
  const gbpS = audit.gbp_structured || {};
  const cmsGuide = audit.cms_fix_guide || {};

  const bullets = (arr, emptyLabel = "- None") =>
    arr && arr.length ? arr.map((x) => `- ${x}`).join("\n") : emptyLabel;

  return [
    `# DigiAudit Digital Presence Report — ${audit.business_name || "Business"}`,
    `Category: ${audit.business_category || "Local Business"}${audit.overall_health_verdict ? ` | Verdict: ${audit.overall_health_verdict}` : ""}`,
    `Audited At: ${audit.audited_at || new Date().toISOString()} (${audit.mode || "live"} mode)`,
    `\n**Scores:** Overall ${s.overall ?? 0}/100 | SEO ${s.seo ?? 0}/100 | AEO ${s.aeo ?? 0}/100 | Conversion ${s.conversion ?? 0}/100 | Social ${s.social ?? 0}/100`,
    `\n> ${audit.summary || ""}\n`,
    `## What Is Working Well\n${bullets(audit.what_is_working_well)}`,
    `\n## Deep Feature & Automation Audit\n${
      (audit.essential_features_audit || [])
        .map(
          (f) =>
            `- **[${f.status} | ${f.relevance}] ${f.feature}** (Tools: ${f.detected_tools || "None"})\n  - Assessment: ${f.assessment}\n  - Recommendation: ${f.recommendation}`
        )
        .join("\n") || "- None"
    }`,
    `\n## Website UX & Booking/Conversion Health`,
    `- **Modernity Verdict:** ${ux.modernity_verdict || "—"}`,
    `- **Booking / Conversion Status:** ${ux.booking_or_conversion_status || "—"}`,
    bullets(ux.findings),
    `\n## Scraped Website Intelligence`,
    `- **Pages Scraped:** ${scraped.pages_scraped_count || 0}`,
    `- **Phones Found:** ${(scraped.phones || []).join(", ") || "None"}`,
    `- **Emails Found:** ${(scraped.emails || []).join(", ") || "None"}`,
    `- **WhatsApp Links:** ${(scraped.whatsapp_links || []).join(", ") || "None"}`,
    `- **Booking Tools Detected:** ${(caps.detected_booking_tools || []).join(", ") || "None"}`,
    `- **Payment Gateways Detected:** ${(caps.detected_payment_gateways || []).join(", ") || "None"}`,
    `- **Automation / Chat / CRM:** ${(caps.detected_automation_and_chat || []).join(", ") || "None"}`,
    `- **Tech Stack / Analytics:** ${[...(caps.detected_tech_stack || []), ...(caps.detected_analytics || [])].join(", ") || "None"}`,
    `- **Load & Mobile UX:** Full load ${perf.full_load_ms ? `${perf.full_load_ms}ms` : "—"} | Mobile overflow: ${perf.mobile_horizontal_overflow ? "Yes" : "No"} | Small tap targets: ${perf.small_tap_targets_count ?? 0}`,
    `- **Dead CTAs / PDF Links:** ${(scraped.dead_ctas || []).length} dead CTAs | ${(scraped.pdf_links || []).length} PDFs`,
    `- **Security & Email Auth:** HTTPS=${sec.https_enforced ? "Yes" : "No"} | HSTS=${sec.hsts_present ? "Yes" : "No"} | SPF=${sec.spf_configured === true ? "Yes" : sec.spf_configured === false ? "Missing" : "—"} | DMARC=${sec.dmarc_configured === true ? "Yes" : sec.dmarc_configured === false ? "Missing" : "—"}`,
    `- **Runtime Browser Errors:** ${(rt.console_errors || []).length} console errors | ${(rt.page_errors || []).length} JS exceptions | ${(rt.failed_requests || []).length} failed requests`,
    `- **Google Business Profile:** ${audit.gbp_blocked_by_verification ? "Skipped (Human verification gate)" : `Rating ${gbpS.star_rating ?? "—"} | Reviews ${gbpS.review_count ?? "—"}`}`,
    `\n## Cross-Channel NAP Consistency\n${bullets(nap.consistency_notes, "- Checked across available channels.")}`,
    `\n## Missing on Website\n${bullets(audit.missing_on_website, "- No critical gaps detected.")}`,
    `\n## Missing on Social & GBP\n${bullets(vis.missing_on_social, "- No critical gaps detected.")}`,
    `\n## Why Social Visibility Is Low\n${bullets(vis.why_visibility_is_low, "- No major visibility blockers detected.")}`,
    `\n## How to Grow Visibility\n${bullets(vis.how_to_grow_visibility)}`,
    `\n## Priority Action Plan\n${
      (audit.action_plan || [])
        .map((a) => `- **[${a.priority} | ${a.channel}] ${a.title}:** ${a.description}`)
        .join("\n") || "- None"
    }`,
    `\n## Technical SEO Findings\n${
      (audit.seo_findings || [])
        .map((f) => `- **[${f.tag} | ${f.metric || ""}] ${f.title}:** ${f.description}`)
        .join("\n") || "- None"
    }`,
    `\n## AEO Findings\n${
      (audit.aeo_findings || [])
        .map((f) => `- **[${f.tag} | ${f.metric || ""}] ${f.title}:** ${f.description}`)
        .join("\n") || "- None"
    }`,
    `\n## Visual UI Findings\n${bullets(v.visual_ui_findings)}`,
    `\n## AI Vision Agent Navigation Log\n${
      (v.ai_navigation_log || [])
        .map(
          (n) =>
            `- [${n.channel || "Web"} | ${n.action || "step"}] \`${n.url}\` (${n.status}): ${n.note}`
        )
        .join("\n") || "- None"
    }`,
    `\n## Auto-Generated Schema.org JSON-LD\n\`\`\`json\n${formatJsonLd(audit.generated_json_ld)}\n\`\`\``,
    `\n## Auto-Generated /llms.txt\n\`\`\`markdown\n${audit.generated_llms_txt || ""}\n\`\`\``,
    `\n## CMS Deployment Guide (${cmsGuide.detected_platform || "Website"})\n${bullets(cmsGuide.steps)}\n`,
  ].join("\n");
}

export default function WorkspacePage({
  audit,
  form,
  setForm,
  useMock,
  setUseMock,
  loading,
  progress,
  error,
  setError,
  onSubmit,
}) {
  const [activeTab, setActiveTab] = useState("business");
  const [copiedField, setCopiedField] = useState("");
  const [listening, setListening] = useState(false);

  const recognitionRef = useRef(null);
  const businessInputRef = useRef(null);

  const scores = audit?.scores || {};
  const ux = audit?.website_ux_and_booking || {};
  const vis = audit?.social_visibility_diagnosis || {};
  const visual = audit?.visual_inspection || {};
  const scraped = audit?.scraped_intelligence || audit?.raw_telemetry?.website?.deep_scrape || null;
  const scrapedCaps = scraped?.capabilities || {};
  const scrapedTrust = scraped?.trust_signals || {};
  const scrapedPerf = scraped?.performance_and_mobile || {};
  const scrapedA11y = scraped?.accessibility || {};
  const secDns = audit?.security_and_dns || null;
  const runtimeDiag = audit?.runtime_diagnostics || null;
  const gbpStruct = audit?.gbp_structured || {};
  const cmsGuide = audit?.cms_fix_guide || null;
  const nap = audit?.nap_consistency || null;

  const kpiCards = [
    { label: "OVERALL SCORE", value: scores.overall ?? 0 },
    { label: "SEO HEALTH", value: scores.seo ?? 0 },
    { label: "AEO READINESS", value: scores.aeo ?? 0 },
    { label: "CONVERSION UX", value: scores.conversion ?? 0 },
    { label: "SOCIAL & GBP", value: scores.social ?? 0 },
  ];

  const handleSpeakToggle = () => {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setError(
        "Web Speech API is not supported in this browser. Please type your description."
      );
      return;
    }
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    setError("");
    const recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        setForm((prev) => ({
          ...prev,
          business_description: prev.business_description
            ? `${prev.business_description.trim()} ${transcript}`
            : transcript,
        }));
      }
    };
    recognition.onerror = () => setListening(false);
    recognition.onend = () => setListening(false);

    recognitionRef.current = recognition;
    setListening(true);
    recognition.start();
  };

  const handleCopy = async (key, text) => {
    try {
      await navigator.clipboard.writeText(text || "");
      setCopiedField(key);
      setTimeout(() => setCopiedField(""), 1800);
    } catch {
      // ignore clipboard denial
    }
  };

  const handleDownloadReport = () => {
    if (!audit) return;
    const md = generateMarkdownReport(audit);
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const slug = (audit.business_name || "digiaudit-report")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-");
    a.href = url;
    a.download = `${slug}-digiaudit.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const fieldInputClass =
    "w-full h-[58px] sm:h-[64px] rounded-2xl border border-black/15 bg-white px-5 text-base sm:text-lg text-[#111315] placeholder:text-neutral-400 transition-colors focus:border-[#111315] focus:outline-none";

  return (
    /* 60% Pure White Canvas | 30% Black & Neutral Stone | 10% Warm Sand Accent (#F3E2CE) */
    <div className="min-h-screen bg-white pb-24 text-[#111315]">
      {/* Open Editorial Audit Input Canvas (No Outer Card, Zero Gradients) */}
      <section className="mx-auto max-w-[1260px] px-4 pt-6 pb-14 sm:px-8 sm:pt-10 sm:pb-20 lg:px-14">
        <div className="max-w-4xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-black/10 bg-[#F3E2CE] px-4 py-2 text-xs sm:text-sm font-medium text-[#111315]">
            <Compass className="h-4 w-4 text-[#111315]" aria-hidden="true" />
            <span>DigiAudit Live Inspector · Chrome + Gemini Vision</span>
          </div>

          <h1 className="mt-6 text-[2.2rem] font-semibold tracking-[-0.03em] leading-[1.08] text-[#111315] sm:text-[3.75rem] lg:text-[4.4rem]">
            Configure Your{" "}
            <span className="font-serif-italic font-normal">Presence Audit</span>
          </h1>
          <p className="mt-4 max-w-2xl text-[15px] leading-relaxed text-[#4A4F57] sm:text-lg">
            Enter each business channel below. DigiAudit inspects your live website UX,
            SEO &amp; AEO readiness, Instagram, Facebook, and Google Business Profile in one
            sequential Chrome run.
          </p>
        </div>

        <form onSubmit={onSubmit} className="mt-10 sm:mt-12 space-y-8">
          <div className="grid grid-cols-1 gap-x-8 gap-y-7 md:grid-cols-2">
            <div>
              <label className="mb-2.5 flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-[0.14em] text-[#4A4F57]">
                <Sparkles className="h-4 w-4 text-[#111315]" aria-hidden="true" />
                <span>
                  Business Name <span className="text-[#111315]">*</span>
                </span>
              </label>
              <input
                ref={businessInputRef}
                type="text"
                required
                placeholder="e.g., XYZ Homestay"
                value={form.business_name}
                onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                className={fieldInputClass}
              />
            </div>

            <div>
              <label className="mb-2.5 flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-[0.14em] text-[#4A4F57]">
                <Globe className="h-4 w-4 text-[#111315]" aria-hidden="true" />
                <span>Website URL</span>
              </label>
              <input
                type="text"
                placeholder="https://yourbusiness.com"
                value={form.website_url}
                onChange={(e) => setForm({ ...form, website_url: e.target.value })}
                className={fieldInputClass}
              />
            </div>

            <div>
              <label className="mb-2.5 flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-[0.14em] text-[#4A4F57]">
                <Instagram className="h-4 w-4 text-[#111315]" aria-hidden="true" />
                <span>Instagram Handle / URL</span>
              </label>
              <input
                type="text"
                placeholder="@brandhandle or instagram.com/brand"
                value={form.instagram_handle}
                onChange={(e) => setForm({ ...form, instagram_handle: e.target.value })}
                className={fieldInputClass}
              />
            </div>

            <div>
              <label className="mb-2.5 flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-[0.14em] text-[#4A4F57]">
                <Share2 className="h-4 w-4 text-[#111315]" aria-hidden="true" />
                <span>Facebook Page URL</span>
              </label>
              <input
                type="text"
                placeholder="https://facebook.com/yourpage"
                value={form.facebook_url}
                onChange={(e) => setForm({ ...form, facebook_url: e.target.value })}
                className={fieldInputClass}
              />
            </div>

            <div className="md:col-span-2">
              <label className="mb-2.5 flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-[0.14em] text-[#4A4F57]">
                <MapPin className="h-4 w-4 text-[#111315]" aria-hidden="true" />
                <span>Google Business Profile URL</span>
              </label>
              <input
                type="text"
                placeholder="https://maps.google.com/?cid=... (optional — searches Google automatically if omitted)"
                value={form.gbp_url}
                onChange={(e) => setForm({ ...form, gbp_url: e.target.value })}
                className={fieldInputClass}
              />
            </div>

            <div className="md:col-span-2">
              <div className="mb-2.5 flex flex-wrap items-center justify-between gap-3">
                <label className="flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-[0.14em] text-[#4A4F57]">
                  <FileText className="h-4 w-4 text-[#111315]" aria-hidden="true" />
                  <span>Business Description</span>
                </label>
                <button
                  type="button"
                  onClick={handleSpeakToggle}
                  className={`inline-flex items-center gap-2 rounded-full border px-5 py-2 text-sm font-semibold transition cursor-pointer ${
                    listening
                      ? "border-[#111315] bg-[#111315] text-white"
                      : "border-black/15 bg-white text-[#111315] hover:bg-[#F5F5F4]"
                  }`}
                >
                  {listening ? (
                    <MicOff className="h-4 w-4" />
                  ) : (
                    <Mic className="h-4 w-4" />
                  )}
                  <span>{listening ? "Listening..." : "Speak"}</span>
                </button>
              </div>
              <textarea
                rows={3}
                placeholder="Briefly describe your products, target audience, and city/service area..."
                value={form.business_description}
                onChange={(e) =>
                  setForm({ ...form, business_description: e.target.value })
                }
                className="w-full rounded-2xl border border-black/15 bg-white px-5 py-4 text-base sm:text-lg text-[#111315] placeholder:text-neutral-400 transition-colors focus:border-[#111315] focus:outline-none"
              />
            </div>
          </div>

          {error && (
            <div className="rounded-2xl border border-[#111315] bg-[#F5F5F4] px-5 py-3.5 text-sm font-medium text-[#111315]">
              {error}
            </div>
          )}

          {/* Toggles + Primary Obsidian CTA */}
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6 pt-2">
            <div className="flex flex-col sm:flex-row sm:items-center gap-4 sm:gap-7">
              <label className="inline-flex items-center gap-2.5 text-sm sm:text-base font-medium text-[#111315] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={form.show_browser}
                  onChange={(e) =>
                    setForm({ ...form, show_browser: e.target.checked })
                  }
                  className="h-4.5 w-4.5 rounded border-black/30 accent-[#111315]"
                />
                <span>Watch Real-Time Auditing (Show Live Browser)</span>
              </label>

              <label className="inline-flex items-center gap-2.5 text-sm sm:text-base text-[#4A4F57] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={useMock}
                  onChange={(e) => setUseMock(e.target.checked)}
                  className="h-4.5 w-4.5 rounded border-black/30 accent-[#111315]"
                />
                <span>Use cached mock audit (`?mock=true`)</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex w-full sm:w-auto h-[56px] sm:h-[72px] items-center justify-center gap-3 rounded-full bg-[#111315] px-10 sm:px-12 text-[17px] sm:text-[21px] font-medium text-white transition-colors hover:bg-[#22262b] disabled:opacity-60 cursor-pointer"
            >
              {loading ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" />
                  <span>Auditing Presence...</span>
                </>
              ) : (
                <>
                  <Sparkles className="h-5 w-5" />
                  <span>See Auditing</span>
                </>
              )}
            </button>
          </div>

          {loading && (
            <div className="rounded-3xl bg-[#111315] text-white p-6 space-y-3">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 text-sm font-semibold">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#F3E2CE] animate-pulse" />
                  <span className="text-[#F3E2CE]">{progress?.stage || "Running"}:</span>
                  <span className="text-white">
                    {progress?.message || "Executing live digital presence audit..."}
                  </span>
                </div>
                <Loader2 className="h-5 w-5 animate-spin text-white/70 shrink-0" />
              </div>

              {progress?.steps && progress.steps.length > 0 && (
                <div className="max-h-36 overflow-y-auto space-y-1.5 border-t border-white/15 pt-3">
                  {progress.steps.slice(-6).map((st, idx) => (
                    <div
                      key={idx}
                      className="text-xs font-mono text-white/80 flex items-center gap-2"
                    >
                      <span className="text-white/45">[{st.ts}]</span>
                      <span className="text-[#F3E2CE]">{st.stage}</span>
                      <span className="truncate">{st.message}</span>
                    </div>
                  ))}
                </div>
              )}

              <p className="text-xs text-white/60">
                If Instagram prompts for login, CAPTCHA, or OTP in the opened Chrome window,
                complete it there—auditing will resume automatically once you reach the home
                feed.
              </p>
            </div>
          )}
        </form>
      </section>

      {/* Results Section (60% White, 30% Black/Stone, 10% Warm Sand Accent) */}
      {audit && (
        <section className="border-t border-black/10 bg-white px-4 py-14 sm:px-8 sm:py-20 lg:px-14">
          <div className="mx-auto max-w-[1260px]">
            {/* Top Result Header */}
            <div className="flex flex-wrap items-center justify-between gap-5 pb-8">
              <div>
                <div className="flex flex-wrap items-center gap-3">
                  <h2 className="font-[family-name:var(--font-display)] text-3xl font-bold tracking-tight text-[#111315] sm:text-4xl lg:text-5xl">
                    {audit.business_name}
                  </h2>
                  {audit.business_category && (
                    <span className="rounded-full bg-[#F3E2CE] px-4 py-1.5 text-xs sm:text-sm font-semibold text-[#111315]">
                      {audit.business_category}
                    </span>
                  )}
                  {audit.overall_health_verdict && (
                    <span className="rounded-full bg-[#111315] px-4 py-1.5 text-xs sm:text-sm font-semibold text-white">
                      {audit.overall_health_verdict}
                    </span>
                  )}
                  {audit.mode && (
                    <span className="rounded-full border border-black/15 bg-white px-3 py-1 font-mono text-xs font-semibold uppercase text-[#111315]">
                      {audit.mode}
                    </span>
                  )}
                </div>
                <p className="mt-3 max-w-3xl text-sm sm:text-base leading-relaxed text-[#4A4F57]">
                  {audit.summary}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3 print:hidden">
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex h-[52px] items-center gap-2.5 rounded-full border border-black/15 bg-[#F5F5F4] px-6 text-sm sm:text-base font-semibold text-[#111315] transition hover:bg-[#F3E2CE] cursor-pointer"
                >
                  <Printer className="h-4.5 w-4.5" />
                  <span>Print / Save PDF</span>
                </button>
                <button
                  type="button"
                  onClick={handleDownloadReport}
                  className="inline-flex h-[52px] items-center gap-2.5 rounded-full border border-black/15 bg-white px-6 text-sm sm:text-base font-semibold text-[#111315] transition hover:bg-[#F5F5F4] cursor-pointer"
                >
                  <Download className="h-4.5 w-4.5" />
                  <span>Download Report (.md)</span>
                </button>
              </div>
            </div>

            {/* 5 KPI Cards Row */}
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
              {kpiCards.map((kpi) => (
                <div
                  key={kpi.label}
                  className="rounded-3xl border border-black/10 bg-[#F5F5F4] p-5 sm:p-6"
                >
                  <p className="font-mono text-[11px] font-semibold tracking-[0.14em] text-[#4A4F57]">
                    {kpi.label}
                  </p>
                  <div className="mt-2.5 flex items-baseline gap-1">
                    <span className="tabular-mono text-3xl sm:text-4xl font-bold tracking-tight text-[#111315]">
                      {kpi.value}
                    </span>
                    <span className="tabular-mono text-xs sm:text-sm text-[#4A4F57]">
                      /100
                    </span>
                  </div>
                  <div className="mt-4 h-1.5 w-full overflow-hidden rounded-full bg-black/10">
                    <div
                      className="h-full rounded-full bg-[#111315]"
                      style={{ width: `${Math.min(100, Math.max(0, kpi.value))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>

            {/* Tab Bar */}
            <div className="mt-10 flex flex-wrap gap-3 border-b border-black/10 pb-4">
              {[
                { id: "business", label: "Business & Conversion Audit", icon: Layers },
                { id: "technical", label: "Technical SEO, AEO & Code Fixes", icon: Wrench },
                { id: "evidence", label: "Live Visual Evidence & Agent Log", icon: Eye },
              ].map((tab) => {
                const Icon = tab.icon;
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    className={`inline-flex items-center gap-2 rounded-full px-6 py-3 text-sm sm:text-base font-semibold transition cursor-pointer ${
                      isActive
                        ? "bg-[#111315] text-white"
                        : "bg-white text-[#4A4F57] border border-black/12 hover:text-[#111315] hover:bg-[#F5F5F4]"
                    }`}
                  >
                    <Icon className="h-4.5 w-4.5" />
                    <span>{tab.label}</span>
                  </button>
                );
              })}
            </div>

            {/* Tab Content */}
            <div className="mt-8 space-y-7">
              {/* TAB 1: Business & Conversion Audit */}
              {activeTab === "business" && (
                <>
                  {(audit.what_is_working_well || []).length > 0 && (
                    <div className="rounded-3xl border border-black/10 bg-[#F3E2CE] p-6 sm:p-8">
                      <div className="flex items-center gap-2.5 mb-5">
                        <ShieldCheck className="h-5 w-5 text-[#111315]" />
                        <h3 className="text-xl font-bold text-[#111315]">
                          Verified Strengths (What&apos;s Already Working Well)
                        </h3>
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                        {audit.what_is_working_well.map((item, idx) => (
                          <div
                            key={idx}
                            className="flex items-start gap-3 rounded-2xl border border-black/10 bg-white px-4 py-3.5 text-sm text-[#111315] leading-relaxed"
                          >
                            <CheckCircle2 className="h-4.5 w-4.5 text-[#111315] shrink-0 mt-0.5" />
                            <span>{item}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {(audit.essential_features_audit || []).length > 0 && (
                    <div className="rounded-3xl border border-black/10 bg-white p-6 sm:p-8">
                      <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
                        <div className="flex items-center gap-2.5">
                          <Cpu className="h-5 w-5 text-[#111315]" />
                          <h3 className="text-xl sm:text-2xl font-bold text-[#111315]">
                            Essential Business Systems &amp; Automation Audit
                          </h3>
                        </div>
                        <span className="font-mono text-xs uppercase tracking-wider text-[#4A4F57]">
                          Booking · Payments · Automation · Trust
                        </span>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        {audit.essential_features_audit.map((feat, idx) => {
                          const isGood =
                            (feat.status || "").toLowerCase().includes("modern") ||
                            (feat.status || "").toLowerCase().includes("not needed");
                          return (
                            <div
                              key={idx}
                              className="rounded-2xl border border-black/10 bg-[#F5F5F4] p-5 flex flex-col justify-between gap-3"
                            >
                              <div>
                                <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
                                  <span
                                    className={`rounded-full px-3 py-0.5 text-xs font-bold ${
                                      isGood
                                        ? "bg-[#F3E2CE] text-[#111315]"
                                        : "bg-[#111315] text-white"
                                    }`}
                                  >
                                    {feat.status}
                                  </span>
                                  <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#4A4F57]">
                                    {feat.relevance} Priority
                                  </span>
                                </div>
                                <h4 className="text-base font-bold text-[#111315]">
                                  {feat.feature}
                                </h4>
                                {feat.detected_tools && (
                                  <p className="mt-1 font-mono text-xs text-[#4A4F57]">
                                    Detected: {feat.detected_tools}
                                  </p>
                                )}
                                <p className="mt-2.5 text-sm text-[#111315] leading-relaxed">
                                  {feat.assessment}
                                </p>
                              </div>
                              {feat.recommendation && (
                                <div className="rounded-xl border border-black/10 bg-white px-3.5 py-2.5 text-xs sm:text-sm text-[#4A4F57]">
                                  <span className="font-semibold text-[#111315]">Action: </span>
                                  {feat.recommendation}
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  <div className="rounded-3xl border border-black/10 bg-[#F5F5F4] p-6 sm:p-8">
                    <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
                      <div className="flex items-center gap-3">
                        <Globe className="h-6 w-6 text-[#111315]" />
                        <h3 className="text-xl sm:text-2xl font-bold text-[#111315]">
                          Website UX &amp; Booking / Conversion Health
                        </h3>
                      </div>
                      <span className="rounded-full bg-[#111315] px-4 py-1.5 text-xs sm:text-sm font-bold text-white">
                        Conversion Flow: {ux.booking_or_conversion_status || "Pending"}
                      </span>
                    </div>

                    <p className="rounded-2xl border border-black/10 bg-white px-5 py-4 text-sm sm:text-base text-[#111315] mb-5">
                      <span className="font-semibold">Design &amp; UX Verdict: </span>
                      {ux.modernity_verdict || "—"}
                    </p>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      {(ux.findings || []).map((item, idx) => (
                        <div
                          key={idx}
                          className="flex items-start gap-3 rounded-2xl border border-black/10 bg-white p-4 text-sm text-[#111315] leading-relaxed"
                        >
                          <CheckCircle2 className="h-4.5 w-4.5 text-[#111315] shrink-0 mt-0.5" />
                          <span>{item}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {scraped && (
                    <div className="rounded-3xl border border-black/10 bg-white p-6 sm:p-8">
                      <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
                        <div className="flex items-center gap-2.5">
                          <CreditCard className="h-5 w-5 text-[#111315]" />
                          <h3 className="text-xl font-bold text-[#111315]">
                            Deep Website Scraper Findings (Contacts, Links &amp; Stack)
                          </h3>
                        </div>
                        <span className="rounded-full bg-[#F5F5F4] border border-black/10 px-3.5 py-1 font-mono text-xs font-semibold text-[#111315]">
                          {scraped.pages_scraped_count || 0} Pages Scraped ·{" "}
                          {(scraped.forms_summary || []).length} Forms
                        </span>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                        <div className="rounded-2xl border border-black/10 bg-[#F5F5F4] p-4 space-y-2">
                          <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-[#4A4F57]">
                            <Phone className="h-3.5 w-3.5 text-[#111315]" />
                            <span>Extracted Phones &amp; WhatsApp</span>
                          </div>
                          <p className="text-sm text-[#111315] break-words">
                            {(scraped.phones || []).length
                              ? scraped.phones.join(" · ")
                              : "No phone numbers detected across scraped pages"}
                          </p>
                          {(scraped.whatsapp_links || []).length > 0 && (
                            <p className="text-xs font-mono text-[#4A4F57] break-all">
                              WhatsApp: {scraped.whatsapp_links.join(", ")}
                            </p>
                          )}
                        </div>

                        <div className="rounded-2xl border border-black/10 bg-[#F5F5F4] p-4 space-y-2">
                          <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-[#4A4F57]">
                            <Mail className="h-3.5 w-3.5 text-[#111315]" />
                            <span>Emails &amp; Physical Address</span>
                          </div>
                          <p className="text-sm text-[#111315] break-all">
                            {(scraped.emails || []).length
                              ? scraped.emails.join(" · ")
                              : "No public email detected"}
                          </p>
                          {(scraped.addresses || []).length > 0 && (
                            <p className="text-xs text-[#4A4F57]">
                              {scraped.addresses[0]}
                            </p>
                          )}
                        </div>

                        <div className="rounded-2xl border border-black/10 bg-[#F5F5F4] p-4 space-y-2">
                          <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-[#4A4F57]">
                            <Cpu className="h-3.5 w-3.5 text-[#111315]" />
                            <span>Booking &amp; Payment Stack</span>
                          </div>
                          <p className="text-xs sm:text-sm text-[#111315]">
                            <span className="font-semibold">Booking: </span>
                            {(scrapedCaps.detected_booking_tools || []).join(", ") ||
                              (scrapedCaps.has_interactive_booking_form
                                ? "On-site booking form"
                                : "None detected")}
                          </p>
                          <p className="text-xs sm:text-sm text-[#111315]">
                            <span className="font-semibold">Payments: </span>
                            {(scrapedCaps.detected_payment_gateways || []).join(", ") ||
                              (scrapedCaps.has_payment_form
                                ? "Payment form detected"
                                : "None detected")}
                          </p>
                          {(scrapedCaps.detected_ota_links || []).length > 0 && (
                            <p className="text-xs text-[#4A4F57]">
                              3rd-Party OTAs: {scrapedCaps.detected_ota_links.join(", ")}
                            </p>
                          )}
                        </div>
                      </div>

                      <div className="mt-4 flex flex-wrap gap-2">
                        {[
                          ...(scrapedCaps.detected_tech_stack || []),
                          ...(scrapedCaps.detected_automation_and_chat || []),
                          ...(scrapedCaps.detected_analytics || []),
                          scrapedTrust.uses_https ? "HTTPS SSL" : null,
                          scrapedTrust.has_sitemap_xml ? "sitemap.xml" : null,
                          scrapedTrust.has_open_graph ? "OpenGraph Tags" : null,
                          scrapedTrust.has_pricing_or_tariffs ? "Pricing Published" : null,
                          scrapedTrust.has_privacy_or_terms ? "Privacy / Terms" : null,
                          scrapedTrust.has_faq_section ? "FAQ" : null,
                          scrapedPerf.full_load_ms ? `Load ${scrapedPerf.full_load_ms}ms` : null,
                          scrapedPerf.mobile_inner_width
                            ? scrapedPerf.mobile_horizontal_overflow
                              ? "Mobile Overflow Issue"
                              : `Mobile ${scrapedPerf.mobile_inner_width}px OK`
                            : null,
                        ]
                          .filter(Boolean)
                          .map((badge, idx) => (
                            <span
                              key={idx}
                              className="rounded-full border border-black/10 bg-[#F5F5F4] px-3 py-1 font-mono text-xs text-[#111315]"
                            >
                              {badge}
                            </span>
                          ))}
                        {(scraped.broken_internal_links || []).length > 0 && (
                          <span className="rounded-full bg-[#111315] px-3 py-1 font-mono text-xs text-white">
                            {scraped.broken_internal_links.length} Broken Internal Link(s)
                          </span>
                        )}
                        {(scraped.dead_ctas || []).length > 0 && (
                          <span className="rounded-full bg-[#111315] px-3 py-1 font-mono text-xs text-white">
                            {scraped.dead_ctas.length} Dead CTA Button(s)
                          </span>
                        )}
                        {(scraped.pdf_links || []).length > 0 && (
                          <span className="rounded-full border border-black/15 bg-[#F3E2CE] px-3 py-1 font-mono text-xs text-[#111315]">
                            {scraped.pdf_links.length} PDF Link(s)
                          </span>
                        )}
                      </div>

                      {nap && (nap.consistency_notes || []).length > 0 && (
                        <div className="mt-4 rounded-2xl border border-black/10 bg-[#F5F5F4] p-4">
                          <div className="font-mono text-xs font-bold uppercase tracking-wider text-[#4A4F57] mb-2">
                            Cross-Channel NAP &amp; Link Consistency
                          </div>
                          <ul className="space-y-1 text-xs sm:text-sm text-[#111315]">
                            {nap.consistency_notes.map((note, idx) => (
                              <li key={idx}>• {note}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {(secDns || runtimeDiag || audit.gbp_blocked_by_verification || gbpStruct.star_rating) && (
                        <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
                          <div className="rounded-2xl border border-black/10 bg-[#F5F5F4] p-4 space-y-2">
                            <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-[#4A4F57]">
                              <ShieldAlert className="h-3.5 w-3.5 text-[#111315]" />
                              <span>Runtime Errors, Security &amp; Email Auth</span>
                            </div>
                            <div className="flex flex-wrap gap-1.5">
                              <span className="rounded-full bg-white border border-black/10 px-2.5 py-0.5 font-mono text-[11px] text-[#111315]">
                                Console/JS Errors: {((runtimeDiag?.console_errors || []).length + (runtimeDiag?.page_errors || []).length)}
                              </span>
                              <span className="rounded-full bg-white border border-black/10 px-2.5 py-0.5 font-mono text-[11px] text-[#111315]">
                                Failed Requests: {(runtimeDiag?.failed_requests || []).length}
                              </span>
                              {secDns?.spf_configured !== null && secDns?.spf_configured !== undefined && (
                                <span
                                  className={`rounded-full px-2.5 py-0.5 font-mono text-[11px] font-semibold ${
                                    secDns.spf_configured
                                      ? "bg-[#F3E2CE] text-[#111315]"
                                      : "bg-[#111315] text-white"
                                  }`}
                                >
                                  SPF {secDns.spf_configured ? "OK" : "Missing"}
                                </span>
                              )}
                              {secDns?.dmarc_configured !== null && secDns?.dmarc_configured !== undefined && (
                                <span
                                  className={`rounded-full px-2.5 py-0.5 font-mono text-[11px] font-semibold ${
                                    secDns.dmarc_configured
                                      ? "bg-[#F3E2CE] text-[#111315]"
                                      : "bg-[#111315] text-white"
                                  }`}
                                >
                                  DMARC {secDns.dmarc_configured ? "OK" : "Missing"}
                                </span>
                              )}
                              {secDns?.hsts_present && (
                                <span className="rounded-full bg-white border border-black/10 px-2.5 py-0.5 font-mono text-[11px] text-[#111315]">
                                  HSTS
                                </span>
                              )}
                              {(scrapedA11y.mixed_content_count || 0) > 0 && (
                                <span className="rounded-full bg-[#111315] px-2.5 py-0.5 font-mono text-[11px] text-white">
                                  {scrapedA11y.mixed_content_count} Mixed Content
                                </span>
                              )}
                            </div>
                            {secDns?.email_deliverability_note && (
                              <p className="text-xs text-[#4A4F57]">{secDns.email_deliverability_note}</p>
                            )}
                          </div>

                          <div className="rounded-2xl border border-black/10 bg-[#F5F5F4] p-4 space-y-2">
                            <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-[#4A4F57]">
                              <MapPin className="h-3.5 w-3.5 text-[#111315]" />
                              <span>Google Business &amp; CTA Flow Check</span>
                            </div>
                            {audit.gbp_blocked_by_verification ? (
                              <p className="text-xs sm:text-sm text-[#111315]">
                                Google Search triggered human verification (&ldquo;unusual traffic&rdquo;); GBP was skipped cleanly. Tip: paste a direct Google Maps GBP URL to avoid search rate limits.
                              </p>
                            ) : (
                              <p className="text-xs sm:text-sm text-[#111315]">
                                <span className="font-semibold">GBP Rating: </span>
                                {gbpStruct.star_rating ? `${gbpStruct.star_rating}★` : "—"} ·{" "}
                                <span className="font-semibold">Reviews: </span>
                                {gbpStruct.review_count ?? "—"}
                                {gbpStruct.hours_detected ? ` · ${gbpStruct.hours_detected}` : ""}
                              </p>
                            )}
                            {(runtimeDiag?.cta_tests || []).length > 0 && (
                              <p className="text-xs text-[#4A4F57]">
                                CTA Tests:{" "}
                                {runtimeDiag.cta_tests
                                  .map((t) => `${t.target} (${t.outcome})`)
                                  .join(" · ")}
                              </p>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* 10% Accent Card (#F3E2CE Warm Sand) */}
                    <div className="rounded-3xl border border-black/10 bg-[#F3E2CE] p-6 sm:p-8">
                      <div className="flex items-center gap-2.5 mb-5">
                        <AlertTriangle className="h-5 w-5 text-[#111315]" />
                        <h3 className="text-xl font-bold text-[#111315]">
                          Missing on Website
                        </h3>
                      </div>
                      {(audit.missing_on_website || []).length > 0 ? (
                        <ul className="space-y-3">
                          {audit.missing_on_website.map((item, idx) => (
                            <li
                              key={idx}
                              className="rounded-2xl border border-black/10 bg-white px-4 py-3 text-sm text-[#111315]"
                            >
                              {item}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <div className="rounded-2xl border border-black/10 bg-white px-4 py-3.5 text-sm text-[#111315]">
                          No material website gaps detected — core details and systems are in place.
                        </div>
                      )}
                    </div>

                    <div className="rounded-3xl border border-black/10 bg-[#F5F5F4] p-6 sm:p-8">
                      <div className="flex items-center gap-2.5 mb-5">
                        <Share2 className="h-5 w-5 text-[#111315]" />
                        <h3 className="text-xl font-bold text-[#111315]">
                          Missing on Social &amp; GBP
                        </h3>
                      </div>
                      {(vis.missing_on_social || []).length > 0 ? (
                        <ul className="space-y-3">
                          {vis.missing_on_social.map((item, idx) => (
                            <li
                              key={idx}
                              className="rounded-2xl border border-black/10 bg-white px-4 py-3 text-sm text-[#111315]"
                            >
                              {item}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <div className="rounded-2xl border border-black/10 bg-white px-4 py-3.5 text-sm text-[#111315]">
                          Social &amp; Google Business Profile essentials look well covered.
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div className="rounded-3xl border border-black/10 bg-white p-6 sm:p-8">
                      <div className="flex items-center gap-2.5 mb-5">
                        <Search className="h-5 w-5 text-[#111315]" />
                        <h3 className="text-xl font-bold text-[#111315]">
                          Why Visibility Is Low
                        </h3>
                      </div>
                      {(vis.why_visibility_is_low || []).length > 0 ? (
                        <ul className="space-y-3">
                          {vis.why_visibility_is_low.map((item, idx) => (
                            <li
                              key={idx}
                              className="rounded-2xl border border-black/10 bg-[#F5F5F4] px-4 py-3 text-sm text-[#4A4F57] leading-relaxed"
                            >
                              {item}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <div className="rounded-2xl border border-black/10 bg-[#F5F5F4] px-4 py-3.5 text-sm text-[#111315]">
                          No major organic or social visibility bottlenecks detected.
                        </div>
                      )}
                    </div>

                    <div className="rounded-3xl bg-[#111315] p-6 sm:p-8 text-white">
                      <div className="flex items-center gap-2.5 mb-5">
                        <TrendingUp className="h-5 w-5 text-[#F3E2CE]" />
                        <h3 className="text-xl font-bold text-white">
                          How to Increase Visibility
                        </h3>
                      </div>
                      {(vis.how_to_grow_visibility || []).length > 0 ? (
                        <ul className="space-y-3">
                          {vis.how_to_grow_visibility.map((item, idx) => (
                            <li
                              key={idx}
                              className="rounded-2xl border border-white/15 bg-white/5 px-4 py-3 text-sm text-white/90 leading-relaxed"
                            >
                              {item}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <div className="rounded-2xl border border-white/15 bg-white/5 px-4 py-3.5 text-sm text-white/85">
                          Current visibility strategy is performing solidly; continue consistent content and review velocity.
                        </div>
                      )}
                    </div>
                  </div>

                  {(audit.action_plan || []).length > 0 && (
                    <div className="rounded-3xl border border-black/10 bg-[#F5F5F4] p-6 sm:p-8">
                      <h3 className="text-xl font-bold text-[#111315] mb-5">
                        Priority Action Plan
                      </h3>
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                        {audit.action_plan.map((act, idx) => (
                          <div
                            key={idx}
                            className="rounded-2xl border border-black/10 bg-white p-5"
                          >
                            <div className="flex items-center justify-between gap-2 mb-2.5">
                              <span
                                className={`rounded-full px-3 py-0.5 text-xs font-bold ${
                                  act.priority === "Critical"
                                    ? "bg-[#111315] text-white"
                                    : "bg-[#F3E2CE] text-[#111315]"
                                }`}
                              >
                                {act.priority}
                              </span>
                              <span className="font-mono text-xs font-semibold text-[#4A4F57]">
                                {act.channel}
                              </span>
                            </div>
                            <h4 className="text-base font-bold text-[#111315]">{act.title}</h4>
                            <p className="mt-1.5 text-sm text-[#4A4F57] leading-relaxed">
                              {act.description}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}

              {/* TAB 2: Technical SEO, AEO & Code Fixes */}
              {activeTab === "technical" && (
                <>
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div className="rounded-3xl border border-black/10 bg-[#F5F5F4] p-6 sm:p-8">
                      <div className="flex items-center gap-2.5 mb-5">
                        <Search className="h-5 w-5 text-[#111315]" />
                        <h3 className="text-xl font-bold text-[#111315]">
                          Technical SEO Telemetry
                        </h3>
                      </div>
                      <div className="space-y-3">
                        {(audit.seo_findings || []).map((item, idx) => (
                          <div
                            key={idx}
                            className="rounded-2xl border border-black/10 bg-white p-4"
                          >
                            <div className="flex items-center justify-between gap-2 mb-1.5">
                              <span
                                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                                  item.tag === "Pass"
                                    ? "bg-[#F3E2CE] text-[#111315]"
                                    : "bg-[#111315] text-white"
                                }`}
                              >
                                {item.tag}
                              </span>
                              <span className="tabular-mono text-xs text-[#4A4F57]">
                                {item.metric}
                              </span>
                            </div>
                            <h4 className="text-base font-semibold text-[#111315]">
                              {item.title}
                            </h4>
                            <p className="mt-1 text-sm text-[#4A4F57]">
                              {item.description}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="rounded-3xl border border-black/10 bg-[#F5F5F4] p-6 sm:p-8">
                      <div className="flex items-center gap-2.5 mb-5">
                        <Bot className="h-5 w-5 text-[#111315]" />
                        <h3 className="text-xl font-bold text-[#111315]">
                          AEO (AI Answer Engines) Readiness
                        </h3>
                      </div>
                      <div className="space-y-3">
                        {(audit.aeo_findings || []).map((item, idx) => (
                          <div
                            key={idx}
                            className="rounded-2xl border border-black/10 bg-white p-4"
                          >
                            <div className="flex items-center justify-between gap-2 mb-1.5">
                              <span
                                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                                  item.tag === "Ready"
                                    ? "bg-[#F3E2CE] text-[#111315]"
                                    : "bg-[#111315] text-white"
                                }`}
                              >
                                {item.tag}
                              </span>
                              <span className="tabular-mono text-xs text-[#4A4F57]">
                                {item.metric}
                              </span>
                            </div>
                            <h4 className="text-base font-semibold text-[#111315]">
                              {item.title}
                            </h4>
                            <p className="mt-1 text-sm text-[#4A4F57]">
                              {item.description}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  <div className="rounded-3xl border border-black/10 bg-[#F5F5F4] p-6 sm:p-8">
                    <div className="flex items-center gap-2.5 mb-5">
                      <Code2 className="h-5 w-5 text-[#111315]" />
                      <h3 className="text-xl font-bold text-[#111315]">
                        Auto-Generated AEO Code Fixes
                      </h3>
                    </div>

                    {cmsGuide && (cmsGuide.steps || []).length > 0 && (
                      <div className="mb-5 rounded-2xl border border-black/10 bg-[#F3E2CE] p-5">
                        <p className="font-mono text-xs font-bold uppercase tracking-wider text-[#111315] mb-2">
                          How to Deploy on {cmsGuide.detected_platform || "Your Website"}
                        </p>
                        <ul className="space-y-1.5 text-sm text-[#111315]">
                          {cmsGuide.steps.map((step, idx) => (
                            <li key={idx}>
                              {idx + 1}. {step}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                      <div className="rounded-2xl border border-black/10 bg-white overflow-hidden flex flex-col">
                        <div className="px-4 py-3 bg-[#F5F5F4] border-b border-black/10 flex items-center justify-between">
                          <span className="text-sm font-semibold text-[#111315] flex items-center gap-2">
                            <Code2 className="w-4 h-4 text-[#111315]" />
                            Schema.org JSON-LD
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              handleCopy("jsonld", formatJsonLd(audit.generated_json_ld))
                            }
                            className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-black/15 text-xs font-semibold text-[#111315] hover:bg-[#F3E2CE] cursor-pointer"
                          >
                            {copiedField === "jsonld" ? (
                              <>
                                <Check className="w-3.5 h-3.5" /> Copied
                              </>
                            ) : (
                              <>
                                <Copy className="w-3.5 h-3.5" /> Copy
                              </>
                            )}
                          </button>
                        </div>
                        <pre className="p-4 text-xs sm:text-sm font-mono text-[#111315] overflow-x-auto max-h-80 whitespace-pre-wrap break-words">
                          {formatJsonLd(audit.generated_json_ld)}
                        </pre>
                      </div>

                      <div className="rounded-2xl border border-black/10 bg-white overflow-hidden flex flex-col">
                        <div className="px-4 py-3 bg-[#F5F5F4] border-b border-black/10 flex items-center justify-between">
                          <span className="text-sm font-semibold text-[#111315] flex items-center gap-2">
                            <FileText className="w-4 h-4 text-[#111315]" />
                            /llms.txt Manifest
                          </span>
                          <button
                            type="button"
                            onClick={() => handleCopy("llms", audit.generated_llms_txt)}
                            className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-black/15 text-xs font-semibold text-[#111315] hover:bg-[#F3E2CE] cursor-pointer"
                          >
                            {copiedField === "llms" ? (
                              <>
                                <Check className="w-3.5 h-3.5" /> Copied
                              </>
                            ) : (
                              <>
                                <Copy className="w-3.5 h-3.5" /> Copy
                              </>
                            )}
                          </button>
                        </div>
                        <pre className="p-4 text-xs sm:text-sm font-mono text-[#111315] overflow-x-auto max-h-80 whitespace-pre-wrap">
                          {audit.generated_llms_txt || ""}
                        </pre>
                      </div>
                    </div>
                  </div>
                </>
              )}

              {/* TAB 3: Live Visual Evidence & Agent Log */}
              {activeTab === "evidence" && (
                <div className="rounded-3xl border border-black/10 bg-[#F5F5F4] p-6 sm:p-8">
                  <div className="flex items-center gap-2.5 mb-5">
                    <Eye className="h-5 w-5 text-[#111315]" />
                    <h3 className="text-xl font-bold text-[#111315]">
                      Live Visual Evidence &amp; Agent Log
                    </h3>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
                    <div className="rounded-2xl border border-black/10 bg-white overflow-hidden">
                      <div className="px-4 py-2.5 border-b border-black/10 bg-[#F5F5F4] flex items-center gap-2 text-xs sm:text-sm font-semibold text-[#111315]">
                        <Globe className="w-4 h-4 text-[#111315]" />
                        Website Desktop
                      </div>
                      {visual.website_screenshot_b64 ? (
                        <img
                          src={`data:image/jpeg;base64,${visual.website_screenshot_b64}`}
                          alt="Website live capture"
                          className="w-full h-56 object-cover object-top"
                        />
                      ) : (
                        <div className="h-56 flex flex-col items-center justify-center text-xs sm:text-sm text-[#4A4F57] px-6 text-center">
                          <Globe className="w-8 h-8 mb-2 text-neutral-400" />
                          No website screenshot captured.
                        </div>
                      )}
                    </div>

                    <div className="rounded-2xl border border-black/10 bg-white overflow-hidden">
                      <div className="px-4 py-2.5 border-b border-black/10 bg-[#F5F5F4] flex items-center gap-2 text-xs sm:text-sm font-semibold text-[#111315]">
                        <Smartphone className="w-4 h-4 text-[#111315]" />
                        Mobile (390×844)
                      </div>
                      {visual.mobile_screenshot_b64 ? (
                        <img
                          src={`data:image/jpeg;base64,${visual.mobile_screenshot_b64}`}
                          alt="Website mobile capture"
                          className="w-full h-56 object-cover object-top"
                        />
                      ) : (
                        <div className="h-56 flex flex-col items-center justify-center text-xs sm:text-sm text-[#4A4F57] px-6 text-center">
                          <Smartphone className="w-8 h-8 mb-2 text-neutral-400" />
                          No mobile screenshot captured.
                        </div>
                      )}
                    </div>

                    <div className="rounded-2xl border border-black/10 bg-white overflow-hidden">
                      <div className="px-4 py-2.5 border-b border-black/10 bg-[#F5F5F4] flex items-center gap-2 text-xs sm:text-sm font-semibold text-[#111315]">
                        <Share2 className="w-4 h-4 text-[#111315]" />
                        Instagram Profile
                      </div>
                      {visual.instagram_screenshot_b64 ? (
                        <img
                          src={`data:image/jpeg;base64,${visual.instagram_screenshot_b64}`}
                          alt="Instagram profile capture"
                          className="w-full h-56 object-cover object-top"
                        />
                      ) : (
                        <div className="h-56 flex flex-col items-center justify-center text-xs sm:text-sm text-[#4A4F57] px-6 text-center">
                          <Share2 className="w-8 h-8 mb-2 text-neutral-400" />
                          No Instagram screenshot captured.
                        </div>
                      )}
                    </div>

                    <div className="rounded-2xl border border-black/10 bg-white overflow-hidden">
                      <div className="px-4 py-2.5 border-b border-black/10 bg-[#F5F5F4] flex items-center gap-2 text-xs sm:text-sm font-semibold text-[#111315]">
                        <Search className="w-4 h-4 text-[#111315]" />
                        Google Business Profile
                      </div>
                      {visual.gbp_screenshot_b64 ? (
                        <img
                          src={`data:image/jpeg;base64,${visual.gbp_screenshot_b64}`}
                          alt="Google Business Profile capture"
                          className="w-full h-56 object-cover object-top"
                        />
                      ) : (
                        <div className="h-56 flex flex-col items-center justify-center text-xs sm:text-sm text-[#4A4F57] px-6 text-center">
                          <Search className="w-8 h-8 mb-2 text-neutral-400" />
                          No Google Business Profile screenshot captured.
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="mt-6 grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div>
                      <h4 className="font-mono text-xs font-bold uppercase tracking-wider text-[#4A4F57] mb-3">
                        AI Visual UI Findings
                      </h4>
                      <ul className="space-y-2.5">
                        {(visual.visual_ui_findings || []).map((finding, idx) => (
                          <li
                            key={idx}
                            className="text-sm text-[#111315] bg-white border border-black/10 rounded-2xl px-4 py-3 leading-relaxed"
                          >
                            {finding}
                          </li>
                        ))}
                      </ul>
                    </div>

                    <div>
                      <h4 className="font-mono text-xs font-bold uppercase tracking-wider text-[#4A4F57] mb-3">
                        AI Vision Agent Navigation Log
                      </h4>
                      <ul className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                        {(visual.ai_navigation_log || []).map((nav, idx) => (
                          <li
                            key={idx}
                            className="text-xs sm:text-sm bg-white border border-black/10 rounded-2xl px-4 py-3 flex items-start justify-between gap-3"
                          >
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-1.5 mb-1">
                                {nav.channel && (
                                  <span className="px-2.5 py-0.5 rounded-full bg-[#F3E2CE] text-[#111315] text-[11px] font-bold">
                                    {nav.channel}
                                  </span>
                                )}
                                {nav.action && (
                                  <span className="px-2.5 py-0.5 rounded-full bg-[#F5F5F4] text-[#111315] font-mono text-[11px] font-semibold">
                                    {nav.action}
                                  </span>
                                )}
                              </div>
                              <div className="font-mono text-xs text-[#111315] truncate flex items-center gap-1">
                                <ExternalLink className="w-3.5 h-3.5 shrink-0" />
                                {nav.url}
                              </div>
                              <p className="text-[#4A4F57] mt-1">{nav.note}</p>
                            </div>
                            <span
                              className={`shrink-0 px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                                nav.status && nav.status < 400
                                  ? "bg-[#F3E2CE] text-[#111315]"
                                  : "bg-[#111315] text-white"
                              }`}
                            >
                              {nav.status || "ERR"}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
