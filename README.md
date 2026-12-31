# DigiAudit — AI Digital Presence, UX & AEO Auditor

> **Audit any business across Website UX, SEO, AEO (AI Search), Instagram, Facebook, and Google Business Profile in one sequential Chrome + Multimodal Gemini Vision run.**

DigiAudit is built to give **small businesses** (without dedicated engineering teams) clear, actionable answers on what is manual, broken, or missing—while grading **well-established businesses** truthfully without inventing fake issues.

---

## Why DigiAudit?

Most automated site checkers stop at basic SEO meta tags. DigiAudit goes deeper by combining **live browser automation**, **multi-page scraping**, **runtime diagnostics**, and **Multimodal Gemini Vision**:

- **Sees & clicks like a real customer:** Uses one sequential Google Chrome persistent session with a live `DOM - Agent` HUD overlay, automatically dismissing splash screens and stubborn popups while testing CTAs (`Book Now`, `Pricing`, `Contact`, `Demo`, `Shop`).
- **Distinguishes modern automation from manual friction:** Detects automated booking engines (`Calendly`, `Cloudbeds`, `Fresha`, `OpenTable`, etc.), payment gateways (`Stripe`, `Razorpay`, `PayPal`, `Shopify`, `UPI`), live chat/CRM tools, vs. manual-only workflows (`mailto:`, static contact forms, PDF-only menus, dead `#` buttons).
- **Checks mobile & runtime health:** Emulates a `390×844` mobile viewport via Chrome DevTools Protocol, captures real load times, and records silent browser `console.error`, JS exceptions, and failed API/asset network requests.
- **Verifies trust & deliverability:** Checks HTTPS redirect enforcement, `HSTS`/`CSP` headers, mixed content, accessibility basics, `robots.txt` AI crawlers, `sitemap.xml`, `/llms.txt`, and `SPF`/`DMARC` DNS TXT records so inquiry emails don't land in spam.
- **Truthful scoring (no forced nitpicking):** Evaluates every business relative to its detected vertical (`SaaS`, `Hospitality`, `Restaurants`, `Healthcare`, `E-commerce`, `EdTech`, `Real Estate`, `B2B`, etc.) and highlights what is already working well.
- **Ethical gate handling:** Never bypasses CAPTCHAs or anti-bot gates (`detect_page_gate` pauses cleanly so a user can solve Instagram login/OTP or verification manually in Chrome, or skips that channel honestly).

---

## Architecture

```text
+-------------------------------------------------------------------+
|  React + Vite + Tailwind Frontend (frontend/)                     |
|  - Overview & Editorial Landing Page (LandingPage.jsx)            |
|  - Live Auditor Workspace + 3-Tab Dashboard (WorkspacePage.jsx)   |
|  - Web Speech API voice input, .md & Print/PDF export             |
+---------------------------------+---------------------------------+
                                  |  /api/* proxy -> 127.0.0.1:8000
                                  v
+-------------------------------------------------------------------+
|  FastAPI Backend (backend/main.py)                                |
|                                                                   |
|  1. Pre-flight (async httpx):                                     |
|     robots.txt, /llms.txt, /sitemap.xml, security headers,        |
|     SPF/DMARC (DNS-over-HTTPS), Facebook & GBP reachability       |
|                                                                   |
|  2. Sequential Chrome Audit (Playwright sync_api + threading):    |
|     [Website] -> runtime error listeners + deep multi-page crawl  |
|               -> CDP 390x844 mobile audit + Vision CTA loop       |
|               -> JS SPA fallback rendering                        |
|     [Instagram] -> persistent ./ig_session + manual login wait    |
|     [Facebook]  -> page reachability & public text capture        |
|     [GBP/SERP]  -> single search or direct GBP URL + rating/hours  |
|                                                                   |
|  3. Cross-Channel Synthesis (Multimodal Gemini Cascade):          |
|     GEMINI_DEMO_KEY -> GEMINI_DEV_KEY                             |
|     gemini-3.5-flash-lite -> gemini-3.1-flash-lite -> 2.5-flash   |
+-------------------------------------------------------------------+
```

---

## Project Structure

```text
DigiAudit/
├── backend/
│   ├── main.py                # FastAPI server, deep scraper, Chrome Vision loop, Gemini synthesis
│   ├── requirements.txt       # Python dependencies
│   ├── sample_audit.json      # Anonymized mock fixture for ?mock=true testing
│   ├── .env.example           # API key template (copy to .env)
│   ├── ig_session/            # Auto-created local Chrome profile (gitignored)
│   └── runs/                  # Auto-created live audit outputs (gitignored)
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js         # Proxies /api to http://127.0.0.1:8000
│   └── src/
│       ├── App.jsx            # View state, polling & audit submission
│       ├── index.css          # Typography & design tokens
│       └── components/
│           ├── Navbar.jsx     # Adaptive header + engine health popover
│           ├── LandingPage.jsx
│           ├── WorkspacePage.jsx
│           └── ui/            # Interactive CTA buttons
├── .github/                   # Issue & PR templates
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── LICENSE
└── README.md
```

---

## Prerequisites

- **Python** `3.11+` (tested on `3.13`)
- **Node.js** `18+` & `npm`
- **Google Chrome** installed locally (used by Playwright `channel="chrome"`)
- A **Google Gemini API Key** (free tier works; or use `?mock=true` in the UI with zero API quota)

---

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/Adarsh-709/DigiAudit.git
cd DigiAudit
```

### 2. Backend Setup (`http://127.0.0.1:8000`)

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and add your GEMINI_DEMO_KEY (and optional GEMINI_DEV_KEY)
.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your GEMINI_DEMO_KEY
uvicorn main:app --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup (`http://localhost:5173`)

Open a second terminal from the project root:

**Windows (PowerShell):**
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

**macOS / Linux:**
```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** in your browser and click **Run Audit** (or **Auditor** in the top bar).

> **Tip:** Check **"Use cached mock audit (`?mock=true`)"** in the Auditor view to preview the full dashboard immediately using `backend/sample_audit.json` without using any Gemini API quota.

---

## Environment Variables (`backend/.env`)

| Variable | Required | Description |
| --- | --- | --- |
| `GEMINI_DEMO_KEY` | Yes (for live audits) | Primary Google Gemini API key. If empty, `POST /api/audit` automatically falls back to `sample_audit.json` mock mode. |
| `GEMINI_DEV_KEY` | Optional | Secondary fallback Gemini API key used automatically on `429` / `503` rate-limit cascades. |

---

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Returns backend status, count of configured Gemini keys, and whether `./ig_session` exists. |
| `GET` | `/api/audit/progress/{audit_id}` | Polled by the UI every `800ms` for real-time stage and step updates. |
| `POST` | `/api/audit?mock=false` | Runs the full live audit pipeline (or returns `sample_audit.json` when `mock=true` or no keys are configured). |

### Example `POST /api/audit` Payload

```json
{
  "business_name": "XYZ Homestay",
  "website_url": "https://example.com",
  "instagram_handle": "@xyzhomestay",
  "facebook_url": "",
  "gbp_url": "",
  "business_description": "Boutique mountain homestay in Darjeeling",
  "show_browser": true,
  "audit_id": "optional-uuid"
}
```

---

## Privacy, Sessions & Ethical Automation

- **Local Persistent Session (`backend/ig_session/`):** Created locally when inspecting Instagram. If Instagram prompts for login/OTP/2FA, complete sign-in inside the visible Chrome window and auditing resumes automatically. Never commit `backend/ig_session/` or `backend/.env`.
- **No Anti-Bot Bypassing:** DigiAudit never solves, clicks through, or bypasses CAPTCHAs. If Google Search or a target site presents human verification, `detect_page_gate` notifies the user cleanly and skips the gated channel without fabricating scores.

---

## How to Contribute (Roadmap & Extension Points)

Contributions of all sizes are welcome! Look at [CONTRIBUTING.md](CONTRIBUTING.md) for setup and PR instructions. Great areas to jump into right now:

1. **Add More Industry Tool Signatures (`backend/main.py`):** Expand `BOOKING_SIGNATURES`, `PAYMENT_SIGNATURES`, `AUTOMATION_CHAT_SIGNATURES`, or `CMS_FRAMEWORK_SIGNATURES` for niche verticals (e.g., logistics, legal, fitness, automotive).
2. **Pluggable LLM Backends (`backend/main.py`):** Abstract `call_gemini_cascade` / `call_gemini_cascade_sync` so contributors can plug in OpenAI, Anthropic, Groq, or local Ollama models via `.env`.
3. **Cross-Platform Chromium Fallback & Docker:** Add automatic fallback from `channel="chrome"` to Playwright's bundled `chromium` plus a `Dockerfile` / `docker-compose.yml`.
4. **Competitor Benchmarking:** Allow 1–2 optional competitor URLs in `AuditRequest` and render side-by-side comparisons in `WorkspacePage.jsx`.
5. **Audit History & Score Diffs:** Persist runs in `backend/runs/` (or SQLite) to display Before vs. After score deltas across re-audits.
6. **Live AEO Grounding Probe:** Test what AI search engines currently cite for the business name and category.

---

## License

Released under the [MIT License](LICENSE).  
Open sourced by **ADARSHH** ([Adarsh-709](https://github.com/Adarsh-709)).
