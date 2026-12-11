from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.http import HttpResponseForbidden
from django.db import transaction
from django.views.decorators.http import require_POST

from .demo_data import demo_data_available, load_synthetic_demo_for_user
from django.shortcuts import get_object_or_404, redirect, render

from .allocation import seed_split_for_budget
from .forms import FinancialProfileForm, MonthlyBudgetForm, SignUpForm
from .health import financial_health_score
from .models import FinancialProfile, MonthlyBudget


def landing(request):
    if request.user.is_authenticated:
        return redirect("money:dashboard")
    return render(request, "money/landing.html")


def signup(request):
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("money:profile_setup")
    else:
        form = SignUpForm()
    return render(request, "registration/signup.html", {"form": form})


@login_required
def profile_setup(request):
    profile, _ = FinancialProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = FinancialProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile saved. Add this month's money snapshot.")
            return redirect("money:budget_create")
    else:
        form = FinancialProfileForm(instance=profile)
    return render(request, "money/profile_setup.html", {"form": form})


@login_required
def budget_create(request):
    profile, _ = FinancialProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = MonthlyBudgetForm(request.POST, profile=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Money snapshot saved.")
            return redirect("money:dashboard")
    else:
        form = MonthlyBudgetForm(profile=profile)
    return render(request, "money/budget_form.html", {"form": form})


@login_required
def budget_edit(request, pk):
    """Edit a past snapshot belonging strictly to the signed-in user."""
    budget = get_object_or_404(MonthlyBudget, pk=pk, profile__user=request.user)
    if request.method == "POST":
        form = MonthlyBudgetForm(request.POST, instance=budget, profile=budget.profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Money snapshot updated.")
            return redirect("money:dashboard")
    else:
        form = MonthlyBudgetForm(instance=budget, profile=budget.profile)
    return render(request, "money/budget_form.html", {
        "form": form, "editing": True, "budget": budget,
    })


@login_required
def dashboard(request):
    profile, _ = FinancialProfile.objects.get_or_create(user=request.user)
    budgets = profile.monthly_budgets.all()
    latest_budget = budgets.first()
    seed_split = seed_split_for_budget(profile, latest_budget) if latest_budget else None
    health_score = financial_health_score(profile, latest_budget)
    return render(
        request,
        "money/dashboard.html",
        {
            "profile": profile,
            "budgets": budgets[:6],
            "latest_budget": latest_budget,
            "seed_split": seed_split,
            "health_score": health_score,
            "demo_data_available": demo_data_available(request.user),
        },
    )



@login_required
@require_POST
def load_demo_data(request):
    """Account owner explicitly requests disposable, synthetic example records."""
    if load_synthetic_demo_for_user(request.user):
        messages.success(request, "Synthetic demo records loaded. All figures are fictional.")
    else:
        messages.info(request, "Demo setup skipped because this account already has records.")
    return redirect("money:dashboard")


def privacy_notice(request):
    """Public, readable notice for users before entering demo values."""
    return render(request, "money/privacy_notice.html")


@login_required
def delete_account(request):
    """Permanently erase locally stored account-linked demo records after reauthentication.

    Do not delete a still-linked Sandbox item: require unlinking at provider first.
    This is not a guarantee of removal from provider backups or Gemini.
    """
    from planning.models import SandboxBankConnection
    if request.method == "POST":
        if SandboxBankConnection.objects.filter(user=request.user).exists():
            messages.error(request, "Disconnect the simulated bank first from Spending Insights.")
            return redirect("account_delete")
        confirmation = request.POST.get("confirmation", "")
        password = request.POST.get("password", "")
        if confirmation != "DELETE" or not request.user.check_password(password):
            messages.error(request, "Enter your current password and type DELETE exactly.")
            return redirect("account_delete")
        user = request.user
        logout(request)
        user.delete()  # Cascades to financial profile, budgets, goals, transactions.
        messages.success(request, "Your Seedcast account and associated active database records were deleted.")
        return redirect("landing")
    return render(request, "money/delete_account.html")
