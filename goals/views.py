from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import SavingsGoalForm
from .models import SavingsGoal


@login_required
def goal_list(request):
    if request.method == "POST":
        form = SavingsGoalForm(request.POST)
        if form.is_valid():
            goal = form.save(commit=False)
            goal.user = request.user
            goal.save()
            messages.success(request, "Goal scenario saved.")
            return redirect("goals:detail", pk=goal.pk)
    else:
        form = SavingsGoalForm()
    return render(
        request,
        "goals/goal_list.html",
        {"form": form, "goals": request.user.savings_goals.all()},
    )


@login_required
def goal_detail(request, pk):
    goal = get_object_or_404(SavingsGoal, pk=pk, user=request.user)
    return render(request, "goals/goal_detail.html", {"goal": goal})


@login_required
def goal_edit(request, pk):
    goal = get_object_or_404(SavingsGoal, pk=pk, user=request.user)
    if request.method == "POST":
        form = SavingsGoalForm(request.POST, instance=goal)
        if form.is_valid():
            form.save()
            messages.success(request, "Goal scenario updated.")
            return redirect("goals:detail", pk=goal.pk)
    else:
        form = SavingsGoalForm(instance=goal)
    return render(request, "goals/goal_edit.html", {"goal": goal, "form": form})


@login_required
@require_POST
def goal_delete(request, pk):
    goal = get_object_or_404(SavingsGoal, pk=pk, user=request.user)
    goal.delete()
    messages.success(request, "Goal scenario deleted.")
    return redirect("goals:list")
