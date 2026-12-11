from django import forms

class TransactionUploadForm(forms.Form):
    file = forms.FileField(help_text="CSV up to 1 MB. Required: date,description,amount. Expenses are negative.")

    def clean_file(self):
        file = self.cleaned_data["file"]
        if file.size > 1024 * 1024:
            raise forms.ValidationError("Maximum CSV size is 1 MB.")
        if not file.name.lower().endswith(".csv"):
            raise forms.ValidationError("Upload a .csv file.")
        return file

class PlanningForm(forms.Form):
    emergency_allocation = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2, initial=0)
    extra_debt_payment = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2, initial=0)
    debt_apr = forms.DecimalField(min_value=0, max_value=100, max_digits=5, decimal_places=2, initial=0,
                                  help_text="APR supports an illustrative one-month interest comparison.")
    current_savings = forms.DecimalField(min_value=0, max_digits=12, decimal_places=2, initial=0)
    monthly_goal_savings = forms.DecimalField(min_value=0, max_digits=12, decimal_places=2, initial=100)
    months = forms.IntegerField(min_value=1, max_value=120, initial=12)
    monthly_expense_shock = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2, initial=0, required=False,
                                               help_text="Optional unexpected expense to subtract from the monthly surplus.")
    inflation_rate = forms.DecimalField(min_value=0, max_value=30, max_digits=5, decimal_places=2, initial=2, required=False,
                                       help_text="Illustrative annual inflation assumption for purchasing-power comparison.")
    annual_return = forms.DecimalField(min_value=-30, max_value=30, max_digits=5, decimal_places=2, initial=0,
                                       help_text="Scenario assumption, not an AI market forecast.")


class TransactionCategoryForm(forms.Form):
    category = forms.ChoiceField(choices=[
        ("Groceries", "Groceries"), ("Dining", "Dining"),
        ("Transport", "Transport"), ("Housing", "Housing"),
        ("Utilities", "Utilities"), ("Subscriptions", "Subscriptions"),
        ("Healthcare", "Healthcare"), ("Education", "Education"),
        ("Other", "Other"), ("Income", "Income"),
    ])
