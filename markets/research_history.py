"""Private, opt-in Twelve Data daily-series adapter (not for public display).

Never stores provider data or calls from a Django HTTP view. The Basic plan
is internal, non-display development only. See docs/MARKET_DATA_POLICY.md.
"""
import json
import os
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .research_quotes import ResearchFeedError, SUPPORTED, is_configured

HOST = "https://api.twelvedata.com/time_series"
MAX_BYTES = 320000
MIN_DAILY_ROWS = 220
MAX_DAILY_ROWS = 500


@dataclass(frozen=True)
class ResearchDailySeries:
    symbol: str
    bars: tuple
    as_of: date
    provider: str = "Twelve Data (internal non-display research)"


def parse_daily_series(symbol, payload, today=None):
    """Validate strictly monotonic, close-only dates (input provider is newest first)."""
    today = today or datetime.now(timezone.utc).date()
    if not isinstance(payload, dict) or payload.get("status") == "error":
        raise ResearchFeedError("No usable research history returned.")
    meta = payload.get("meta")
    if not isinstance(meta, dict) or str(meta.get("symbol", "")).upper() != symbol:
        raise ResearchFeedError("Unexpected symbol in research history.")
    values = payload.get("values")
    if not isinstance(values, list) or not MIN_DAILY_ROWS <= len(values) <= MAX_DAILY_ROWS:
        raise ResearchFeedError("At least 220 and at most 500 daily bars are required.")
    bars = []
    try:
        for item in reversed(values):
            if not isinstance(item, dict):
                raise ValueError("Invalid bar")
            trading_day = date.fromisoformat(item["datetime"])
            close = Decimal(str(item["close"]))
            if (not close.is_finite() or close <= 0
                    or close > Decimal("9999999999") or trading_day > today):
                raise ValueError("Invalid price or date")
            if bars and trading_day <= bars[-1]["date"]:
                raise ValueError("Duplicate or out-of-order series")
            bars.append({"date": trading_day, "close": close})
    except (ValueError, TypeError, KeyError, InvalidOperation, OverflowError) as exc:
        raise ResearchFeedError("Research history contains invalid bars or dates.") from exc
    return ResearchDailySeries(symbol, tuple(bars), bars[-1]["date"])


def fetch_research_daily_series(symbol, count=500):
    symbol = str(symbol).strip().upper()
    if symbol not in SUPPORTED:
        raise ResearchFeedError("Unknown curated ticker.")
    if not is_configured():
        raise ResearchFeedError("Research feed is disabled.")
    if not isinstance(count, int) or not MIN_DAILY_ROWS <= count <= MAX_DAILY_ROWS:
        raise ResearchFeedError("History request must be between 220 and 500 days.")
    query = urlencode({
        "symbol": symbol, "interval": "1day", "outputsize": count,
        "apikey": os.environ["TWELVEDATA_API_KEY"],
    })
    req = Request(HOST + "?" + query, headers={"Accept": "application/json"})
    try:
        with urlopen(req, timeout=12) as response:
            if int(response.headers.get("Content-Length", "0") or 0) > MAX_BYTES:
                raise ResearchFeedError("Provider history response is too large.")
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ResearchFeedError("Provider history response is too large.")
            payload = json.loads(raw.decode("utf-8"))
        return parse_daily_series(symbol, payload)
    except (HTTPError, URLError, TimeoutError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        # Do not log the URL; its query string contains a private API key.
        raise ResearchFeedError("Private research history is unavailable.") from exc
