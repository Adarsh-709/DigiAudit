# Contributing to DigiAudit

First off, thank you for considering contributing to **DigiAudit**! Whether you want to add new SaaS/booking/payment signatures, support additional LLM providers, improve browser edge-case handling, or polish the UI, your help is welcome.

---

## Development Setup

Follow the [Quick Start](README.md#quick-start) in `README.md` to run the FastAPI backend (`http://127.0.0.1:8000`) and Vite React frontend (`http://localhost:5173`).

You can test frontend UI changes safely without spending Gemini API quota by enabling **Use cached mock audit (`?mock=true`)** in the Auditor view, which loads `backend/sample_audit.json`.

---

## Where Features Live

- **Backend Pipeline & Scraper (`backend/main.py`):**
  - Tech stack, booking, payment & CRM signatures: `BOOKING_SIGNATURES`, `PAYMENT_SIGNATURES`, `OTA_REDIRECT_SIGNATURES`, `AUTOMATION_CHAT_SIGNATURES`, `ANALYTICS_SIGNATURES`, `CMS_FRAMEWORK_SIGNATURES`
  - Page parsing & deep crawling: `_extract_page_signals`, `deep_crawl_subpages_sync`, `merge_website_deep_scrape`
  - Security, headers & DNS email auth: `check_security_and_dns`, `check_robots_and_llms`
  - Browser automation & gate handling: `detect_page_gate`, `clear_overlays_and_wait`, `_inspect_performance_and_mobile`, `run_vision_channel_agent`, `_sync_run_sequential_browser_audit`
  - LLM synthesis & schema: `build_multimodal_prompt`, `call_gemini_cascade`, `call_gemini_cascade_sync`
- **Frontend UI (`frontend/src/`):**
  - Navigation & health check popover: `frontend/src/components/Navbar.jsx`
  - Editorial landing & overview page: `frontend/src/components/LandingPage.jsx`
  - Audit form, live progress tracker, 3-tab report & `.md`/PDF export: `frontend/src/components/WorkspacePage.jsx`

---

## Contribution Guidelines

1. **Fork & Branch:** Create a focused feature/fix branch from `main` (e.g., `feat/ollama-provider`, `fix/wix-booking-detection`).
2. **Keep Secrets & Sessions Local:** Never commit `backend/.env`, `backend/ig_session/`, `backend/runs/`, or real business screenshots into `backend/sample_audit.json`.
3. **Respect Ethical Automation:** Do not add CAPTCHA solvers or anti-bot bypass mechanisms. Use `detect_page_gate` to pause for manual user completion or skip cleanly.
4. **Verify Before Opening a PR:**
   - Backend syntax check:
     ```bash
     python -m py_compile backend/main.py
     ```
   - Frontend production build:
     ```bash
     cd frontend && npm run build
     ```
5. **Open a Pull Request:** Describe what you changed, why it helps businesses/contributors, and how you tested it.
