import { useCallback, useEffect, useRef, useState } from "react";
import { MotionConfig } from "motion/react";
import Navbar from "./components/Navbar";
import LandingPage from "./components/LandingPage";
import WorkspacePage from "./components/WorkspacePage";

const INITIAL_FORM = {
  business_name: "",
  website_url: "",
  instagram_handle: "",
  facebook_url: "",
  gbp_url: "",
  business_description: "",
  show_browser: true,
};

export default function App() {
  const [activeView, setActiveView] = useState("overview");

  const [form, setForm] = useState(INITIAL_FORM);
  const [useMock, setUseMock] = useState(false);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState("");
  const [audit, setAudit] = useState(null);
  const [health, setHealth] = useState(null);
  const [connectionError, setConnectionError] = useState("");

  const pollRef = useRef(null);

  const refreshHealth = useCallback(async () => {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error("Backend offline");
      const data = await res.json();
      setHealth(data);
      setConnectionError("");
    } catch {
      setConnectionError("Backend offline");
    }
  }, []);

  useEffect(() => {
    refreshHealth();
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [refreshHealth]);

  const goToAuditor = useCallback(() => {
    setActiveView("workspace");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.business_name.trim()) {
      setError("Business Name is required.");
      return;
    }
    setError("");
    setLoading(true);

    const auditId =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `audit-${Date.now()}`;

    if (!useMock) {
      setProgress({
        stage: "Starting",
        message: "Launching audit pipeline...",
        steps: [],
      });
      if (pollRef.current) clearInterval(pollRef.current);
      pollRef.current = setInterval(async () => {
        try {
          const pRes = await fetch(`/api/audit/progress/${auditId}`);
          if (pRes.ok) {
            const pData = await pRes.json();
            setProgress(pData);
          }
        } catch {
          // ignore transient poll errors
        }
      }, 800);
    } else {
      setProgress(null);
    }

    try {
      const endpoint = useMock ? "/api/audit?mock=true" : "/api/audit";
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...form, audit_id: auditId }),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Audit request failed (${res.status})`);
      }
      const data = await res.json();
      setAudit(data);
    } catch (err) {
      setError(err.message || "Unable to complete audit.");
    } finally {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
      setLoading(false);
      refreshHealth();
    }
  };

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-canvas text-ink-primary">
        <Navbar
          activeView={activeView}
          onSelectView={(view) => {
            setActiveView(view);
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
          isAuditing={loading}
          health={health}
          connectionError={connectionError}
          onRefreshHealth={refreshHealth}
          overlayHero={activeView === "overview"}
        />

        {activeView === "overview" ? (
          <LandingPage
            onOpenAuditModal={goToAuditor}
            onGoToWorkspace={goToAuditor}
            isAuditing={loading}
            auditStageSubtitle={progress?.stage || ""}
            connectionError={connectionError}
          />
        ) : (
          <WorkspacePage
            audit={audit}
            form={form}
            setForm={setForm}
            useMock={useMock}
            setUseMock={setUseMock}
            loading={loading}
            progress={progress}
            error={error}
            setError={setError}
            onSubmit={handleSubmit}
          />
        )}
      </div>
    </MotionConfig>
  );
}
