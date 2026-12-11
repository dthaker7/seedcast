from decimal import Decimal

from django import forms
from .models import MarketAsset


class PaperPortfolioForm(forms.Form):
    principal = forms.DecimalField(
        label="Hypothetical starting amount (USD)", min_value=Decimal("1"),
        max_value=Decimal("1000000000"), decimal_places=2, max_digits=12, initial="1000.00",
    )
    first = forms.ChoiceField(label="Fund 1")
    first_weight = forms.DecimalField(label="Fund 1 weight (%)", min_value=0,
                                       max_value=100, decimal_places=2, initial=50)
    first_return = forms.DecimalField(label="Fund 1 assumed 1-year return (%)",
                                       min_value=-100, max_value=100, decimal_places=2, initial=5)
    second = forms.ChoiceField(label="Fund 2")
    second_weight = forms.DecimalField(label="Fund 2 weight (%)", min_value=0,
                                        max_value=100, decimal_places=2, initial=50)
    second_return = forms.DecimalField(label="Fund 2 assumed 1-year return (%)",
                                        min_value=-100, max_value=100, decimal_places=2, initial=3)
    third = forms.ChoiceField(label="Optional fund 3", required=False)
    third_weight = forms.DecimalField(label="Fund 3 weight (%)", min_value=0,
                                       max_value=100, decimal_places=2, required=False, initial=0)
    third_return = forms.DecimalField(label="Fund 3 assumed 1-year return (%)",
                                       min_value=-100, max_value=100, decimal_places=2, required=False, initial=0)
    shock_pct = forms.DecimalField(label="Additional hypothetical loss after 1 year (%)",
                                    min_value=-100, max_value=0, decimal_places=2,
                                    required=False, initial=-20,
                                    help_text="For example, -20 means every hypothetical end balance is reduced by 20%.")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        etfs = MarketAsset.objects.filter(
            is_active=True, asset_type=MarketAsset.AssetType.ETF
        ).order_by("ticker")
        choices = [(asset.ticker, f"{asset.ticker} — {asset.name}") for asset in etfs]
        self.fields["first"].choices = choices
        self.fields["second"].choices = choices
        self.fields["third"].choices = [("", "No third fund")] + choices

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        selected = [data["first"], data["second"]]
        weights = [data["first_weight"], data["second_weight"]]
        if data.get("third"):
            if data.get("third_weight") is None or data.get("third_return") is None:
                raise forms.ValidationError("Enter a weight and assumed return for fund 3.")
            selected.append(data["third"])
            weights.append(data["third_weight"])
        elif (data.get("third_weight") or Decimal("0")) != 0:
            raise forms.ValidationError("Select fund 3 or set its weight to 0%.")
        if len(set(selected)) != len(selected):
            raise forms.ValidationError("Select different funds for each holding.")
        if sum(weights) != Decimal("100"):
            raise forms.ValidationError("Fund weights must total exactly 100%.")
        return data
