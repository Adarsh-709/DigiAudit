import { useRef, useState } from "react";
import { ReactLenis } from "lenis/react";
import {
  animate,
  motion,
  useMotionValue,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from "motion/react";
import {
  ArrowUpRight,
  Compass,
  Globe,
  Globe2,
  Instagram,
  MapPin,
  Plus,
  Radar,
} from "lucide-react";
import { FlowButton } from "./ui/flow-button";
import { WorkingParticleButton } from "./ui/working-particle-button";

function WorldGridBackdrop() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 560 360"
      fill="none"
      className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-20"
    >
      <ellipse
        cx="350"
        cy="180"
        rx="230"
        ry="140"
        stroke="#4B8B82"
        strokeWidth="1"
        strokeDasharray="4 6"
      />
      <ellipse
        cx="350"
        cy="180"
        rx="145"
        ry="140"
        stroke="#4B8B82"
        strokeWidth="1"
        strokeDasharray="3 6"
      />
      <line
        x1="110"
        y1="180"
        x2="580"
        y2="180"
        stroke="#4B8B82"
        strokeWidth="1"
        strokeDasharray="3 6"
      />
      <line
        x1="140"
        y1="115"
        x2="555"
        y2="115"
        stroke="#4B8B82"
        strokeWidth="1"
        strokeDasharray="2 7"
      />
      <line
        x1="140"
        y1="245"
        x2="555"
        y2="245"
        stroke="#4B8B82"
        strokeWidth="1"
        strokeDasharray="2 7"
      />
      <path
        d="M210 112c18-16 44-18 64-7 16 9 25 27 18 44-6 14-24 20-34 32-11 14-8 36-22 46-14 10-36 3-44-12-8-14-2-32 4-46 6-15 0-43 14-57Z"
        fill="#2C5E58"
      />
      <path
        d="M346 88c24-12 58-10 80 8 18 14 26 38 14 58-11 18-36 22-46 40-10 18 4 42-12 56-16 14-46 8-58-10-12-18-6-42 0-62 5-18-10-72 22-90Z"
        fill="#2C5E58"
      />
      <path
        d="M448 206c18-10 42-4 54 12 12 16 10 40-6 54-16 12-40 10-54-4-14-14-14-50 6-62Z"
        fill="#2C5E58"
      />
      <circle cx="244" cy="142" r="4" fill="#6ED3C2" />
      <circle cx="388" cy="136" r="4" fill="#6ED3C2" />
      <circle cx="472" cy="232" r="3.5" fill="#6ED3C2" />
    </svg>
  );
}

export default function LandingPage({
  onOpenAuditModal,
  onGoToWorkspace,
  audit,
  isAuditing = false,
  auditStageSubtitle = "",
  connectionError = "",
}) {
  const prefersReducedMotion = useReducedMotion();
  const aboutRef = useRef(null);
  const headerRef = useRef(null);
  const sweepControlsRef = useRef(null);
  const [isSweeping, setIsSweeping] = useState(false);
  const lightSweepX = useMotionValue("100%");

  const { scrollYProgress: enterRaw } = useScroll({
    target: headerRef,
    offset: ["start 0.92", "start 0.34"],
  });
  const enterProgress = useSpring(enterRaw, {
    stiffness: 150,
    damping: 28,
    restDelta: 0.001,
  });

  const line1RevealX = useTransform(enterProgress, [0, 0.56], ["100%", "0%"]);
  const line2RevealX = useTransform(enterProgress, [0.42, 0.96], ["100%", "0%"]);
  const subOpacity = useTransform(enterProgress, [0.24, 0.78], [0, 1]);
  const subY = useTransform(enterProgress, [0.24, 0.78], [18, 0]);

  const handleHeadlineClick = () => {
    if (prefersReducedMotion) return;
    if (sweepControlsRef.current) {
      sweepControlsRef.current.stop();
    }
    setIsSweeping(true);
    lightSweepX.set("100%");
    sweepControlsRef.current = animate(lightSweepX, "0%", {
      duration: 0.95,
      ease: [0.22, 1, 0.36, 1],
      onComplete: () => setIsSweeping(false),
    });
  };

  return (
    <ReactLenis
      root
      options={{
        lerp: prefersReducedMotion ? 1 : 0.085,
        duration: prefersReducedMotion ? 0 : 1.15,
        smoothWheel: !prefersReducedMotion,
      }}
    >
      <main id="top" className="w-full bg-surface">
        {/* FULL-VIEWPORT HERO */}
        <section className="relative flex min-h-dvh w-full flex-col items-center justify-center overflow-hidden">
          <div
            aria-hidden="true"
            className="landing-photo-bg pointer-events-none absolute inset-0 z-0"
          />
          <div
            aria-hidden="true"
            className="landing-hero-fade pointer-events-none absolute inset-0 z-0"
          />

          <div className="relative z-10 mx-auto flex w-full max-w-[1440px] flex-col items-center justify-center px-4 pt-24 pb-12 text-center sm:px-8 sm:pt-28 sm:pb-16 lg:px-12">
            {/* Top Floating Pill */}
            <div className="orbix-white-pill-shadow inline-flex items-center gap-1.5 sm:gap-2 rounded-full border border-slate-900/10 bg-white px-3.5 py-1.5 sm:px-4 sm:py-2 text-[11px] sm:text-xs font-medium text-ink-secondary">
              <Globe2 className="h-3.5 w-3.5 shrink-0 text-ink-primary" aria-hidden="true" />
              <span>Website · Instagram · Facebook · Google Business</span>
            </div>

            {/* Commanding 2-Line Headline */}
            <h1 className="mt-5 sm:mt-7 text-[2.2rem] font-semibold tracking-[-0.03em] leading-[1.08] text-ink-primary sm:text-[4.2rem] lg:text-[5.2rem]">
              Digital Presence Auditor For
              <span className="block">
                Search &amp; AI{" "}
                <span className="font-serif-italic font-normal">Growth</span>
              </span>
            </h1>

            {/* Subtitle */}
            <p className="mx-auto mt-4 sm:mt-5 max-w-2xl text-[14px] leading-relaxed text-ink-secondary sm:text-base">
              Single-session Chrome browser automation and Multimodal Gemini Vision across
              your Website UX, SEO/AEO readiness, Instagram, and Google Business Profile.
            </p>

            {/* Live Capability Metrics Row */}
            <div className="mt-6 sm:mt-7 flex flex-wrap items-center justify-center gap-x-5 gap-y-2.5 sm:gap-6 text-sm text-ink-primary">
              <div className="inline-flex items-center gap-2">
                <span
                  className={
                    connectionError
                      ? "h-2.5 w-2.5 rounded-full bg-error"
                      : isAuditing
                        ? "h-2.5 w-2.5 rounded-full bg-amber-500 animate-pulse"
                        : "h-2.5 w-2.5 rounded-full bg-hot"
                  }
                />
                <span className="tabular-mono text-lg sm:text-xl font-bold tracking-tight">
                  4
                </span>
                <span className="text-xs font-medium text-ink-secondary">
                  Channels Audited
                </span>
              </div>

              <span className="hidden sm:inline-block h-4 w-px bg-slate-900/15" aria-hidden="true" />

              <div className="inline-flex items-baseline gap-1.5">
                <span className="tabular-mono text-lg sm:text-xl font-bold tracking-tight">
                  2
                </span>
                <span className="text-xs font-medium text-ink-secondary">
                  Auto AEO Fixes
                </span>
              </div>

              <span className="hidden sm:inline-block h-4 w-px bg-slate-900/15" aria-hidden="true" />

              <div className="inline-flex items-baseline gap-1.5">
                <span className="tabular-mono text-lg sm:text-xl font-bold tracking-tight">
                  1
                </span>
                <span className="text-xs font-medium text-ink-secondary">
                  Live Chrome Session
                </span>
              </div>
            </div>

            {/* Hero CTAs */}
            <div className="mt-7 sm:mt-9 flex w-full max-w-md sm:max-w-none flex-col sm:flex-row flex-wrap items-center justify-center gap-3.5 sm:gap-6">
              <motion.button
                type="button"
                onClick={() =>
                  aboutRef.current?.scrollIntoView({ behavior: "smooth" })
                }
                whileHover={prefersReducedMotion ? undefined : { y: -2 }}
                whileTap={prefersReducedMotion ? undefined : { scale: 0.98 }}
                transition={{ type: "spring", stiffness: 450, damping: 28 }}
                className="orbix-pill-shadow inline-flex w-full sm:w-auto h-[54px] sm:h-[76px] items-center justify-center gap-3 rounded-full bg-[#111315] px-8 sm:px-12 text-[17px] sm:text-[22px] font-medium text-white transition-colors hover:bg-[#22262b] cursor-pointer"
              >
                <span>Know More</span>
              </motion.button>

              {isAuditing ? (
                <WorkingParticleButton
                  label="Auditing...."
                  subtitle={auditStageSubtitle}
                  onClick={onOpenAuditModal}
                  className="w-full sm:w-auto h-[54px] sm:h-[76px] px-8 sm:px-11 text-[17px] sm:text-[22px]"
                />
              ) : (
                <FlowButton
                  text="Run Audit"
                  onClick={onOpenAuditModal}
                  className="orbix-white-pill-shadow w-full sm:w-auto h-[54px] sm:h-[76px] bg-white px-8 sm:px-12 text-[17px] sm:text-[22px] font-medium"
                />
              )}
            </div>
          </div>
        </section>

        {/* WHITE SECTION 01: PURE WHITE EDITORIAL BENTO (DiscoveryCarouselSection Aesthetic) */}
        <section
          id="about"
          ref={aboutRef}
          className="relative z-10 bg-white px-4 pt-20 pb-24 sm:px-6 sm:pt-32 sm:pb-36 lg:px-8"
        >
          <div ref={headerRef} className="mx-auto max-w-[1260px] text-center">
            <h2 className="text-[clamp(2.1rem,5.7vw,5.25rem)] font-semibold tracking-[-0.03em] leading-[1.08] text-ink-primary">
              <motion.span
                style={
                  prefersReducedMotion
                    ? undefined
                    : { backgroundPositionX: line1RevealX }
                }
                className={
                  prefersReducedMotion
                    ? "block"
                    : "scroll-reveal-line-violet block pb-[0.04em]"
                }
              >
                Every digital channel,
              </motion.span>
              <button
                type="button"
                onClick={handleHeadlineClick}
                aria-label="audited & verified. — replay colorful light sweep"
                className="mx-auto block cursor-pointer rounded-lg border-0 bg-transparent p-0 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-slate-900"
              >
                <motion.span
                  style={
                    prefersReducedMotion
                      ? undefined
                      : {
                          backgroundPositionX: isSweeping
                            ? lightSweepX
                            : line2RevealX,
                        }
                  }
                  className={
                    prefersReducedMotion
                      ? "font-serif-italic block font-normal"
                      : isSweeping
                        ? "font-serif-italic whatsapp-light-sweep block px-[0.06em] pb-[0.08em] font-normal"
                        : "font-serif-italic scroll-reveal-line-pink block px-[0.06em] pb-[0.08em] font-normal"
                  }
                >
                  audited &amp; verified.
                </motion.span>
              </button>
            </h2>
            <motion.p
              style={
                prefersReducedMotion
                  ? undefined
                  : { opacity: subOpacity, y: subY }
              }
              className="mx-auto mt-5 max-w-[46rem] text-[15px] leading-relaxed text-ink-secondary sm:text-[19px]"
            >
              Running live Chrome UX checks across your storefront while diagnosing
              Instagram Reels visibility, Google Business Profile completeness, and
              AI search readiness.
            </motion.p>
          </div>

          {/* 3-Card Asymmetric Bento Row */}
          <motion.div
            initial={prefersReducedMotion ? false : { opacity: 0, y: 24 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.15 }}
            transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
            className="mx-auto mt-12 sm:mt-14 grid w-full sm:w-[92%] max-w-[2138px] grid-cols-1 gap-5 sm:gap-6 lg:grid-cols-[1fr_1fr_1.45fr]"
          >
            {/* Left Card — Warm Sand/Peach */}
            <article className="flex min-h-[380px] sm:min-h-[520px] flex-col justify-between rounded-[28px] bg-[#F3E2CE] p-8 transition-transform duration-200 hover:-translate-y-0.5 sm:p-12 lg:h-[620px] lg:p-14">
              <div>
                <span className="inline-flex items-center rounded-full bg-[#111315] px-5 py-2 text-sm font-semibold tracking-tight text-white">
                  Single Session
                </span>
              </div>

              <div>
                <p className="tabular-mono text-6xl font-bold tracking-tight text-ink-primary sm:text-8xl lg:text-[6rem]">
                  3×
                </p>
                <p className="mt-3 text-base font-medium text-[#3D3126] sm:text-lg">
                  Channels Audited in One Persistent Chrome Run
                </p>

                <div className="mt-7 flex items-center -space-x-3">
                  <span
                    className="flex h-12 w-12 items-center justify-center rounded-full border-2 border-[#F3E2CE] bg-[#E8F0FE] text-[#1D4ED8] shadow-sm"
                    title="Website UX & SEO"
                  >
                    <Globe className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <span
                    className="flex h-12 w-12 items-center justify-center rounded-full border-2 border-[#F3E2CE] bg-[#FCE7F3] text-[#BE185D] shadow-sm"
                    title="Instagram"
                  >
                    <Instagram className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <span
                    className="flex h-12 w-12 items-center justify-center rounded-full border-2 border-[#F3E2CE] bg-[#DCFCE7] text-[#15803D] shadow-sm"
                    title="Google Business Profile"
                  >
                    <MapPin className="h-5 w-5" aria-hidden="true" />
                  </span>
                </div>
              </div>
            </article>

            {/* Middle Card — Soft Off-White */}
            <article className="flex min-h-[380px] sm:min-h-[520px] flex-col justify-between rounded-[28px] border border-slate-900/6 bg-[#F7F7F8] p-8 shadow-[0_14px_36px_-12px_rgba(17,19,21,0.08)] transition-transform duration-200 hover:-translate-y-0.5 sm:p-12 lg:h-[620px] lg:p-14">
              <div>
                <span className="inline-flex h-14 w-14 items-center justify-center rounded-2xl border border-slate-900/8 bg-white text-ink-primary shadow-sm">
                  <Radar className="h-7 w-7" aria-hidden="true" />
                </span>

                <h3 className="mt-8 text-3xl font-bold leading-[1.15] tracking-tight text-ink-primary sm:text-4xl lg:text-[2.5rem]">
                  Zero blind spots. Full coverage.
                </h3>
                <p className="mt-4 text-base leading-relaxed text-ink-secondary sm:text-lg">
                  Dismisses splash modals, tests booking flows, and reveals why local
                  visibility is stalling.
                </p>
              </div>

              <div className="mt-6">
                <button
                  type="button"
                  onClick={onGoToWorkspace}
                  className="orbix-pill-shadow inline-flex items-center gap-2.5 rounded-full bg-[#111315] px-8 py-4 text-base font-medium text-white transition-colors hover:bg-[#22262b] cursor-pointer sm:text-lg"
                >
                  <span>Open Auditor</span>
                  <ArrowUpRight className="h-5 w-5" aria-hidden="true" />
                </button>
              </div>
            </article>

            {/* Right Card — Deep Forest/Charcoal */}
            <article className="relative flex min-h-[380px] sm:min-h-[520px] flex-col justify-between overflow-hidden rounded-[28px] bg-[#0B1F1E] p-8 text-white shadow-[0_18px_44px_-14px_rgba(11,31,30,0.45)] transition-transform duration-200 hover:-translate-y-0.5 sm:p-12 lg:h-[620px] lg:p-14">
              <WorldGridBackdrop />

              <div className="relative z-10">
                <p className="tabular-mono text-5xl font-bold tracking-tight text-white sm:text-7xl lg:text-[5.2rem]">
                  AEO+UX
                </p>
                <p className="mt-3 text-base font-medium text-[#C5D6D4] sm:text-lg">
                  Multimodal Gemini Vision, Schema.org JSON-LD &amp; /llms.txt Pipeline
                </p>
              </div>

              <div className="relative z-10 mt-8 flex items-center gap-3">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-[#234A47] bg-[#122D2B] text-white">
                  <Compass className="h-5 w-5" aria-hidden="true" />
                </span>
                <span className="font-[family-name:var(--font-display)] text-xl font-semibold tracking-tight text-white">
                  DigiAudit
                </span>
              </div>
            </article>
          </motion.div>
        </section>

        {/* BLACK SECTION: HIGH-CONTRAST EDITORIAL CTA */}
        <section className="relative z-10 bg-[#0B0D0F] px-5 py-24 text-white sm:px-8 sm:py-36 lg:px-12">
          <div className="mx-auto max-w-[1100px] text-center">
            <motion.div
              initial={prefersReducedMotion ? false : { opacity: 0, y: 24 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.25 }}
              transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
            >
              <h2 className="text-4xl font-semibold tracking-[-0.03em] leading-[1.08] text-white sm:text-6xl lg:text-[4.25rem]">
                Launch your next{" "}
                <span className="font-serif-italic font-normal">
                  presence audit.
                </span>
              </h2>
              <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-[#B8C0CC] sm:text-lg">
                Inspect booking UX, diagnose social reach, and export ready-to-deploy
                Schema.org JSON-LD, /llms.txt, and Markdown reports in minutes.
              </p>

              <div className="mt-10 flex items-center justify-center">
                {isAuditing ? (
                  <WorkingParticleButton
                    label="Auditing...."
                    subtitle={auditStageSubtitle}
                    onClick={onOpenAuditModal}
                    className="h-[64px] px-10 text-[18px]"
                  />
                ) : (
                  <button
                    type="button"
                    onClick={onOpenAuditModal}
                    className="inline-flex w-full sm:w-auto h-[62px] sm:h-[71px] items-center justify-center gap-2.5 rounded-full bg-white px-11 text-[17px] sm:text-[19px] font-semibold text-[#111315] shadow-[0_18px_36px_-10px_rgba(0,0,0,0.6)] transition-colors hover:bg-slate-100 cursor-pointer"
                  >
                    <Plus className="h-5 w-5 text-[#111315]" aria-hidden="true" />
                    <span>Run Audit</span>
                  </button>
                )}
              </div>
            </motion.div>
          </div>
        </section>

        {/* WHITE SECTION 02: OPEN SOURCE SIGNATURE */}
        <section className="relative z-10 bg-white px-4 py-16 text-center sm:px-8 sm:py-24 lg:px-12">
          <div className="mx-auto max-w-[1100px]">
            <p className="font-mono text-xs font-semibold uppercase tracking-[0.22em] text-ink-muted">
              Open Source Project · 2026
            </p>
            <p className="mt-3 font-[family-name:var(--font-display)] text-2xl font-semibold tracking-tight text-ink-primary sm:text-4xl">
              Open sourced by{" "}
              <span className="font-serif-italic font-normal text-[1.12em]">
                ADARSHH
              </span>
            </p>
          </div>
        </section>
      </main>
    </ReactLenis>
  );
}
