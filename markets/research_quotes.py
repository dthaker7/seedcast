"""Optional Twelve Data free-tier INTERNAL RESEARCH feed.

Not for public display or commercial redistribution. No quotes are stored in
Seedcast's historical PriceBar/Forecast records. No secrets reach the browser.
See docs/MARKET_DATA_POLICY.md before enabling.
"""
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# Never accept symbols directly from an untrusted API request.
SUPPORTED = frozenset({"SPY", "VTI", "VXUS", "BND", "QQQ",
                       "AAPL", "MSFT", "NVDA", "JNJ", "KO"})
HOST = "https://api.twelvedata.com/quote"


class ResearchFeedError(Exception):
    pass


@dataclass(frozen=True)
class ResearchQuote:
    symbol: str
    price: Decimal
    currency: str
    as_of_utc: datetime
    provider: str = "Twelve Data (research only)"

    def age_seconds(self, now=None):
        now = now or datetime.now(timezone.utc)
        return max(0, int((now - self.as_of_utc).total_seconds()))


def is_configured():
    return (
        os.getenv("TWELVEDATA_RESEARCH_ENABLED", "").casefold() == "true"
        and bool(os.getenv("TWELVEDATA_API_KEY", ""))
        and os.getenv("TWELVEDATA_RESEARCH_ONLY", "true").casefold() == "true"
    )


def parse_quote(symbol, payload):
    if not isinstance(payload, dict) or payload.get("status") == "error":
        raise ResearchFeedError("Provider returned an unavailable quote.")
    if payload.get("symbol", "").upper() != symbol:
        raise ResearchFeedError("Provider returned an unexpected ticker.")
    try:
        price = Decimal(str(payload["close"]))
        stamp = int(payload["timestamp"])
    except (ValueError, TypeError, KeyError, InvalidOperation, OverflowError) as exc:
        raise ResearchFeedError("Provider response lacks a valid quote or timestamp.") from exc
    if not price.is_finite() or price <= 0 or price > Decimal("9999999999"):
        raise ResearchFeedError("Invalid provider price.")
    try:
        as_of = datetime.fromtimestamp(stamp, timezone.utc)
    except (OverflowError, ValueError, OSError) as exc:
        raise ResearchFeedError("Invalid timestamp.") from exc
    if as_of > datetime.now(timezone.utc):
        raise ResearchFeedError("Provider quote timestamp is in the future.")
    return ResearchQuote(symbol, price, str(payload.get("currency") or "USD"), as_of)


def fetch_research_quote(symbol):
    """Fetch a single quote for internal testing. Never call from public views."""
    symbol = symbol.strip().upper()
    if symbol not in SUPPORTED:
        raise ResearchFeedError("Unknown curated ticker.")
    if not is_configured():
        raise ResearchFeedError("Research feed is disabled.")
    query = urlencode({"symbol": symbol, "apikey": os.environ["TWELVEDATA_API_KEY"]})
    # Endpoint hostname is hard-coded; no input can alter the request destination.
    req = Request(HOST + "?" + query, headers={"Accept": "application/json"})
    try:
        with urlopen(req, timeout=8) as response:
            if int(response.headers.get("Content-Length", "0") or 0) > 32768:
                raise ResearchFeedError("Provider response is too large.")
            payload = json.loads(response.read(32769).decode("utf-8"))
        return parse_quote(symbol, payload)
    except (HTTPError, URLError, TimeoutError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        # Do not log full URLs or secrets because query params contain API key.
        raise ResearchFeedError("Research provider temporarily unavailable.") from exc
