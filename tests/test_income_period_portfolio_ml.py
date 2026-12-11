from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from markets.models import Forecast, MarketAsset, PriceBar
from markets.views import build_portfolio_model_outlook
from money.models import FinancialProfile, MonthlyBudget


class IncomePeriodTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("wages", password="test-password-123")
        FinancialProfile.objects.create(user=self.user)
        self.client.force_login(self.user)

    def submit(self, period, income, hours=None):
        data = {
            "month": "2026-11-01",
            "income": income,
            "income_period": period,
            "fixed_expenses": "200",
            "flexible_expenses": "100",
            "debt_payments": "0",
        }
        if hours is not None:
            data["hours_per_week"] = hours
        return self.client.post(reverse("money:budget_create"), data)

    def test_hourly_pay_is_normalized_to_monthly(self):
        response = self.submit("hourly", "20", "40")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(MonthlyBudget.objects.get().income, Decimal("3466.67"))

    def test_yearly_pay_is_normalized_to_monthly(self):
        response = self.submit("yearly", "48000")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(MonthlyBudget.objects.get().income, Decimal("4000.00"))

    def test_monthly_pay_remains_unchanged(self):
        response = self.submit("monthly", "1500")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(MonthlyBudget.objects.get().income, Decimal("1500.00"))

    def test_hourly_requires_weekly_hours(self):
        response = self.submit("hourly", "20")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter your average paid hours per week")
        self.assertFalse(MonthlyBudget.objects.exists())

    def test_income_period_is_visible(self):
        self.assertContains(self.client.get(reverse("money:budget_create")), "Income entered as")


class PortfolioForecastSafetyTests(TestCase):
    def setUp(self):
        self.assets = [MarketAsset.objects.create(
            ticker=t, name=t+" ETF", asset_type="etf"
        ) for t in ("SPY", "VTI")]

    def test_missing_fund_forecasts_are_not_invented(self):
        result = build_portfolio_model_outlook(1000, {"SPY": 50, "VTI": 50})
        self.assertFalse(result["available"])

    def test_stale_saved_models_are_rejected(self):
        old = timezone.localdate().replace(year=2017)
        for asset in self.assets:
            PriceBar.objects.create(asset=asset, date=old, close=100, source="test")
            Forecast.objects.create(asset=asset, as_of_date=old,
                expected_return=Decimal("0.05"), p10_return=Decimal("-0.1"),
                p90_return=Decimal("0.1"))
        result = build_portfolio_model_outlook(1000, {"SPY": 50, "VTI": 50})
        self.assertFalse(result["available"])

    def test_fresh_fund_model_estimates_are_weighted(self):
        today = timezone.localdate()
        for asset, expectation in zip(self.assets, ("0.02", "0.04")):
            PriceBar.objects.create(asset=asset, date=today, close=100, source="test")
            Forecast.objects.create(asset=asset, as_of_date=today,
                expected_return=Decimal(expectation), p10_return=Decimal("-0.05"),
                p90_return=Decimal("0.1"), model_version="test-gbr")
        result = build_portfolio_model_outlook(1000, {"SPY": 25, "VTI": 75})
        self.assertTrue(result["available"])
        self.assertEqual(result["model_return_pct"], Decimal("3.50"))
        self.assertEqual(result["estimated_value"], Decimal("1035.00"))

    def test_no_false_12_month_model_prediction(self):
        r = build_portfolio_model_outlook(1000, {"SPY": 50, "VTI": 50})
        self.assertFalse(r["available"])
