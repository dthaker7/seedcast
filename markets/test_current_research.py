"""Offline tests for the restricted current-market research interface."""
import io
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .current_research import evaluate_current_research
from .models import MarketAsset, PriceBar
from .research_history import ResearchDailySeries, fetch_research_daily_series, parse_daily_series
from .research_quotes import ResearchFeedError, ResearchQuote


class PrivateResearchHistoryTests(TestCase):
    def make_payload(self, size=300, ticker="AAPL"):
        now = datetime.now(timezone.utc).date()
        return {"meta": {"symbol": ticker}, "status": "ok", "values": [
            {"datetime": (now-timedelta(days=i)).isoformat(),
             "close": str(Decimal("210") - Decimal(i) / 5)}
            for i in range(size)
        ]}

    def test_sorted_daily_series_and_source_dates(self):
        result = parse_daily_series("AAPL", self.make_payload(300))
        self.assertEqual(len(result.bars), 300)
        self.assertLess(result.bars[0]["date"], result.bars[-1]["date"])
        self.assertEqual(result.as_of, datetime.now(timezone.utc).date())
        self.assertEqual(result.bars[-1]["close"], Decimal("210"))

    def test_unsupported_malformed_and_future_bars_rejected(self):
        payload = self.make_payload()
        with self.assertRaises(ResearchFeedError):
            parse_daily_series("SPY", payload)
        payload["values"][0]["close"] = "NaN"
        with self.assertRaises(ResearchFeedError):
            parse_daily_series("AAPL", payload)
        payload = self.make_payload()
        payload["values"][0]["datetime"] = (datetime.now(timezone.utc).date()+timedelta(days=2)).isoformat()
        with self.assertRaises(ResearchFeedError):
            parse_daily_series("AAPL", payload)
        payload = self.make_payload()
        payload["values"][0]["datetime"] = payload["values"][1]["datetime"]
        with self.assertRaises(ResearchFeedError):
            parse_daily_series("AAPL", payload)

    def test_no_network_when_disabled_or_invalid_symbol(self):
        with patch.dict("os.environ", {"TWELVEDATA_RESEARCH_ENABLED": "false"}):
            with patch("markets.research_history.urlopen") as network:
                with self.assertRaises(ResearchFeedError):
                    fetch_research_daily_series("AAPL")
                with self.assertRaises(ResearchFeedError):
                    fetch_research_daily_series("UNKNOWN")
                network.assert_not_called()

    def test_allowlisted_hardcoded_url_private_key_and_response(self):
        class FakeResponse:
            headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, count):
                return json.dumps(self.data).encode()
        response = FakeResponse()
        response.data = self.make_payload()
        variables = {
            "TWELVEDATA_RESEARCH_ENABLED": "true",
            "TWELVEDATA_RESEARCH_ONLY": "true",
            "TWELVEDATA_API_KEY": "secret-test-value",
        }
        with patch.dict("os.environ", variables), patch(
            "markets.research_history.urlopen", return_value=response
        ) as network:
            result = fetch_research_daily_series("aapl", 300)
            self.assertEqual(len(result.bars), 300)
            request = network.call_args.args[0]
            self.assertTrue(request.full_url.startswith("https://api.twelvedata.com/time_series?"))
            self.assertIn("symbol=AAPL", request.full_url)
            self.assertIn("outputsize=300", request.full_url)


class CurrentPriceEngineTests(TestCase):
    def make_data(self, recent=True, quote_minutes=5):
        now = datetime.now(timezone.utc)
        lag = 1 if recent else 20
        dates = [
            now.date()-timedelta(days=i+lag)
            for i in range(320)
        ]
        bars = tuple({
            "date": dt,
            "close": Decimal("120")-Decimal(i)/Decimal("8"),
        } for i, dt in reversed(list(enumerate(dates))))
        history = ResearchDailySeries("AAPL", bars, bars[-1]["date"])
        quote = ResearchQuote("AAPL", Decimal("122.75"), "USD",
                              now-timedelta(minutes=quote_minutes))
        return history, quote, now

    def test_recent_bars_and_quote_metadata_are_preserved(self):
        history, quote, now = self.make_data()
        result = evaluate_current_research(history, quote, now)
        self.assertEqual(result.ticker, "AAPL")
        self.assertEqual(result.quote_freshness, "recent spot snapshot")
        self.assertEqual(result.daily_freshness, "recent daily history")
        self.assertEqual(result.current_quote.price, Decimal("122.75"))
        self.assertEqual(result.study.as_of, history.as_of)
        # No fabricated estimate when trend filter or historical sample count fails.
        if result.conditional_illustration is not None:
            self.assertIsNotNone(result.study.median_pct)

    def test_stale_history_suppresses_any_current_target(self):
        history, quote, now = self.make_data(recent=False)
        result = evaluate_current_research(history, quote, now)
        self.assertEqual(result.daily_freshness, "stale daily history")
        self.assertIsNone(result.conditional_illustration)

    def test_stale_spot_suppresses_any_current_target(self):
        history, quote, now = self.make_data(quote_minutes=60)
        result = evaluate_current_research(history, quote, now)
        self.assertEqual(result.quote_freshness, "dated spot snapshot")
        self.assertIsNone(result.conditional_illustration)

    def test_mismatched_symbols_rejected(self):
        history, quote, now = self.make_data()
        quote = ResearchQuote("MSFT", Decimal("100"), "USD", quote.as_of_utc)
        with self.assertRaises(ResearchFeedError):
            evaluate_current_research(history, quote, now)

    def test_command_does_not_print_market_prices(self):
        history, quote, now = self.make_data()
        obj = evaluate_current_research(history, quote, now)
        stream = io.StringIO()
        with patch("markets.management.commands.check_current_research.run_private_research",
                   return_value=obj):
            call_command("check_current_research", "AAPL", stdout=stream)
        output = stream.getvalue()
        self.assertIn("Research connection verified", output)
        self.assertNotIn("122.75", output)
        self.assertNotIn("secret-test-value", output)
        self.assertIn("No provider prices", output)

    def test_public_market_page_does_not_trigger_private_feed(self):
        MarketAsset.objects.create(ticker="AAPL", name="Apple", asset_type="stock")
        with patch("markets.research_history.urlopen") as history, patch(
            "markets.research_quotes.urlopen"
        ) as quote:
            response = self.client.get(reverse("markets:asset_detail", args=["AAPL"]))
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "122.75")
            history.assert_not_called()
            quote.assert_not_called()
