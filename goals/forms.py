from django import forms

from .models import SavingsGoal


class SavingsGoalForm(forms.ModelForm):
    class Meta:
        model = SavingsGoal
        fields = [
            "name",
            "target_amount",
            "current_savings",
            "monthly_contribution",
            "horizon_months",
            "annual_return_rate",
        ]
        widgets = {
            "target_amount": forms.NumberInput(attrs={"min": "1", "step": "0.01"}),
            "current_savings": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
            "monthly_contribution": forms.NumberInput(attrs={"min": "0", "step": "0.01"}),
            "horizon_months": forms.NumberInput(attrs={"min": "1", "max": "600"}),
            "annual_return_rate": forms.NumberInput(attrs={"min": "-50", "max": "50", "step": "0.1"}),
        }

    def clean(self):
        cleaned = super().clean()
        current = cleaned.get("current_savings")
        contribution = cleaned.get("monthly_contribution")
        if current == 0 and contribution == 0:
            raise forms.ValidationError(
                "Enter current savings or a monthly contribution to run the scenario."
            )
        return cleaned
