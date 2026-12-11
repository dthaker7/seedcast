import json
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from money.models import FinancialProfile, MonthlyBudget
from .gemini import GeminiError, explain_with_gemini, configured
from .service import GuideAnswer


class GeminiDemoTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("gemini-test-user", password="safe-test-password")
        self.client.force_login(self.user)
        profile = FinancialProfile.objects.create(user=self.user, emergency_fund_months=2)
        MonthlyBudget.objects.create(profile=profile, month=date(2026, 11, 1),
                                     income=Decimal("2000"), fixed_expenses=Decimal("1000"),
                                     flexible_expenses=Decimal("300"), debt_payments=Decimal("100"))
        self.url = reverse("guide:home")

    def test_gemini_disabled_by_default_does_not_send_network(self):
        with patch.dict("os.environ", {"SEEDCAST_GEMINI_ENABLED": "false", "GEMINI_API_KEY": ""}):
            with patch("guide.gemini.urlopen") as network:
                response = self.client.post(self.url, {"question": "What is my surplus?", "use_gemini": "on"})
                self.assertContains(response, "$600.00")
                self.assertFalse(response.context["gemini_available"])
                network.assert_not_called()

    def test_gemini_is_off_without_explicit_opt_in(self):
        env = {"SEEDCAST_GEMINI_ENABLED": "true", "SEEDCAST_GEMINI_DEMO_ONLY": "true", "GEMINI_API_KEY": "mock-key"}
        with patch.dict("os.environ", env), patch("guide.gemini.urlopen") as network:
            response = self.client.post(self.url, {"question": "What is my surplus?"})
            self.assertContains(response, "$600.00")
            self.assertTrue(response.context["gemini_available"])
            network.assert_not_called()

    def test_consent_only_calls_provider_and_preserves_sources(self):
        env = {"SEEDCAST_GEMINI_ENABLED": "true", "SEEDCAST_GEMINI_DEMO_ONLY": "true",
               "GEMINI_API_KEY": "mock-key", "GEMINI_MODEL": "gemini-2.5-flash-lite"}
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self, amount): return json.dumps({
                "candidates": [{"content": {"parts": [{"text": "Your documented surplus is $600.00."}]}}]
            }).encode()
        with patch.dict("os.environ", env), patch("guide.gemini.urlopen", return_value=FakeResponse()) as network:
            response = self.client.post(self.url, {"question": "What is my surplus?", "use_gemini": "on"})
            self.assertContains(response, "Your documented surplus is $600.00.")
            self.assertContains(response, "Optional Google Gemini rephrasing")
            self.assertContains(response, "Latest saved MonthlyBudget")
            request = network.call_args.args[0]
            self.assertEqual(request.headers["X-goog-api-key"], "mock-key")
            self.assertNotIn("mock-key", request.full_url)
            data = json.loads(request.data.decode())
            self.assertIn("$600.00", data["contents"][0]["parts"][0]["text"])

    def test_refused_stock_advice_never_sent(self):
        env = {"SEEDCAST_GEMINI_ENABLED": "true", "SEEDCAST_GEMINI_DEMO_ONLY": "true", "GEMINI_API_KEY": "mock-key"}
        with patch.dict("os.environ", env), patch("guide.gemini.urlopen") as network:
            response = self.client.post(self.url, {"question": "Which ETF should I buy?", "use_gemini": "on"})
            self.assertContains(response, "cannot choose an investment")
            network.assert_not_called()

    def test_provider_error_falls_back_to_local_calculation(self):
        env = {"SEEDCAST_GEMINI_ENABLED": "true", "SEEDCAST_GEMINI_DEMO_ONLY": "true", "GEMINI_API_KEY": "mock-key"}
        with patch.dict("os.environ", env), patch("guide.gemini.urlopen", side_effect=TimeoutError):
            response = self.client.post(self.url, {"question": "What is my surplus?", "use_gemini": "on"})
            self.assertContains(response, "$600.00")
            self.assertNotContains(response, "Optional Google Gemini rephrasing")

    def test_gemini_usage_limited_per_session(self):
        env = {"SEEDCAST_GEMINI_ENABLED": "true", "SEEDCAST_GEMINI_DEMO_ONLY": "true", "GEMINI_API_KEY": "mock-key"}
        with patch.dict("os.environ", env), patch("guide.gemini.urlopen", side_effect=TimeoutError) as network:
            for _ in range(14):
                self.client.post(self.url, {"question": "What is my surplus?", "use_gemini": "on"})
            self.assertEqual(network.call_count, 12)

    def test_disallow_unsupported_model_config(self):
        env = {"SEEDCAST_GEMINI_ENABLED": "true", "SEEDCAST_GEMINI_DEMO_ONLY": "true",
               "GEMINI_API_KEY": "mock-key", "GEMINI_MODEL": "unrecognized-model"}
        answer = GuideAnswer("test", "Grounded facts", ("local",))
        with patch.dict("os.environ", env), patch("guide.gemini.urlopen") as network:
            with self.assertRaises(GeminiError):
                explain_with_gemini("Hello", answer)
            network.assert_not_called()
