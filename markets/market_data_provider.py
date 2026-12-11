"""Server-side Twelve Data ingestion. No credentials exposed in templates or URLs.

External requests are opt-in. Price history and quotes have separate access
flags; a provider API key alone is NOT a public redistribution license.
"""
import json
import os
from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ENDPOINT = "https://api.twelvedata.com"
ALLOWED_SYMBOLS = frozenset({"AAPL", "MSFT", "NVDA", "JNJ", "KO", "SPY", "VTI", "VXUS", "BND", "QQQ"})
HISTORY_CUTOFF = date(2026, 12, 10)
MAX_HISTORY_ROWS = 5000


class MarketDataError(Exception):
    pass


def _enabled():
    return os.getenv("TWELVEDATA_API_ENABLED", "false").casefold() == "true"


def _call(endpoint, params, *, transport=None):
    key = os.getenv("TWELVEDATA_API_KEY", "").strip()
    if not (_enabled() and key):
        raise MarketDataError("Market data API not configured.")
    # Provider auth goes in an HTTP header rather than the query string.
    url = ENDPOINT + endpoint + "?" + urlencode(params)
    request = Request(url, headers={"Authorization": "apikey " + key,
                                    "Accept": "application/json",
                                    "User-Agent": "Seedcast-market-data/1.0"})
    opener = transport or urlopen
    try:
        with opener(request, timeout=12) as response:
            payload = response.read(3_000_001)
        if len(payload) > 3_000_000:
            raise MarketDataError("Market data response too large.")
        result = json.loads(payload)
    except (HTTPError, URLError, OSError, ValueError, UnicodeError, TimeoutError) as exc:
        raise MarketDataError("Market data provider request failed.") from exc
    if not isinstance(result, dict) or result.get("status") == "error" or result.get("code"):
        raise MarketDataError("Market data provider returned an error or denied access.")
    return result


def parse_daily_bars(payload, *, symbol, end_date=HISTORY_CUTOFF, start_date=None):
    """Reject inconsistent, future-dated, duplicate or invalid provider records."""
    if payload.get("meta", {}).get("symbol", "").upper() != symbol:
        raise MarketDataError("Returned symbol does not match requested asset.")
    values = payload.get("values")
    if not isinstance(values, list) or not values or len(values) > MAX_HISTORY_ROWS:
        raise MarketDataError("Missing or excessive historical price data.")
    seen = set()
    bars = []
    for row in values:
        try:
            day = date.fromisoformat(row["datetime"])
            close = Decimal(str(row["close"]))
            volume = int(row["volume"])
        except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
            raise MarketDataError("Invalid market-data row.") from exc
        if day > end_date or (start_date is not None and day < start_date) or day in seen or not close.is_finite() or close <= 0 or volume < 0:
            raise MarketDataError("Historical data has invalid dates, prices or volumes.")
        seen.add(day)
        bars.append((day, close, volume))
    return sorted(bars)


def fetch_daily_history(symbol, *, start_date=date(2016, 12, 9),
                        end_date=HISTORY_CUTOFF, transport=None):
    symbol = symbol.upper()
    if symbol not in ALLOWED_SYMBOLS or end_date > HISTORY_CUTOFF or start_date >= end_date:
        raise MarketDataError("Invalid symbol or historical import date range.")
    payload = _call("/time_series", {
        "symbol": symbol, "interval": "1day",
        "start_date": start_date.isoformat(), "end_date": end_date.isoformat(),
        "outputsize": MAX_HISTORY_ROWS, "format": "JSON",
    }, transport=transport)
    return parse_daily_bars(payload, symbol=symbol, start_date=start_date, end_date=end_date)


def parse_quote(payload, *, symbol):
    if payload.get("symbol", "").upper() != symbol:
        raise MarketDataError("Returned quote is for a different symbol.")
    try:
        value = Decimal(str(payload["close"]))
    except (KeyError, ValueError, TypeError, InvalidOperation) as exc:
        raise MarketDataError("Missing or invalid quote.") from exc
    if not value.is_finite() or value <= 0:
        raise MarketDataError("Invalid quote price.")
    # Only report provider timestamps when explicitly supplied.
    timestamp = payload.get("datetime") or None
    return {"symbol": symbol, "price": str(value), "provider_timestamp": timestamp,
            "provider": "Twelve Data", "price_type": "provider_quote",
            "is_realtime_verified": False}


def fetch_quote(symbol, *, transport=None):
    symbol = symbol.upper()
    if symbol not in ALLOWED_SYMBOLS:
        raise MarketDataError("Unsupported market symbol.")
    return parse_quote(_call("/quote", {"symbol": symbol}, transport=transport), symbol=symbol)
