import asyncio
import base64
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from playwright.sync_api import sync_playwright
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
IG_SESSION_DIR = BASE_DIR / "ig_session"
SAMPLE_AUDIT_PATH = BASE_DIR / "sample_audit.json"
RUNS_DIR = BASE_DIR / "runs"

load_dotenv(BASE_DIR / ".env")

app = FastAPI(title="DigiAudit Digital Presence Auditor", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Single lock serializing sequential Chrome persistent context access across audits.
browser_lock = threading.Lock()

GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
]

AI_CRAWLERS = [
    "GPTBot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "ClaudeBot",
    "anthropic-ai",
    "PerplexityBot",
    "Google-Extended",
    "CCBot",
]


class AuditRequest(BaseModel):
    business_name: str = Field(..., min_length=1, description="Business name (required)")
    website_url: Optional[str] = ""
    instagram_handle: Optional[str] = ""
    facebook_url: Optional[str] = ""
    gbp_url: Optional[str] = ""
    business_description: Optional[str] = ""
    show_browser: bool = True
    audit_id: Optional[str] = ""


progress_lock = threading.Lock()
progress_store: Dict[str, Dict[str, Any]] = {}


def push_progress(
    audit_id: str,
    stage: str,
    message: str,
    done: bool = False,
) -> None:
    if not audit_id:
        return
    ts = datetime.now().strftime("%H:%M:%S")
    with progress_lock:
        entry = progress_store.setdefault(
            audit_id,
            {"audit_id": audit_id, "stage": stage, "message": message, "steps": [], "done": False},
        )
        entry["stage"] = stage
        entry["message"] = message
        entry["done"] = done
        if not entry["steps"] or entry["steps"][-1]["message"] != message:
            entry["steps"].append({"ts": ts, "stage": stage, "message": message})
            if len(entry["steps"]) > 30:
                entry["steps"] = entry["steps"][-30:]


def _ensure_win32_proactor_policy() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())


def normalize_url(raw: Optional[str]) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    if not re.match(r"^https?://", val, re.IGNORECASE):
        return f"https://{val}"
    return val


def extract_ig_username(raw: Optional[str]) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    if "instagram.com" in val.lower():
        parsed = urlparse(normalize_url(val))
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            return parts[0].lstrip("@")
    return val.lstrip("@").strip("/")


def get_gemini_keys() -> List[Tuple[str, str]]:
    keys: List[Tuple[str, str]] = []
    demo = os.getenv("GEMINI_DEMO_KEY", "").strip()
    dev = os.getenv("GEMINI_DEV_KEY", "").strip()
    if demo:
        keys.append(("GEMINI_DEMO_KEY", demo))
    if dev:
        keys.append(("GEMINI_DEV_KEY", dev))
    return keys


def load_sample_audit(mode: str = "mock", business_name_override: Optional[str] = None) -> Dict[str, Any]:
    if not SAMPLE_AUDIT_PATH.exists():
        raise HTTPException(status_code=404, detail="sample_audit.json not found.")
    data = json.loads(SAMPLE_AUDIT_PATH.read_text(encoding="utf-8"))
    data["mode"] = mode
    if business_name_override and mode == "mock":
        data["business_name"] = business_name_override
    return data


def _parse_gemini_json(body: Dict[str, Any]) -> Dict[str, Any]:
    text = (
        body.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [{}])[0]
        .get("text", "")
    )
    if not text:
        raise ValueError("Empty text from Gemini")
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL)
    return json.loads(cleaned)


def call_gemini_cascade_sync(
    parts: List[Dict[str, Any]],
    api_keys: List[Tuple[str, str]],
    response_mime_type: str = "application/json",
    temperature: float = 0.2,
) -> Dict[str, Any]:
    if not api_keys:
        raise RuntimeError("No Gemini API keys configured.")

    last_error = "Unknown Gemini error"
    with httpx.Client(timeout=60.0) as client:
        for key_name, api_key in api_keys:
            for model in GEMINI_MODELS:
                endpoint = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent?key={api_key}"
                )
                payload = {
                    "contents": [{"role": "user", "parts": parts}],
                    "generationConfig": {
                        "temperature": temperature,
                        "responseMimeType": response_mime_type,
                    },
                }
                try:
                    resp = client.post(endpoint, json=payload)
                    if resp.status_code in (429, 503):
                        last_error = f"{key_name}/{model} returned {resp.status_code}"
                        continue
                    if resp.status_code >= 400:
                        last_error = f"{key_name}/{model} returned {resp.status_code}: {resp.text[:300]}"
                        continue
                    return _parse_gemini_json(resp.json())
                except Exception as exc:
                    last_error = f"{key_name}/{model} exception: {exc}"
                    continue

    raise RuntimeError(f"All Gemini keys/models failed. Last error: {last_error}")


async def call_gemini_cascade(
    parts: List[Dict[str, Any]],
    response_mime_type: str = "application/json",
    temperature: float = 0.2,
) -> Dict[str, Any]:
    keys = get_gemini_keys()
    if not keys:
        raise RuntimeError("No Gemini API keys configured.")

    last_error = "Unknown Gemini error"
    async with httpx.AsyncClient(timeout=60.0) as client:
        for key_name, api_key in keys:
            for model in GEMINI_MODELS:
                endpoint = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent?key={api_key}"
                )
                payload = {
                    "contents": [{"role": "user", "parts": parts}],
                    "generationConfig": {
                        "temperature": temperature,
                        "responseMimeType": response_mime_type,
                    },
                }
                try:
                    resp = await client.post(endpoint, json=payload)
                    if resp.status_code in (429, 503):
                        last_error = f"{key_name}/{model} returned {resp.status_code}"
                        continue
                    if resp.status_code >= 400:
                        last_error = f"{key_name}/{model} returned {resp.status_code}: {resp.text[:300]}"
                        continue
                    return _parse_gemini_json(resp.json())
                except Exception as exc:
                    last_error = f"{key_name}/{model} exception: {exc}"
                    continue

    raise RuntimeError(f"All Gemini keys/models failed. Last error: {last_error}")


async def check_robots_and_llms(base_url: str) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "robots_txt_found": False,
        "robots_txt_status": None,
        "blocked_ai_crawlers": [],
        "allowed_ai_crawlers": [],
        "llms_txt_found": False,
        "llms_txt_status": None,
        "llms_txt_preview": "",
        "sitemap_found": False,
        "sitemap_urls": [],
    }
    if not base_url:
        return result

    parsed = urlparse(base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    base_netloc = parsed.netloc.lower()

    async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
        try:
            r = await client.get(f"{origin}/robots.txt")
            result["robots_txt_status"] = r.status_code
            if r.status_code == 200 and "html" not in r.headers.get("content-type", "").lower():
                result["robots_txt_found"] = True
                txt = r.text
                current_agents: List[str] = []
                blocked = set()
                for raw_line in txt.splitlines():
                    line = raw_line.split("#", 1)[0].strip()
                    if not line:
                        continue
                    lower = line.lower()
                    if lower.startswith("user-agent:"):
                        agent = line.split(":", 1)[1].strip()
                        current_agents = [agent]
                    elif lower.startswith("disallow:"):
                        path = line.split(":", 1)[1].strip()
                        if path == "/":
                            for ag in current_agents:
                                if ag == "*":
                                    blocked.update(AI_CRAWLERS)
                                else:
                                    for crawler in AI_CRAWLERS:
                                        if crawler.lower() in ag.lower():
                                            blocked.add(crawler)
                result["blocked_ai_crawlers"] = sorted(blocked)
                result["allowed_ai_crawlers"] = [c for c in AI_CRAWLERS if c not in blocked]
        except Exception:
            pass

        try:
            r_llms = await client.get(f"{origin}/llms.txt")
            result["llms_txt_status"] = r_llms.status_code
            if r_llms.status_code == 200 and "html" not in r_llms.headers.get("content-type", "").lower():
                result["llms_txt_found"] = True
                result["llms_txt_preview"] = r_llms.text[:600]
        except Exception:
            pass

        try:
            r_sm = await client.get(f"{origin}/sitemap.xml")
            if r_sm.status_code == 200 and "<url" in r_sm.text.lower():
                result["sitemap_found"] = True
                locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", r_sm.text, flags=re.I)
                same_host = [
                    u.strip()
                    for u in locs
                    if urlparse(u.strip()).netloc.lower() == base_netloc
                    and not u.strip().lower().endswith((".xml", ".jpg", ".png", ".webp"))
                ]
                result["sitemap_urls"] = list(dict.fromkeys(same_host))[:40]
        except Exception:
            pass

    return result


async def check_security_and_dns(base_url: str) -> Dict[str, Any]:
    """Inspect HTTPS redirect enforcement, security headers, and SPF/DMARC email auth via DoH."""
    info: Dict[str, Any] = {
        "https_enforced": False,
        "http_redirects_to_https": None,
        "hsts_present": False,
        "csp_present": False,
        "x_frame_options_present": False,
        "x_content_type_options_present": False,
        "spf_configured": None,
        "dmarc_configured": None,
        "email_deliverability_note": "",
    }
    if not base_url:
        return info

    parsed = urlparse(base_url)
    host = parsed.netloc.lower()
    bare_domain = host[4:] if host.startswith("www.") else host
    info["https_enforced"] = parsed.scheme.lower() == "https"

    async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
        try:
            r_https = await client.get(base_url)
            hdrs = {k.lower(): v for k, v in r_https.headers.items()}
            info["hsts_present"] = "strict-transport-security" in hdrs
            info["csp_present"] = "content-security-policy" in hdrs
            info["x_frame_options_present"] = "x-frame-options" in hdrs
            info["x_content_type_options_present"] = "x-content-type-options" in hdrs
            if str(r_https.url).lower().startswith("https://"):
                info["https_enforced"] = True
        except Exception:
            pass

        try:
            r_http = await client.get(f"http://{host}", follow_redirects=True)
            info["http_redirects_to_https"] = str(r_http.url).lower().startswith("https://")
        except Exception:
            pass

        if bare_domain and "." in bare_domain:
            try:
                r_spf = await client.get(
                    f"https://dns.google/resolve?name={quote_plus(bare_domain)}&type=TXT"
                )
                if r_spf.status_code == 200:
                    answers = r_spf.json().get("Answer", []) or []
                    txts = " ".join(str(a.get("data", "")).lower() for a in answers)
                    info["spf_configured"] = "v=spf1" in txts
            except Exception:
                pass

            try:
                r_dmarc = await client.get(
                    f"https://dns.google/resolve?name={quote_plus('_dmarc.' + bare_domain)}&type=TXT"
                )
                if r_dmarc.status_code == 200:
                    answers = r_dmarc.json().get("Answer", []) or []
                    txts = " ".join(str(a.get("data", "")).lower() for a in answers)
                    info["dmarc_configured"] = "v=dmarc1" in txts
            except Exception:
                pass

    if info["spf_configured"] is False or info["dmarc_configured"] is False:
        missing = []
        if info["spf_configured"] is False:
            missing.append("SPF")
        if info["dmarc_configured"] is False:
            missing.append("DMARC")
        info["email_deliverability_note"] = (
            f"Missing {' & '.join(missing)} DNS records — inquiry/booking emails risk landing in spam."
        )
    elif info["spf_configured"] and info["dmarc_configured"]:
        info["email_deliverability_note"] = "SPF & DMARC email authentication records are properly configured."

    return info


async def check_lightweight_url(label: str, raw_url: Optional[str]) -> Dict[str, Any]:
    url = normalize_url(raw_url)
    info: Dict[str, Any] = {
        "channel": label,
        "url": url,
        "provided": bool(url),
        "reachable": False,
        "status_code": None,
        "final_url": "",
        "title": "",
        "error": "",
    }
    if not url:
        return info

    try:
        async with httpx.AsyncClient(
            timeout=6.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; DigiAuditAuditor/1.0)"},
        ) as client:
            resp = await client.get(url)
            info["status_code"] = resp.status_code
            info["final_url"] = str(resp.url)
            info["reachable"] = resp.status_code < 400
            if "html" in resp.headers.get("content-type", "").lower():
                soup = BeautifulSoup(resp.text[:50000], "html.parser")
                if soup.title and soup.title.string:
                    info["title"] = soup.title.string.strip()[:140]
    except Exception as exc:
        info["error"] = str(exc)[:200]

    return info


def _capture_screenshot_b64(page: Any) -> str:
    try:
        jpeg_bytes = page.screenshot(type="jpeg", quality=65, full_page=False)
        return base64.b64encode(jpeg_bytes).decode("ascii")
    except Exception:
        return ""


def _extract_clickable_elements(page: Any, limit: int = 30) -> List[Dict[str, Any]]:
    js = """
    (limit) => {
      const nodes = Array.from(document.querySelectorAll('a, button, [role="button"]'));
      const out = [];
      for (const el of nodes) {
        if (out.length >= limit) break;
        const rect = el.getBoundingClientRect();
        if (rect.width < 8 || rect.height < 8) continue;
        if (rect.bottom < 0 || rect.top > window.innerHeight * 2) continue;
        const text = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || '').replace(/\\s+/g, ' ').trim();
        const href = el.getAttribute('href') || '';
        if (!text && !href) continue;
        out.push({
          tag: el.tagName.toLowerCase(),
          text: text.slice(0, 70),
          href: href.slice(0, 140),
          box: { x: Math.round(rect.x), y: Math.round(rect.y), w: Math.round(rect.width), h: Math.round(rect.height) }
        });
      }
      return out;
    }
    """
    try:
        return page.evaluate(js, limit) or []
    except Exception:
        return []


def update_agent_hud(
    page: Any,
    action_text: str,
    finding_text: str = "",
    capture_effect: bool = False,
) -> None:
    js = """
    ({ actionText, findingText, captureEffect }) => {
      const rootId = 'presencepulse-ai-hud';
      let root = document.getElementById(rootId);
      window.__ppAgentLogs = window.__ppAgentLogs || [];

      if (!root) {
        root = document.createElement('div');
        root.id = rootId;
        root.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483647;font-family:Inter,system-ui,-apple-system,sans-serif;transition:opacity 50ms ease;';

        const style = document.createElement('style');
        style.textContent = `
          @keyframes pp-agent-glow {
            0%, 100% {
              box-shadow: inset 0 0 28px rgba(56, 189, 248, 0.48), inset 0 0 10px rgba(125, 211, 252, 0.8);
            }
            50% {
              box-shadow: inset 0 0 52px rgba(56, 189, 248, 0.8), inset 0 0 18px rgba(125, 211, 252, 0.95);
            }
          }
          @keyframes pp-red-pulse {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.4; transform: scale(0.82); }
          }
          #pp-hud-feed::-webkit-scrollbar { width: 4px; }
          #pp-hud-feed::-webkit-scrollbar-track { background: transparent; }
          #pp-hud-feed::-webkit-scrollbar-thumb { background: rgba(125, 211, 252, 0.4); border-radius: 4px; }
        `;
        root.appendChild(style);

        const frame = document.createElement('div');
        frame.id = 'pp-hud-frame';
        frame.style.cssText = 'position:fixed;inset:0;pointer-events:none;border:5px solid rgba(56,189,248,0.9);animation:pp-agent-glow 1.8s ease-in-out infinite;';
        root.appendChild(frame);

        const flash = document.createElement('div');
        flash.id = 'pp-hud-flash';
        flash.style.cssText = 'position:fixed;inset:0;pointer-events:none;background:rgba(255,255,255,0.38);opacity:0;transition:opacity 350ms ease;';
        root.appendChild(flash);

        const brackets = document.createElement('div');
        brackets.id = 'pp-hud-brackets';
        brackets.style.cssText = 'position:fixed;inset:24px;pointer-events:none;opacity:0;transition:opacity 150ms ease;';
        brackets.innerHTML = `
          <div style="position:absolute;top:0;left:0;width:28px;height:28px;border-top:3px solid #E0F2FE;border-left:3px solid #E0F2FE;border-radius:3px 0 0 0;"></div>
          <div style="position:absolute;top:0;right:0;width:28px;height:28px;border-top:3px solid #E0F2FE;border-right:3px solid #E0F2FE;border-radius:0 3px 0 0;"></div>
          <div style="position:absolute;bottom:0;left:0;width:28px;height:28px;border-bottom:3px solid #E0F2FE;border-left:3px solid #E0F2FE;border-radius:0 0 0 3px;"></div>
          <div style="position:absolute;bottom:0;right:0;width:28px;height:28px;border-bottom:3px solid #E0F2FE;border-right:3px solid #E0F2FE;border-radius:0 0 3px 0;"></div>
        `;
        root.appendChild(brackets);

        const pill = document.createElement('div');
        pill.id = 'pp-hud-pill';
        pill.style.cssText = 'position:fixed;bottom:18px;left:50%;transform:translateX(-50%);border-radius:9999px;background:rgba(9,9,11,0.82);backdrop-filter:blur(8px);border:1px solid rgba(56,189,248,0.45);padding:6px 14px;display:flex;align-items:center;gap:8px;pointer-events:none;white-space:nowrap;box-shadow:0 8px 24px rgba(0,0,0,0.35);';
        pill.innerHTML = `
          <span style="width:8px;height:8px;border-radius:50%;background:#ef4444;box-shadow:0 0 8px #ef4444;animation:pp-red-pulse 1.2s ease-in-out infinite;"></span>
          <span style="color:#F8FAFC;font-size:12px;font-weight:700;letter-spacing:0.02em;">DOM - Agent</span>
          <span style="color:rgba(148,163,184,0.6);font-size:11px;">|</span>
          <span id="pp-hud-stage" style="color:#7DD3FC;font-size:11.5px;font-weight:600;">Inspecting</span>
        `;
        root.appendChild(pill);

        const feed = document.createElement('div');
        feed.id = 'pp-hud-feed';
        feed.style.cssText = 'position:fixed;bottom:18px;right:20px;width:320px;max-height:150px;overflow-y:auto;pointer-events:auto;background:rgba(9,9,11,0.35);backdrop-filter:blur(4px);border:1px solid rgba(125,211,252,0.25);border-radius:12px;padding:8px 10px;scrollbar-width:thin;scrollbar-color:rgba(125,211,252,0.4) transparent;';
        root.appendChild(feed);

        (document.body || document.documentElement).appendChild(root);
      }

      const stageEl = document.getElementById('pp-hud-stage');
      const lower = (actionText || '').toLowerCase();
      let stageLabel = 'Inspecting';
      if (lower.includes('scan') || lower.includes('dom')) stageLabel = 'Scanning';
      else if (lower.includes('click') || lower.includes('nav') || lower.includes('goto') || lower.includes('search')) stageLabel = 'Navigating';
      else if (lower.includes('wait') || lower.includes('login')) stageLabel = 'Waiting';
      else if (lower.includes('analyz')) stageLabel = 'Analyzing';

      if (stageEl) {
        stageEl.textContent = captureEffect ? '📸 Snapshot Captured' : stageLabel;
      }

      const last = window.__ppAgentLogs[window.__ppAgentLogs.length - 1];
      if (actionText && (!last || last.action !== actionText || last.finding !== findingText)) {
        const now = new Date();
        const ts = now.toTimeString().slice(0, 8);
        window.__ppAgentLogs.push({ ts, action: actionText, finding: findingText || '' });
        if (window.__ppAgentLogs.length > 40) {
          window.__ppAgentLogs.shift();
        }
      }

      const feedEl = document.getElementById('pp-hud-feed');
      if (feedEl) {
        feedEl.innerHTML = '';
        for (const item of window.__ppAgentLogs) {
          const row = document.createElement('div');
          row.style.cssText = 'padding:4px 0;border-bottom:1px solid rgba(148,163,184,0.14);font-size:11px;line-height:1.35;';

          const act = document.createElement('div');
          act.style.cssText = 'color:#F8FAFC;font-weight:600;';
          act.textContent = `[${item.ts}] ${item.action}`;
          row.appendChild(act);

          if (item.finding) {
            const fnd = document.createElement('div');
            fnd.style.cssText = 'color:#6EE7B7;font-size:10.5px;margin-top:1px;';
            fnd.textContent = `↳ ${item.finding}`;
            row.appendChild(fnd);
          }
          feedEl.appendChild(row);
        }
        feedEl.scrollTop = feedEl.scrollHeight;
      }

      if (captureEffect) {
        const flashEl = document.getElementById('pp-hud-flash');
        const bracketsEl = document.getElementById('pp-hud-brackets');
        if (flashEl) {
          flashEl.style.opacity = '1';
          setTimeout(() => {
            const fl = document.getElementById('pp-hud-flash');
            if (fl) fl.style.opacity = '0';
          }, 80);
        }
        if (bracketsEl) {
          bracketsEl.style.opacity = '1';
          setTimeout(() => {
            const br = document.getElementById('pp-hud-brackets');
            if (br) br.style.opacity = '0';
          }, 420);
        }
        setTimeout(() => {
          const st = document.getElementById('pp-hud-stage');
          if (st) st.textContent = stageLabel;
        }, 450);
      }
    }
    """
    try:
        page.evaluate(
            js,
            {
                "actionText": action_text,
                "findingText": finding_text,
                "captureEffect": capture_effect,
            },
        )
    except Exception:
        pass


def safe_goto(page: Any, url: str) -> Any:
    resp = page.goto(url, wait_until="domcontentloaded", timeout=25000)
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        pass
    return resp


def detect_page_gate(page: Any) -> str:
    """Detect whether the current page is gated by anti-bot verification, consent, or login."""
    try:
        current_url = (page.url or "").lower()
    except Exception:
        current_url = ""

    if any(k in current_url for k in ("google.com/sorry", "/sorry/index", "challenge-platform")):
        return "verification"
    if any(k in current_url for k in ("accounts/login", "two_factor", "/checkpoint")):
        return "login"

    try:
        gate = page.evaluate(
            """() => {
              const txt = (document.body?.innerText || '').toLowerCase();
              const verificationMarkers = [
                'unusual traffic from your computer network',
                'our systems have detected unusual traffic',
                'verify you are human',
                'checking your browser before accessing',
                'enable javascript and cookies to continue',
                'not a robot'
              ];
              if (verificationMarkers.some(m => txt.includes(m))) return 'verification';

              const challengeFrame = document.querySelector(
                'iframe[src*="recaptcha/api2/bframe"], iframe[src*="hcaptcha.com"], iframe[src*="challenges.cloudflare.com"]'
              );
              if (challengeFrame) {
                const r = challengeFrame.getBoundingClientRect();
                if (r.width > 120 && r.height > 120) return 'verification';
              }

              if (txt.includes('before you continue to google') || txt.includes('before you continue')) {
                return 'consent';
              }

              if (document.querySelector('input[type="password"]')) {
                const u = location.href.toLowerCase();
                if (u.includes('instagram.com') || u.includes('facebook.com')) return 'login';
              }
              return 'none';
            }"""
        )
        return str(gate or "none")
    except Exception:
        return "none"


def clear_overlays_and_wait(page: Any, wait_for_content: bool = True) -> None:
    if wait_for_content:
        try:
            page.wait_for_function(
                """() => {
                  if (!document.body || document.body.innerText.trim().length <= 150) return false;
                  const loaders = document.querySelectorAll('#preloader, .preloader, #splash, .splash-screen, [class*="loader"]');
                  for (const el of loaders) {
                    if (el.offsetParent !== null && getComputedStyle(el).opacity !== '0') {
                      const r = el.getBoundingClientRect();
                      if (r.width >= window.innerWidth * 0.5 && r.height >= window.innerHeight * 0.5) {
                        return false;
                      }
                    }
                  }
                  return true;
                }""",
                timeout=10000,
            )
        except Exception:
            pass

    if detect_page_gate(page) == "verification":
        return

    for _ in range(2):
        try:
            page.keyboard.press("Escape")
            page.wait_for_timeout(150)
        except Exception:
            break

    dismiss_selectors = [
        'button:has-text("Not Now")',
        'button:has-text("No thanks")',
        'button:has-text("No, thanks")',
        'button:has-text("Maybe later")',
        'button:has-text("Accept all")',
        'button:has-text("Accept All")',
        'button:has-text("Reject all")',
        'button:has-text("I agree")',
        'button:has-text("Accept")',
        'button:has-text("Got it")',
        'button:has-text("Skip")',
        'button:has-text("Dismiss")',
        'button:has-text("Close")',
        '[aria-label*="close" i]',
        '[aria-label*="dismiss" i]',
        '[data-bs-dismiss="modal"]',
        '[data-dismiss="modal"]',
        ".close-modal",
        ".modal-close",
        "dialog[open] button",
    ]
    for sel in dismiss_selectors:
        try:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=150):
                loc.click(timeout=500)
                page.wait_for_timeout(120)
        except Exception:
            continue

    # Try dismissing non-CAPTCHA popup modals inside accessible child frames.
    try:
        for fr in page.frames[1:5]:
            furl = (fr.url or "").lower()
            if any(k in furl for k in ("recaptcha", "hcaptcha", "cloudflare", "turnstile", "accounts")):
                continue
            for sel in ('[aria-label*="close" i]', 'button:has-text("Close")', 'button:has-text("No thanks")'):
                try:
                    floc = fr.locator(sel).first
                    if floc.is_visible(timeout=120):
                        floc.click(timeout=400)
                        break
                except Exception:
                    continue
    except Exception:
        pass

    # If a stubborn full-screen non-login/non-CAPTCHA backdrop is still trapping clicks, neutralize only the backdrop.
    try:
        page.evaluate(
            """() => {
              const vw = window.innerWidth;
              const vh = window.innerHeight;
              for (const el of document.querySelectorAll('div, section, aside, dialog')) {
                if (el.id === 'presencepulse-ai-hud' || el.closest('#presencepulse-ai-hud')) continue;
                const st = getComputedStyle(el);
                if (st.position !== 'fixed' && st.position !== 'sticky') continue;
                if (st.display === 'none' || st.pointerEvents === 'none') continue;
                const z = parseInt(st.zIndex || '0', 10) || 0;
                if (z < 40) continue;
                const r = el.getBoundingClientRect();
                if (r.width < vw * 0.72 || r.height < vh * 0.72) continue;
                if (el.querySelector('input[type="password"], iframe[src*="captcha"], iframe[src*="turnstile"]')) continue;
                const txt = (el.innerText || '').toLowerCase();
                if (txt.includes('unusual traffic') || txt.includes('verify you are human')) continue;
                el.style.pointerEvents = 'none';
                el.style.opacity = '0';
              }
              if (document.body && getComputedStyle(document.body).overflow === 'hidden') {
                document.body.style.overflow = 'auto';
              }
            }"""
        )
    except Exception:
        pass


def capture_clean_screenshot_with_effect(
    page: Any,
    current_action: str,
    current_finding: str = "",
) -> str:
    try:
        page.evaluate(
            "() => { const h = document.getElementById('presencepulse-ai-hud'); if (h) h.style.opacity = '0'; }"
        )
        page.wait_for_timeout(50)
    except Exception:
        pass

    shot_b64 = _capture_screenshot_b64(page)

    try:
        page.evaluate(
            "() => { const h = document.getElementById('presencepulse-ai-hud'); if (h) h.style.opacity = '1'; }"
        )
    except Exception:
        pass

    update_agent_hud(page, current_action, current_finding, capture_effect=True)
    try:
        page.wait_for_timeout(450)
    except Exception:
        pass
    return shot_b64


def run_vision_channel_agent(
    page: Any,
    channel_name: str,
    goal: str,
    max_steps: int,
    api_keys: List[Tuple[str, str]],
    initial_finding: str = "",
    audit_id: str = "",
    runtime_diag: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    screenshots: List[str] = []
    findings: List[str] = []
    navigation_log: List[Dict[str, Any]] = []
    visited_page_signals: List[Dict[str, Any]] = []
    cta_tests: List[Dict[str, Any]] = []
    history: List[Dict[str, Any]] = []
    current_finding = initial_finding

    for step_idx in range(1, max_steps + 1):
        if detect_page_gate(page) == "verification":
            findings.append(f"{channel_name} hit a human verification gate; paused automatic inspection cleanly.")
            break

        shot_b64 = capture_clean_screenshot_with_effect(
            page,
            f"[{channel_name}] Capturing visual snapshot (Step {step_idx}/{max_steps})",
            current_finding,
        )
        if shot_b64:
            screenshots.append(shot_b64)
        clickables = _extract_clickable_elements(page)
        current_url = page.url

        update_agent_hud(
            page,
            f"[{channel_name}] Gemini Vision analyzing screen (Step {step_idx}/{max_steps})...",
            current_finding,
        )

        prompt = (
            f"You are a Gemini Vision browser auditor inspecting the '{channel_name}' channel.\n"
            f"Goal: {goal}\n"
            f"Step {step_idx} of {max_steps}. Current URL: {current_url}\n"
            f"Prior steps: {json.dumps(history)}\n"
            f"Visible clickable elements: {json.dumps(clickables)}\n\n"
            "Inspect the attached viewport screenshot and decide ONE next action. "
            "Return ONLY valid JSON matching one of:\n"
            '- {"action": "click_text", "target": "<exact visible button/link text>", "reason": "..."}\n'
            '- {"action": "goto", "target": "<full url>", "reason": "..."}\n'
            '- {"action": "scroll_down", "reason": "..."}\n'
            '- {"action": "hover_first_post", "reason": "..."}\n'
            '- {"action": "dismiss_modal", "reason": "..."}\n'
            '- {"action": "done_channel", "findings": ["concise visual/UX/content finding", ...], "reason": "..."}\n'
        )
        parts: List[Dict[str, Any]] = [{"text": prompt}]
        if shot_b64:
            parts.append({"inlineData": {"mimeType": "image/jpeg", "data": shot_b64}})

        try:
            decision = call_gemini_cascade_sync(parts, api_keys, response_mime_type="application/json")
        except Exception as exc:
            navigation_log.append(
                {
                    "channel": channel_name,
                    "action": "agent_error",
                    "url": current_url,
                    "status": 0,
                    "note": f"Step {step_idx}: Gemini vision decision failed ({str(exc)[:100]})",
                }
            )
            break

        action = (decision.get("action") or "done_channel").strip()
        target = (decision.get("target") or "").strip()
        reason = (decision.get("reason") or "").strip()

        if action == "done_channel":
            step_findings = decision.get("findings") or []
            if isinstance(step_findings, list):
                findings.extend([str(f) for f in step_findings if f])
            if findings:
                current_finding = findings[-1][:140]
            update_agent_hud(
                page,
                f"[{channel_name}] Completed visual inspection",
                current_finding or reason[:140],
            )
            navigation_log.append(
                {
                    "channel": channel_name,
                    "action": "done_channel",
                    "url": current_url,
                    "status": 200,
                    "note": f"Step {step_idx}: {reason or 'Channel inspection complete.'}",
                }
            )
            break

        update_agent_hud(
            page,
            f"AI Action ({action}): {reason or target}"[:140],
            current_finding,
        )
        push_progress(
            audit_id,
            channel_name,
            f"{channel_name}: {action}{(' -> ' + target) if target else ''} ({reason[:60]})",
        )

        status_code = 200
        exec_note = reason
        interaction_outcome = ""
        try:
            if action == "click_text" and target:
                before_url = page.url
                before_state = page.evaluate(
                    "() => ({len: (document.body?.innerText || '').trim().length, dialogs: document.querySelectorAll('dialog[open], [role=\"dialog\"], iframe').length})"
                )
                err_before = len((runtime_diag or {}).get("console_errors", [])) + len((runtime_diag or {}).get("page_errors", []))

                clear_overlays_and_wait(page, wait_for_content=False)
                locator = page.get_by_text(target, exact=False).first
                locator.wait_for(state="visible", timeout=6000)
                locator.scroll_into_view_if_needed(timeout=4000)
                locator.click(timeout=5000)
                try:
                    page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                page.wait_for_timeout(400)

                after_url = page.url
                after_state = page.evaluate(
                    "() => ({len: (document.body?.innerText || '').trim().length, dialogs: document.querySelectorAll('dialog[open], [role=\"dialog\"], iframe').length})"
                )
                err_after = len((runtime_diag or {}).get("console_errors", [])) + len((runtime_diag or {}).get("page_errors", []))
                if after_url != before_url:
                    interaction_outcome = "navigated_to_new_page"
                elif after_state.get("dialogs", 0) > before_state.get("dialogs", 0):
                    interaction_outcome = "opened_modal_or_embed"
                elif abs(after_state.get("len", 0) - before_state.get("len", 0)) > 80:
                    interaction_outcome = "updated_dom_content"
                elif err_after > err_before:
                    interaction_outcome = "triggered_js_error"
                else:
                    interaction_outcome = "no_visible_change"

                if channel_name == "Website":
                    cta_tests.append(
                        {
                            "target": target[:60],
                            "before_url": before_url,
                            "after_url": after_url,
                            "outcome": interaction_outcome,
                            "errors_triggered": max(0, err_after - err_before),
                        }
                    )
                    exec_note = f"{reason} [Outcome: {interaction_outcome}]"
            elif action == "goto" and target:
                abs_target = urljoin(current_url, target)
                resp = safe_goto(page, abs_target)
                status_code = resp.status if resp else 200
            elif action == "scroll_down":
                page.evaluate("window.scrollBy(0, Math.round(window.innerHeight * 0.8))")
                page.wait_for_timeout(800)
            elif action == "hover_first_post":
                post_loc = page.locator('article a, main a[href*="/p/"], main a[href*="/reel/"]').first
                post_loc.wait_for(state="visible", timeout=5000)
                post_loc.scroll_into_view_if_needed(timeout=4000)
                post_loc.hover(timeout=4000)
                page.wait_for_timeout(800)
            elif action == "dismiss_modal":
                clear_overlays_and_wait(page, wait_for_content=False)
            else:
                exec_note = f"Unsupported/empty action '{action}'; stopping channel."
                navigation_log.append(
                    {
                        "channel": channel_name,
                        "action": action,
                        "url": page.url,
                        "status": 0,
                        "note": f"Step {step_idx}: {exec_note}",
                    }
                )
                break
        except Exception as act_exc:
            status_code = 0
            exec_note = f"{reason} (action '{action}' failed: {str(act_exc)[:90]})"

        current_finding = f"Visited {page.url[:90]}"
        update_agent_hud(
            page,
            f"[{channel_name}] Settled after {action}",
            current_finding,
        )

        history.append({"step": step_idx, "action": action, "target": target, "url": page.url})
        navigation_log.append(
            {
                "channel": channel_name,
                "action": action,
                "url": page.url,
                "status": status_code,
                "note": f"Step {step_idx} ({action}{' -> ' + target if target else ''}): {exec_note}",
            }
        )
        if channel_name == "Website" and action in ("click_text", "goto") and status_code:
            try:
                visited_page_signals.append(_extract_page_signals(page.content(), page.url))
            except Exception:
                pass

    return {
        "screenshots": screenshots,
        "findings": findings,
        "navigation_log": navigation_log,
        "visited_page_signals": visited_page_signals,
        "cta_tests": cta_tests,
    }


PHONE_REGEX = re.compile(
    r"(?:(?:\+|00)\d{1,3}[\s.-]?)?(?:\(?\d{2,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{3,5}(?:[\s.-]?\d{2,4})?"
)
EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

IGNORED_EMAIL_DOMAINS = (
    "example.com",
    "domain.com",
    "email.com",
    "sentry.io",
    "wixpress.com",
    "w3.org",
    "schema.org",
)
IGNORED_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".css", ".js")

IGNORED_EXTERNAL_DOMAINS = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "cdnjs.cloudflare.com",
    "cdn.jsdelivr.net",
    "unpkg.com",
    "w3.org",
    "schema.org",
    "xmlns.com",
)

BOOKING_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "Calendly": ("calendly.com", "assets.calendly.com"),
    "Cal.com": ("https://cal.com/", "https://www.cal.com/", "app.cal.com"),
    "Acuity Scheduling": ("acuityscheduling.com", "squarespacescheduling.com"),
    "Square Appointments": ("squareup.com/appointments", "square.site/book"),
    "Fresha": ("fresha.com",),
    "Vagaro": ("vagaro.com",),
    "Mindbody": ("mindbodyonline.com", "healcode.com"),
    "JaneApp": ("janeapp.com",),
    "Setmore": ("setmore.com",),
    "SimplyBook.me": ("simplybook.me", "simplybook.it"),
    "Zoho Bookings": ("zohobookings", "bookings.zoho"),
    "Amelia (WordPress)": ("wpamelia", "amelia-booking"),
    "Bookly (WordPress)": ("bookly",),
    "OpenTable": ("opentable.com",),
    "Resy": ("resy.com",),
    "Toast / BentoBox": ("toasttab.com", "getbento.com"),
    "SevenRooms": ("sevenrooms.com",),
    "Petpooja / DotPe / Thrive": ("petpooja", "dotpe.in", "thrivenow.in"),
    "ChowNow": ("chownow.com",),
    "Cloudbeds": ("cloudbeds.com", "hotels.cloudbeds.com"),
    "eZee / Yanolja": ("ezeeabsolute", "ezeereservation", "book.ezeetechnosys"),
    "STAAH": ("staah.net", "staah.com"),
    "Little Hotelier": ("littlehotelier.com",),
    "Lodgify": ("lodgify.com",),
    "Guesty": ("guesty.com",),
    "Sirvoy": ("sirvoy.com",),
    "Bookeo": ("bookeo.com",),
    "FareHarbor": ("fareharbor.com",),
    "Checkfront": ("checkfront.com",),
    "Rezdy": ("rezdy.com",),
    "HubSpot Meetings": ("meetings.hubspot.com",),
    "Practo / Zocdoc / Telehealth": ("practo.com/consult", "zocdoc.com", "simplepractice.com", "phreesia.com", "doctolib."),
    "LMS / Course Portal": ("teachable.com", "thinkific.com", "kajabi.com", "podia.com", "graphy.com", "classplusapp.com", "moodle"),
    "Typeform / Jotform / Tally": ("typeform.com", "jotform.com", "tally.so", "docs.google.com/forms"),
    "Matterport / Virtual Tour": ("my.matterport.com", "kuula.co"),
}

OTA_REDIRECT_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "Airbnb": ("airbnb.com", "airbnb.co."),
    "Booking.com": ("booking.com",),
    "MakeMyTrip": ("makemytrip.com",),
    "Goibibo": ("goibibo.com",),
    "Agoda": ("agoda.com",),
    "Expedia": ("expedia.com",),
    "TripAdvisor": ("tripadvisor.",),
    "Zomato": ("zomato.com",),
    "Swiggy": ("swiggy.com",),
    "UberEats / DoorDash": ("ubereats.com", "doordash.com"),
    "Practo": ("practo.com",),
    "Justdial / IndiaMART": ("justdial.com", "indiamart.com"),
}

PAYMENT_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "Stripe": ("js.stripe.com", "checkout.stripe.com", "stripe.com/pay"),
    "Razorpay": ("checkout.razorpay.com", "razorpay.com", "rzp.io"),
    "PayPal": ("paypal.com/sdk", "paypalobjects.com", "paypal.me"),
    "Square Payments": ("web.squarecdn.com", "squareup.com"),
    "Cashfree": ("sdk.cashfree.com", "cashfree.com"),
    "PayU": ("payu.in", "secure.payu"),
    "PhonePe": ("phonepe.com", "mercury.phonepe"),
    "Paytm": ("securegw.paytm.in", "paytm.com"),
    "Instamojo": ("instamojo.com", "imjo.in"),
    "CCAvenue": ("ccavenue.com",),
    "Shopify Checkout": ("cdn.shopify.com", "myshopify.com", "/checkouts/"),
    "WooCommerce Checkout": ("wc-ajax", "woocommerce", "woocommerce-checkout"),
    "BigCommerce / Magento": ("bigcommerce.com", "mage/cookies", "magento"),
    "Ecwid": ("app.ecwid.com", "ecwid.com"),
    "Adyen": ("adyen.com",),
    "Braintree": ("braintreegateway.com",),
    "Klarna": ("klarna.com",),
    "Paddle / Chargebee / Recurly": ("cdn.paddle.com", "js.chargebee.com", "js.recurly.com"),
    "Lemon Squeezy / Gumroad": ("lemonsqueezy.com", "gumroad.com"),
    "UPI Deep Link": ("upi://pay",),
}

AUTOMATION_CHAT_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "WhatsApp Chat / Widget": ("wa.me/", "api.whatsapp.com", "whatsapp-widget", "getbutton.io"),
    "Intercom": ("widget.intercom.io", "intercomcdn.com"),
    "Crisp Chat": ("client.crisp.chat",),
    "Tawk.to": ("embed.tawk.to",),
    "Zendesk": ("static.zdassets.com", "zendesk.com/embeddable"),
    "Freshchat / Freshsales": ("wchat.freshchat.com", "freshworks.com"),
    "Tidio": ("code.tidio.co",),
    "Drift": ("js.driftt.com",),
    "HubSpot CRM / Chat": ("js.hs-scripts.com", "hs-analytics.net", "hubspot.com"),
    "Zoho SalesIQ / CRM": ("salesiq.zoho", "zoho.com/crm"),
    "Salesforce / Pipedrive": ("force.com", "salesforce.com", "pipedrive.com", "leadbooster"),
    "LeadSquared": ("leadsquared.com",),
    "Mailchimp / Klaviyo / Brevo": ("chimpstatic.com", "list-manage.com", "static.klaviyo.com", "sibautomation.com", "brevo.com"),
    "ManyChat / Botpress / Voiceflow": ("manychat.com", "botpress.cloud", "voiceflow.com"),
    "Auth / Customer Portal": ("auth0.com", "clerk.com", "clerk.accounts"),
}

ANALYTICS_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "Google Analytics 4 (GA4)": ("googletagmanager.com/gtag/js", "gtag("),
    "Google Tag Manager": ("googletagmanager.com/gtm.js", "gtm-"),
    "Meta / Facebook Pixel": ("connect.facebook.net", "fbq("),
    "Microsoft Clarity": ("clarity.ms/tag",),
    "Hotjar": ("static.hotjar.com",),
    "Plausible": ("plausible.io/js",),
    "PostHog / Mixpanel": ("posthog.com", "us.i.posthog.com", "cdn.mxpnl.com"),
}

CMS_FRAMEWORK_SIGNATURES: Dict[str, Tuple[str, ...]] = {
    "Next.js": ("__next_data__", "/_next/static"),
    "Nuxt.js / Astro / SvelteKit": ("/_nuxt/", "astro-island", "__sveltekit"),
    "Shopify": ("cdn.shopify.com", "shopify.theme"),
    "WordPress": ("/wp-content/", "/wp-includes/"),
    "WooCommerce": ("woocommerce", "/wp-content/plugins/woocommerce"),
    "Webflow": ("website-files.com", "data-wf-site"),
    "Wix": ("static.wixstatic.com", "wixsite.com"),
    "Squarespace": ("squarespace.com", "static1.squarespace.com"),
    "Framer": ("framerusercontent.com", "framer.com"),
    "Duda / GoDaddy": ("irp.cdn-website.com", "wsimg.com"),
    "Ghost": ("ghost.io", "content/images/size"),
    "React / Vite": ("/assets/index-", "data-reactroot", 'id="root"'),
}


def _classify_internal_link(href: str, text: str) -> str:
    combined = f"{urlparse(href).path} {text}".lower()
    if any(k in combined for k in ("book", "reserv", "appoint", "schedule", "slot", "availability", "demo", "trial", "quote", "rfq", "enroll", "admissions")):
        return "booking"
    if any(k in combined for k in ("contact", "reach", "location", "visit", "find-us", "support")):
        return "contact"
    if any(k in combined for k in ("price", "pricing", "tariff", "rate", "plans", "menu", "room", "package", "shop", "product", "store", "cart", "checkout", "catalog")):
        return "pricing"
    if any(k in combined for k in ("service", "feature", "solution", "offering", "treatment", "amenit", "course", "doctor", "listing", "propert")):
        return "services"
    if any(k in combined for k in ("about", "story", "team", "our-story", "who-we-are", "case-stud", "portfolio")):
        return "about"
    if any(k in combined for k in ("faq", "question", "help", "docs", "documentation", "guide")):
        return "faq"
    if any(k in combined for k in ("privacy", "terms", "refund", "cancellation", "policy", "security", "compliance")):
        return "legal"
    return "other"


def _normalize_phone(raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw).strip(" .,-|")
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) < 10 or len(digits) > 15:
        return ""
    # Skip obvious non-phone numeric strings like years/dates or repeating digits
    if len(set(digits)) <= 2:
        return ""
    if re.fullmatch(r"(19|20)\d{6,8}", digits):
        return ""
    return cleaned


def _extract_page_signals(html: str, page_url: str) -> Dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")
    lower_html = html.lower()

    meta_desc = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    meta_vp = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)})
    meta_robots = soup.find("meta", attrs={"name": re.compile(r"^robots$", re.I)})
    canonical = soup.find("link", attrs={"rel": re.compile(r"canonical", re.I)})
    imgs = soup.find_all("img")

    schema_types: List[str] = []
    schema_objects: List[Dict[str, Any]] = []
    addresses: List[str] = []

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            raw_json = json.loads(script.string or "{}")
            items = raw_json if isinstance(raw_json, list) else [raw_json]
            for item in items:
                if isinstance(item, dict):
                    t = item.get("@type")
                    if isinstance(t, list):
                        schema_types.extend([str(x) for x in t])
                    elif t:
                        schema_types.append(str(t))
                    addr = item.get("address")
                    if isinstance(addr, dict):
                        addr_str = ", ".join(
                            str(addr.get(k, "")).strip()
                            for k in ("streetAddress", "addressLocality", "addressRegion", "postalCode", "addressCountry")
                            if addr.get(k)
                        )
                        if addr_str:
                            addresses.append(addr_str)
                    elif isinstance(addr, str) and addr.strip():
                        addresses.append(addr.strip())
                    schema_objects.append(
                        {
                            k: item[k]
                            for k in ("@type", "name", "telephone", "email", "priceRange", "openingHours", "address")
                            if k in item
                        }
                    )
                    for g in item.get("@graph", []) or []:
                        if isinstance(g, dict) and g.get("@type"):
                            schema_types.append(str(g.get("@type")))
        except Exception:
            continue

    for addr_tag in soup.find_all("address"):
        txt = re.sub(r"\s+", " ", addr_tag.get_text(" ", strip=True))
        if txt and len(txt) > 8:
            addresses.append(txt[:200])

    body_text = re.sub(r"\s+", " ", soup.body.get_text(" ", strip=True)) if soup.body else ""

    phones: List[str] = []
    emails: List[str] = []
    whatsapp_links: List[str] = []
    maps_links: List[str] = []
    social_links: Dict[str, List[str]] = {
        "instagram": [],
        "facebook": [],
        "youtube": [],
        "linkedin": [],
        "x_twitter": [],
        "google_maps": [],
    }

    base_netloc = urlparse(page_url).netloc.lower()
    seen_internal = set()
    internal_links: List[Dict[str, str]] = []
    external_links: List[Dict[str, str]] = []
    seen_external = set()
    dead_ctas: List[Dict[str, str]] = []
    pdf_links: List[Dict[str, str]] = []

    cta_keywords = (
        "book", "order", "buy", "pay", "reserve", "schedule", "quote",
        "enroll", "contact", "get started", "sign up", "demo", "menu", "pricing",
    )

    for a in soup.find_all("a", href=True):
        raw_href = (a.get("href") or "").strip()
        link_text = re.sub(r"\s+", " ", a.get_text(" ", strip=True))[:80]
        if (
            not raw_href
            or raw_href == "#"
            or raw_href.lower().startswith("javascript:")
        ):
            has_modal_hook = bool(
                a.get("onclick")
                or a.get("data-bs-toggle")
                or a.get("data-toggle")
                or a.get("data-target")
            )
            if (
                link_text
                and not has_modal_hook
                and any(kw in link_text.lower() for kw in cta_keywords)
            ):
                dead_ctas.append({"text": link_text, "href": raw_href or "(empty)", "page_url": page_url})
            continue
        if raw_href.startswith("#"):
            continue

        if raw_href.lower().startswith("tel:"):
            norm = _normalize_phone(raw_href[4:])
            if norm:
                phones.append(norm)
            continue

        if raw_href.lower().startswith("mailto:"):
            em = raw_href[7:].split("?")[0].strip()
            if em and "@" in em:
                emails.append(em.lower())
            continue

        abs_href = urljoin(page_url, raw_href).split("#")[0]
        parsed_href = urlparse(abs_href)
        if parsed_href.scheme not in ("http", "https"):
            if raw_href.lower().startswith("upi://"):
                external_links.append({"text": link_text or "UPI Link", "href": raw_href[:120]})
            continue

        hl = abs_href.lower()
        host = parsed_href.netloc.lower()

        if "wa.me/" in hl or "api.whatsapp.com" in hl or "whatsapp.com/send" in hl:
            whatsapp_links.append(abs_href)
            # Also pull phone if present in wa.me/<digits>
            m_wa = re.search(r"wa\.me/(\d{10,15})", hl)
            if m_wa:
                phones.append(f"+{m_wa.group(1)}")

        if "instagram.com/" in hl and not any(x in hl for x in ("/p/", "/reel/")):
            social_links["instagram"].append(abs_href)
        elif "facebook.com/" in hl or "fb.com/" in hl:
            social_links["facebook"].append(abs_href)
        elif "youtube.com/" in hl or "youtu.be/" in hl:
            social_links["youtube"].append(abs_href)
        elif "linkedin.com/" in hl:
            social_links["linkedin"].append(abs_href)
        elif "twitter.com/" in hl or "x.com/" in hl:
            social_links["x_twitter"].append(abs_href)
        elif any(m in hl for m in ("google.com/maps", "maps.google.", "goo.gl/maps", "maps.app.goo.gl")):
            social_links["google_maps"].append(abs_href)
            maps_links.append(abs_href)

        if host == base_netloc:
            if hl.endswith(".pdf"):
                pdf_links.append({"text": link_text or "PDF Document", "href": abs_href[:180]})
            elif abs_href.rstrip("/") != page_url.rstrip("/") and abs_href not in seen_internal:
                if not any(hl.endswith(ext) for ext in IGNORED_IMAGE_EXTS):
                    seen_internal.add(abs_href)
                    internal_links.append(
                        {
                            "text": link_text,
                            "href": abs_href,
                            "category": _classify_internal_link(abs_href, link_text),
                        }
                    )
        else:
            if hl.endswith(".pdf"):
                pdf_links.append({"text": link_text or "External PDF", "href": abs_href[:180]})
            elif not any(ign in host for ign in IGNORED_EXTERNAL_DOMAINS) and abs_href not in seen_external:
                seen_external.add(abs_href)
                external_links.append({"text": link_text, "href": abs_href[:180]})

    # Extract phone numbers and emails from visible text
    for match in PHONE_REGEX.finditer(body_text):
        candidate = match.group(0)
        # Require at least one separator, parenthesis, or '+' or Indian/mobile 10-digit prefix to cut false positives
        if any(ch in candidate for ch in ("+", "-", "(", " ")) or len(re.sub(r"\D", "", candidate)) == 10:
            norm = _normalize_phone(candidate)
            if norm:
                phones.append(norm)

    for match in EMAIL_REGEX.finditer(body_text):
        em = match.group(0).lower()
        if not any(dom in em for dom in IGNORED_EMAIL_DOMAINS) and not em.endswith(IGNORED_IMAGE_EXTS):
            emails.append(em)

    # Extract forms and classify intent
    forms: List[Dict[str, Any]] = []
    for form in soup.find_all("form"):
        action = (form.get("action") or "").strip()
        method = (form.get("method") or "get").upper()
        fields: List[str] = []
        field_types: List[str] = []
        for inp in form.find_all(["input", "select", "textarea"]):
            itype = (inp.get("type") or inp.name or "text").lower()
            if itype == "hidden":
                continue
            fname = inp.get("name") or inp.get("placeholder") or inp.get("id") or itype
            fields.append(f"{str(fname)[:30]}({itype})")
            field_types.append(f"{fname} {itype}".lower())

        submit_btn = form.find(["button", "input"], attrs={"type": re.compile(r"submit", re.I)}) or form.find("button")
        submit_text = re.sub(r"\s+", " ", submit_btn.get_text(" ", strip=True))[:40] if submit_btn else ""
        blob = f"{action} {' '.join(field_types)} {submit_text}".lower()
        if any(k in blob for k in ("pay", "card", "stripe", "razorpay", "checkout")):
            purpose = "payment"
        elif any(k in blob for k in ("date", "check-in", "checkin", "checkout", "book", "reserv", "guest", "room", "slot", "appoint")):
            purpose = "booking"
        elif any(k in blob for k in ("search", "query", "q(")):
            purpose = "search"
        elif any(k in blob for k in ("subscribe", "newsletter")):
            purpose = "newsletter"
        elif any(k in blob for k in ("login", "password", "signin")):
            purpose = "login"
        elif fields:
            purpose = "contact"
        else:
            purpose = "unknown"

        forms.append(
            {
                "page_url": page_url,
                "action": action[:100],
                "method": method,
                "purpose_hint": purpose,
                "fields": fields[:10],
                "submit_text": submit_text,
            }
        )

    scripts_and_iframes: List[str] = []
    mixed_content_urls: List[str] = []
    is_https_page = page_url.lower().startswith("https://")
    for tag in soup.find_all(["script", "iframe"], src=True):
        src = (tag.get("src") or "").strip()
        if src:
            scripts_and_iframes.append(src[:220])
            if is_https_page and src.lower().startswith("http://"):
                mixed_content_urls.append(src[:160])
            if tag.name == "iframe" and any(m in src.lower() for m in ("google.com/maps", "maps.google.")):
                maps_links.append(src[:220])
    if is_https_page:
        for img in imgs:
            isrc = (img.get("src") or "").strip()
            if isrc.lower().startswith("http://"):
                mixed_content_urls.append(isrc[:160])

    # Accessibility basics
    html_lang = (soup.html.get("lang") or "").strip() if soup.html else ""
    label_fors = {
        (lbl.get("for") or "").strip()
        for lbl in soup.find_all("label")
        if lbl.get("for")
    }
    inputs_missing_label = 0
    for inp in soup.find_all(["input", "select", "textarea"]):
        itype = (inp.get("type") or "").lower()
        if itype in ("hidden", "submit", "button", "reset"):
            continue
        iid = (inp.get("id") or "").strip()
        has_lbl = bool(
            (iid and iid in label_fors)
            or inp.get("aria-label")
            or inp.get("aria-labelledby")
            or inp.find_parent("label")
        )
        if not has_lbl:
            inputs_missing_label += 1

    buttons_without_label = 0
    for btn in soup.find_all("button"):
        btxt = re.sub(r"\s+", " ", btn.get_text(" ", strip=True))
        if not btxt and not (btn.get("aria-label") or btn.get("title")):
            buttons_without_label += 1

    # Extract concise script/marker signatures present on this page
    sig_sources = " ".join(scripts_and_iframes).lower() + " " + lower_html[:120000]
    og_title = soup.find("meta", attrs={"property": "og:title"})
    og_desc = soup.find("meta", attrs={"property": "og:description"})
    og_img = soup.find("meta", attrs={"property": "og:image"})
    favicon = soup.find("link", attrs={"rel": re.compile(r"icon", re.I)})

    return {
        "url": page_url,
        "title": (soup.title.string or "").strip() if soup.title else "",
        "meta_description": (meta_desc.get("content", "") if meta_desc else "").strip(),
        "viewport": (meta_vp.get("content", "") if meta_vp else "").strip(),
        "robots_meta": (meta_robots.get("content", "") if meta_robots else "").strip(),
        "canonical_url": (canonical.get("href", "") if canonical else "").strip(),
        "open_graph_complete": bool(og_title and og_desc and og_img),
        "favicon_found": bool(favicon and favicon.get("href")),
        "html_lang": html_lang,
        "mixed_content_urls": mixed_content_urls[:8],
        "inputs_missing_label": inputs_missing_label,
        "buttons_without_label": buttons_without_label,
        "h1s": [re.sub(r"\s+", " ", h.get_text(" ", strip=True)) for h in soup.find_all("h1")][:5],
        "h2s": [re.sub(r"\s+", " ", h.get_text(" ", strip=True)) for h in soup.find_all("h2")][:10],
        "total_images": len(imgs),
        "missing_image_alts": sum(1 for img in imgs if not (img.get("alt") or "").strip()),
        "schema_types": sorted(set(schema_types)),
        "schema_objects": schema_objects[:4],
        "phones": phones,
        "emails": emails,
        "whatsapp_links": whatsapp_links,
        "addresses": addresses,
        "maps_links": maps_links,
        "social_links": social_links,
        "internal_links": internal_links[:50],
        "external_links": external_links[:35],
        "dead_ctas": dead_ctas[:10],
        "pdf_links": pdf_links[:10],
        "forms": forms[:10],
        "scripts_and_iframes": scripts_and_iframes[:40],
        "script_count": len(scripts_and_iframes),
        "sig_blob": sig_sources,
        "visible_text": body_text,
    }


def _match_signatures(sig_blob: str, signature_map: Dict[str, Tuple[str, ...]]) -> List[str]:
    found: List[str] = []
    for name, markers in signature_map.items():
        if any(m in sig_blob for m in markers):
            found.append(name)
    return found


def deep_crawl_subpages_sync(
    website_url: str,
    homepage_signals: Dict[str, Any],
    sitemap_urls: Optional[List[str]] = None,
    max_pages: int = 10,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Fetch high-value internal pages (nav + sitemap.xml) in parallel; flag JS-rendered SPA shells."""
    priority_order = ("booking", "pricing", "contact", "services", "about", "faq", "legal", "other")
    links = list(homepage_signals.get("internal_links", []) or [])
    known_hrefs = {l.get("href", "").rstrip("/") for l in links}
    for sm_url in sitemap_urls or []:
        if sm_url.rstrip("/") not in known_hrefs:
            known_hrefs.add(sm_url.rstrip("/"))
            links.append(
                {
                    "text": "",
                    "href": sm_url,
                    "category": _classify_internal_link(sm_url, ""),
                }
            )

    picked: List[str] = []
    picked_set = {website_url.rstrip("/")}
    for cat in priority_order:
        for item in links:
            if len(picked) >= max_pages:
                break
            if item.get("category") != cat:
                continue
            href = item.get("href", "")
            norm = href.rstrip("/")
            if href and norm not in picked_set:
                picked_set.add(norm)
                picked.append(href)
        if len(picked) >= max_pages:
            break

    subpage_signals: List[Dict[str, Any]] = []
    broken_links: List[Dict[str, Any]] = []
    js_shell_urls: List[str] = []
    if not picked:
        return subpage_signals, broken_links, js_shell_urls

    def _fetch_one(client: httpx.Client, target_url: str) -> Tuple[str, Optional[int], Optional[Dict[str, Any]], str, bool]:
        try:
            r = client.get(target_url)
            if r.status_code >= 400:
                return (target_url, r.status_code, None, f"HTTP {r.status_code}", False)
            ctype = r.headers.get("content-type", "").lower()
            if "html" not in ctype and "text" not in ctype:
                return (target_url, r.status_code, None, "", False)
            sigs = _extract_page_signals(r.text, str(r.url))
            is_js_shell = len(sigs.get("visible_text", "")) < 120 and sigs.get("script_count", 0) > 0
            return (target_url, r.status_code, sigs, "", is_js_shell)
        except Exception as exc:
            return (target_url, None, None, str(exc)[:120], False)

    with httpx.Client(
        timeout=7.0,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 (compatible; DigiAuditDeepScraper/1.0)"},
    ) as client:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(_fetch_one, client, u) for u in picked]
            for fut in as_completed(futures):
                u, status, sigs, err, is_js_shell = fut.result()
                if sigs is not None:
                    if is_js_shell:
                        js_shell_urls.append(str(sigs.get("url") or u))
                    else:
                        subpage_signals.append(sigs)
                elif err:
                    broken_links.append({"url": u, "status": status or 0, "error": err})

    return subpage_signals, broken_links, js_shell_urls


def merge_website_deep_scrape(
    website_url: str,
    page_signals_list: List[Dict[str, Any]],
    broken_links: List[Dict[str, Any]],
    robots_llms: Optional[Dict[str, Any]] = None,
    perf_mobile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Deduplicate and synthesize full-site telemetry for the LLM & UI."""
    dedup_pages: Dict[str, Dict[str, Any]] = {}
    for ps in page_signals_list:
        key = ps.get("url", "").rstrip("/")
        if key and key not in dedup_pages:
            dedup_pages[key] = ps

    phones: List[str] = []
    seen_phone_digits = set()
    emails: List[str] = []
    seen_emails = set()
    whatsapp_links: List[str] = []
    addresses: List[str] = []
    maps_links: List[str] = []
    social_links: Dict[str, List[str]] = {
        "instagram": [],
        "facebook": [],
        "youtube": [],
        "linkedin": [],
        "x_twitter": [],
        "google_maps": [],
    }
    forms: List[Dict[str, Any]] = []
    external_links: List[Dict[str, str]] = []
    seen_ext = set()
    dead_ctas: List[Dict[str, str]] = []
    seen_dead = set()
    pdf_links: List[Dict[str, str]] = []
    seen_pdfs = set()
    categorized_internal_pages: Dict[str, List[str]] = {}
    combined_sig_parts: List[str] = []
    combined_text_parts: List[str] = []
    scraped_pages_summary: List[Dict[str, Any]] = []
    all_h2s: List[str] = []
    og_complete = False
    favicon_found = False
    html_lang = ""
    mixed_content_urls: List[str] = []
    inputs_missing_label = 0
    buttons_without_label = 0

    for ps in dedup_pages.values():
        og_complete = og_complete or bool(ps.get("open_graph_complete"))
        favicon_found = favicon_found or bool(ps.get("favicon_found"))
        if not html_lang and ps.get("html_lang"):
            html_lang = str(ps.get("html_lang"))
        for mc in ps.get("mixed_content_urls", []):
            if mc not in mixed_content_urls:
                mixed_content_urls.append(mc)
        inputs_missing_label += int(ps.get("inputs_missing_label") or 0)
        buttons_without_label += int(ps.get("buttons_without_label") or 0)
        for ph in ps.get("phones", []):
            d = re.sub(r"\D", "", ph)[-10:]
            if d and d not in seen_phone_digits:
                seen_phone_digits.add(d)
                phones.append(ph)
        for em in ps.get("emails", []):
            if em not in seen_emails:
                seen_emails.add(em)
                emails.append(em)
        for wa in ps.get("whatsapp_links", []):
            if wa not in whatsapp_links:
                whatsapp_links.append(wa)
        for ad in ps.get("addresses", []):
            if ad not in addresses:
                addresses.append(ad)
        for mp in ps.get("maps_links", []):
            if mp not in maps_links:
                maps_links.append(mp)
        for s_key, s_vals in (ps.get("social_links") or {}).items():
            for v in s_vals:
                if v not in social_links[s_key]:
                    social_links[s_key].append(v)
        forms.extend(ps.get("forms", []))
        for ext in ps.get("external_links", []):
            eh = ext.get("href", "")
            if eh and eh not in seen_ext:
                seen_ext.add(eh)
                external_links.append(ext)
        for dc in ps.get("dead_ctas", []):
            k = (dc.get("text", ""), dc.get("page_url", ""))
            if k not in seen_dead:
                seen_dead.add(k)
                dead_ctas.append(dc)
        for pf in ps.get("pdf_links", []):
            phref = pf.get("href", "")
            if phref and phref not in seen_pdfs:
                seen_pdfs.add(phref)
                pdf_links.append(pf)
        for link in ps.get("internal_links", []):
            cat = link.get("category", "other")
            bucket = categorized_internal_pages.setdefault(cat, [])
            if link.get("href") and link["href"] not in bucket and len(bucket) < 10:
                bucket.append(link["href"])
        all_h2s.extend(ps.get("h2s", []))
        combined_sig_parts.append(ps.get("sig_blob", ""))
        combined_text_parts.append(ps.get("visible_text", ""))

        text_limit = 2200 if ps.get("url", "").rstrip("/") == website_url.rstrip("/") else 950
        scraped_pages_summary.append(
            {
                "url": ps.get("url", ""),
                "title": ps.get("title", ""),
                "h1s": ps.get("h1s", []),
                "text_excerpt": ps.get("visible_text", "")[:text_limit],
            }
        )

    full_sig_blob = " ".join(combined_sig_parts)
    full_text_lower = " ".join(combined_text_parts).lower()

    detected_booking_tools = _match_signatures(full_sig_blob, BOOKING_SIGNATURES)
    detected_ota_links = _match_signatures(full_sig_blob, OTA_REDIRECT_SIGNATURES)
    detected_payment_gateways = _match_signatures(full_sig_blob, PAYMENT_SIGNATURES)
    detected_automation_and_chat = _match_signatures(full_sig_blob, AUTOMATION_CHAT_SIGNATURES)
    detected_analytics = _match_signatures(full_sig_blob, ANALYTICS_SIGNATURES)
    detected_tech_stack = _match_signatures(full_sig_blob, CMS_FRAMEWORK_SIGNATURES)

    has_booking_form = any(f.get("purpose_hint") == "booking" for f in forms)
    has_payment_form = any(f.get("purpose_hint") == "payment" for f in forms)
    has_contact_form = any(f.get("purpose_hint") == "contact" for f in forms)

    trust_signals = {
        "uses_https": website_url.lower().startswith("https://"),
        "has_embedded_map": len(maps_links) > 0,
        "has_open_graph": og_complete,
        "has_favicon": favicon_found,
        "has_sitemap_xml": bool((robots_llms or {}).get("sitemap_found")),
        "has_pricing_or_tariffs": bool(
            categorized_internal_pages.get("pricing")
            or re.search(r"(₹|\$|€|£|\binr\b|\busd\b)\s?\d", full_text_lower)
        ),
        "has_faq_section": bool(
            categorized_internal_pages.get("faq") or "frequently asked" in full_text_lower or "faq" in full_text_lower
        ),
        "has_testimonials_or_reviews": any(
            k in full_text_lower for k in ("testimonial", "reviews", "what our guests say", "what clients say", "rated ")
        ),
        "has_privacy_or_terms": bool(
            categorized_internal_pages.get("legal")
            or "privacy policy" in full_text_lower
            or "terms & conditions" in full_text_lower
            or "terms of service" in full_text_lower
        ),
        "has_cancellation_or_refund_policy": any(
            k in full_text_lower for k in ("cancellation policy", "refund policy", "return policy")
        ),
    }

    return {
        "pages_scraped_count": len(scraped_pages_summary),
        "phones": phones[:12],
        "emails": emails[:10],
        "whatsapp_links": whatsapp_links[:6],
        "addresses": addresses[:5],
        "maps_links": maps_links[:5],
        "social_links": {k: v[:4] for k, v in social_links.items() if v},
        "categorized_internal_pages": categorized_internal_pages,
        "external_links": external_links[:35],
        "dead_ctas": dead_ctas[:8],
        "pdf_links": pdf_links[:8],
        "forms_summary": forms[:12],
        "capabilities": {
            "detected_booking_tools": detected_booking_tools,
            "detected_ota_links": detected_ota_links,
            "has_interactive_booking_form": has_booking_form,
            "detected_payment_gateways": detected_payment_gateways,
            "has_payment_form": has_payment_form,
            "has_contact_form": has_contact_form,
            "detected_automation_and_chat": detected_automation_and_chat,
            "detected_analytics": detected_analytics,
            "detected_tech_stack": detected_tech_stack,
        },
        "trust_signals": trust_signals,
        "accessibility": {
            "html_lang": html_lang or None,
            "inputs_missing_label": inputs_missing_label,
            "buttons_without_label": buttons_without_label,
            "mixed_content_count": len(mixed_content_urls),
            "mixed_content_samples": mixed_content_urls[:5],
        },
        "performance_and_mobile": perf_mobile or {},
        "broken_internal_links": broken_links[:10],
        "top_headings_h2": list(dict.fromkeys(all_h2s))[:18],
        "scraped_pages_summary": scraped_pages_summary[:10],
    }


def _inspect_performance_and_mobile(context: Any, page: Any) -> Tuple[Dict[str, Any], str]:
    """Measure desktop load timing + emulate 390x844 mobile viewport via CDP and capture screenshot."""
    metrics: Dict[str, Any] = {
        "ttfb_ms": None,
        "dom_content_loaded_ms": None,
        "full_load_ms": None,
        "resource_count": 0,
        "desktop_horizontal_overflow": False,
        "mobile_inner_width": None,
        "mobile_horizontal_overflow": False,
        "small_tap_targets_count": 0,
        "tiny_text_detected": False,
    }
    mobile_b64 = ""
    try:
        desktop_perf = page.evaluate(
            """() => {
              const nav = performance.getEntriesByType('navigation')[0];
              const resources = performance.getEntriesByType('resource') || [];
              return {
                ttfb_ms: nav ? Math.round(nav.responseStart - nav.requestStart) : null,
                dom_content_loaded_ms: nav && nav.domContentLoadedEventEnd > 0 ? Math.round(nav.domContentLoadedEventEnd - nav.startTime) : null,
                full_load_ms: nav && nav.loadEventEnd > 0 ? Math.round(nav.loadEventEnd - nav.startTime) : null,
                resource_count: resources.length,
                desktop_horizontal_overflow: document.documentElement.scrollWidth > window.innerWidth + 2
              };
            }"""
        )
        if isinstance(desktop_perf, dict):
            metrics.update(desktop_perf)
    except Exception:
        pass

    cdp = None
    try:
        cdp = context.new_cdp_session(page)
        cdp.send(
            "Emulation.setDeviceMetricsOverride",
            {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True},
        )
        page.wait_for_timeout(550)
        mob_eval = page.evaluate(
            """() => {
              const vw = window.innerWidth;
              const sw = document.documentElement.scrollWidth;
              let smallTargets = 0;
              for (const el of document.querySelectorAll('a, button, [role="button"]')) {
                const r = el.getBoundingClientRect();
                if (r.width > 0 && r.height > 0 && r.top >= 0 && r.top <= 900) {
                  if (r.height < 32 || r.width < 32) smallTargets++;
                }
              }
              const bodySize = parseFloat(getComputedStyle(document.body).fontSize || '16');
              return {
                mobile_inner_width: vw,
                mobile_horizontal_overflow: sw > vw + 4,
                small_tap_targets_count: smallTargets,
                tiny_text_detected: bodySize < 13
              };
            }"""
        )
        if isinstance(mob_eval, dict):
            metrics.update(mob_eval)
        mobile_b64 = capture_clean_screenshot_with_effect(
            page,
            "Capturing Mobile (390x844) responsive snapshot",
            f"Mobile width: {metrics.get('mobile_inner_width')}px | Overflow: {'Yes' if metrics.get('mobile_horizontal_overflow') else 'None'}",
        )
    except Exception:
        pass
    finally:
        if cdp is not None:
            try:
                cdp.send("Emulation.clearDeviceMetricsOverride")
                cdp.detach()
                page.wait_for_timeout(250)
            except Exception:
                pass

    return metrics, mobile_b64


def _build_dynamic_website_goal(
    req: AuditRequest,
    website_data: Dict[str, Any],
    homepage_signals: Dict[str, Any],
) -> str:
    hints = " ".join(
        [
            req.business_name or "",
            req.business_description or "",
            website_data.get("title") or "",
            " ".join(website_data.get("h1s") or []),
            " ".join(homepage_signals.get("h2s") or [])[:400],
        ]
    ).lower()

    if any(k in hints for k in ("saas", "software", "platform", "api", "cloud", "ai ", "app", "crm", "dashboard")):
        domain_focus = "pricing tiers, free trial / demo signup, login portal, documentation, and product clarity"
    elif any(k in hints for k in ("hotel", "homestay", "resort", "villa", "stay", "hostel", "bnb", "lodge")):
        domain_focus = "room/stay catalog, transparent tariffs, instant automated booking/payment engine vs. manual inquiry, and contact/location details"
    elif any(k in hints for k in ("restaurant", "cafe", "bakery", "bistro", "kitchen", "food", "dining")):
        domain_focus = "digital HTML menu (vs. PDF), table reservation, direct online ordering/delivery, hours, and location"
    elif any(k in hints for k in ("clinic", "hospital", "doctor", "dental", "therapy", "health", "medical", "salon", "spa")):
        domain_focus = "service/treatment list, transparent fees, instant online appointment scheduling, practitioner credentials, and contact info"
    elif any(k in hints for k in ("shop", "store", "ecommerce", "cart", "collection", "buy", "apparel", "furniture", "jewel")):
        domain_focus = "product browsing/filters, cart & modern payment gateway checkout, shipping/return policies, and reviews"
    elif any(k in hints for k in ("course", "academy", "school", "institute", "coaching", "training", "university")):
        domain_focus = "course curriculum, fees, LMS/student portal, admission/enrollment flow, and placement/testimonials"
    elif any(k in hints for k in ("real estate", "property", "homes", "apartments", "builders", "realtor")):
        domain_focus = "property listings/filters, floor plans/virtual tours, site-visit scheduling, and verified contact info"
    elif any(k in hints for k in ("manufactur", "wholesale", "industrial", "b2b", "logistics", "agency", "consult")):
        domain_focus = "service/product catalog, RFQ/quote request or discovery call scheduling, case studies, and lead-capture automation"
    else:
        domain_focus = "primary offering clarity, pricing/packages, core conversion/checkout/booking CTA flows, and contact/trust completeness"

    return (
        f"Audit {req.business_name}'s website UX, modernity, and end-to-end customer journey. "
        f"Prioritize inspecting {domain_focus}. Test the primary CTA buttons, navigation links, forms, or payment/booking "
        "flows visible on the site, and truthfully report both strengths (if well-built/automated) and real friction/gaps."
    )


def _compute_nap_consistency(
    business_name: str,
    website_url: str,
    deep_scrape: Dict[str, Any],
    ig_data: Dict[str, Any],
    fb_browser_data: Dict[str, Any],
    gbp_data: Dict[str, Any],
) -> Dict[str, Any]:
    web_phones = deep_scrape.get("phones", []) or []
    web_digits = {re.sub(r"\D", "", p)[-10:] for p in web_phones if len(re.sub(r"\D", "", p)) >= 10}

    ig_blob = f"{ig_data.get('header_bio_text', '')} {ig_data.get('og_description', '')}"
    fb_blob = f"{fb_browser_data.get('title', '')} {fb_browser_data.get('visible_text_sample', '')}"
    gbp_blob = f"{gbp_data.get('title', '')} {gbp_data.get('visible_text_sample', '')}"

    def _digits_in_text(txt: str) -> set:
        return {re.sub(r"\D", "", m)[-10:] for m in re.findall(r"[\d\s\-+()]{10,18}", txt) if len(re.sub(r"\D", "", m)) >= 10}

    ig_digits = _digits_in_text(ig_blob)
    fb_digits = _digits_in_text(fb_blob)
    gbp_digits = _digits_in_text(gbp_blob)

    domain_root = urlparse(website_url).netloc.lower().lstrip("www.") if website_url else ""

    notes: List[str] = []
    if web_digits and gbp_digits:
        if web_digits & gbp_digits:
            notes.append("Phone number matches between Website and Google Business Profile.")
        else:
            notes.append("Phone mismatch or unverified phone difference between Website and Google results.")
    if domain_root and ig_data.get("checked"):
        if domain_root in ig_blob.lower() or ig_data.get("has_external_link"):
            notes.append("Instagram profile includes an external website link.")
        else:
            notes.append("Instagram bio appears to be missing a clickable website link.")
    if domain_root and gbp_data.get("checked"):
        if domain_root in gbp_blob.lower():
            notes.append("Website domain appears in Google Business / search listing.")

    return {
        "business_name": business_name,
        "website_domain": domain_root,
        "website_phones": web_phones[:5],
        "phone_matched_on_gbp": bool(web_digits & gbp_digits) if (web_digits and gbp_digits) else None,
        "phone_matched_on_ig": bool(web_digits & ig_digits) if (web_digits and ig_digits) else None,
        "phone_matched_on_fb": bool(web_digits & fb_digits) if (web_digits and fb_digits) else None,
        "website_link_in_ig": bool(ig_data.get("has_external_link")),
        "consistency_notes": notes,
    }


def _extract_gbp_signals(gbp_soup: BeautifulSoup, body_text: str) -> Dict[str, Any]:
    """Extract star rating, review count, hours, category, and phone hints from Google GBP / SERP."""
    rating = None
    review_count = None
    m_rat = re.search(r"\b([1-4]\.\d|5\.0)\s*(?:★|stars?|out of 5|\([\d,]+\))", body_text, re.I)
    if m_rat:
        try:
            rating = float(m_rat.group(1))
        except Exception:
            pass

    m_rev = re.search(r"\(([\d,]+)\)\s*(?:·|Google reviews?|$)|\b([\d,]+)\s+Google reviews?\b", body_text, re.I)
    if m_rev:
        raw_cnt = (m_rev.group(1) or m_rev.group(2) or "").replace(",", "")
        if raw_cnt.isdigit():
            review_count = int(raw_cnt)

    hours_match = re.search(
        r"(Open\s+(?:24 hours|now|⋅\s*Closes[^·\n]+)|Closed\s*⋅\s*Opens[^·\n]+|Hours:\s*[^\n]{5,60})",
        body_text,
        re.I,
    )
    gbp_phones = []
    for m in PHONE_REGEX.finditer(body_text):
        p = _normalize_phone(m.group(0))
        if p and p not in gbp_phones:
            gbp_phones.append(p)

    return {
        "star_rating": rating,
        "review_count": review_count,
        "hours_detected": hours_match.group(1)[:90] if hours_match else "",
        "phones_in_gbp": gbp_phones[:3],
    }


def _extract_website_telemetry(page: Any, website_url: str, response: Any) -> Dict[str, Any]:
    html = page.content()
    soup = BeautifulSoup(html, "html.parser")

    meta_desc = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    meta_vp = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.I)})
    meta_robots = soup.find("meta", attrs={"name": re.compile(r"^robots$", re.I)})
    imgs = soup.find_all("img")

    schema_types: List[str] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            raw_json = json.loads(script.string or "{}")
            items = raw_json if isinstance(raw_json, list) else [raw_json]
            for item in items:
                if isinstance(item, dict):
                    t = item.get("@type")
                    if isinstance(t, list):
                        schema_types.extend([str(x) for x in t])
                    elif t:
                        schema_types.append(str(t))
                    for g in item.get("@graph", []) or []:
                        if isinstance(g, dict) and g.get("@type"):
                            schema_types.append(str(g.get("@type")))
        except Exception:
            continue

    body_text = soup.body.get_text(" ", strip=True) if soup.body else ""
    base_netloc = urlparse(website_url).netloc
    seen_links = set()
    internal_links: List[Dict[str, str]] = []
    for a in soup.find_all("a", href=True):
        abs_href = urljoin(website_url, a["href"]).split("#")[0]
        parsed_href = urlparse(abs_href)
        if (
            parsed_href.scheme in ("http", "https")
            and parsed_href.netloc == base_netloc
            and abs_href.rstrip("/") != website_url.rstrip("/")
            and abs_href not in seen_links
        ):
            seen_links.add(abs_href)
            internal_links.append({"text": a.get_text(" ", strip=True)[:60], "href": abs_href})

    return {
        "url": website_url,
        "reachable": bool(response and response.status < 400),
        "status_code": response.status if response else None,
        "title": (soup.title.string or "").strip() if soup.title else "",
        "meta_description": (meta_desc.get("content", "") if meta_desc else "").strip(),
        "viewport": (meta_vp.get("content", "") if meta_vp else "").strip(),
        "robots_meta": (meta_robots.get("content", "") if meta_robots else "").strip(),
        "h1s": [h.get_text(" ", strip=True) for h in soup.find_all("h1")][:5],
        "total_images": len(imgs),
        "missing_image_alts": sum(1 for img in imgs if not (img.get("alt") or "").strip()),
        "schema_types": sorted(set(schema_types)),
        "visible_text_sample": re.sub(r"\s+", " ", body_text)[:2500],
        "internal_links": internal_links[:30],
    }


def is_instagram_authenticated(context: Any, page: Any) -> bool:
    try:
        cookies = context.cookies("https://www.instagram.com")
        has_sessionid = any(
            c.get("name") == "sessionid" and bool(str(c.get("value", "")).strip())
            for c in cookies
        )
        if not has_sessionid:
            return False

        current = page.url.lower()
        if any(k in current for k in ("accounts/login", "challenge", "two_factor")):
            return False

        if page.locator('input[name="username"]').first.is_visible():
            return False
        if page.locator('input[name="password"]').first.is_visible():
            return False
        return True
    except Exception:
        return False


def _is_ig_nav_visible(page: Any) -> bool:
    try:
        return page.locator(
            'svg[aria-label="Home"], a[href="/"], svg[aria-label="Search"]'
        ).first.is_visible()
    except Exception:
        return False


def _build_chrome_launch_kwargs(show_browser: bool) -> Dict[str, Any]:
    return {
        "user_data_dir": str(IG_SESSION_DIR),
        "channel": "chrome",
        "headless": not show_browser,
        "no_viewport": show_browser,
        "viewport": None if show_browser else {"width": 1280, "height": 720},
        "ignore_default_args": ["--enable-automation", "--no-sandbox"],
        "args": (
            [
                "--start-fullscreen",
                "--disable-infobars",
            ]
            if show_browser
            else []
        ),
    }


def _sync_run_sequential_browser_audit(
    payload: AuditRequest,
    website_url: str,
    robots_llms: Dict[str, Any],
    api_keys: List[Tuple[str, str]],
) -> Dict[str, Any]:
    _ensure_win32_proactor_policy()
    IG_SESSION_DIR.mkdir(parents=True, exist_ok=True)

    website_data: Dict[str, Any] = {"url": website_url, **robots_llms}
    ig_username = extract_ig_username(payload.instagram_handle)
    ig_data: Dict[str, Any] = {
        "username": ig_username,
        "profile_url": f"https://www.instagram.com/{ig_username}/" if ig_username else "",
        "checked": False,
        "login_redirect": False,
        "title": "",
        "og_description": "",
        "header_bio_text": "",
        "has_external_link": False,
        "error": "",
    }
    gbp_data: Dict[str, Any] = {
        "url": normalize_url(payload.gbp_url),
        "searched_via_google": not bool(normalize_url(payload.gbp_url)),
        "checked": False,
        "title": "",
        "visible_text_sample": "",
        "error": "",
    }
    fb_browser_data: Dict[str, Any] = {
        "url": normalize_url(payload.facebook_url),
        "checked": False,
        "login_wall": False,
        "title": "",
        "og_description": "",
        "visible_text_sample": "",
        "error": "",
    }

    web_screenshot_b64 = ""
    mobile_screenshot_b64 = ""
    ig_screenshot_b64 = ""
    fb_screenshot_b64 = ""
    gbp_screenshot_b64 = ""
    all_findings: List[str] = []
    all_nav_logs: List[Dict[str, Any]] = []
    cta_tests: List[Dict[str, Any]] = []
    runtime_diag: Dict[str, Any] = {
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
        "http_error_responses": [],
    }

    with browser_lock:
        context = None
        try:
            with sync_playwright() as p:
                context = p.chromium.launch_persistent_context(
                    **_build_chrome_launch_kwargs(payload.show_browser)
                )
                page = context.pages[0] if context.pages else context.new_page()
                page.set_default_timeout(15000)

                # --- Stage 1: Website ---
                if website_url:
                    def _on_console(msg: Any) -> None:
                        try:
                            if msg.type == "error" and len(runtime_diag["console_errors"]) < 15:
                                txt = (msg.text or "")[:200]
                                if txt and txt not in runtime_diag["console_errors"]:
                                    runtime_diag["console_errors"].append(txt)
                        except Exception:
                            pass

                    def _on_pageerror(err: Any) -> None:
                        try:
                            if len(runtime_diag["page_errors"]) < 10:
                                txt = str(err)[:200]
                                if txt and txt not in runtime_diag["page_errors"]:
                                    runtime_diag["page_errors"].append(txt)
                        except Exception:
                            pass

                    def _on_req_failed(req: Any) -> None:
                        try:
                            if len(runtime_diag["failed_requests"]) < 12:
                                runtime_diag["failed_requests"].append(
                                    {
                                        "url": (req.url or "")[:150],
                                        "resource_type": req.resource_type,
                                        "failure": str(req.failure or "failed")[:80],
                                    }
                                )
                        except Exception:
                            pass

                    def _on_response(res: Any) -> None:
                        try:
                            if res.status >= 400 and len(runtime_diag["http_error_responses"]) < 12:
                                runtime_diag["http_error_responses"].append(
                                    {"url": (res.url or "")[:150], "status": res.status}
                                )
                        except Exception:
                            pass

                    page.on("console", _on_console)
                    page.on("pageerror", _on_pageerror)
                    page.on("requestfailed", _on_req_failed)
                    page.on("response", _on_response)

                    try:
                        push_progress(payload.audit_id or "", "Website", "Scanning website UX, speed & runtime errors...")
                        resp = safe_goto(page, website_url)
                        update_agent_hud(page, "Waiting for splash/modals & inspecting DOM...")
                        clear_overlays_and_wait(page, wait_for_content=True)

                        gate = detect_page_gate(page)
                        if gate == "verification":
                            website_data["blocked_by_verification"] = True
                            if payload.show_browser:
                                push_progress(
                                    payload.audit_id or "",
                                    "Website",
                                    "Human verification gate on website; waiting up to 45s if you complete it in Chrome...",
                                )
                                update_agent_hud(
                                    page,
                                    "Human verification detected on website",
                                    "Complete it manually in Chrome within 45s if you wish, or wait to continue.",
                                )
                                for _ in range(22):
                                    if detect_page_gate(page) != "verification":
                                        website_data["blocked_by_verification"] = False
                                        clear_overlays_and_wait(page, wait_for_content=True)
                                        break
                                    page.wait_for_timeout(2000)

                        homepage_html = page.content()
                        homepage_signals = _extract_page_signals(homepage_html, page.url)
                        website_data.update(_extract_website_telemetry(page, website_url, resp))

                        push_progress(
                            payload.audit_id or "",
                            "Website",
                            "Deep-scraping subpages, sitemap, contacts & tech stack...",
                        )
                        update_agent_hud(
                            page,
                            "Deep-scraping subpages, sitemap, contacts & tech stack...",
                        )
                        subpage_signals, broken_links, js_shell_urls = deep_crawl_subpages_sync(
                            website_url,
                            homepage_signals,
                            sitemap_urls=robots_llms.get("sitemap_urls", []),
                            max_pages=10,
                        )

                        web_finding = (
                            f"Title {'OK' if website_data.get('title') else 'Missing'} | "
                            f"H1s: {len(website_data.get('h1s', []))} | "
                            f"Schemas: {len(website_data.get('schema_types', []))} | "
                            f"Subpages: {len(subpage_signals)}"
                        )
                        if not website_data.get("blocked_by_verification"):
                            web_screenshot_b64 = capture_clean_screenshot_with_effect(
                                page,
                                "Capturing Website desktop snapshot",
                                web_finding,
                            )

                        push_progress(
                            payload.audit_id or "",
                            "Website",
                            "Testing mobile responsiveness (390x844) & load performance...",
                        )
                        perf_mobile, mobile_screenshot_b64 = _inspect_performance_and_mobile(context, page)

                        dynamic_goal = _build_dynamic_website_goal(payload, website_data, homepage_signals)
                        web_agent = run_vision_channel_agent(
                            page,
                            channel_name="Website",
                            goal=dynamic_goal,
                            max_steps=4,
                            api_keys=api_keys,
                            initial_finding=web_finding,
                            audit_id=payload.audit_id or "",
                            runtime_diag=runtime_diag,
                        )
                        cta_tests = web_agent.get("cta_tests", [])

                        visited_urls = {
                            ps.get("url", "").rstrip("/")
                            for ps in [homepage_signals] + web_agent.get("visited_page_signals", [])
                        }
                        spa_subpage_signals: List[Dict[str, Any]] = []
                        for js_url in js_shell_urls:
                            if len(spa_subpage_signals) >= 2:
                                break
                            if js_url.rstrip("/") in visited_urls:
                                continue
                            try:
                                push_progress(
                                    payload.audit_id or "",
                                    "Website",
                                    f"Rendering JS subpage in Chrome: {js_url[:60]}...",
                                )
                                safe_goto(page, js_url)
                                clear_overlays_and_wait(page, wait_for_content=True)
                                spa_subpage_signals.append(_extract_page_signals(page.content(), page.url))
                                visited_urls.add(js_url.rstrip("/"))
                            except Exception:
                                continue

                        deep_scrape = merge_website_deep_scrape(
                            website_url,
                            [homepage_signals]
                            + web_agent.get("visited_page_signals", [])
                            + spa_subpage_signals
                            + subpage_signals,
                            broken_links,
                            robots_llms=robots_llms,
                            perf_mobile=perf_mobile,
                        )
                        website_data["deep_scrape"] = deep_scrape
                        if (
                            len(website_data.get("visible_text_sample", "")) < 150
                            and len(web_agent.get("screenshots", [])) > 1
                            and not website_data.get("blocked_by_verification")
                        ):
                            web_screenshot_b64 = web_agent["screenshots"][-1]
                        all_findings.extend(web_agent["findings"])
                        all_nav_logs.extend(web_agent["navigation_log"])
                    except Exception as exc:
                        website_data["error"] = str(exc)[:300]
                    finally:
                        for ev, fn in (
                            ("console", _on_console),
                            ("pageerror", _on_pageerror),
                            ("requestfailed", _on_req_failed),
                            ("response", _on_response),
                        ):
                            try:
                                page.remove_listener(ev, fn)
                            except Exception:
                                pass

                # --- Stage 2: Instagram ---
                if ig_username:
                    try:
                        push_progress(payload.audit_id or "", "Instagram", "Checking Instagram session...")
                        safe_goto(page, "https://www.instagram.com/")
                        update_agent_hud(page, "Checking Instagram session...")
                        clear_overlays_and_wait(page, wait_for_content=False)

                        if not is_instagram_authenticated(context, page):
                            if not payload.show_browser:
                                context.close()
                                context = None
                                context = p.chromium.launch_persistent_context(
                                    **_build_chrome_launch_kwargs(True)
                                )
                                page = context.pages[0] if context.pages else context.new_page()
                                page.set_default_timeout(15000)
                                safe_goto(page, "https://www.instagram.com/")
                                clear_overlays_and_wait(page, wait_for_content=False)

                            print("[IG LOGIN REQUIRED] Waiting for user to log in and reach the Instagram Home feed...")
                            push_progress(
                                payload.audit_id or "",
                                "Instagram",
                                "Waiting for user login/OTP on Instagram...",
                            )
                            update_agent_hud(
                                page,
                                "Waiting for user login/OTP on Instagram...",
                                "Complete sign-in in this Chrome window; auditing resumes automatically.",
                            )
                            feed_ready = False
                            for _ in range(120):  # 120 * 2s = 240s
                                try:
                                    if is_instagram_authenticated(context, page) and _is_ig_nav_visible(page):
                                        feed_ready = True
                                        break
                                except Exception:
                                    pass
                                page.wait_for_timeout(2000)

                            if not feed_ready:
                                ig_data["login_redirect"] = True
                                ig_data["error"] = "Timed out waiting for Instagram login/OTP."
                            else:
                                # Allow Chrome to flush sessionid and IndexedDB to ./ig_session.
                                page.wait_for_timeout(3000)

                        if not ig_data["error"]:
                            push_progress(
                                payload.audit_id or "",
                                "Instagram",
                                f"Inspecting Instagram @{ig_username} profile & engagement...",
                            )
                            safe_goto(page, ig_data["profile_url"])
                            update_agent_hud(
                                page,
                                f"Inspecting Instagram @{ig_username} bio & posts...",
                            )
                            clear_overlays_and_wait(page, wait_for_content=True)

                            if "accounts/login" in page.url.lower():
                                ig_data["login_redirect"] = True

                            html = page.content()
                            soup = BeautifulSoup(html, "html.parser")
                            ig_data["title"] = (soup.title.string or "").strip() if soup.title else ""
                            og_desc = soup.find("meta", attrs={"property": "og:description"})
                            ig_data["og_description"] = (
                                og_desc.get("content", "") if og_desc else ""
                            ).strip()

                            header = soup.find("header")
                            if header:
                                ig_data["header_bio_text"] = re.sub(
                                    r"\s+", " ", header.get_text(" ", strip=True)
                                )[:600]
                                ext_links = [
                                    a.get("href", "")
                                    for a in header.find_all("a", href=True)
                                    if "l.instagram.com" in a.get("href", "")
                                    or (
                                        a.get("href", "").startswith("http")
                                        and "instagram.com" not in a.get("href", "")
                                    )
                                ]
                                ig_data["has_external_link"] = len(ext_links) > 0

                            ig_finding = (
                                f"@{ig_username} loaded | "
                                f"External link: {'Yes' if ig_data['has_external_link'] else 'Missing'}"
                            )
                            ig_screenshot_b64 = capture_clean_screenshot_with_effect(
                                page,
                                "Capturing Instagram profile snapshot",
                                ig_finding,
                            )
                            ig_data["checked"] = True

                            ig_agent = run_vision_channel_agent(
                                page,
                                channel_name="Instagram",
                                goal=(
                                    f"Inspect @{ig_username}'s bio clarity, branding, and scroll/hover posts "
                                    "to check engagement (likes/views)."
                                ),
                                max_steps=3,
                                api_keys=api_keys,
                                initial_finding=ig_finding,
                                audit_id=payload.audit_id or "",
                            )
                            all_findings.extend(ig_agent["findings"])
                            all_nav_logs.extend(ig_agent["navigation_log"])
                    except Exception as exc:
                        ig_data["error"] = str(exc)[:300]

                # --- Stage 2.5: Facebook Page (if provided) ---
                if fb_browser_data["url"]:
                    try:
                        push_progress(
                            payload.audit_id or "",
                            "Facebook",
                            "Inspecting Facebook business page...",
                        )
                        safe_goto(page, fb_browser_data["url"])
                        update_agent_hud(page, "Inspecting Facebook page...")
                        clear_overlays_and_wait(page, wait_for_content=False)

                        fb_html = page.content()
                        fb_soup = BeautifulSoup(fb_html, "html.parser")
                        fb_browser_data["title"] = (fb_soup.title.string or "").strip() if fb_soup.title else ""
                        fb_og = fb_soup.find("meta", attrs={"property": "og:description"})
                        fb_browser_data["og_description"] = (fb_og.get("content", "") if fb_og else "").strip()
                        fb_body = fb_soup.body.get_text(" ", strip=True) if fb_soup.body else ""
                        fb_browser_data["visible_text_sample"] = re.sub(r"\s+", " ", fb_body)[:1500]
                        fb_browser_data["login_wall"] = any(
                            k in page.url.lower() for k in ("login", "checkpoint")
                        ) or ("log in or sign up" in fb_browser_data["visible_text_sample"].lower())
                        fb_browser_data["checked"] = True
                        fb_screenshot_b64 = capture_clean_screenshot_with_effect(
                            page,
                            "Capturing Facebook page snapshot",
                            fb_browser_data["title"][:80] or "Facebook loaded",
                        )
                    except Exception as exc:
                        fb_browser_data["error"] = str(exc)[:250]

                # --- Stage 3: Google Business Profile / Single Clean Search Fallback ---
                if payload.business_name.strip():
                    try:
                        push_progress(
                            payload.audit_id or "",
                            "Google Business Profile",
                            "Checking Google Business Profile & Search Knowledge Panel...",
                        )
                        if gbp_data["url"]:
                            safe_goto(page, gbp_data["url"])
                            update_agent_hud(page, "Inspecting Google Business Profile...")
                        else:
                            # Single clean search URL avoids extra click/form round-trips to Google Search.
                            search_url = f"https://www.google.com/search?q={quote_plus(payload.business_name.strip())}&hl=en"
                            safe_goto(page, search_url)
                            update_agent_hud(
                                page,
                                f"Checking Google results for '{payload.business_name}'...",
                            )

                        gate = detect_page_gate(page)
                        if gate == "consent":
                            clear_overlays_and_wait(page, wait_for_content=False)
                            gate = detect_page_gate(page)

                        if gate == "verification":
                            if payload.show_browser:
                                push_progress(
                                    payload.audit_id or "",
                                    "Google Business Profile",
                                    "Google showed human verification. Complete it manually in Chrome within 45s if you wish, or wait to skip GBP cleanly...",
                                )
                                update_agent_hud(
                                    page,
                                    "Google human verification detected",
                                    "Complete verification manually in Chrome within 45s to include GBP, or wait to continue without it.",
                                )
                                for _ in range(22):
                                    if detect_page_gate(page) != "verification":
                                        gate = detect_page_gate(page)
                                        break
                                    page.wait_for_timeout(2000)

                        if gate == "verification":
                            gbp_data["blocked_by_verification"] = True
                            gbp_data["checked"] = False
                            gbp_data["error"] = (
                                "Google Search triggered human verification ('unusual traffic'); "
                                "GBP inspection was skipped cleanly without guessing."
                            )
                            push_progress(
                                payload.audit_id or "",
                                "Google Business Profile",
                                "Google verification active — skipping GBP cleanly and finishing audit.",
                            )
                        else:
                            clear_overlays_and_wait(page, wait_for_content=True)
                            gbp_html = page.content()
                            gbp_soup = BeautifulSoup(gbp_html, "html.parser")
                            gbp_data["title"] = (gbp_soup.title.string or "").strip() if gbp_soup.title else ""
                            gbp_body = gbp_soup.body.get_text(" ", strip=True) if gbp_soup.body else ""
                            gbp_body_clean = re.sub(r"\s+", " ", gbp_body)
                            gbp_data["visible_text_sample"] = gbp_body_clean[:2000]
                            gbp_data["structured"] = _extract_gbp_signals(gbp_soup, gbp_body_clean)
                            gbp_data["checked"] = True

                            s_gbp = gbp_data["structured"]
                            gbp_finding = (
                                f"Rating: {s_gbp.get('star_rating') or '—'} | "
                                f"Reviews: {s_gbp.get('review_count') if s_gbp.get('review_count') is not None else '—'}"
                            )
                            gbp_screenshot_b64 = capture_clean_screenshot_with_effect(
                                page,
                                "Capturing Google Business Profile snapshot",
                                gbp_finding,
                            )

                            # Only run multi-step clicks when inspecting a direct Google Maps / GBP URL (avoid clicking around on Google Search).
                            if gbp_data["url"]:
                                gbp_agent = run_vision_channel_agent(
                                    page,
                                    channel_name="Google Business Profile",
                                    goal=(
                                        f"Inspect {payload.business_name}'s Google Business Profile "
                                        "for ratings, reviews, hours, and contact completeness."
                                    ),
                                    max_steps=2,
                                    api_keys=api_keys,
                                    initial_finding=gbp_finding,
                                    audit_id=payload.audit_id or "",
                                )
                                all_findings.extend(gbp_agent["findings"])
                                all_nav_logs.extend(gbp_agent["navigation_log"])
                    except Exception as exc:
                        gbp_data["error"] = str(exc)[:300]
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass

    nap_consistency = _compute_nap_consistency(
        payload.business_name,
        website_url,
        website_data.get("deep_scrape", {}),
        ig_data,
        fb_browser_data,
        gbp_data,
    )

    runtime_diag["cta_tests"] = cta_tests

    return {
        "website_data": website_data,
        "ig_data": ig_data,
        "fb_browser_data": fb_browser_data,
        "gbp_browser_data": gbp_data,
        "nap_consistency": nap_consistency,
        "runtime_diagnostics": runtime_diag,
        "web_screenshot_b64": web_screenshot_b64,
        "mobile_screenshot_b64": mobile_screenshot_b64,
        "ig_screenshot_b64": ig_screenshot_b64,
        "fb_screenshot_b64": fb_screenshot_b64,
        "gbp_screenshot_b64": gbp_screenshot_b64,
        "agent_findings": all_findings,
        "agent_nav_logs": all_nav_logs,
    }


def build_multimodal_prompt(
    req: AuditRequest,
    website_data: Dict[str, Any],
    ig_data: Dict[str, Any],
    fb_data: Dict[str, Any],
    gbp_http_data: Dict[str, Any],
    gbp_browser_data: Dict[str, Any],
    agent_findings: List[str],
    agent_nav_logs: List[Dict[str, Any]],
    nap_consistency: Optional[Dict[str, Any]] = None,
    security_and_dns: Optional[Dict[str, Any]] = None,
    runtime_diagnostics: Optional[Dict[str, Any]] = None,
) -> str:
    deep_scrape = website_data.get("deep_scrape", {})
    website_core = {k: v for k, v in website_data.items() if k != "deep_scrape"}

    schema_instruction = {
        "business_name": req.business_name,
        "business_category": "Detected industry vertical, e.g. Boutique Homestay & Eco-Retreat",
        "overall_health_verdict": "Strong / Well-Established | Solid Foundation, Needs Automation | Needs Foundational Modernization",
        "scores": {"overall": 0, "seo": 0, "aeo": 0, "conversion": 0, "social": 0},
        "summary": "2-3 sentence truthful executive summary grounded in observed capabilities, tech maturity, and digital presence.",
        "what_is_working_well": [
            "Genuine verified strengths (e.g. modern booking widget, complete contact details, fast UX, strong SEO/schema, active social links)"
        ],
        "essential_features_audit": [
            {
                "feature": "Domain-essential capability (e.g. Online Booking & Scheduling Automation, Payment Gateway & Checkout, Lead Capture & WhatsApp/CRM Automation, Contact & Location Completeness, Pricing/Menu Transparency, Trust & Legal Policies)",
                "relevance": "Critical | Recommended | Optional",
                "status": "Modern & Automated | Basic / Partial | Manual / Outdated | Missing | Not Needed",
                "detected_tools": "Exact tools/links/forms observed (e.g. Razorpay, Calendly, WhatsApp link, plain contact form, or None)",
                "assessment": "Truthful explanation of how well this works today vs. whether manual back-and-forth or outdated workflows hurt the business",
                "recommendation": "Practical next step for a small business (or 'Already well covered — keep maintaining' if Modern & Automated)",
            }
        ],
        "website_ux_and_booking": {
            "modernity_verdict": "Assessment of whether the site looks outdated/static vs. modern UX",
            "booking_or_conversion_status": "Automated & Working | Basic Form Only | Manual / Friction | Broken | Missing | Not Applicable",
            "findings": [
                "Specific finding on product/room/service presentation, CTA clarity, payment/booking capability, and tested flows"
            ],
        },
        "missing_on_website": [
            "ONLY real missing details verified across ALL scraped pages (return [] if nothing essential is missing)"
        ],
        "social_visibility_diagnosis": {
            "why_visibility_is_low": [
                "Truthful root causes if reach/discoverability is weak (return [] if social/GBP presence is already strong)"
            ],
            "how_to_grow_visibility": [
                "Practical visibility recommendations (or next-level optimization tips)"
            ],
            "missing_on_social": [
                "Verified missing profile fields across Instagram, Facebook, and Google Business Profile (return [] if complete)"
            ],
        },
        "seo_findings": [
            {
                "title": "SEO check name",
                "description": "Observed finding",
                "tag": "Pass | Warn | Fail",
                "metric": "Short metric",
            }
        ],
        "aeo_findings": [
            {
                "title": "AEO signal",
                "description": "AI discoverability finding",
                "tag": "Ready | Partial | Missing",
                "metric": "Short metric",
            }
        ],
        "action_plan": [
            {
                "title": "Actionable fix",
                "description": "1-2 sentence implementation step",
                "priority": "Critical | High | Medium",
                "channel": "Website | AEO | Instagram | Facebook | GBP",
            }
        ],
        "visual_inspection": {
            "visual_ui_findings": [
                "Specific visual UI / hierarchy / mobile / branding observation from the attached screenshots."
            ]
        },
        "generated_json_ld": "Valid Schema.org JSON-LD string tailored to this business",
        "generated_llms_txt": "Clean Markdown /llms.txt content tailored to this business",
        "cms_fix_guide": {
            "detected_platform": "Detected CMS/framework (e.g. WordPress, Shopify, Next.js, Wix, Custom HTML)",
            "steps": [
                "Concise platform-specific step explaining exactly where/how to apply JSON-LD, /llms.txt, and top fixes"
            ],
        },
    }

    return (
        "You are DigiAudit, an expert Business Technology, Digital Presence, UX Conversion, SEO, AEO (Answer Engine Optimization), "
        "and Social/GBP Auditor.\n"
        "Your users include both small businesses without tech teams (who urgently need to know what is broken, manual, or missing "
        "and what systems matter most for their business) AND well-established businesses with strong tech teams.\n\n"
        "CRITICAL AUDIT PRINCIPLES (STRICT TRUTHFULNESS):\n"
        "1. First identify the business's exact industry/vertical and evaluate what systems genuinely matter for THIS business "
        "(e.g., automated booking + payment gateway for hospitality/salons/clinics; cart + modern payment gateways for D2C/retail; "
        "instant call booking + lead/CRM automation for B2B services; digital menu + reservations/ordering for restaurants).\n"
        "2. Check EVERY detail in Deep Website Scrape Telemetry (phones, emails, WhatsApp, addresses, forms, booking engines, OTA redirects, "
        "payment gateways, chat/CRM automation, analytics, trust/pricing/policy pages, broken links, and all scraped subpage excerpts).\n"
        "3. Distinguish clearly between MODERN AUTOMATED SYSTEMS (zero manual work needed) vs. OLD/MANUAL SYSTEMS (e.g. 'call us to book', "
        "static contact form requiring manual email replies, OTA-only dependency, missing payment gateway where online payment helps).\n"
        "4. DO NOT INVENT PROBLEMS OR FORCE NEGATIVE ITEMS: If a business already has everything covered (modern UX, automated booking/checkout, "
        "payment gateway, complete contacts, strong SEO/schema, active social/GBP), report truthfully! Give high scores (85-98), set "
        "overall_health_verdict to 'Strong / Well-Established', celebrate their strengths in what_is_working_well, and leave "
        "missing_on_website / why_visibility_is_low / missing_on_social / action_plan empty ([]) or minimal.\n"
        "5. Never claim a phone number, booking feature, link, or policy is missing if it appears in Deep Website Scrape Telemetry or scraped subpages.\n\n"
        f"Business Name: {req.business_name}\n"
        f"Business Description: {req.business_description or 'Not provided'}\n"
        f"Website Core SEO/Meta Telemetry: {json.dumps(website_core)}\n"
        f"Deep Website Scrape Telemetry (All Subpages, Contacts, Links, Forms, Booking/Payment/Automation Stack, Speed & Mobile): {json.dumps(deep_scrape)}\n"
        f"Runtime Browser Diagnostics (JS Console Errors, Failed Requests, Interactive CTA Click Outcomes): {json.dumps(runtime_diagnostics or {})}\n"
        f"Security Headers, HTTPS Redirect & Email Auth (SPF/DMARC): {json.dumps(security_and_dns or {})}\n"
        f"Cross-Channel NAP & Link Consistency: {json.dumps(nap_consistency or {})}\n"
        f"Instagram Telemetry: {json.dumps(ig_data)}\n"
        f"Facebook Inspection: {json.dumps(fb_data)}\n"
        f"GBP HTTP Check: {json.dumps(gbp_http_data)}\n"
        f"GBP Browser Inspection (Note: if blocked_by_verification is true, state GBP could not be verified automatically rather than penalizing unfairly): {json.dumps(gbp_browser_data)}\n"
        f"Vision Agent Step Findings: {json.dumps(agent_findings)}\n"
        f"Vision Agent Navigation Log: {json.dumps(agent_nav_logs)}\n"
        "(Attached screenshots may include: Desktop Website, Mobile 390x844 Website, Instagram, Facebook, and Google Business Profile.)\n\n"
        "Return ONLY valid JSON matching the exact schema below. List lengths should reflect reality (e.g. 0-6 items for gap/action lists, "
        "2-6 items for what_is_working_well, 4-8 items for essential_features_audit):\n"
        f"{json.dumps(schema_instruction)}"
    )


@app.get("/api/health")
async def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "gemini_keys_configured": len(get_gemini_keys()),
        "ig_session_exists": IG_SESSION_DIR.exists(),
    }


@app.get("/api/audit/progress/{audit_id}")
async def get_audit_progress(audit_id: str) -> Dict[str, Any]:
    with progress_lock:
        return progress_store.get(
            audit_id,
            {"audit_id": audit_id, "stage": "Starting", "message": "Initializing audit...", "steps": [], "done": False},
        )


@app.post("/api/audit")
async def run_audit(
    payload: AuditRequest,
    mock: bool = Query(default=False, description="Return cached sample_audit.json without calling Gemini"),
) -> Dict[str, Any]:
    api_keys = get_gemini_keys()
    if mock or not api_keys:
        return load_sample_audit(mode="mock", business_name_override=payload.business_name)

    audit_id = payload.audit_id or ""
    push_progress(audit_id, "Pre-flight", "Checking robots.txt, llms.txt & social reachability...")
    website_url = normalize_url(payload.website_url)

    # Lightweight HTTP checks before launching the single sequential Chrome session.
    robots_llms, security_and_dns, fb_data, gbp_http_data = await asyncio.gather(
        check_robots_and_llms(website_url),
        check_security_and_dns(website_url),
        check_lightweight_url("Facebook", payload.facebook_url),
        check_lightweight_url("GBP", payload.gbp_url),
    )

    browser_res = await asyncio.to_thread(
        _sync_run_sequential_browser_audit,
        payload,
        website_url,
        robots_llms,
        api_keys,
    )

    website_data = browser_res["website_data"]
    ig_data = browser_res["ig_data"]
    fb_merged_data = {**fb_data, **(browser_res.get("fb_browser_data") or {})}
    gbp_browser_data = browser_res["gbp_browser_data"]
    nap_consistency = browser_res.get("nap_consistency", {})
    runtime_diagnostics = browser_res.get("runtime_diagnostics", {})
    agent_findings = browser_res["agent_findings"]
    agent_nav_logs = browser_res["agent_nav_logs"]

    push_progress(audit_id, "Synthesis", "Synthesizing business-specific diagnosis with Gemini...")
    prompt_text = build_multimodal_prompt(
        payload,
        website_data,
        ig_data,
        fb_merged_data,
        gbp_http_data,
        gbp_browser_data,
        agent_findings,
        agent_nav_logs,
        nap_consistency=nap_consistency,
        security_and_dns=security_and_dns,
        runtime_diagnostics=runtime_diagnostics,
    )
    parts: List[Dict[str, Any]] = [{"text": prompt_text}]

    for shot in (
        browser_res["web_screenshot_b64"],
        browser_res.get("mobile_screenshot_b64", ""),
        browser_res["ig_screenshot_b64"],
        browser_res["gbp_screenshot_b64"],
    ):
        if shot:
            parts.append({"inlineData": {"mimeType": "image/jpeg", "data": shot}})

    ai_result = await call_gemini_cascade(parts, response_mime_type="application/json")
    visual = ai_result.get("visual_inspection", {}) or {}
    merged_findings = visual.get("visual_ui_findings") or agent_findings

    final_result: Dict[str, Any] = {
        "business_name": ai_result.get("business_name") or payload.business_name,
        "business_category": ai_result.get("business_category") or "Local Business",
        "overall_health_verdict": ai_result.get("overall_health_verdict") or "",
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "mode": "live",
        "scores": ai_result.get(
            "scores", {"overall": 0, "seo": 0, "aeo": 0, "conversion": 0, "social": 0}
        ),
        "summary": ai_result.get("summary", ""),
        "what_is_working_well": ai_result.get("what_is_working_well", []),
        "essential_features_audit": ai_result.get("essential_features_audit", []),
        "website_ux_and_booking": ai_result.get(
            "website_ux_and_booking",
            {"modernity_verdict": "", "booking_or_conversion_status": "Unknown", "findings": []},
        ),
        "missing_on_website": ai_result.get("missing_on_website", []),
        "social_visibility_diagnosis": ai_result.get(
            "social_visibility_diagnosis",
            {"why_visibility_is_low": [], "how_to_grow_visibility": [], "missing_on_social": []},
        ),
        "seo_findings": ai_result.get("seo_findings", []),
        "aeo_findings": ai_result.get("aeo_findings", []),
        "action_plan": ai_result.get("action_plan", []),
        "generated_json_ld": ai_result.get("generated_json_ld", "{}"),
        "generated_llms_txt": ai_result.get("generated_llms_txt", ""),
        "cms_fix_guide": ai_result.get("cms_fix_guide", {"detected_platform": "", "steps": []}),
        "scraped_intelligence": website_data.get("deep_scrape", {}),
        "security_and_dns": security_and_dns,
        "runtime_diagnostics": runtime_diagnostics,
        "gbp_structured": gbp_browser_data.get("structured", {}),
        "gbp_blocked_by_verification": bool(gbp_browser_data.get("blocked_by_verification")),
        "nap_consistency": nap_consistency,
        "visual_inspection": {
            "website_screenshot_b64": browser_res["web_screenshot_b64"],
            "mobile_screenshot_b64": browser_res.get("mobile_screenshot_b64", ""),
            "instagram_screenshot_b64": browser_res["ig_screenshot_b64"],
            "facebook_screenshot_b64": browser_res.get("fb_screenshot_b64", ""),
            "gbp_screenshot_b64": browser_res["gbp_screenshot_b64"],
            "visual_ui_findings": merged_findings,
            "ai_navigation_log": agent_nav_logs,
        },
        "raw_telemetry": {
            "website": website_data,
            "instagram": ig_data,
            "facebook": fb_merged_data,
            "gbp": gbp_browser_data,
        },
    }

    try:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        (RUNS_DIR / "latest_audit.json").write_text(
            json.dumps(final_result, indent=2), encoding="utf-8"
        )
    except Exception:
        pass

    push_progress(audit_id, "Complete", "Audit complete!", done=True)
    return final_result
