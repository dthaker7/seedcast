"""The coach must visibly distinguish Gemini from local explanations."""
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from money.models import FinancialProfile, MonthlyBudget


class CoachProviderStatusTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("provider-test", password="test-only-secret")
        p = FinancialProfile.objects.create(user=self.user, emergency_fund_months=2)
        MonthlyBudget.objects.create(
            profile=p, month=date(2026, 11, 1),
            income=Decimal("2000"), fixed_expenses=Decimal("1000"),
            flexible_expenses=Decimal("300"), debt_payments=Decimal("100"),
        )
        self.client.force_login(self.user)
        self.url = reverse("guide:home")

    def test_without_opt_in_marks_answer_local(self):
        with patch.dict("os.environ", {
            "SEEDCAST_GEMINI_ENABLED": "true",
            "SEEDCAST_GEMINI_DEMO_ONLY": "true",
            "GEMINI_API_KEY": "fake-key"
        }):
            r = self.client.post(self.url, {"question": "What is my surplus?"})
        self.assertContains(r, "Local Seedcast explanation")
        self.assertEqual(r.context["conversation"][-1]["provider_status"], "local")

    def test_success_labels_gemini_clearly(self):
        from guide.service import GuideAnswer
        with patch.dict("os.environ", {
            "SEEDCAST_GEMINI_ENABLED": "true",
            "SEEDCAST_GEMINI_DEMO_ONLY": "true",
            "GEMINI_API_KEY": "fake-key"
        }), patch("guide.conversation.explain_with_gemini",
                  return_value=GuideAnswer(
                      "Gemini explanation", "The saved surplus is $600.00.",
                      ("Latest saved MonthlyBudget", "Optional Google Gemini rephrasing")
                  )) as network:
            r = self.client.post(self.url, {
                "question": "What is my surplus?", "use_gemini": "on"
            })
        self.assertEqual(network.call_count, 1)
        self.assertEqual(r.context["conversation"][-1]["provider_status"], "gemini")
        self.assertContains(r, "Gemini used.")

    def test_provider_failure_reports_fallback_not_ai(self):
        from guide.gemini import GeminiError
        with patch.dict("os.environ", {
            "SEEDCAST_GEMINI_ENABLED": "true",
            "SEEDCAST_GEMINI_DEMO_ONLY": "true",
            "GEMINI_API_KEY": "fake-key"
        }), patch("guide.conversation.explain_with_gemini",
                  side_effect=GeminiError("hidden provider error")):
            r = self.client.post(self.url, {
                "question": "What is my surplus?", "use_gemini": "on"
            })
        self.assertEqual(r.context["conversation"][-1]["provider_status"], "fallback")
        self.assertContains(r, "Local fallback used.")
        self.assertNotContains(r, "hidden provider error")
        self.assertContains(r, "$600.00")

    def test_quota_exhaustion_reports_local_status(self):
        with patch.dict("os.environ", {
            "SEEDCAST_GEMINI_ENABLED": "true",
            "SEEDCAST_GEMINI_DEMO_ONLY": "true",
            "GEMINI_API_KEY": "fake-key"
        }), patch("guide.conversation.explain_with_gemini") as network:
            session = self.client.session
            from django.utils import timezone
            session["seedcast_gemini_demo_quota_" + str(self.user.pk)] = {
                "date": timezone.localdate().isoformat(), "calls": 12,
            }
            session.save()
            r = self.client.post(self.url, {
                "question": "What is my surplus?", "use_gemini": "on"
            })
        network.assert_not_called()
        self.assertEqual(r.context["conversation"][-1]["provider_status"], "limit")
        self.assertContains(r, "demo quota reached")
