import csv
import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from markets.models import MarketAsset
from markets.views import TRADINGVIEW_SYMBOLS
from money.models import FinancialProfile

from .forms import PlanningForm, TransactionUploadForm, TransactionCategoryForm
from .models import SandboxBankConnection, Transaction
from .plaid_client import PlaidSandboxError, configured as plaid_configured
from . import plaid_client
from .plaid_sync import encrypt_access_token, decrypt_access_token, apply_updates
from .services import adaptive_allocation_options, adaptive_education, compare_scenarios, educational_insights, parse_csv_upload, transaction_summary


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
        "plaid_enabled": plaid_configured(),
        "sandbox_connected": SandboxBankConnection.objects.filter(user=request.user).exists(),
    })


@login_required
def export_transactions(request):
    """Download the current user's sample records, protecting CSV spreadsheet readers."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="seedcast-transactions.csv"'
    response["Cache-Control"] = "no-store"
    response["X-Content-Type-Options"] = "nosniff"
    writer = csv.writer(response)
    writer.writerow(["date", "description", "amount", "category"])
    for row in Transaction.objects.filter(user=request.user).iterator():
        description = row.description
        # A spreadsheet can execute formula-like CSV cells. Prefix a quote
        # so downloaded user/provider descriptions are always text.
        if description.lstrip().startswith(("=", "+", "-", "@", "\\t", "\\r", "\\n")):
            description = "'" + description
        writer.writerow([row.date.isoformat(), description, str(row.amount), row.category])
    return response


@login_required
@require_POST
def clear_csv_transactions(request):
    """Remove manual imports only. Never silently orphan a linked sandbox bank."""
    count, _ = Transaction.objects.filter(
        user=request.user, sandbox_source__isnull=True
    ).delete()
    messages.success(request, f"Removed {count} locally imported sample transactions.")
    return redirect("planning:transactions")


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
    options = []
    form = PlanningForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            result = compare_scenarios(form.cleaned_data, surplus)
            education = adaptive_education(profile, budget, form.cleaned_data["debt_apr"])
            options = adaptive_allocation_options(profile, budget, form.cleaned_data["debt_apr"])
        except ValueError as exc:
            form.add_error(None, str(exc))
    return render(request, "planning/scenarios.html",
                  {"form": form, "surplus": surplus, "budget": budget, "result": result, "education": education, "options": options})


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
    comparison_charts = [
        {"ticker": asset.ticker, "symbol": TRADINGVIEW_SYMBOLS[asset.ticker]}
        for asset in comparison if asset.ticker in TRADINGVIEW_SYMBOLS
    ]
    return render(request, "planning/etf_guide.html", {
        "etfs": etfs, "comparison": comparison,
        "comparison_charts": comparison_charts,
    })


def _sandbox_error(message, code=400):
    return JsonResponse({"error": message}, status=code)


@login_required
@require_POST
def sandbox_link_token(request):
    if not plaid_configured():
        return _sandbox_error("Sandbox linking is not enabled.", 503)
    if SandboxBankConnection.objects.filter(user=request.user).exists():
        return _sandbox_error("Disconnect the previous sandbox link first.")
    try:
        token = plaid_client.create_link_token(request.user.pk)
        return JsonResponse({"link_token": token})
    except (PlaidSandboxError, KeyError, ValueError):
        return _sandbox_error("Could not create a Sandbox link token.", 502)


@login_required
@require_POST
def sandbox_exchange(request):
    if not plaid_configured():
        return _sandbox_error("Sandbox linking is not enabled.", 503)
    if SandboxBankConnection.objects.filter(user=request.user).exists():
        return _sandbox_error("A Sandbox bank is already connected.")
    try:
        data = json.loads(request.body)
        token = data.get("public_token", "")
        if not isinstance(token, str) or not (5 <= len(token) <= 512):
            return _sandbox_error("Invalid public token.")
        result = plaid_client.exchange_public_token(token)
        encrypted = encrypt_access_token(result["access_token"])
        SandboxBankConnection.objects.create(
            user=request.user, item_id=result["item_id"],
            encrypted_access_token=encrypted,
        )
        return JsonResponse({"connected": True})
    except (ValueError, KeyError, PlaidSandboxError, TypeError):
        return _sandbox_error("Could not connect Sandbox account.", 502)


@login_required
@require_POST
def sandbox_sync(request):
    if not plaid_configured():
        return _sandbox_error("Sandbox linking is not enabled.", 503)
    connection = SandboxBankConnection.objects.filter(user=request.user).first()
    if connection is None:
        return _sandbox_error("Connect a Sandbox account first.")
    try:
        token = decrypt_access_token(connection.encrypted_access_token)
        added, modified, removed, cursor = plaid_client.transaction_updates(
            token, connection.cursor
        )
        apply_updates(connection, added, modified, removed, cursor)
        return JsonResponse({"synced": True, "added": len(added),
                             "modified": len(modified), "removed": len(removed)})
    except (PlaidSandboxError, ValueError, KeyError, TypeError):
        return _sandbox_error("Sandbox sync failed; no new local changes were saved.", 502)


@login_required
@require_POST
def sandbox_disconnect(request):
    connection = SandboxBankConnection.objects.filter(user=request.user).first()
    if connection is None:
        return _sandbox_error("No Sandbox bank is connected.")
    if not plaid_configured():
        return _sandbox_error("Sandbox linking is not enabled.", 503)
    try:
        plaid_client.remove_item(decrypt_access_token(connection.encrypted_access_token))
    except (PlaidSandboxError, ValueError):
        return _sandbox_error("Sandbox disconnect could not be confirmed; nothing was removed.", 502)
    # Only delete provider-synced records. Manually imported CSV data is preserved.
    with transaction.atomic():
        for mapping in connection.synced_transactions.select_related("transaction"):
            mapping.transaction.delete()
        connection.delete()
    return JsonResponse({"disconnected": True})
