from dataclasses import dataclass

from markets.models import Forecast
from money.allocation import seed_split_for_budget


@dataclass(frozen=True)
class GuideAnswer:
    title: str
    text: str
    sources: tuple[str, ...]
    refused: bool = False


def _money_context(user):
    profile = getattr(user, "financial_profile", None)
    budget = profile.monthly_budgets.first() if profile else None
    return profile, budget


def answer_question(user, question):
    """Explain saved Seedcast values without calculating or inventing new facts."""
    normalized = question.casefold()
    profile, budget = _money_context(user)

    stock_pick_terms = ("which stock", "what stock", "should i buy", "buy or sell", "stock pick")
    if any(term in normalized for term in stock_pick_terms):
        return GuideAnswer(
            title="I cannot choose an investment for you",
            text=(
                "Seedcast does not provide personalized stock picks or buy/sell instructions. "
                "Use Cast Explorer to review dated forecast ranges, freshness, and measured model performance."
            ),
            sources=("Seedcast educational-use policy",),
            refused=True,
        )

    if any(term in normalized for term in ("surplus", "left over", "leftover")):
        if budget is None:
            return GuideAnswer(
                "No money snapshot is available",
                "Add a monthly snapshot before asking about surplus. Seedcast will not guess missing income or expenses.",
                ("No saved MonthlyBudget record",),
            )
        return GuideAnswer(
            "Your latest monthly surplus",
            (
                f"For {budget.month:%B %Y}, saved income is ${budget.income:,.2f}. "
                f"Saved fixed, flexible, and debt expenses total "
                f"${budget.fixed_expenses + budget.flexible_expenses + budget.debt_payments:,.2f}. "
                f"The resulting surplus is ${budget.surplus:,.2f}."
            ),
            ("Latest saved MonthlyBudget",),
        )

    if any(term in normalized for term in ("seed split", "allocation", "bucket")):
        if profile is None or budget is None:
            return GuideAnswer(
                "A profile and snapshot are required",
                "Complete your profile and monthly snapshot before Seedcast explains an allocation.",
                ("Missing saved profile or budget",),
            )
        split = seed_split_for_budget(profile, budget)
        if not split.has_split:
            return GuideAnswer("No positive surplus to split", split.message, ("Latest saved budget",))
        parts = "; ".join(f"{bucket.label}: ${bucket.amount:,.2f}" for bucket in split.buckets)
        return GuideAnswer(
            "Your latest Seed Split",
            f"Seedcast allocated the ${split.surplus:,.2f} surplus as follows: {parts}. These are transparent educational rules, not investment advice.",
            ("Latest saved FinancialProfile", "Latest saved MonthlyBudget", "Seed Split rules"),
        )

    if any(term in normalized for term in ("goal", "target", "on track")):
        goal = user.savings_goals.first()
        if goal is None:
            return GuideAnswer(
                "No saved goal is available",
                "Create a Goal Simulator scenario first. Seedcast will not assume a target or contribution.",
                ("No saved SavingsGoal record",),
            )
        status = "on track" if goal.is_on_track else f"short by ${goal.projected_gap:,.2f}"
        return GuideAnswer(
            f"Goal scenario: {goal.name}",
            (
                f"Using your saved ${goal.monthly_contribution:,.2f} monthly contribution and "
                f"{goal.annual_return_rate}% annual assumption, the projected value after "
                f"{goal.horizon_months} months is ${goal.projected_value:,.2f}. The scenario is {status}."
            ),
            ("Latest saved SavingsGoal",),
        )

    if any(term in normalized for term in ("forecast", "aapl", "apple", "market")):
        forecast = Forecast.objects.filter(expected_return__isnull=False).select_related("asset").first()
        if forecast is None:
            return GuideAnswer(
                "No saved forecast is available",
                "Load cached data and run the offline model before asking about a forecast. Seedcast will not invent one.",
                ("No computed Forecast record",),
            )
        stale_text = " It is stale historical demonstration data." if forecast.is_stale() else ""
        return GuideAnswer(
            f"Saved {forecast.asset.ticker} forecast",
            (
                f"The saved {forecast.horizon_trading_days}-trading-day expected return is "
                f"{forecast.expected_return * 100:.2f}%, with a P10-P90 range from "
                f"{forecast.p10_return * 100:.2f}% to {forecast.p90_return * 100:.2f}%. "
                f"The forecast date is {forecast.as_of_date}.{stale_text}"
            ),
            (f"Forecast record {forecast.pk}", forecast.data_source or "Saved forecast source"),
        )

    return GuideAnswer(
        "I can explain saved Seedcast results",
        "Ask about your surplus, Seed Split, latest goal scenario, or saved market forecast. I only use values already stored by Seedcast.",
        ("Supported grounded topics",),
    )
