from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import MarketAsset
from .portfolio import simulate_portfolio


class PaperPortfolioCalculationTests(TestCase):
    def test_weighted_return_and_stress_values_are_exact(self):
        result = simulate_portfolio(
            "1000", {"SPY": "60", "BND": "40"},
            {"SPY": "10", "BND": "-5"}, "-20",
        )
        self.assertEqual(result["weighted_return"], Decimal("4.00"))
        self.assertEqual(result["end_value"], Decimal("1040.00"))
        self.assertEqual(result["gain_loss"], Decimal("40.00"))
        self.assertEqual(result["stressed_value"], Decimal("832.00"))
        self.assertEqual(result["stress_change"], Decimal("-208.00"))
        self.assertEqual(result["largest_weight"], Decimal("60"))
        self.assertEqual(result["concentration_index"], Decimal("5200.00"))
        self.assertEqual(len(result["holdings"]), 2)

    def test_full_loss_assumption_is_not_negative_balance(self):
        result = simulate_portfolio(
            "200", {"SPY": 50, "BND": 50},
            {"SPY": -100, "BND": -100}, "-100",
        )
        self.assertEqual(result["end_value"], Decimal("0.00"))
        self.assertEqual(result["stressed_value"], Decimal("0.00"))

    def test_rejects_invalid_weights_and_assumptions(self):
        cases = [
            ("1000", {"SPY": 60, "BND": 30}, {"SPY": 5, "BND": 5}, -20),
            ("1000", {"SPY": 150, "BND": -50}, {"SPY": 5, "BND": 5}, 0),
            ("0", {"SPY": 50, "BND": 50}, {"SPY": 5, "BND": 5}, 0),
            ("1000", {"SPY": 50, "BND": 50}, {"SPY": "NaN", "BND": 5}, 0),
            ("1000", {"SPY": 50, "BND": 50}, {"SPY": 5, "BND": 5}, -150),
            ("1000", {"SPY": 50, "BND": 50}, {"SPY": 5, "BND": 5}, 20),
            ("1000", {"SPY": 50, "BND": 50}, {"SPY": 5}, 0),
        ]
        for principal, weights, returns, shock in cases:
            with self.subTest(case=(principal, weights, returns, shock)):
                with self.assertRaises(ValueError):
                    simulate_portfolio(principal, weights, returns, shock)

    def test_three_assets_are_supported(self):
        result = simulate_portfolio(
            "500", {"SPY": 40, "VXUS": 30, "BND": 30},
            {"SPY": 4, "VXUS": 5, "BND": 3}, -10,
        )
        self.assertEqual(len(result["holdings"]), 3)
        self.assertEqual(result["weighted_return"], Decimal("4.00"))


class PaperPortfolioViewTests(TestCase):
    def setUp(self):
        for ticker in ("SPY", "VXUS", "BND", "VTI"):
            MarketAsset.objects.create(
                ticker=ticker, name=ticker + " Fund", asset_type="etf"
            )
        MarketAsset.objects.create(ticker="AAPL", name="Apple", asset_type="stock")
        MarketAsset.objects.create(
            ticker="INACTIVE", name="Inactive", asset_type="etf", is_active=False
        )

    def sample(self, **extra):
        data = {
            "principal": "1000.00",
            "first": "SPY", "first_weight": "60", "first_return": "10",
            "second": "BND", "second_weight": "40", "second_return": "-5",
            "third": "", "third_weight": "0", "third_return": "0",
            "shock_pct": "-20",
        }
        data.update(extra)
        return data

    def test_page_and_nav_work_without_login(self):
        response = self.client.get(reverse("markets:paper_portfolio"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Paper Portfolio Lab")
        self.assertContains(response, "No real money")
        self.assertContains(response, "SPY")
        self.assertNotContains(response, "AAPL</option>")
        self.assertNotContains(response, "INACTIVE</option>")

    def test_valid_submission_displays_correct_scenario(self):
        response = self.client.post(reverse("markets:paper_portfolio"), self.sample())
        self.assertEqual(response.status_code, 200)
        result = response.context["result"]
        self.assertEqual(result["end_value"], Decimal("1040.00"))
        self.assertContains(response, "$1,040.00")
        self.assertContains(response, "$832.00")

    def test_rejects_duplicate_etfs_and_non_100_weights(self):
        response = self.client.post(reverse("markets:paper_portfolio"), self.sample(second="SPY"))
        self.assertIsNone(response.context["result"])
        self.assertContains(response, "Select different funds")
        response = self.client.post(reverse("markets:paper_portfolio"), self.sample(second_weight="20"))
        self.assertIsNone(response.context["result"])
        self.assertContains(response, "weights must total exactly 100%")

    def test_rejects_unsupported_and_inactive_assets(self):
        for ticker in ("AAPL", "INACTIVE", "NOTREAL"):
            response = self.client.post(reverse("markets:paper_portfolio"), self.sample(first=ticker))
            self.assertIsNone(response.context["result"])
            self.assertTrue(response.context["form"].errors)

    def test_three_fund_input_requires_valid_weights(self):
        response = self.client.post(
            reverse("markets:paper_portfolio"),
            self.sample(first_weight="40", second_weight="30", third="VXUS",
                        third_weight="30", third_return="8")
        )
        self.assertEqual(len(response.context["result"]["holdings"]), 3)
        response = self.client.post(
            reverse("markets:paper_portfolio"),
            self.sample(third="", third_weight="10")
        )
        self.assertIsNone(response.context["result"])
        self.assertTrue(response.context["form"].non_field_errors())

    def test_no_current_prices_or_quotes_appear_in_result(self):
        response = self.client.post(reverse("markets:paper_portfolio"), self.sample())
        self.assertNotContains(response, "real-time forecast")
        self.assertContains(response, "user-entered")
