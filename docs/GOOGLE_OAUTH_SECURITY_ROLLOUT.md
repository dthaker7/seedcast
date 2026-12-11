# Google OAuth and financial-data security rollout

## Implementation

Google sign-in uses django-allauth 65.23.0 with Google OAuth 2.0. It is gated by
all three Render settings: `SEEDCAST_GOOGLE_OAUTH_ENABLED=true`,
`GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET`. Without these it
stays hidden and local username/password login still works.

- User-facing Google login begins with a CSRF-protected POST, not a GET.
- Existing local accounts are NOT silently merged by email; Google users with
  an existing password-account email must use an explicit future linking flow.
- No Google refresh/access tokens are stored in Seedcast.
- Google permission scope is limited to basic profile + email, never Google
  Drive, Gmail, financial information or contacts.
- The Google callback path is `https://seedcast-v2-demo.onrender.com/oauth/google/login/callback/`.
- Google OAuth does not automatically give permission to retain real financial
  records or to access production banking data.
- Social-only users have unusable passwords. Current account-deletion flow
  requires a password and therefore needs a separate secure reauthentication
  mechanism before social-only accounts can self-delete. Do not weaken or bypass
  that check in production.
- Django's existing password login throttling uses a per-process memory cache.
  Before handling real financial information, replace with shared throttling,
  add MFA/recovery flows and a production session/auth security audit.

## Owner configuration (Google Cloud console and Render)

1. Create a **Google OAuth Client ID** of type **Web application**, with a
   consent-screen configuration covering its intended audience.
2. Authorize JavaScript origin `https://seedcast-v2-demo.onrender.com` and the
   exact redirect URI `https://seedcast-v2-demo.onrender.com/oauth/google/login/callback/`.
3. Add `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` privately in
   the Render Environment settings, never in chat, GitHub or frontend JS.
4. Set `SEEDCAST_GOOGLE_OAUTH_ENABLED=true` only after testing the callback
   on a non-production service using a Google test account. Existing users
   can still log in with username and password.
5. Deploy and test: new Google signup, returning Google login, existing local
   account same-email collision, logout, CSRF/state protection, session
   rotation, user-specific financial data isolation, and account deletion.

## Security readiness gates before real financial data

- Separately verify runtime PostgreSQL TLS and migrate the application off
  the Neon owner role (current owner role can bypass row-level security).
- Implement secure reauthentication and account deletion for social-only
  users, with provider revocation, retention and backup disclosures.
- Shared rate limiting, login notifications, account recovery, and MFA.
- Independent end-to-end authorization testing and a security audit.
- Sensitive-field encryption and managed key rotation where necessary;
  least-privilege credentials, data minimization and encrypted backups.
- Vendor data processing terms for Plaid, Neon, Render and Gemini; do not
  send personal financial data to a provider without suitable terms/consent.
- Review hosting plan, recovery testing, audit logging and incident response.

**The public site must keep its DEMO ONLY warning. Google OAuth availability
is not certification of safe handling of actual financial information.**
