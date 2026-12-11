from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from .services import adaptive_allocation_options, compare_scenarios


class AdaptiveFinancialEducationTests(SimpleTestCase):
    def test_options_conserve_surplus_and_do_not_rank_stocks(self):
        profile = SimpleNamespace(emergency_fund_months=Decimal("1"))
        budget = SimpleNamespace(surplus=Decimal("300.00"), debt_payments=Decimal("50.00"))
        options = adaptive_allocation_options(profile, budget, Decimal("24"))
        self.assertEqual(len(options), 3)
        self.assertEqual(options[0]["emergency"], Decimal("180.00"))
        self.assertEqual(options[0]["debt"], Decimal("60.00"))
        for item in options:
            self.assertEqual(item["emergency"] + item["debt"] + item["goals"], budget.surplus)
            self.assertGreaterEqual(item["goals"], 0)
            self.assertNotIn("buy", item["explanation"].lower())

    def test_no_debt_or_negative_surplus(self):
        profile = SimpleNamespace(emergency_fund_months=Decimal("7"))
        budget = SimpleNamespace(surplus=Decimal("87.43"), debt_payments=Decimal("0"))
        options = adaptive_allocation_options(profile, budget)
        self.assertTrue(all(item["debt"] == 0 for item in options))
        self.assertEqual(sum([options[0][key] for key in ("emergency", "debt", "goals")]), budget.surplus)
        self.assertEqual(adaptive_allocation_options(profile, SimpleNamespace(surplus=Decimal("-1"))), [])

    def test_timeline_starts_and_ends_at_computed_values(self):
        data = {
            "emergency_allocation": Decimal("50"), "extra_debt_payment": Decimal("25"),
            "debt_apr": Decimal("20"), "current_savings": Decimal("100"),
            "monthly_goal_savings": Decimal("50"), "months": 12,
            "annual_return": Decimal("0"), "monthly_expense_shock": Decimal("0"),
            "inflation_rate": Decimal("2"),
        }
        result = compare_scenarios(data, Decimal("200"))
        points = result["timeline"]
        self.assertEqual(points[0]["month"], 0)
        self.assertEqual(points[0]["base"], Decimal("100"))
        self.assertEqual(points[-1]["month"], 12)
        self.assertEqual(points[-1]["base"], result["base"])
        self.assertEqual(points[-1]["expanded"], result["expanded"])
        self.assertLess(result["expanded_in_today_dollars"], result["expanded"])

    def test_short_time_horizon_has_unique_valid_checkpoints(self):
        data = {
            "emergency_allocation": Decimal("0"), "extra_debt_payment": Decimal("0"),
            "debt_apr": Decimal("0"), "current_savings": Decimal("0"),
            "monthly_goal_savings": Decimal("100"), "months": 1,
            "annual_return": Decimal("0"),
        }
        result = compare_scenarios(data, Decimal("100"))
        self.assertEqual([point["month"] for point in result["timeline"]], [0, 1])
