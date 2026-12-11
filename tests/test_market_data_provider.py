from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, SimpleTestCase, override_settings
from django.urls import reverse

from markets.market_data_provider import (
    MarketDataError, parse_daily_bars, parse_quote, fetch_daily_history, fetch_quote
)
from markets.models import MarketAsset


class ProviderParsingTests(SimpleTestCase):
    def test_history_end_date_is_enforced(self):
        payload = {"meta": {"symbol": "SPY"}, "values": [
            {"datetime": "2026-12-10", "close": "600.23", "volume": "1000"},
            {"datetime": "2026-12-09", "close": "599.10", "volume": "990"},
        ]}
        self.assertEqual(
            parse_daily_bars(payload, symbol="SPY")[-1],
            (date(2026, 12, 10), Decimal("600.23"), 1000)
        )
        with self.assertRaises(MarketDataError):
            parse_daily_bars({
                **payload, "values": [{"datetime": "2026-12-11",
                                       "close": "610", "volume": "1000"}]
            }, symbol="SPY")

    def test_no_duplicate_dates_or_bad_values(self):
        with self.assertRaises(MarketDataError):
            parse_daily_bars({"meta": {"symbol": "SPY"}, "values": [
                {"datetime": "2026-12-10", "close": "-1", "volume": "10"}
            ]}, symbol="SPY")
        with self.assertRaises(MarketDataError):
            parse_daily_bars({"meta": {"symbol": "SPY"}, "values": [
                {"datetime": "2026-12-10", "close": "1", "volume": "10"},
                {"datetime": "2026-12-10", "close": "2", "volume": "10"},
            ]}, symbol="SPY")

    def test_foreign_symbol_rejected(self):
        with self.assertRaises(MarketDataError):
            parse_daily_bars({"meta": {"symbol": "MSFT"}, "values": [
                {"datetime": "2026-12-10", "close": "3", "volume": "10"}
            ]}, symbol="SPY")

    def test_quote_parsing_never_claims_realtime_verified(self):
        quote = parse_quote({"symbol": "SPY", "close": "650.25",
                             "datetime": "2026-12-10"}, symbol="SPY")
        self.assertFalse(quote["is_realtime_verified"])
        self.assertEqual(quote["price"], "650.25")

    @patch.dict("os.environ", {}, clear=True)
    def test_provider_calls_disabled_without_credentials(self):
        with self.assertRaises(MarketDataError):
            fetch_daily_history("SPY")
        with self.assertRaises(MarketDataError):
            fetch_quote("SPY")


class QuoteEndpointTests(TestCase):
    def setUp(self):
        cache.clear()
        MarketAsset.objects.create(ticker="SPY", name="SPY ETF", asset_type="etf")

    @patch.dict("os.environ", {"TWELVEDATA_API_ENABLED": "false",
                                "SEEDCAST_MARKET_PUBLIC_DISPLAY_LICENSED": "false"})
    def test_public_quote_disabled_without_license(self):
        response = self.client.get(reverse("markets:api_live_quote", args=["SPY"]))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["status"], "disabled")

    def test_unknown_ticker_rejected(self):
        self.assertEqual(
            self.client.get(reverse("markets:api_live_quote", args=["UNKNOWN"])).status_code, 404
        )

    @patch.dict("os.environ", {"TWELVEDATA_API_ENABLED": "true",
                                "SEEDCAST_MARKET_PUBLIC_DISPLAY_LICENSED": "true"})
    @patch("markets.views.fetch_quote")
    def test_licensed_quote_is_cached(self, mocked_quote):
        mocked_quote.return_value = {
            "symbol": "SPY", "price": "600.23", "provider_timestamp": "2026-12-10",
            "provider": "Twelve Data", "price_type": "provider_quote",
            "is_realtime_verified": False
        }
        url = reverse("markets:api_live_quote", args=["SPY"])
        self.assertEqual(self.client.get(url).json()["price"], "600.23")
        self.assertEqual(self.client.get(url).json()["price"], "600.23")
        mocked_quote.assert_called_once_with("SPY")
