from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .forms import GuideQuestionForm
from .service import answer_question


@login_required
def guide(request):
    answer = None
    if request.method == "POST":
        form = GuideQuestionForm(request.POST)
        if form.is_valid():
            answer = answer_question(request.user, form.cleaned_data["question"])
    else:
        form = GuideQuestionForm()
    return render(request, "guide/guide.html", {"form": form, "answer": answer})
