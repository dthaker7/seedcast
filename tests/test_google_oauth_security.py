from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from allauth.core.exceptions import ImmediateHttpResponse

from money.google_oauth_adapter import SeedcastSocialAccountAdapter


class GoogleOAuthSafetyTests(TestCase):
    def setUp(self):
        self.adapter = SeedcastSocialAccountAdapter()

    def fake_login(self, email="new@example.com", existing=False):
        return SimpleNamespace(
            account=SimpleNamespace(provider="google"),
            user=SimpleNamespace(email=email),
            is_existing=existing,
        )

    @override_settings(GOOGLE_OAUTH_ENABLED=False)
    def test_google_hidden_without_credentials(self):
        self.assertNotContains(self.client.get(reverse("login")), "Continue with Google")
        self.assertNotContains(self.client.get(reverse("signup")), "Sign up with Google")

    @override_settings(GOOGLE_OAUTH_ENABLED=False)
    def test_disabled_oauth_rejects_start(self):
        self.assertFalse(self.adapter.is_open_for_signup(None, self.fake_login()))

    @override_settings(GOOGLE_OAUTH_ENABLED=True)
    def test_existing_password_account_cannot_be_auto_linked_by_email(self):
        get_user_model().objects.create_user(
            username="existing", email="person@example.com",
            password="password-123456"
        )
        from django.test import RequestFactory
        from django.contrib.messages.storage.fallback import FallbackStorage
        request = RequestFactory().get("/oauth/google/login/callback/")
        request.session = {}
        request._messages = FallbackStorage(request)
        with self.assertRaises(ImmediateHttpResponse) as context:
            self.adapter.pre_social_login(
                request, self.fake_login("PERSON@example.com")
            )
        self.assertEqual(context.exception.response.status_code, 302)
        self.assertEqual(get_user_model().objects.count(), 1)

    @override_settings(GOOGLE_OAUTH_ENABLED=True)
    def test_new_google_account_can_proceed(self):
        from django.test import RequestFactory
        request = RequestFactory().get("/oauth/google/login/callback/")
        self.assertIsNone(
            self.adapter.pre_social_login(request, self.fake_login())
        )

    @override_settings(GOOGLE_OAUTH_ENABLED=True)
    def test_returning_google_identity_can_proceed(self):
        from django.test import RequestFactory
        request = RequestFactory().get("/oauth/google/login/callback/")
        self.assertIsNone(
            self.adapter.pre_social_login(request, self.fake_login(existing=True))
        )
