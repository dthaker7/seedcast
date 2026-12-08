# Seedcast Free-Tier Deployment (classroom demo only)

## Strict $0 setup

The root `render.yaml` defines exactly **one Render Free web service**, with deployment disabled until manually triggered and **no paid resources**. Verify the Render plan is displayed as `free` before approval. Do **not** connect a paid PostgreSQL plan, purchase storage, select an instance upgrade, or enable a paid add-on. The blueprint is a configuration file, not evidence that anything was deployed.

### Setup

1. In Render, select the correct workspace and add a new Blueprint from `dthaker7/seedcast` using `render.yaml` on `main` **after deployment PR is reviewed and merged**.
2. Verify service type Web Service, plan **Free**, no extra services or databases, and no payment-inducing options before approval.
3. Render should generate `DJANGO_SECRET_KEY`. `DJANGO_DEBUG=False` and `DJANGO_ALLOWED_HOSTS=.onrender.com` are explicitly set. Never paste secrets into Git.
4. Build installs `requirements.txt` and gathers static assets. Start performs migrations, loads frozen demo data, and runs Gunicorn.
5. Confirm the home page and `/markets/`, `/markets/AAPL/`, `/markets/api/forecasts/AAPL/`. Create a disposable test user; verify profile, budget, goal and Plan Guide. Do not put real personal financial information into this demonstration.
6. Run a smoke test after service restart: free-tier filesystem data may be wiped and seeded again.

### Key limitation: Free-tier ephemeral persistence

The default configuration uses SQLite in the Render service's **ephemeral filesystem**, strictly for classroom demonstration. **User accounts, budgets, and goals can disappear upon restart or redeployment.** It is NOT acceptable for real user storage or production claims. The command reloads market demo history at boot but does not restore user accounts. Existing code treats 2017 AAPL data as stale. Render Free spins down on inactivity and incurs cold-start delays.

For durable storage later, create an independently approved **free** Neon PostgreSQL database and set `DATABASE_URL` with its TLS connection string in Render environment variables. This blueprint deliberately does **not** create any DB, does not require credentials to run a disposable demo, and does not guarantee that any database will remain within free quota. Test all migrations, connection limits, cleanup and backups before using a durable service.

### Technical notes

- The site uses server-rendered Django and WhiteNoise for static files.
- Configured `DEBUG=False` requires a real `DJANGO_SECRET_KEY` and enables SSL proxy handling, HTTPS redirect, secure cookies and static asset collection.
- No paid cron, worker, persistent disk, email or external LLM service is used.
- Model training happens at web-service boot for frozen sample data, **not within the request path**.
- A warmup/seed process on every boot and shared 512 MB instance may cause cold starts or memory pressure; if this happens, keep using local demo or optimize startup. Do not silently upgrade plans.
- For grading, README local setup remains the reliable reproduction route if hosting fails.
- To test deployment settings in an appropriate shell, set `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY` to a locally generated secret, and `DJANGO_ALLOWED_HOSTS` to the intended host; run `python manage.py check --deploy` and inspect warnings. These settings are not evidence that a production security audit was completed.

### Status

Deployed on December 8, 2026 from `main` as a Render Free web service at **https://seedcast-classroom-demo.onrender.com**. The live site was checked in a browser: signup, profile, monthly snapshot, dashboard and Seed Split, goals, Plan Guide, Cast Explorer (10 assets), the AAPL forecast page and `/markets/api/forecasts/AAPL/` (`"status": "stale"`). Storage is still ephemeral SQLite, so accounts reset on restart. **No durable storage, load test or billing verification is claimed.**
