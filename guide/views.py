from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET
from .glossary import TERMS
from django.views.decorators.http import require_POST

from .conversation import answer_in_conversation, clear_history, history_for_user
from .forms import GuideQuestionForm
from .gemini import configured as gemini_configured


@login_required
def guide(request):
    answer = None
    if request.method == "POST":
        form = GuideQuestionForm(request.POST)
        if form.is_valid():
            answer, _ = answer_in_conversation(
                request.user, request.session, form.cleaned_data["question"],
                use_gemini=(request.POST.get("use_gemini") == "on")
            )
            # Clear the textarea but keep displayed history.
            form = GuideQuestionForm()
    else:
        form = GuideQuestionForm()
    requested_term = request.GET.get("term", "")
    suggested_question = ("What is " + TERMS[requested_term].name + "?"
                          if requested_term in TERMS else "")
    return render(
        request, "guide/guide.html",
        {"form": form, "answer": answer,
         "conversation": history_for_user(request.session, request.user),
         "gemini_available": gemini_configured(),
         "suggested_question": suggested_question},
    )


@login_required
@require_POST
def clear_conversation(request):
    clear_history(request.session, request.user)
    return redirect("guide:home")

@require_GET
def glossary(request):
    return render(request, "guide/glossary.html", {
        "glossary": sorted(TERMS.items(), key=lambda row: row[1].name.casefold())
    })
