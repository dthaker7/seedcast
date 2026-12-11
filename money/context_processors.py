"""Lightweight visibility guard for optional Google OAuth sign-in controls."""
from django.conf import settings


def google_login(request):
    return {"google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED}
