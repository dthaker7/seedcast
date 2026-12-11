# Seedcast

Seedcast is an educational Django web application for beginners who have a small amount of money left after monthly expenses. It starts with the user's money picture, calculates a monthly surplus, proposes a transparent allocation, connects the plan to uncertainty-aware market forecasts and goals, and explains saved values through a grounded Plan Guide.

Seedcast uses paper-money simulations only. It does not provide investment advice.

**Seedcast 2.0 demo:** https://seedcast-v2-demo.onrender.com — Render Free web service with a separate Neon PostgreSQL demo database. Use fictional inputs only. Render may sleep when idle; the database is separate from the disposable original classroom demo.

**Original classroom presentation backup:** https://seedcast-classroom-demo.onrender.com — an independent Render Free deployment documented below. Do not assume its data or features match Seedcast 2.0.

## Seedcast 2.0 — six-capability walkthrough (December 11, 2026)

The Seedcast 2.0 site exposes six educational workflows from the dashboard at `/money/dashboard/`. Sign up at `/accounts/signup/`, log in, and click **Load synthetic demo data** on a new empty account to create a fictional monthly budget, goal, and sample transaction history without supplying actual financial information. This opt-in action is available only for an empty account and does not overwrite existing user records.

| Capability | Start here | What is implemented |
| --- | --- | --- |
| Smart Transaction Tracking | `/planning/` | Signed CSV imports (up to 500 rows / 1 MB), heuristic categorization, month/category summaries, recurring-description candidates, category edits, individual deletion, export, and manual-import clearing. Optional Plaid **Sandbox** fake-bank sync is configuration-gated, not real bank access. |
| AI Financial Coach | `/guide/` | Grounded local calculations/explanations of saved figures. Optional Gemini rewording requires ticking a per-question consent checkbox and a server-side key. Replies explicitly label Gemini usage, local fallback, and quota-limit status. No guarantee that a given request reached Gemini. |
| Adaptive Seed Split | `/money/dashboard/` | Transparent emergency-savings, debt and paper-investing allocation based on the latest saved money snapshot. Includes an educational financial-health breakdown and owner-only snapshot corrections. |
| Financial Time Machine | `/planning/scenarios/` | User-entered what-if surplus, debt, inflation and monthly savings scenarios, with projected balances and educational trade-offs; not historical market time travel or guaranteed investment returns. |
| ETF & Investment Explorer | `/markets/`, `/markets/paper-portfolio/`, `/planning/etf-guide/` | Curated stocks/ETFs, dated locally cached prices and saved offline model forecasts, third-party TradingView-hosted charts on supported asset pages, ETF education and paper portfolio stress tests with user-selected assumptions. |
| Personalized Financial Education | `/planning/`, `/guide/` | Rules-based contextual spending education, explanations of allocations and saved budgets, and optional Gemini phrasing. Not a personalized securities adviser. |

**Suggested test path:** sign up → load fictional data → verify the $1,000 sample monthly surplus → inspect Seed Split → view and recategorize an imported transaction → compare a Time Machine scenario → inspect ETF Explorer and a paper portfolio → ask the Coach "What is my latest surplus?" in local mode → optionally tick Gemini on one synthetic-data question and check whether the response says **Gemini used** or **Local fallback used** → review goals and try editing a monthly snapshot.

For additional synthetic CSV testing use `data/sample_transactions_demo.csv` (headers `date,description,amount,category`; expenses negative). Imports of identical date/description/amount values are skipped; the synthetic-data starter action and manual CSV import are distinct.

### Current market data: public versus private

- **Public browser charts:** supported ticker detail pages embed or link to TradingView-hosted charts. Data shown by TradingView can be delayed, real-time or end-of-day depending on exchange entitlements; it is supplied by TradingView, not fetched or stored by Seedcast. Do not promise real-time quotes.
- **Public Seedcast table and forecast:** `PriceBar` entries are historical cached observations. Forecasts and EMA/RSI historical illustrations are dated, offline/research outputs; they are **not** automatically recalculated from current market prices.
- **Private developer research:** `markets/current_research.py` and `markets/research_history.py` support manually fetching a Twelve Data daily history (220–500 rows) and timestamped spot snapshot, then running a guarded internal indicator check via `python manage.py check_current_research AAPL`. This needs a separately configured API key and is **not enabled as a public market-data API**, does not save retrieved quotes, and must not be scheduled on the public Render demo.
- **Licensing boundary:** free/basic provider data does not authorize public redistribution or production price display. Before implementing a server-side live-price/target UI, obtain suitable provider and exchange permissions, verify freshness and market hours, account for corporate actions, and validate forecasts on genuinely out-of-sample recent history. See `docs/MARKET_DATA_POLICY.md`.

### Deployment and verification

The `seedcast-v2-demo` Render service deploys from `main`, runs migrations and `load_demo_market_data` at start, and uses the separate `seedcast-v2-demo` Neon PostgreSQL 17 project. **Auto-deploy is off**; a GitHub merge alone does not deploy changes. The latest inspected production release was commit `d885385` (PR #27), marked live on December 11, 2026. GitHub Actions Django checks on that commit completed successfully, but a real signed-in browser/Gemini-provider smoke test is still required.

Do not place API keys or personally identifying financial data in source control, screenshots, the public app, or the sample data. The public demo is educational only; it is not production banking infrastructure.

## Current application

Seedcast currently provides these connected product workflows:

1. A user creates an account.
2. The user saves emergency-fund and risk-comfort information.
3. The user submits a monthly income and expense snapshot.
4. Django stores related `FinancialProfile` and `MonthlyBudget` records.
5. The dashboard displays the computed monthly surplus and recent snapshots.
6. The user can save a Goal Simulator scenario and see its projected value and gap.
7. Cast Explorer displays cached market history, a saved model forecast, and measured performance against a baseline.
8. The Plan Guide explains the user's saved surplus, allocation, goal, or forecast and refuses personalized stock-pick requests.

The application includes authentication, protected user records, related Django models, validated forms, reusable templates, internal JSON APIs, cached market data, and an offline scikit-learn pipeline that writes a real forecast to Django.

## Money workflow rules (Parul)

- **Validation:** emergency-fund months must be 0 to 60; snapshot amounts cannot be negative; a snapshot needs at least one non-zero amount; months later than the current month are rejected; a second snapshot for the same month shows a form error instead of a database error.
- **User isolation:** the logged-in user's profile is always taken from the session, never from POST data. Tests in `money/tests.py` (`UserIsolationTests`) prove one user cannot see or write another user's records.
- **Seed Split (initial rules):** `money/allocation.py` splits a positive monthly surplus into an emergency fund (60% under 3 months saved, 30% from 3 to 6 months, 0% at 6+), extra debt payoff (20% when the budget has debt payments), and paper-money practice (the remainder). Buckets always sum exactly to the surplus. The dashboard shows the split with the reason for each bucket.
- **Financial health summary:** `money/health.py` produces a transparent 0-100 educational score from surplus ratio, emergency-fund months, and debt-payment load. The dashboard exposes every point contribution; it is not a credit score.

## Local setup

```powershell
git clone <repository-url>
cd seedcast
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py load_demo_market_data
python manage.py runserver
```

Open `http://127.0.0.1:8000/`, create an account, add a monthly snapshot, save a goal scenario, and visit `/markets/`. The demo command loads 506 frozen AAPL prices, trains the model offline, and saves one real forecast for the Cast Explorer.

Optional environment variables are documented in `.env.example`. Set them in the operating-system environment; the project does not automatically load a local `.env` file. Never commit credentials.

Run checks and tests:

```powershell
python manage.py check
python manage.py test
```

## Team ownership

Ownership is divided by complete product slices so every member contributes models, views, URLs, templates, tests, and documentation.

| Owner | Final feature slice | Monday first-draft deliverable | Primary branch |
| --- | --- | --- | --- |
| Parul Mudaliar (`parulm2`) | Money Snapshot, profile, dashboard, health score, Seed Split | Review and extend the `money` models/forms; add profile validation and one allocation rule test | `feature/money-profile` |
| Suriyavardhan Gopal (`gopal8`) | Market data pipeline, Cast Explorer, Stock Detail, Report Card, deterministic Plan Guide, and evaluation | Add `markets` app with `MarketAsset` and `Forecast` models, sample data, explorer list, and one JSON endpoint | `feature/markets-explorer` |
| Dhruv Thakkar (`dthaker3`) | Forecast ML service, Goal Simulator, and shared UI patterns (Time Machine remains future work) | Add the initial scikit-learn experiment/service contract, `README_AI.md`, and a small feasibility result using frozen sample data | `feature/ai-goals` (merged into `main`) |

The split reconciles the contribution contract with the later project plan: Suriyavardhan owns market data and AI-agent integration; Dhruv owns the stock-prediction model and financial simulation; Parul owns product scoping and the user money workflow.

## Markets app (Suriyavardhan)

The `markets` app owns curated assets, cached prices and saved forecasts.

| Piece | Where | Notes |
| --- | --- | --- |
| Models | `markets/models.py` | `MarketAsset` 1-to-many `PriceBar` and `Forecast`. `Forecast` follows the TEAM_SETUP.md contract; returns are decimals (0.01 = 1%) and `null` means not computed. |
| Demo data | `python manage.py load_demo_market_data` | Loads 10 curated assets, 506 frozen AAPL prices, runs the real model, and saves one forecast. Safe to rerun. |
| Cached prices | `python manage.py import_prices <file.csv> --source <name>` | CSV header `ticker,date,close[,volume]`. Runs offline, skips unknown tickers and bad rows. |
| Train from cache | `python manage.py train_forecast <TICKER>` | Requires at least 171 cached rows with volume; trains offline and saves the latest model result. |
| Cast Explorer | `/markets/` | Search by ticker/name (`?q=`), filter by type (`?type=etf` or `stock`), empty states. |
| Asset detail | `/markets/<TICKER>/` | Latest forecast with P10 to P90 range and freshness, or a clear "not computed" state; recent prices. |
| JSON API | `/markets/api/assets/` and `/markets/api/forecasts/<TICKER>/` | GET only. Unknown ticker returns 404. A ticker with no forecast returns nulls and `"status": "unavailable"`; forecasts older than 7 days return `"status": "stale"`. |

**Integration with Dhruv's model:** `load_demo_market_data` writes a real `Forecast` row (`asset`, `as_of_date`, `horizon_trading_days`, `expected_return`, `p10_return`, `p90_return`, `probability_positive`, `model_version`, `data_source`). Normal web requests only read saved results and never train a model while the user waits.

## Current feature boundaries

- The profile is a form and saved monthly-budget workflow, **not** a five-step wizard.
- The **Time Machine what-if simulator is implemented** at `/planning/scenarios/`; it does not replay historical stock-market outcomes.
- Public market forecasts are based on dated historical data. The private Twelve Data research adapter does not authorize public live-price predictions.
- The **Financial Coach supports optional Gemini** with per-question opt-in. Its original local grounding and trade-refusal rules remain available as fallback. Check the displayed provider status to confirm whether Gemini actually responded.
- No real-bank Plaid access, automatic trading, production personal finance advice, or publicly redistributed live quote API is enabled.

## Goal Simulator

Authenticated users can save contribution scenarios at `/goals/`. Each scenario stores a target, starting savings, monthly contribution, time horizon, and user-supplied annual return assumption. Seedcast displays the projected value and gap while clearly distinguishing the assumption from the market model. Goal records are scoped to their owner and covered by automated isolation tests.

## Grounded Plan Guide

The authenticated `/guide/` workflow explains only values already stored by Seedcast. It supports surplus, Seed Split, goal, and saved-forecast questions; lists the records or rules used; refuses personalized stock picks; and reports missing data instead of inventing numbers. The calculation and grounding layer remains deterministic, with optional consent-based Gemini phrasing. A request may fall back to the local explanation if the provider fails or quota is reached.

## Git workflow

1. Protect `main`; do not develop directly on it.
2. Each teammate branches from the latest `main` using the branch names above.
3. Keep commits small and descriptive, such as `Add market asset model`.
4. Open a pull request into `main` and request one teammate's review.
5. Before merging, run `python manage.py check` and `python manage.py test`.
6. Pull the latest `main` before starting the next task.

Avoid committing `.env`, API keys, local databases, model weights, or large datasets.

## Monday milestone

- [x] Functional Django project and one app
- [x] Two meaningful related models
- [x] Authentication and protected user data
- [x] Form -> view -> database -> visible result workflow
- [x] Initial tests and reproducible setup
- [x] Market models, sample data, explorer, and JSON endpoint
- [x] AI technique, inputs/outputs, Django integration path, and feasibility evidence
- [x] One-page updated scope or explicit reference to unchanged P2-A2 scope
- [x] Development status table with owners and dates
- [x] Push public repository and confirm the instructor can access it

See [ROADMAP.md](ROADMAP.md), [README_AI.md](README_AI.md), and the
[assignment compliance matrix](docs/ASSIGNMENT_CHECKLIST.md) for the detailed plan and evidence status.

The current first-draft scope is documented in
[docs/FIRST_DRAFT_SCOPE.md](docs/FIRST_DRAFT_SCOPE.md). Evaluation results must be recorded from actual runs using
[docs/EVALUATION_PLAN.md](docs/EVALUATION_PLAN.md); placeholders must never be presented as completed results.


## Optional $0 classroom hosting

A **Render Free** blueprint is provided at [`render.yaml`](render.yaml); see [`docs/FREE_TIER_DEPLOYMENT.md`](docs/FREE_TIER_DEPLOYMENT.md) for step-by-step instructions and warnings. The default web service uses **ephemeral SQLite**: any registered users, goals and budgets may disappear after restarts. It is for disposable demonstrations only, **not production or real financial data**. No paid database or persistent disk is provisioned. Use a separately approved free PostgreSQL `DATABASE_URL` if durable demo data is required. Local setup above remains the reliable reproduction path. The blueprint was deployed on December 8, 2026 at https://seedcast-classroom-demo.onrender.com.

## Seedcast 2.0 implementation notes

The six-capability dashboard and the features documented at the top of this README are now on `main`; they are no longer merely a `feature/seedcast-v2-foundation` preview. CSV records are stored per account, import duplicates are skipped, and owner-only editing/deletion are supported. The optional external LLM has been integrated behind explicit consent, but successful real-provider usage must be checked for each request. All simulations are educational, and market research does not constitute investment advice.

Run `python manage.py migrate`, `python manage.py check`, and `python manage.py test` after pulling these changes. CI also checks that migrations are current and collects static files. Render deployment is a separate explicit action while auto-deploy remains off.

## Optional Plaid Sandbox bank sync (development only)

The Seedcast 2.0 planning area supports opt-in **Plaid Sandbox** fake-bank linking and manual transaction synchronization. This is NOT production bank access. It remains disabled unless `PLAID_SANDBOX_ENABLED=true`, `PLAID_ENV=sandbox`, and all Sandbox credentials plus a separate Fernet encryption key are supplied via secure environment variables. The service requests only `https://sandbox.plaid.com` and supports no other Plaid environment.

See [docs/PLAID_SANDBOX_SETUP.md](docs/PLAID_SANDBOX_SETUP.md) for configuration, privacy constraints, provider costs, recovery, and supported workflows. **Do not enable or test with real bank credentials on the classroom demo**. No Plaid credentials, real transactions, or paid provider plan are included in this repository.
