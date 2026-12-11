"""Smoke tests for the optional Google login configuration and legacy auth."""
from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse


class GoogleLoginVisibilityTests(TestCase):
    @override_settings(GOOGLE_OAUTH_ENABLED=False)
    def test_google_controls_hidden_without_secrets(self):
        for url in (reverse("login"), reverse("signup")):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "Continue with Google")
            self.assertNotContains(response, "Sign up with Google")

    @override_settings(GOOGLE_OAUTH_ENABLED=True)
    def test_google_controls_present_when_configured(self):
        self.assertContains(self.client.get(reverse("login")), "Continue with Google")
        self.assertContains(self.client.get(reverse("signup")), "Sign up with Google")

    def test_password_login_route_remains_available(self):
        self.assertEqual(reverse("login"), "/accounts/login/")
        self.assertEqual(reverse("signup"), "/accounts/signup/")
        self.assertEqual(reverse("logout"), "/accounts/logout/")
