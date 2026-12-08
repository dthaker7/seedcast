# Seedcast — Final Production Readiness and Scalability Analysis
**INFO 490 · Project 2 final technical supplement · December 8, 2026**

## 1. Verified current architecture and deployment status

This assessment is based on the code present on `main` at commit `ec16772`. **The GitHub repository is public and the CI workflow passed.** A classroom demonstration is live on Render Free at https://seedcast-classroom-demo.onrender.com (deployed December 8, 2026); it is not a production deployment.

Current implementation:
- **Frontend:** Server-rendered Django templates and static CSS.
- **Backend:** Django 6.1.1, WSGI/ASGI entrypoints, authentication, forms, user-scoped views, and JSON endpoints.
- **Database:** SQLite configured at `BASE_DIR/db.sqlite3`. Django models store user financial profiles, monthly budgets, goals, cached market assets/prices, and saved forecasts.
- **AI/analytics:** Python 3.14 CI; NumPy, pandas, and scikit-learn. Offline commands `load_demo_market_data` and `train_forecast` train on cached data and persist forecasts. Ordinary HTTP requests read saved predictions.
- **Plan Guide:** Deterministic explanations grounded in saved data; **not a hosted LLM**.
- **CI:** GitHub Actions installs dependencies, runs Django system checks, migration checks, and tests on pull requests to main. A successful run was recorded for the current main commit.
- **Data freshness:** The reproducible AAPL demo source ends February 16, 2017. The resulting forecast is stale and not valid as a current investment prediction.

### Current data flow
```text
Authenticated user -> Django forms -> validation -> SQLite models
                  -> dashboard / Seed Split / goal projection / Plan Guide

Frozen CSV -> offline feature engineering -> scikit-learn models
           -> Forecast row -> Cast Explorer / Stock Detail / JSON API
```

## 2. Infrastructure inventory (current vs production target)

| Component | As implemented | Production target |
| --- | --- | --- |
| HTTP / app server | Gunicorn pinned in `requirements.txt` and used by `render.yaml`; `runserver` for local use | Production WSGI server (e.g. Gunicorn), TLS proxy, health checks |
| Runtime | Python 3.14 in CI; Django 6.1.1 | Pinned compatible runtime, reproducible build |
| Web RAM / CPU | Not measured | Start with 0.5 vCPU / 512 MB for *testing only*; memory/load testing may require 1 vCPU / 2 GB or larger |
| Database | SQLite by default; PostgreSQL through `DATABASE_URL` (`dj-database-url` and `psycopg`) | Managed PostgreSQL with TLS, backups, migrations and connection limits |
| Cached market data | Django rows, frozen CSV | Scheduled ingestion with permitted/licensed data, timestamps and validation |
| AI training | Offline Django management command | Scheduled background job / worker with bounded CPU and memory, no request-time training |
| Static files | WhiteNoise with compressed static files and `collectstatic` | Collected static assets via WhiteNoise or external static host |
| Secrets | Operating-system environment variables supported | Managed deployment secrets, unique `DJANGO_SECRET_KEY`, rotated credentials |
| Observability | Django / GitHub logs | Error monitoring, request latency, model age and pipeline failure alerts |

No load, resource utilization or production uptime measurement has been recorded. The suggested target sizes are **planning assumptions**, not benchmark evidence.

## 3. Hosting/cost comparison (USD, checked December 8, 2026)

Two implementable **architectural options**, not completed deployments:

| | Option A — class demo | Option B — always-on small pilot |
| --- | --- | --- |
| Web service | Render Free web service | Render paid Starter web service (0.5 CPU / 512 MB) |
| Database | Neon Free PostgreSQL (subject to quota) | Neon Free for a small pilot; paid database required when usage/availability exceeds free quotas |
| Base monthly hosting estimate | **$0** within free tier limits | **$7/month** for web instance + $0 for Neon Free within its quota |
| Main limitation | Free service sleeps after inactivity; cold start; single instance, ephemeral disk | Small RAM/CPU; no automatic HA; database/storage/egress beyond free quotas add cost |
| Data safety | **Never use local SQLite for durable Render storage** | Same: use managed DB, TLS and backups |
| Suitable for | Classroom demonstration and limited testing | Small demonstration/pilot after production-readiness changes |

**These figures exclude taxes, custom domains, backups, additional workers/cron services, extra bandwidth, paid database compute/storage, monitoring, and incident response. They are not quotes or guaranteed bills.** Render Free service may spin down after 15 minutes idle and lose local files on restart; Render's own free PostgreSQL expires after 30 days, which is why a separately managed database is considered. Neon publicized 1 GB PostgreSQL storage and 100 CU-hours per free project. A free database is not guaranteed production availability or full backup retention.

Vendor sources:
- Render free limitations: https://render.com/docs/free
- Render pricing: https://render.com/pricing
- Render compute specifications: https://render.com/docs/compute-plans
- Neon free capacity announcement (Oct. 2, 2026): https://neon.com/blog/neon-free-plan-1-gb-per-project

**Deployment status:** Gunicorn, the PostgreSQL adapter (`psycopg`), `DATABASE_URL` support (`dj-database-url`) and WhiteNoise static serving are now in `requirements.txt` and `config/settings.py`, and `render.yaml` defines a Render Free web service. Without a `DATABASE_URL`, the free service uses SQLite on an ephemeral disk, so user data can be lost on restart. The service was deployed on December 8, 2026 at https://seedcast-classroom-demo.onrender.com and the main user journey was checked in a browser.

## 4. Illustrative 10,000-daily-active-user capacity analysis

Assumptions (not measured traffic):
- 10,000 DAU × 10 requests/user/day = **100,000 HTTP requests/day**.
- Average over 86,400 seconds = **1.16 requests/second**.
- Assume 10× peak-to-average factor = **11.6 requests/second** peak.
- Assume approximately 20% of requests trigger writes = **20,000 writes/day**.
- Assume JSON/HTML average response body 100 KB: **~10 GB/day** of application responses *before compression/caching* (100,000 × 100 KB ≈ 10 GB). At 30 days this is ~300 GB/month, ignoring static assets and upstream traffic.

These are arithmetic scenarios, **not benchmarks** and do not prove a specific instance can handle the traffic.

Likely bottlenecks and proposed mitigations:
1. **SQLite single-writer contention** under concurrent profile/goal submissions → switch to PostgreSQL; index user/date/asset lookup keys, measure query counts.
2. **Single web process and 512 MB RAM** under several concurrent requests → production worker configuration, measure p95/p99 latency and memory, then scale horizontally.
3. **Repeated asset table queries / stale data** → index and cache low-volatility read endpoints; report cached price and model timestamps.
4. **Model training CPU spikes** → run scheduled, isolated worker; impose dataset/time quotas and keep inference outside the HTTP request path.
5. **Traffic/egress costs** → compressed payloads, static asset caching, pagination and request throttling.
6. **Sensitive user financial data** → per-user authorization, TLS, secrets rotation, least-privilege DB credentials, retention/deletion policy and backups.
7. **Reliability** → health checks, logging, rate limiting, failure-aware JSON responses, restore drills and uptime monitoring.

The model output is **not calibrated or investment-grade**: the leakage-controlled 21-day holdout has MAE 0.056230 versus baseline MAE 0.054991; RMSE 0.069410 versus 0.065537; negative R² (−0.662852). Scaling the website would not make forecasts more accurate.

## 5. Security and deployment readiness audit

**Present in code:**
- Django CSRF/auth/session middleware and password validators.
- Login-protected money/goal/guide workflows and automated user isolation tests.
- `.gitignore` excludes `.env`, SQLite data, local virtual environments, model weights and logs.
- Saved forecasts have stale/unavailable states.

**Must be addressed before hosting publicly:**
1. **Done** (`render.yaml`, `config/settings.py`): `DJANGO_DEBUG=False`, a generated per-deployment `DJANGO_SECRET_KEY`, and `DJANGO_ALLOWED_HOSTS=.onrender.com`.
2. **Done** (`config/settings.py`): startup fails with an error if `DJANGO_SECRET_KEY` is missing while `DJANGO_DEBUG=False`; the development key is used only when debugging.
3. **Partly done:** PostgreSQL configuration through `DATABASE_URL` exists; `migrate` and the demo data load have not yet been tested against a real PostgreSQL database.
4. **Done** (`config/settings.py`, when `DJANGO_DEBUG=False`): `SECURE_PROXY_SSL_HEADER`, `SECURE_SSL_REDIRECT`, secure session and CSRF cookies. HSTS is intentionally not enabled until TLS is validated on the live host.
5. **Done:** WhiteNoise static serving, `collectstatic` in the Render build command, and Gunicorn as the app server.
6. Add throttling and error monitoring; disable public admin exposure if unnecessary, enforce strong admin access.
7. Review license/permission for any future live price feed; frozen historical AAPL demo data is for educational demonstration.
8. Run `python manage.py check --deploy` with deployment environment variables and close findings before release. On December 8, 2026 the only finding was the optional HSTS warning (`security.W004`).
9. Verify the **real browser user journey** on the deployed host, backups and restore capability; no live-deployment claim should be made before these pass.

## 6. Reproducibility (current local prototype)

Use the root README instructions. A fresh setup should run:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py load_demo_market_data
python manage.py test
python manage.py runserver 127.0.0.1:8001 --noreload
```
Then verify signup → profile → monthly budget → dashboard; goal scenario; Cast Explorer → AAPL detail/JSON; and Plan Guide. The poster/video should label AAPL as 2017 historical demo data.

## 7. Assessment and next action

**Current status: working Django and ML prototype, reproducible locally and live as a classroom demo on Render Free (https://seedcast-classroom-demo.onrender.com); production hosting with durable storage and 10,000-DAU readiness remain unverified.** For the course, this supplement provides documented infrastructure requirements, a sourced two-option cost comparison, and quantitative scaling assumptions. The working classroom deployment is recorded in `docs/FREE_TIER_DEPLOYMENT.md`; this supplement does not constitute measured load testing.

Next development priorities: PostgreSQL migration test and durable storage; performance and reliability checks on the deployed host. Do not mark any of these complete without real evidence.
