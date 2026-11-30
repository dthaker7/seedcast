from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class SavingsGoal(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="savings_goals",
    )
    name = models.CharField(max_length=100)
    target_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1.00"))],
    )
    current_savings = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    monthly_contribution = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    horizon_months = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(600)]
    )
    annual_return_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("-50.00")), MaxValueValidator(Decimal("50.00"))],
        help_text="Scenario assumption only, from -50% to 50%. This is not a forecast.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.user.username}: {self.name}"

    @property
    def projected_value(self):
        monthly_rate = self.annual_return_rate / Decimal("1200")
        balance = self.current_savings
        for _ in range(self.horizon_months):
            balance = balance * (Decimal("1") + monthly_rate) + self.monthly_contribution
        return balance.quantize(Decimal("0.01"))

    @property
    def progress_percent(self):
        if self.target_amount <= 0:
            return Decimal("0")
        return min(
            Decimal("100"),
            (self.projected_value / self.target_amount * Decimal("100")).quantize(Decimal("0.1")),
        )

    @property
    def projected_gap(self):
        return (self.target_amount - self.projected_value).quantize(Decimal("0.01"))

    @property
    def is_on_track(self):
        return self.projected_value >= self.target_amount
