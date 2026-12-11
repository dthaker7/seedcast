# Google Sign-in setup — Seedcast 2.0

Google OAuth is optional. Existing username/password accounts keep working; no change to the old classroom deployment.

1. In Google Cloud Console, select/create a project and configure the Google Auth Platform OAuth consent screen. For a public demo with external users, choose the appropriate audience and publishing/testing status. During Testing mode, add each test Google account as a test user.
2. Create an **OAuth client ID** of type **Web application**. Set Authorized JavaScript origin to `https://seedcast-v2-demo.onrender.com`. Set **Authorized redirect URI exactly** to `https://seedcast-v2-demo.onrender.com/oauth/google/login/callback/` (including trailing slash).
3. On Render **seedcast-v2-demo**, add `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` as secret environment variables. Never put values in Git, documentation, or chat.
4. Once this PR passes checks and is merged, explicitly deploy the updated main branch (Render auto-deploy is off). The application runs standard migrations during startup, including django-allauth account and social-account tables.
5. Visit `/accounts/login/` and `/accounts/signup/`. Google buttons appear only when both secret variables are set. Sign in with an allowed Google account. Confirm that Google sends you to the Seedcast dashboard and that a second login returns to the same profile.
6. Verify the original username/password sign-up, login and logout still work. Verify that an existing local account is **not silently joined to a Google account simply because the emails match**. Avoid logging in with a Google email already associated with a separate local account until account linking is deliberately designed.
7. Negative tests: missing client secret hides the Google button; a mismatched redirect URI causes Google to reject the callback without exposing credentials; session logout still terminates the Seedcast session.

The OAuth URLs live under `/oauth/` to avoid replacing Django's existing `/accounts/login/`, `/accounts/signup/` and `/accounts/logout/` endpoints. Google needs only profile and email scopes. Seedcast stores a social-account connection; provider access tokens are not persisted. OAuth is not Google Drive access.

**Never enable this on the existing demonstration service until the callback and password-login regression checks pass.**
