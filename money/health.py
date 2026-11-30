from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class HealthScore:
    score: int
    label: str
    factors: tuple[str, ...]


def financial_health_score(profile, budget):
    """Return a transparent 0-100 educational score from saved values."""
    if budget is None or budget.income <= 0:
        return HealthScore(
            score=0,
            label="Needs a snapshot",
            factors=("Add a monthly snapshot with income to calculate this score.",),
        )

    income = Decimal(budget.income)
    surplus_ratio = max(Decimal("0"), budget.surplus / income)
    surplus_points = min(40, int(surplus_ratio / Decimal("0.20") * 40))

    emergency_months = max(Decimal("0"), Decimal(profile.emergency_fund_months))
    emergency_points = min(40, int(emergency_months / Decimal("6") * 40))

    debt_ratio = max(Decimal("0"), budget.debt_payments / income)
    if debt_ratio <= Decimal("0.10"):
        debt_points = 20
    elif debt_ratio <= Decimal("0.20"):
        debt_points = 10
    else:
        debt_points = 0

    score = surplus_points + emergency_points + debt_points
    if score >= 80:
        label = "Strong foundation"
    elif score >= 60:
        label = "Building steadily"
    elif score >= 40:
        label = "Some gaps to address"
    else:
        label = "Focus on the basics"

    return HealthScore(
        score=score,
        label=label,
        factors=(
            f"Positive-surplus contribution: {surplus_points}/40 points.",
            f"Emergency-fund contribution: {emergency_points}/40 points.",
            f"Debt-load contribution: {debt_points}/20 points.",
        ),
    )
