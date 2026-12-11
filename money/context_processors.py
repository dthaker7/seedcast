"""Hide social-login controls unless Google OAuth is fully configured."""
from django.conf import settings


def google_login(request):
    return {"google_oauth_enabled": settings.GOOGLE_OAUTH_ENABLED}
