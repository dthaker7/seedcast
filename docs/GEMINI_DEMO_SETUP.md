# Gemini Financial Coach — classroom demo release

Seedcast's deterministic rules calculate the factual budget, spending, goal,
Seed Split and historical model explanations. Gemini can **rephrase** that answer
in friendly language **only after the user checks an opt-in box for that request**.

## Free API setup (no key in GitHub or chat)

1. Open https://aistudio.google.com/api-keys and create an API key in an
   eligible free-tier project; check the model's current free quota and availability.
   Do NOT enable billing unless you explicitly choose to.
2. In a **private local shell** set:
   - `SEEDCAST_GEMINI_ENABLED=true`
   - `SEEDCAST_GEMINI_DEMO_ONLY=true`
   - `GEMINI_API_KEY=<your key>`
   - `GEMINI_MODEL=gemini-3.5-flash-lite` (default; if unavailable, first
     verify eligibility for a currently supported model from the allowlist:
     `gemini-2.5-flash-lite` (legacy, may be unavailable), `gemini-3.1-flash-lite-preview` (verify availability)).
3. Start Django, sign in with an account containing **synthetic records**, open
   `/guide/`, and ask "What is my surplus?". Check the Gemini box for the
   specific request.
4. If the key, model or quota fails, the local calculation should still appear.
   Check the actual result and user-facing labels. Do not claim Gemini works
   until an authenticated live request succeeds.

Gemini uses HTTPS to the official Google Gemini generateContent REST endpoint,
with a server-only API key header and a short request timeout. Calls per browser
session are capped at 12 per user per day; provider failures count towards this
cap. This is a *soft demo safeguard*, not a global billing cap or an enforcement
across devices/users. Avoid publicly deploying a free-tier key on an unrestricted
site: many visitors can exhaust project quota. Restrict access or leave off.

## Privacy and trust

- **Never use real banking records or personally sensitive information** with
  the Gemini Free Tier. Google may use submitted content to improve its products.
- Without opt-in, *nothing* is sent to Gemini.
- With opt-in, the user's typed question and **locally computed answer** (which
  may contain the saved budget or goal figures) go to Google. Keep accounts
  synthetic. No full transaction files or account identifiers are sent.
- Provider text cannot supply financial citations: the source labels always
  come from the deterministic local service.
- Refused personalized stock/ETF selection requests do not call Gemini.
- Provider failure gracefully falls back to the local deterministic answer.
- Model output can still be misleading or hallucinate: review it during booth
  demo, never imply the AI is a certified financial advisor or guarantees gains.

## Demo walkthrough

1. Open Money Snapshot with synthetic income and expenses.
2. Visit Financial Coach, ask "What is my latest surplus?" without AI first.
3. Ask "Why?" to show locally grounded arithmetic.
4. Repeat a supported question with the opt-in Gemini checkbox, if configured.
5. Visit ETF Guide, Paper Portfolio Lab, the external hosted TradingView chart
   and the explicitly **historical** 21-session formula-based growth estimate.

## Before enabling on a teammate's Render service

Coordinate permission/deployment branch, credentials and environment variable
entry with the service owner. Ensure the database is durable; use only synthetic
financial data, verify static assets and data fixtures, and smoke test all routes.
Do not make the deployed classroom site publicly depend on Gemini availability.
