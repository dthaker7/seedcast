"""Fail-closed Google authentication: no implicit account takeover by email.

Existing password users must keep using their existing credentials. Account
linking, if later offered, must be performed from a reauthenticated session.
"""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import redirect

from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter


class SeedcastSocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        if not settings.GOOGLE_OAUTH_ENABLED or sociallogin.account.provider != "google":
            raise ImmediateHttpResponse(redirect("login"))
        if sociallogin.is_existing:
            return
        # A Google identity must not be auto-attached to a pre-existing
        # password account, even if both claim the same email address.
        email = (getattr(sociallogin.user, "email", "") or "").strip()
        if email and get_user_model().objects.filter(email__iexact=email).exists():
            messages.error(
                request,
                "An account already exists with this email. Sign in with your existing "
                "credentials; automatic account linking is disabled."
            )
            raise ImmediateHttpResponse(redirect("login"))

    def is_open_for_signup(self, request, sociallogin):
        return settings.GOOGLE_OAUTH_ENABLED and sociallogin.account.provider == "google"
