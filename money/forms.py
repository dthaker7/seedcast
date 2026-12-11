from datetime import date
from decimal import Decimal

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone

from .models import FinancialProfile, MonthlyBudget


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True)


class FinancialProfileForm(forms.ModelForm):
    class Meta:
        model = FinancialProfile
        fields = ["emergency_fund_months", "risk_comfort"]
        widgets = {
            "emergency_fund_months": forms.NumberInput(attrs={"min": "0", "max": "60", "step": "0.5"}),
        }


class MonthlyBudgetForm(forms.ModelForm):
    INCOME_PERIODS = (
        ("monthly", "Monthly"),
        ("hourly", "Hourly"),
        ("yearly", "Yearly"),
    )
    income_period = forms.ChoiceField(
        label="Income entered as",
        choices=INCOME_PERIODS,
        initial="monthly",
        required=False,  # Old clients without this field remain monthly.
        help_text="Saved snapshots and all calculations use monthly USD amounts.",
    )
    hours_per_week = forms.DecimalField(
        label="Average paid hours per week (hourly income only)",
        min_value=Decimal("0.1"),
        max_value=Decimal("168"),
        decimal_places=2,
        required=False,
        help_text="Needed only for hourly income. Monthly estimate = hourly rate × weekly hours × 52 ÷ 12.",
    )

    """Monthly money snapshot for one user's profile.

    The profile is supplied by the view (never by the POST data), so a user
    can only ever create snapshots for their own profile.
    """

    class Meta:
        model = MonthlyBudget
        fields = [
            "month",
            "income",
            "fixed_expenses",
            "flexible_expenses",
            "debt_payments",
        ]
        widgets = {
            "month": forms.DateInput(attrs={"type": "date"}),
            "income": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
            "fixed_expenses": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
            "flexible_expenses": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
            "debt_payments": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
        }

    def __init__(self, *args, profile=None, **kwargs):
        self.profile = profile
        super().__init__(*args, **kwargs)
        self.fields["income"].label = "Income amount (USD)"
        self.fields["income"].help_text = (
            "Enter your hourly pay rate, monthly income, or annual income and select its period. "
            "The saved monthly income is used throughout Seedcast."
        )

    def clean_month(self):
        month = self.cleaned_data["month"].replace(day=1)
        today = timezone.localdate()
        current_month = date(today.year, today.month, 1)
        if month > current_month:
            raise forms.ValidationError("Snapshots can only be added for this month or earlier.")
        if self.profile is not None:
            existing = MonthlyBudget.objects.filter(profile=self.profile, month=month)
            if self.instance.pk:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise forms.ValidationError(
                    f"You already have a snapshot for {month:%B %Y}. Pick a different month."
                )
        return month

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("income_period") == "hourly" and cleaned.get("hours_per_week") is None:
            self.add_error("hours_per_week", "Enter your average paid hours per week.")
        amounts = [
            cleaned.get(name)
            for name in ("income", "fixed_expenses", "flexible_expenses", "debt_payments")
        ]
        if all(value is not None for value in amounts) and sum(amounts, Decimal("0")) == 0:
            raise forms.ValidationError("Enter at least one non-zero amount for this month.")
        return cleaned

    def save(self, commit=True):
        budget = super().save(commit=False)
        if self.profile is not None:
            budget.profile = self.profile
        if self.is_valid():
            income = self.cleaned_data.get("income")
            period = self.cleaned_data.get("income_period", "monthly")
            if income is not None:
                if period == "hourly":
                    budget.income = (income * self.cleaned_data["hours_per_week"]
                                     * Decimal("52") / Decimal("12")).quantize(Decimal("0.01"))
                elif period == "yearly":
                    budget.income = (income / Decimal("12")).quantize(Decimal("0.01"))
        if commit:
            budget.save()
        return budget
