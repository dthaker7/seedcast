"""Explicit, owner-scoped synthetic starter records for classroom demos.

Only called following an authenticated POST by the account owner. Never
overwrites or mixes with user-entered records, and never calls outside APIs.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from goals.models import SavingsGoal
from planning.models import Transaction
from .models import FinancialProfile, MonthlyBudget


def demo_data_available(user):
    """Only offer samples to wholly empty accounts, not partial real data."""
    return not (
        MonthlyBudget.objects.filter(profile__user=user).exists()
        or Transaction.objects.filter(user=user).exists()
        or SavingsGoal.objects.filter(user=user).exists()
    )


@transaction.atomic
def load_synthetic_demo_for_user(user):
    """Create one fake budget, an example goal, and repeat-spending examples.

    The boolean result signals if any data was written. Existing snapshots,
    transactions, and goals are untouched, including on repeated POSTs.
    """
    if not user.is_authenticated:
        raise ValueError("Sign in before loading synthetic demo data.")
    if not demo_data_available(user):
        return False

    today = timezone.localdate()
    this_month = date(today.year, today.month, 1)
    prev_month_last = this_month - timedelta(days=1)
    previous_month = date(prev_month_last.year, prev_month_last.month, 1)
    profile, created = FinancialProfile.objects.get_or_create(
        user=user,
        defaults={
            "emergency_fund_months": Decimal("2.0"),
            "risk_comfort": FinancialProfile.RiskComfort.BALANCED,
        },
    )
    MonthlyBudget.objects.create(
        profile=profile,
        month=this_month,
        income=Decimal("3000.00"),
        fixed_expenses=Decimal("1400.00"),
        flexible_expenses=Decimal("500.00"),
        debt_payments=Decimal("100.00"),
    )
    SavingsGoal.objects.create(
        user=user, name="Demo emergency fund",
        target_amount=Decimal("5000.00"),
        current_savings=Decimal("500.00"),
        monthly_contribution=Decimal("250.00"),
        horizon_months=18,
        annual_return_rate=Decimal("0.00"),
    )
    entries = [
        (previous_month, "Sample paycheck", "3000.00", "Income"),
        (previous_month, "Sample apartment rent", "-1400.00", "Housing"),
        (previous_month, "Sample groceries", "-125.00", "Groceries"),
        (previous_month, "Sample streaming subscription", "-15.00", "Subscriptions"),
        (this_month, "Sample paycheck", "3000.00", "Income"),
        (this_month, "Sample apartment rent", "-1400.00", "Housing"),
        (this_month, "Sample groceries", "-95.00", "Groceries"),
        (this_month, "Sample streaming subscription", "-15.00", "Subscriptions"),
    ]
    Transaction.objects.bulk_create([
        Transaction(user=user, date=month, description=description,
                    amount=Decimal(amount), category=category)
        for month, description, amount, category in entries
    ])
    return True
