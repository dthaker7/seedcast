import io
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse

from .models import MarketAsset
from .research_quotes import (
    ResearchFeedError, ResearchQuote, fetch_research_quote, parse_quote,
)


class HostedChartTests(TestCase):
    def test_curated_stock_embeds_provider_attribution(self):
        MarketAsset.objects.create(ticker="AAPL", name="Apple", asset_type="stock")
        response = self.client.get(reverse("markets:asset_detail", args=["AAPL"]))
        self.assertContains(response, "TradingView")
        self.assertContains(response, "NASDAQ:AAPL")
        self.assertContains(response, "delayed")
        self.assertContains(response, "embed-widget-advanced-chart.js")

    def test_unknown_fixture_asset_not_embedded(self):
        MarketAsset.objects.create(ticker="FAKE", name="Fictional", asset_type="stock")
        response = self.client.get(reverse("markets:asset_detail", args=["FAKE"]))
        self.assertNotContains(response, "embed-widget-advanced-chart.js")

    def test_public_api_never_exposes_research_quote(self):
        MarketAsset.objects.create(ticker="AAPL", name="Apple", asset_type="stock")
        data = self.client.get(reverse("markets:api_assets")).json()
        self.assertNotIn("real_time", str(data))
        self.assertNotIn("research_quote", str(data))


    def test_selected_etf_pair_displays_only_curated_provider_charts(self):
        for ticker in ("SPY", "VTI"):
            MarketAsset.objects.create(ticker=ticker, name=ticker + " fund", asset_type="etf")
        response = self.client.get(reverse("planning:etf_guide"), {"left": "SPY", "right": "VTI"})
        self.assertContains(response, "AMEX:SPY")
        self.assertContains(response, "AMEX:VTI")
        self.assertContains(response, "Chart by TradingView", count=2)
        self.assertEqual(response.context["comparison_charts"][0]["ticker"], "SPY")

    def test_unknown_symbol_never_injects_tradingview_embed(self):
        MarketAsset.objects.create(ticker="FAKE", name="Fictional", asset_type="etf")
        MarketAsset.objects.create(ticker="SPY", name="Known", asset_type="etf")
        response = self.client.get(reverse("planning:etf_guide"), {"left": "FAKE", "right": "SPY"})
        self.assertEqual(len(response.context["comparison_charts"]), 1)
        self.assertNotContains(response, '"symbol": "FAKE"')


class ResearchQuoteAdapterTests(TestCase):
    def sample(self):
        return {
            "symbol": "AAPL",
            "close": "201.50",
            "timestamp": int((datetime.now(timezone.utc) - timedelta(minutes=2)).timestamp()),
            "currency": "USD",
        }

    def test_parse_with_timestamp_and_price(self):
        quote = parse_quote("AAPL", self.sample())
        self.assertEqual(quote.price, Decimal("201.50"))
        self.assertEqual(quote.symbol, "AAPL")
        self.assertGreaterEqual(quote.age_seconds(), 0)

    def test_rejects_missing_and_fabricated_prices(self):
        for price in ("NaN", "Infinity", "0", "-12"):
            payload = self.sample()
            payload["close"] = price
            with self.subTest(price=price), self.assertRaises(ResearchFeedError):
                parse_quote("AAPL", payload)
        with self.assertRaises(ResearchFeedError):
            parse_quote("MSFT", self.sample())

    def test_rejects_future_timestamp(self):
        payload = self.sample()
        payload["timestamp"] = int((datetime.now(timezone.utc) + timedelta(days=2)).timestamp())
        with self.assertRaises(ResearchFeedError):
            parse_quote("AAPL", payload)

    def test_disabled_or_unknown_tickers_never_call_network(self):
        with patch.dict("os.environ", {"TWELVEDATA_RESEARCH_ENABLED": "false"}):
            with patch("markets.research_quotes.urlopen") as network:
                with self.assertRaises(ResearchFeedError):
                    fetch_research_quote("AAPL")
                with self.assertRaises(ResearchFeedError):
                    fetch_research_quote("FAKE")
                network.assert_not_called()

    def test_uses_only_hardcoded_provider_url_and_known_symbol(self):
        class FakeResponse:
            headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, maximum):
                import json
                return json.dumps(self.payload).encode("utf-8")
        response = FakeResponse()
        response.payload = self.sample()
        env = {
            "TWELVEDATA_RESEARCH_ENABLED": "true",
            "TWELVEDATA_RESEARCH_ONLY": "true",
            "TWELVEDATA_API_KEY": "mock-secret",
        }
        with patch.dict("os.environ", env), patch("markets.research_quotes.urlopen", return_value=response) as mock:
            quote = fetch_research_quote("aapl")
            self.assertEqual(quote.symbol, "AAPL")
            req = mock.call_args.args[0]
            self.assertTrue(req.full_url.startswith("https://api.twelvedata.com/quote?"))
            self.assertIn("symbol=AAPL", req.full_url)

    def test_command_prints_timestamp_only(self):
        sample_quote = ResearchQuote(
            "SPY", Decimal("400.50"), "USD",
            datetime.now(timezone.utc) - timedelta(minutes=3),
        )
        output = io.StringIO()
        with patch("markets.management.commands.check_research_feed.fetch_research_quote",
                   return_value=sample_quote):
            call_command("check_research_feed", "SPY", stdout=output)
        self.assertIn("Provider timestamp", output.getvalue())
        self.assertNotIn("400.50", output.getvalue())
        self.assertIn("No quote", output.getvalue())
