# Seedcast database security audit and safe rollout

## Current status (December 11, 2026)

Neon project `seedcast-v2-demo`, PostgreSQL 17. The public deployment currently connects as the `seedcast_owner` role, which can bypass row-level security. Neon project settings currently allow public database connections; no allowed-IP restrictions are configured. These facts do not by themselves prove unauthorized access, but they are too permissive for a production financial-data app.

**Important:** The Neon SQL API tool's returned `SHOW ssl` setting is not a proof of TLS on the application's Render session. Use `python manage.py audit_database_security` in the deployed environment (or an equivalent `pg_stat_ssl` query for the live backend session) to verify transport. Never print the connection string or credentials.

## Safeguards implemented in this branch

- Fail production startup if `DATABASE_URL` is missing or not PostgreSQL.
- Require encrypted PostgreSQL connections in production even if the URL says `sslmode=disable`; preserve `verify-ca` / `verify-full` when configured.
- Set a ten-second connect timeout and keep connection recycling enabled.
- Add a read-only SQL audit command for actual backend TLS and dangerous PostgreSQL role flags.
- Add regression tests for missing DB, insecure URL and local developer SQLite fallback.
- Enable cautious HSTS (one hour, no subdomain inheritance) for the deployed HTTPS site.

`sslmode=require` encrypts traffic but does **not** provide full hostname verification. Once the provider CA trust chain has been explicitly tested from Render, move to `sslmode=verify-full` with the proper root CA bundle. Do not downgrade encrypted transport to `disable`.

## Required next steps before real personal financial data

1. Verify the running application connection is TLS-encrypted using `audit_database_security`. Verify the Render `DATABASE_URL` targets the expected Neon project and has the intended pooling endpoint, **without pasting the secret into chat or logs**.
2. Create a separate **non-owner, non-superuser** PostgreSQL application role and grant only required schema/table/sequence DML. Because the current deployment runs Django migrations on startup, separate an owner/migration role from the web runtime role, and run migrations as a controlled release step.
3. Test that application role on a non-production database branch, including new signup, login, financial records, transactions, goals, and ownership isolation. Do not change live credentials until that passes.
4. Audit project membership, credential rotation and access restrictions. Public connectivity should be reduced where network support and Render egress IPs permit. Blindly enabling an IP allowlist may interrupt the free Render service.
5. Validate Neon backups/point-in-time recovery and user deletion/retention; maintain an incident-response runbook and monitoring.
6. Conduct full authorization and input validation tests, secret-scan code and CI logs, and arrange independent penetration testing.

Never print passwords, API keys, or user rows when gathering proof of security. **This branch is an initial safeguard, not authorization to accept real financial data.**
