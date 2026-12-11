from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from markets.models import MarketAsset
from money.models import FinancialProfile

from .forms import PlanningForm, TransactionUploadForm, TransactionCategoryForm
from .models import Transaction
from .services import adaptive_education, compare_scenarios, educational_insights, parse_csv_upload, transaction_summary


@login_required
def transactions(request):
    if request.method == "POST":
        form = TransactionUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                rows = parse_csv_upload(form.cleaned_data["file"])
            except ValueError as exc:
                form.add_error("file", str(exc))
            else:
                for row in rows:
                    row.user = request.user
                with transaction.atomic():
                    existing = set(Transaction.objects.filter(user=request.user).values_list("date", "description", "amount"))
                    unique = []
                    for row in rows:
                        signature = (row.date, row.description, row.amount)
                        if signature not in existing:
                            unique.append(row)
                            existing.add(signature)
                    Transaction.objects.bulk_create(unique)
                messages.success(request, f"Imported {len(unique)} new transactions; skipped {len(rows) - len(unique)} duplicates.")
                return redirect("planning:transactions")
    else:
        form = TransactionUploadForm()
    records = list(Transaction.objects.filter(user=request.user)[:500])
    profile = FinancialProfile.objects.filter(user=request.user).first()
    budget = profile.monthly_budgets.first() if profile else None
    summary = transaction_summary(records)
    return render(request, "planning/transactions.html", {
        "form": form, "records": records[:30], "summary": summary,
        "insights": educational_insights(profile, budget, summary),
    })


@login_required
@require_POST
def update_category(request, pk):
    row = get_object_or_404(Transaction, pk=pk, user=request.user)
    form = TransactionCategoryForm(request.POST)
    if form.is_valid():
        row.category = form.cleaned_data["category"]
        row.save(update_fields=["category"])
        messages.success(request, "Category updated.")
    else:
        messages.error(request, "Invalid category.")
    return redirect("planning:transactions")


@login_required
@require_POST
def delete_transaction(request, pk):
    row = get_object_or_404(Transaction, pk=pk, user=request.user)
    row.delete()
    messages.success(request, "Transaction removed.")
    return redirect("planning:transactions")


@login_required
def scenarios(request):
    profile = FinancialProfile.objects.filter(user=request.user).first()
    budget = profile.monthly_budgets.first() if profile else None
    surplus = max(budget.surplus, Decimal("0")) if budget else Decimal("0")
    result = None
    education = []
    form = PlanningForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            result = compare_scenarios(form.cleaned_data, surplus)
            education = adaptive_education(profile, budget, form.cleaned_data["debt_apr"])
        except ValueError as exc:
            form.add_error(None, str(exc))
    return render(request, "planning/scenarios.html",
                  {"form": form, "surplus": surplus, "budget": budget, "result": result, "education": education})


def etf_guide(request):
    # Static curated descriptions: no market quotations or personalized ranking.
    etfs = MarketAsset.objects.filter(is_active=True, asset_type=MarketAsset.AssetType.ETF)
    selected_tickers = [
        request.GET.get("left", "").strip().upper(),
        request.GET.get("right", "").strip().upper(),
    ]
    # Comparison is factual/educational; do not infer a preferred investment.
    selected = list(etfs.filter(ticker__in=selected_tickers))
    selected_map = {asset.ticker: asset for asset in selected}
    comparison = [selected_map.get(ticker) for ticker in selected_tickers]
    if not all(comparison) or selected_tickers[0] == selected_tickers[1]:
        comparison = []
    return render(request, "planning/etf_guide.html", {"etfs": etfs, "comparison": comparison})
