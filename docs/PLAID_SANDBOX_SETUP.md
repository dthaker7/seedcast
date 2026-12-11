# Plaid Sandbox setup — simulated bank connections ONLY

This integration currently connects **fake Plaid Sandbox accounts** to Seedcast's Django Transaction records. It is disabled by default, uses no real banking credentials, and does not incur production API calls. It is NOT a production bank connection, regulated investment service, or secure real-financial-data deployment.

## Developer setup

1. Create a Plaid developer account at https://dashboard.plaid.com/ and locate the **Sandbox** client ID and secret. Avoid real bank accounts.
2. Set the following environment variables securely on your local development machine (or a separately approved protected demo):
   - `PLAID_ENV=sandbox`
   - `PLAID_SANDBOX_ENABLED=true`
   - `PLAID_CLIENT_ID=<your dashboard client ID>`
   - `PLAID_SANDBOX_SECRET=<sandbox secret>`
   - `PLAID_TOKEN_ENCRYPTION_KEY=<a unique Fernet symmetric key>`
3. Generate a separate Fernet key locally:
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
   Save the generated key in a secrets manager or local environment, **not** in GitHub, chat, screenshots, shared files, or `.env.example`. Losing it prevents old access tokens from being decrypted.
4. Install dependencies, migrate, run tests and launch Django:
   `python -m pip install -r requirements.txt`
   `python manage.py migrate`
   `python manage.py test`
   `python manage.py runserver`
5. Sign in using a disposable demo account; visit `/planning/` and click **Connect Sandbox bank**. Plaid Link opens with simulated institutions and credentials described by Plaid's Sandbox documentation.
6. Click **Sync sample transactions**. The app requests Plaid's cursor-based `/transactions/sync`, processes added/modified/removed **nonpending** records, and updates the user's sample spending dashboard. "Disconnect" calls `/item/remove`, deletes synced sample records, and preserves CSV-imported data.

The browser only receives a temporary Link token. The permanent access token is exchanged by Django, encrypted with Fernet before database storage, and never rendered into HTML. The Plaid secret and Fernet key must never be client-visible. Django authentication and CSRF protection apply to link and sync endpoints.

## Behavioral limitations / safety

- Sandbox is always the only permitted environment in the HTTP client; no production base URL is accepted.
- The free Render deployment's ephemeral SQLite is not suitable for sensitive data or durable token storage. **Do not enable Plaid on the shared classroom site** without explicit owner approval, even though Sandbox uses fake accounts.
- Real bank integration requires provider approval, consent and revocation workflows, rate limiting, secure persistent storage, monitoring, privacy controls and a security review.
- `/transactions/sync` is a paginated delta API. It may return no transactions until Plaid's historical ingestion is complete. The prototype supports bounded pagination (20 pages, at most 10k records) and explicit added/modified/removed operations, but does not yet handle sync mutation retry codes, webhooks, or scheduled backfills.
- Categorization is simple keyword matching and user-editable, not AI classification. Pending provider transactions are skipped until posted.
- Provider transaction descriptions and amounts are derived from synthetic Sandbox fixtures. Duplicate syncs are matched using Plaid's transaction IDs; CSV duplicates are handled separately by a heuristic.
- Deleting a CSV record or bank link is permanent in the local database; syncing again may recreate a manually deleted provider record unless Plaid later emits a remove event.
- Current deployment has no production-grade audit, background job processing or external encryption key rotation. These need work before any real-user launch.

Official references:
- https://plaid.com/docs/quickstart/
- https://plaid.com/docs/link/
- https://plaid.com/docs/transactions/
- https://plaid.com/docs/api/products/transactions/

## Required action from the user

The Plaid developer account has been created, but is **not connected** to ChatGPT or Seedcast automatically. A supported direct Plaid connection isn't available in the current chat integration. Credentials are needed only through secure application environment settings, never in chat. All provider calls remain disabled until the user explicitly opts in to local Sandbox configuration.
