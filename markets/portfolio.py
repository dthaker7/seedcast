"""Pure, decimal-based paper-portfolio arithmetic. Never uses market quotes.

All returns and losses come from user assumptions. Outputs cannot be mistaken
for forecasts and must not be used to recommend individual securities.
"""
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def simulate_portfolio(principal, allocations, annual_returns, shock_pct=Decimal("0")):
    """Initial lump-sum, no contributions/rebalancing, one-year simple returns.

    Stress scenarios apply a *user-entered same percentage shock* to each
    holding's hypothetical end value. Not a forecast, risk model, or VaR.
    """
    principal = Decimal(principal)
    shock_pct = Decimal(shock_pct)
    if not principal.is_finite() or not (Decimal("0") < principal <= Decimal("1000000000")):
        raise ValueError("Enter a positive hypothetical investment.")
    if len(allocations) < 2 or len(allocations) > 3:
        raise ValueError("Choose two or three assets.")
    if set(allocations) != set(annual_returns):
        raise ValueError("All selected assets need return assumptions.")
    if len(set(allocations)) != len(allocations):
        raise ValueError("Choose distinct assets.")
    if not Decimal("-100") <= shock_pct <= Decimal("0"):
        raise ValueError("The optional stress shock must be from -100% to 0%.")
    weights = [Decimal(value) for value in allocations.values()]
    returns = [Decimal(value) for value in annual_returns.values()]
    if any(not weight.is_finite() or weight < 0 or weight > 100 for weight in weights):
        raise ValueError("Each allocation must be between 0% and 100%.")
    if sum(weights) != Decimal("100"):
        raise ValueError("Portfolio weights must add up to exactly 100%.")
    if any(not rate.is_finite() or not Decimal("-100") <= rate <= 100 for rate in returns):
        raise ValueError("Each assumed one-year return must be between -100% and 100%.")
    rows = []
    for ticker, allocation in allocations.items():
        rate = Decimal(annual_returns[ticker])
        invested = principal * Decimal(allocation) / Decimal("100")
        end = invested * (Decimal("1") + rate / Decimal("100"))
        stressed = end * (Decimal("1") + shock_pct / Decimal("100"))
        rows.append({
            "ticker": ticker,
            "weight": Decimal(allocation),
            "assumed_return": rate,
            "invested": invested.quantize(CENT, rounding=ROUND_HALF_UP),
            "end_value": end.quantize(CENT, rounding=ROUND_HALF_UP),
            "stressed_value": stressed.quantize(CENT, rounding=ROUND_HALF_UP),
        })
    weighted_return = sum(
        (Decimal(allocations[t]) * Decimal(annual_returns[t]) for t in allocations),
        Decimal("0"),
    ) / Decimal("100")
    end_total = principal * (Decimal("1") + weighted_return / Decimal("100"))
    stressed_total = end_total * (Decimal("1") + shock_pct / Decimal("100"))
    weights_squared = sum((w / Decimal("100")) ** 2 for w in weights)
    return {
        "principal": principal.quantize(CENT),
        "weighted_return": weighted_return.quantize(CENT, rounding=ROUND_HALF_UP),
        "end_value": end_total.quantize(CENT, rounding=ROUND_HALF_UP),
        "gain_loss": (end_total - principal).quantize(CENT, rounding=ROUND_HALF_UP),
        "stressed_value": stressed_total.quantize(CENT, rounding=ROUND_HALF_UP),
        "stress_change": (stressed_total - end_total).quantize(CENT, rounding=ROUND_HALF_UP),
        "shock_pct": shock_pct,
        "largest_weight": max(weights),
        "concentration_index": (weights_squared * Decimal("10000")).quantize(CENT),
        "holdings": rows,
        "notes": [
            "One-year arithmetic assumes lump-sum investment, constant user-entered returns, no fees, taxes, dividends, or rebalancing.",
            "Concentration index is the sum of squared percent weights; lower generally means less allocation concentration, not necessarily less economic risk.",
            "Different ETFs can hold overlapping stocks or bonds, so number of funds does not establish true diversification.",
            "The stress shock is a hypothetical percentage haircut after your assumed return, not a real historical crash or expected loss.",
        ],
    }
