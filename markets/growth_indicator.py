"""Close-only historical trend analogue estimator; not the original Pine strategy.

Uses previously cached, dated closes and only *matured* 21-session outcomes.
No TradingView chart scraping, real-time quotes, or model claims. This is a
descriptive conditional historical analogue, not a validated trading system.
"""
from dataclasses import dataclass
from datetime import date
from math import isfinite
from statistics import median

HORIZON = 21
MIN_HISTORY = 220
MIN_SAMPLES = 3
MAX_BARS = 5000

DISCLAIMERS = (
    "We do not guarantee any growth, return, accuracy, or investment outcome. "
    "These estimated outcomes come only from a transparent formula applied to "
    "dated historical close prices. Past performance and backtests do not "
    "predict or guarantee future results. The estimate can be wrong and losses "
    "of principal are possible."
)


@dataclass(frozen=True)
class GrowthStudy:
    as_of: date
    first_date: date
    bars: int
    latest_close: float
    trend: str
    ema20: float
    ema50: float
    ema200: float
    rsi14: float
    momentum20: float
    sample_size: int
    horizon: int
    median_pct: float | None
    lower_pct: float | None
    upper_pct: float | None
    positive_fraction: float | None
    projected_close: float | None
    sample_from: date | None
    sample_to: date | None
    disclaimer: str = DISCLAIMERS


def _ema(values, period):
    alpha = 2 / (period + 1)
    previous = values[0]
    result = []
    for value in values:
        previous = alpha * value + (1 - alpha) * previous
        result.append(previous)
    return result


def _rsi(values, period=14):
    # Wilder smoothing, based on closes only. First valid RSI after 14 changes.
    out = [None] * len(values)
    if len(values) < period + 1:
        return out
    changes = [values[i] - values[i-1] for i in range(1, len(values))]
    gains = sum(max(d, 0) for d in changes[:period]) / period
    losses = sum(max(-d, 0) for d in changes[:period]) / period
    for i in range(period, len(values)):
        if i > period:
            d = changes[i-1]
            gains = ((period - 1) * gains + max(d, 0)) / period
            losses = ((period - 1) * losses + max(-d, 0)) / period
        out[i] = 100 if losses == 0 else 100 - 100 / (1 + gains / losses)
    return out


def _quantile(values, fraction):
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def analyze_growth_history(rows):
    """rows: oldest-to-newest date/close objects, or mappings with date and close.

    Only dates and closes are read. Never treat close-only data as equivalent
    to Pine Supertrend/ATR/pivot or a realized trade fill.
    """
    rows = list(rows)[-MAX_BARS:]
    if len(rows) < MIN_HISTORY:
        return None
    dates, closes = [], []
    for item in rows:
        when = item["date"] if isinstance(item, dict) else item.date
        close = item["close"] if isinstance(item, dict) else item.close
        price = float(close)
        if not isfinite(price) or price <= 0:
            return None
        if dates and when <= dates[-1]:
            return None
        dates.append(when)
        closes.append(price)

    e20, e50, e200 = (_ema(closes, p) for p in (20, 50, 200))
    rsi = _rsi(closes)
    momentum = [None if i < 20 else 100 * (closes[i] / closes[i-20] - 1)
                for i in range(len(closes))]

    def bullish(i):
        return (i >= MIN_HISTORY-1 and closes[i] > e50[i]
                and e20[i] > e50[i] > e200[i]
                and momentum[i] > 0
                and rsi[i] is not None and 45 <= rsi[i] <= 75)

    latest_bull = bullish(len(closes)-1)
    trend = "Trend filter met" if latest_bull else "Trend filter not met"
    # Every historical sample's full 21-session outcome must be observable.
    # Non-overlap avoids counting consecutive days of the same move as dozens
    # of independent observations. Not out-of-sample validation.
    indices = []
    i = MIN_HISTORY-1
    while i + HORIZON < len(closes):
        if bullish(i):
            indices.append(i)
            i += HORIZON
        else:
            i += 1
    outcomes = [100 * (closes[i+HORIZON] / closes[i] - 1) for i in indices]
    enough = len(outcomes) >= MIN_SAMPLES
    estimate = median(outcomes) if enough and latest_bull else None
    return GrowthStudy(
        as_of=dates[-1], first_date=dates[0], bars=len(closes),
        latest_close=closes[-1], trend=trend,
        ema20=e20[-1], ema50=e50[-1], ema200=e200[-1],
        rsi14=rsi[-1], momentum20=momentum[-1],
        sample_size=len(outcomes), horizon=HORIZON,
        median_pct=estimate,
        lower_pct=_quantile(outcomes, 0.10) if estimate is not None else None,
        upper_pct=_quantile(outcomes, 0.90) if estimate is not None else None,
        positive_fraction=(sum(x > 0 for x in outcomes) / len(outcomes))
            if estimate is not None else None,
        projected_close=(closes[-1] * (1 + estimate / 100))
            if estimate is not None else None,
        sample_from=dates[indices[0]] if indices else None,
        sample_to=dates[indices[-1]+HORIZON] if indices else None,
    )
