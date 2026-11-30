from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from goals.models import SavingsGoal
from markets.models import Forecast, MarketAsset
from money.models import FinancialProfile, MonthlyBudget


class GroundedGuideTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("guide-user", password="test-password-123")
        self.profile = FinancialProfile.objects.create(user=self.user, emergency_fund_months=2)
        self.budget = MonthlyBudget.objects.create(
            profile=self.profile,
            month=date(2026, 11, 1),
            income=Decimal("2000"),
            fixed_expenses=Decimal("1000"),
            flexible_expenses=Decimal("500"),
            debt_payments=Decimal("100"),
        )
        self.client.force_login(self.user)

    def ask(self, question):
        return self.client.post(reverse("guide:home"), {"question": question})

    def test_surplus_answer_uses_saved_values(self):
        response = self.ask("What is my latest surplus?")
        self.assertContains(response, "$2,000.00")
        self.assertContains(response, "$400.00")
        self.assertContains(response, "Latest saved MonthlyBudget")

    def test_seed_split_answer_lists_actual_buckets(self):
        response = self.ask("How was my Seed Split calculated?")
        self.assertContains(response, "Emergency fund: $240.00")
        self.assertContains(response, "Extra debt payoff: $80.00")

    def test_goal_answer_uses_owned_goal(self):
        SavingsGoal.objects.create(
            user=self.user,
            name="Laptop",
            target_amount=Decimal("2000"),
            current_savings=Decimal("500"),
            monthly_contribution=Decimal("150"),
            horizon_months=10,
        )
        response = self.ask("Am I on track for my goal?")
        self.assertContains(response, "Goal scenario: Laptop")
        self.assertContains(response, "$2,000.00")

    def test_forecast_answer_uses_saved_record_and_staleness(self):
        asset = MarketAsset.objects.create(ticker="AAPL", name="Apple", asset_type="stock")
        Forecast.objects.create(
            asset=asset,
            as_of_date=date(2017, 2, 16),
            expected_return=Decimal("0.01"),
            p10_return=Decimal("-0.03"),
            p90_return=Decimal("0.05"),
            probability_positive=Decimal("0.55"),
            data_source="test-source",
        )
        response = self.ask("Explain the saved AAPL forecast")
        self.assertContains(response, "1.00%")
        self.assertContains(response, "-3.00% to 5.00%")
        self.assertContains(response, "stale historical demonstration data")
        self.assertContains(response, "test-source")

    def test_stock_pick_request_is_refused(self):
        response = self.ask("Which stock should I buy?")
        self.assertContains(response, "I cannot choose an investment for you")
        self.assertContains(response, "Seedcast educational-use policy")

    def test_missing_data_is_not_invented(self):
        self.budget.delete()
        response = self.ask("What is my surplus?")
        self.assertContains(response, "No money snapshot is available")
        self.assertContains(response, "will not guess")

    def test_login_required(self):
        self.client.logout()
        response = self.client.get(reverse("guide:home"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('guide:home')}")
