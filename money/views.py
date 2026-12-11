from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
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
