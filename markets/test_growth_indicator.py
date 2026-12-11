"""Historical formula-based estimate tests. Never call a market-data API."""
from datetime import date, timedelta
from decimal import Decimal
from math import sin

from django.test import TestCase
from django.urls import reverse

from .growth_indicator import HORIZON, MIN_HISTORY, analyze_growth_history
from .models import MarketAsset, PriceBar


def make_trending_bars(count=500, start=date(2015, 1, 1)):
    # Historical *synthetic* closes for test coverage; intentionally not labeled
    # as real-market historical backtesting or forward predictive validation.
    return [
        {"date": start + timedelta(days=i),
         "close": Decimal(str(round(100 + i * 0.21 + 4 * sin(i / 7), 4)))}
        for i in range(count)
    ]


class GrowthStudyUnitTests(TestCase):
    def test_insufficient_data_does_not_create_projection(self):
        self.assertIsNone(analyze_growth_history(make_trending_bars(MIN_HISTORY - 1)))

    def test_only_completed_outcomes_and_dated_series(self):
        bars = make_trending_bars(520)
        result = analyze_growth_history(bars)
        self.assertIsNotNone(result)
        self.assertEqual(result.bars, 520)
        self.assertEqual(result.horizon, HORIZON)
        self.assertEqual(result.as_of, bars[-1]["date"])
        self.assertTrue(0 <= result.rsi14 <= 100)
        self.assertGreater(result.ema200, 0)
        if result.sample_to is not None:
            self.assertLessEqual(result.sample_to, result.as_of)
        if result.median_pct is not None:
            self.assertGreaterEqual(result.sample_size, 3)
            self.assertEqual(result.trend, "Trend filter met")
            self.assertLessEqual(result.lower_pct, result.median_pct)
            self.assertLessEqual(result.median_pct, result.upper_pct)
            self.assertGreaterEqual(result.positive_fraction, 0)
            self.assertLessEqual(result.positive_fraction, 1)

    def test_rejects_invalid_prices_and_duplicate_dates(self):
        rows = make_trending_bars(260)
        rows[-1] = {**rows[-1], "close": Decimal("NaN")}
        self.assertIsNone(analyze_growth_history(rows))
        rows = make_trending_bars(260)
        rows[-1] = {**rows[-1], "date": rows[-2]["date"]}
        self.assertIsNone(analyze_growth_history(rows))

    def test_no_guaranteed_positive_prediction_for_downtrend(self):
        rows = [
            {"date": date(2015, 1, 1) + timedelta(days=i),
             "close": Decimal(str(300 - i * 0.15))}
            for i in range(300)
        ]
        result = analyze_growth_history(rows)
        self.assertEqual(result.trend, "Trend filter not met")
        self.assertIsNone(result.median_pct)
        self.assertIsNone(result.projected_close)

    def test_last_matured_outcome_not_reused_as_future_label(self):
        bars = make_trending_bars(400)
        a = analyze_growth_history(bars)
        b = analyze_growth_history(bars + make_trending_bars(1, start=bars[-1]["date"] + timedelta(days=1)))
        self.assertEqual(a.horizon, b.horizon)
        # No future prices are pulled beyond the final passed date.
        if a.sample_to:
            self.assertLessEqual(a.sample_to, a.as_of)
        if b.sample_to:
            self.assertLessEqual(b.sample_to, b.as_of)


class GrowthStudyViewTests(TestCase):
    def setUp(self):
        self.asset = MarketAsset.objects.create(ticker="SPY", name="Test SPY", asset_type="etf")

    def test_missing_history_displays_no_guarantee_and_required_count(self):
        response = self.client.get(reverse("markets:asset_detail", args=["SPY"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "NO RETURNS ARE GUARANTEED")
        self.assertContains(response, "At least 220 dated close records")
        self.assertNotContains(response, "Historical median next 21-session return")

    def test_history_displays_assumptions_and_actual_end_date(self):
        bars = make_trending_bars(330)
        PriceBar.objects.bulk_create([
            PriceBar(asset=self.asset, date=row["date"], close=row["close"],
                     source="unit-test-synthetic")
            for row in bars
        ])
        response = self.client.get(reverse("markets:asset_detail", args=["SPY"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Trend-based growth estimate")
        if response.context["growth_study"].median_pct is not None:
            self.assertContains(response, "historical conditional estimate")
        else:
            self.assertContains(response, "No growth estimate is shown")
        self.assertContains(response, str(bars[-1]["date"]))
        self.assertContains(response, "not the exact Pine Script strategy")
        self.assertContains(response, "Not a live quote", count=1)

    def test_no_estimate_leaks_into_public_forecast_api(self):
        bars = make_trending_bars(250)
        PriceBar.objects.bulk_create([
            PriceBar(asset=self.asset, date=row["date"], close=row["close"])
            for row in bars
        ])
        data = self.client.get(reverse("markets:api_forecast", args=["SPY"])).json()
        self.assertEqual(data["status"], "unavailable")
        self.assertIsNone(data["expected_return"])
