from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from money.models import FinancialProfile, MonthlyBudget


class CoachConversationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "coach-user", password="test-password-123"
        )
        self.other = get_user_model().objects.create_user(
            "coach-other", password="test-password-123"
        )
        self.client.force_login(self.user)
        profile = FinancialProfile.objects.create(user=self.user, emergency_fund_months=1)
        MonthlyBudget.objects.create(
            profile=profile, month=date(2026, 11, 1),
            income=Decimal("2200"), fixed_expenses=Decimal("1000"),
            flexible_expenses=Decimal("600"), debt_payments=Decimal("100")
        )

    def ask(self, question):
        return self.client.post(reverse("guide:home"), {"question": question})

    def test_multiple_turns_preserve_history_and_sources(self):
        self.assertContains(self.ask("What is my surplus?"), "$500.00")
        response = self.ask("Why?")
        self.assertContains(response, "What is my surplus?")
        self.assertContains(response, "Why?")
        self.assertContains(response, "Latest saved MonthlyBudget")
        self.assertEqual(len(response.context["conversation"]), 2)
        self.assertContains(response, "Income (USD 2,200.00) minus fixed expenses")

    def test_followup_without_context_does_not_invent_data(self):
        response = self.ask("Tell me more")
        self.assertContains(response, "I can explain saved Seedcast results")
        self.assertEqual(len(response.context["conversation"]), 1)

    def test_followup_cannot_override_stock_pick_refusal(self):
        self.ask("What is my surplus?")
        response = self.ask("Which ETF should I buy?")
        self.assertContains(response, "cannot choose an investment")
        self.assertTrue(response.context["conversation"][-1]["refused"])

    def test_conversation_capped_at_eight_turns(self):
        for _ in range(11):
            self.ask("What is my surplus?")
        response = self.client.get(reverse("guide:home"))
        self.assertEqual(len(response.context["conversation"]), 8)

    def test_history_is_user_scoped_even_in_shared_browser_session(self):
        self.ask("What is my surplus?")
        self.client.force_login(self.other)
        response = self.client.get(reverse("guide:home"))
        self.assertEqual(response.context["conversation"], [])
        self.assertNotContains(response, "$500.00")

    def test_clear_uses_post_and_removes_only_own_history(self):
        self.ask("What is my surplus?")
        self.assertEqual(self.client.get(reverse("guide:clear")).status_code, 405)
        response = self.client.post(reverse("guide:clear"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse("guide:home")).context["conversation"], [])

    def test_unknown_question_does_not_claim_model_reasoning(self):
        response = self.ask("Tell me the best pizza in Champaign")
        self.assertContains(response, "I can explain saved Seedcast results")
        self.assertNotContains(response, "Based on my model analysis")

    def test_escape_user_submitted_html(self):
        response = self.ask("Explain <script>alert('danger')</script>")
        self.assertNotContains(response, "<script>", html=False)
        self.assertContains(response, "&lt;script&gt;", html=False)

    def test_split_why_explains_saved_emergency_fund_rule(self):
        self.ask("How was my Seed Split calculated?")
        response = self.ask("Why?")
        self.assertContains(response, "Why your Seed Split looks this way")
        self.assertContains(response, "fixed educational rules")
        self.assertContains(response, "1.0 months saved")
