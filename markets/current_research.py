"""Run current market research privately, without exposing provider data on a website.

No side effects: no PriceBar or Forecast writes. Signals use the DAILY closes
provided by Twelve Data rather than a TradingView widget. A recent spot quote
is a separate market snapshot and not a substitute for missing full history.
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone

from .growth_indicator import GrowthStudy, analyze_growth_history
from .research_history import ResearchDailySeries, fetch_research_daily_series
from .research_quotes import ResearchFeedError, ResearchQuote, fetch_research_quote


@dataclass(frozen=True)
class CurrentResearch:
    ticker: str
    daily_as_of: date
    quote_as_of_utc: datetime
    quote_age_seconds: int
    quote_freshness: str
    daily_freshness: str
    study: GrowthStudy
    current_quote: ResearchQuote
    # Price is only combined with the historical estimate in internal research.
    # This is not a public/redistributable price or recommendation.
    conditional_illustration: float | None
    provider: str = "Twelve Data — internal non-display only"


def evaluate_current_research(history, quote, now=None):
    now = now or datetime.now(timezone.utc)
    if history.symbol != quote.symbol:
        raise ResearchFeedError("Daily history and quote symbols do not match.")
    if history.as_of > now.date() or quote.as_of_utc > now:
        raise ResearchFeedError("Provider timestamps are inconsistent.")
    if quote.currency != "USD":
        raise ResearchFeedError("Only USD-denominated instrument snapshots are supported.")
    age = quote.age_seconds(now)
    daily_age = (now.date() - history.as_of).days
    study = analyze_growth_history(history.bars)
    if study is None:
        raise ResearchFeedError("Research series is too short or invalid.")
    # The requested daily series can include an unfinished current-day bar.
    # Never claim the trend is live or validated for current intraday prices.
    daily_freshness = "recent daily history" if daily_age <= 4 else "stale daily history"
    quote_freshness = ("recent spot snapshot" if age <= 900
                       else "dated spot snapshot")
    usable = (study.median_pct is not None
              and daily_age <= 4
              and age <= 900)
    illustration = (
        float(quote.price) * (1 + study.median_pct / 100)
        if usable else None
    )
    return CurrentResearch(
        ticker=history.symbol, daily_as_of=history.as_of,
        quote_as_of_utc=quote.as_of_utc, quote_age_seconds=age,
        quote_freshness=quote_freshness, daily_freshness=daily_freshness,
        study=study, current_quote=quote, conditional_illustration=illustration,
    )


def run_private_research(ticker):
    """Manually invoked only in developer environment; two provider API requests."""
    # Do not use in views or API endpoints.
    history = fetch_research_daily_series(ticker)
    quote = fetch_research_quote(ticker)
    return evaluate_current_research(history, quote)
