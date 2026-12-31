import { useEffect, useRef, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { Compass, Menu, RefreshCw, X } from "lucide-react";

export default function Navbar({
  activeView,
  onSelectView,
  isAuditing = false,
  health,
  connectionError,
  onRefreshHealth,
  overlayHero = false,
}) {
  const prefersReducedMotion = useReducedMotion();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [statusOpen, setStatusOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const popoverRef = useRef(null);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!statusOpen) return;
    const onClickOutside = (e) => {
      if (popoverRef.current && !popoverRef.current.contains(e.target)) {
        setStatusOpen(false);
      }
    };
    const onKey = (e) => {
      if (e.key === "Escape") setStatusOpen(false);
    };
    window.addEventListener("mousedown", onClickOutside);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("mousedown", onClickOutside);
      window.removeEventListener("keydown", onKey);
    };
  }, [statusOpen]);

  const statusText = connectionError
    ? "Offline"
    : isAuditing
      ? "Running"
      : "Live";

  const statusDotClass = connectionError
    ? "h-2 w-2 rounded-full bg-error"
    : isAuditing
      ? "h-2 w-2 rounded-full bg-amber-500 animate-pulse"
      : "h-2 w-2 rounded-full bg-emerald-500 animate-pulse";

  const switchView = (view) => {
    onSelectView(view);
    setMobileOpen(false);
  };

  return (
    <header
      className={
        overlayHero
          ? "absolute inset-x-0 top-0 z-40 h-[76px] sm:h-[108px] md:h-[136px] bg-transparent"
          : `sticky top-0 z-40 h-[76px] sm:h-[108px] md:h-[136px] transition-all duration-200 ${
              scrolled
                ? "bg-white/75 backdrop-blur-md border-b border-black/10"
                : "bg-white border-b border-transparent"
            }`
      }
    >
      <div className="flex h-full w-full items-center justify-between gap-4 sm:gap-7 px-4 sm:px-10 lg:px-14">
        {/* Left: Clean Editorial Brand Mark */}
        <button
          type="button"
          onClick={() => switchView("overview")}
          className="flex items-center gap-2.5 sm:gap-4 text-left transition-opacity duration-150 hover:opacity-80 cursor-pointer"
        >
          <motion.span
            aria-hidden="true"
            animate={prefersReducedMotion ? undefined : { rotate: 360 }}
            transition={
              prefersReducedMotion
                ? undefined
                : { duration: 14, repeat: Infinity, ease: "linear" }
            }
            className="inline-flex h-[28px] w-[28px] sm:h-[34px] sm:w-[34px] md:h-[40px] md:w-[40px] shrink-0 origin-center items-center justify-center will-change-transform"
          >
            <Compass
              className="h-[28px] w-[28px] sm:h-[34px] sm:w-[34px] md:h-[40px] md:w-[40px] text-ink-primary"
              aria-hidden="true"
            />
          </motion.span>
          <div className="flex items-baseline gap-2 sm:gap-3">
            <span className="font-[family-name:var(--font-display)] text-[22px] sm:text-[29px] md:text-[35px] font-bold tracking-tight text-ink-primary">
              DigiAudit
            </span>
            <span className="font-serif-italic text-[24px] sm:text-[31px] md:text-[37px] text-ink-primary">
              Live
            </span>
          </div>
        </button>

        {/* Right: View Switcher + Backend Status */}
        <div className="hidden items-center gap-8 md:flex">
          <nav aria-label="Primary view switcher" className="flex items-center gap-11">
            <button
              type="button"
              onClick={() => switchView("overview")}
              aria-current={activeView === "overview" ? "page" : undefined}
              className={
                activeView === "overview"
                  ? "text-[25px] font-semibold text-ink-primary cursor-pointer"
                  : "text-[25px] font-medium text-ink-secondary transition-colors hover:text-ink-primary cursor-pointer"
              }
            >
              Overview
            </button>
            <button
              type="button"
              onClick={() => switchView("workspace")}
              aria-current={activeView === "workspace" ? "page" : undefined}
              className={
                activeView === "workspace"
                  ? "text-[25px] font-semibold text-ink-primary cursor-pointer"
                  : "text-[25px] font-medium text-ink-secondary transition-colors hover:text-ink-primary cursor-pointer"
              }
            >
              Auditor
            </button>
          </nav>

          {/* Backend Status Popover */}
          <div className="relative" ref={popoverRef}>
            <button
              type="button"
              onClick={() => setStatusOpen((prev) => !prev)}
              aria-expanded={statusOpen}
              aria-haspopup="dialog"
              className="inline-flex h-[49px] items-center gap-2.5 rounded-full border border-slate-900/10 bg-white/80 px-5 text-[16px] font-medium text-ink-primary transition-colors hover:bg-white cursor-pointer"
            >
              <span className={statusDotClass} />
              <span>{statusText}</span>
            </button>

            {statusOpen && (
              <div
                role="dialog"
                aria-label="Backend engine status"
                className="orbix-card absolute right-0 mt-2.5 w-72 rounded-2xl p-4"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-ink-primary">
                    DigiAudit Engine
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-ink-secondary">
                    <span className={statusDotClass} />
                    {statusText}
                  </span>
                </div>
                <div className="mt-3 space-y-1.5 text-xs text-ink-secondary">
                  <div className="flex justify-between">
                    <span>Gemini Keys</span>
                    <span className="tabular-mono font-semibold text-ink-primary">
                      {health?.gemini_keys_configured ?? 0} active
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>IG Session</span>
                    <span className="tabular-mono font-semibold text-ink-primary">
                      {health?.ig_session_exists ? "Saved" : "New on login"}
                    </span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    onRefreshHealth?.();
                    setStatusOpen(false);
                  }}
                  className="mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-ink-primary hover:bg-slate-100 cursor-pointer"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Check Engine Health
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Mobile Status + Menu Toggle */}
        <div className="flex items-center gap-2 md:hidden">
          <span className="inline-flex h-8 items-center gap-1.5 rounded-full border border-slate-900/10 bg-white/80 px-3 text-xs font-medium text-ink-primary">
            <span className={statusDotClass} />
            <span>{statusText}</span>
          </span>
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label="Toggle navigation menu"
            className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-slate-900/10 bg-white/85 text-ink-primary"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="orbix-card mx-4 mt-2 rounded-2xl p-4 md:hidden">
          <div className="flex flex-col gap-2">
            <button
              type="button"
              onClick={() => switchView("overview")}
              className="rounded-xl px-3 py-2 text-left text-sm font-semibold text-ink-primary hover:bg-slate-50"
            >
              Overview
            </button>
            <button
              type="button"
              onClick={() => switchView("workspace")}
              className="rounded-xl px-3 py-2 text-left text-sm font-semibold text-ink-primary hover:bg-slate-50"
            >
              Auditor
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
