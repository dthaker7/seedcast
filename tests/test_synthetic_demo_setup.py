"""End-to-end guardrails for opt-in, fictional starter data."""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from goals.models import SavingsGoal
from money.demo_data import demo_data_available
from money.models import FinancialProfile, MonthlyBudget
from planning.models import Transaction


class SyntheticDemoSetupTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user("demo-seeder", password="test-password-123")
        self.other = User.objects.create_user("other-seeder", password="test-password-123")
        self.url = reverse("money:load_demo_data")

    def test_login_and_post_required(self):
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertFalse(MonthlyBudget.objects.exists())
        self.assertFalse(Transaction.objects.exists())

    def test_opt_in_populates_only_own_fake_data(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("money:dashboard")), "Load synthetic demo data")
        response = self.client.post(self.url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Synthetic demo records loaded")
        profile = FinancialProfile.objects.get(user=self.user)
        budget = MonthlyBudget.objects.get(profile=profile)
        self.assertEqual(budget.surplus, Decimal("1000.00"))
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 8)
        self.assertEqual(SavingsGoal.objects.filter(user=self.user).count(), 1)
        self.assertEqual(SavingsGoal.objects.get(user=self.user).annual_return_rate, Decimal("0"))
        self.assertFalse(Transaction.objects.filter(user=self.other).exists())
        self.assertFalse(SavingsGoal.objects.filter(user=self.other).exists())
        self.assertContains(response, "Seed Split")
        self.assertNotContains(response, "Load synthetic demo data")
        self.assertFalse(demo_data_available(self.user))

        guide = self.client.get(reverse("guide:home"))
        self.assertEqual(guide.status_code, 200)
        spending = self.client.get(reverse("planning:transactions"))
        self.assertContains(spending, "Streaming Subscription")
        goals = self.client.get(reverse("goals:list"))
        self.assertContains(goals, "Demo emergency fund")

    def test_repeat_click_does_not_duplicate(self):
        self.client.force_login(self.user)
        self.client.post(self.url)
        self.client.post(self.url)
        self.assertEqual(MonthlyBudget.objects.filter(profile__user=self.user).count(), 1)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 8)
        self.assertEqual(SavingsGoal.objects.filter(user=self.user).count(), 1)

    def test_existing_budget_never_overwritten(self):
        p = FinancialProfile.objects.create(user=self.user, emergency_fund_months=Decimal("5"))
        original = MonthlyBudget.objects.create(
            profile=p, month=date(2026, 1, 1),
            income=Decimal("19"), fixed_expenses=Decimal("5"),
            flexible_expenses=Decimal("3"), debt_payments=Decimal("0")
        )
        self.client.force_login(self.user)
        self.client.post(self.url)
        self.assertEqual(MonthlyBudget.objects.count(), 1)
        original.refresh_from_db()
        self.assertEqual(original.income, Decimal("19"))
        self.assertEqual(p.emergency_fund_months, Decimal("5"))
        self.assertFalse(Transaction.objects.exists())
        self.assertFalse(SavingsGoal.objects.exists())

    def test_existing_transactions_or_goals_block_setup(self):
        Transaction.objects.create(
            user=self.user, date=date(2026, 1, 1),
            description="My existing record", amount=Decimal("-2")
        )
        self.client.force_login(self.user)
        self.client.post(self.url)
        self.assertFalse(MonthlyBudget.objects.exists())
        self.assertEqual(Transaction.objects.count(), 1)
        self.assertFalse(SavingsGoal.objects.exists())

    def test_separate_new_user_can_load_their_own_demo(self):
        self.client.force_login(self.user)
        self.client.post(self.url)
        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse("money:dashboard")), "Load synthetic demo data")
        self.client.post(self.url)
        self.assertEqual(MonthlyBudget.objects.count(), 2)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 8)
        self.assertEqual(Transaction.objects.filter(user=self.other).count(), 8)
