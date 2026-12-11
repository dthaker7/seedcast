"""Grounded, deterministic conversation support for Seedcast Plan Guide.

This is not a generative language model. Every response uses the existing
rule-based guide and the signed-in user's own saved data. Session history is
bounded and isolated by user ID, and can be cleared explicitly.
"""
from .service import GuideAnswer, answer_question
from .glossary import find_term, educational_answer
from .gemini import configured as gemini_configured, explain_with_gemini, GeminiError, DAILY_SESSION_LIMIT
from django.utils import timezone

MAX_TURNS = 8

TOPICS = {
    "surplus": ("surplus", "left over", "leftover", "cash flow"),
    "split": ("seed split", "allocation", "bucket", "divide my money"),
    "spending": ("spending", "transaction", "subscription", "recurring", "overspend"),
    "goal": ("goal", "target", "on track"),
    "forecast": ("forecast", "aapl", "apple", "market"),
    "education": ("emergency fund", "high interest", "credit card", "financial tips", "save more"),
}

FOLLOW_UP_PHRASES = (
    "why", "explain more", "tell me more", "how so", "what about that",
    "what does that mean", "can you explain", "and then", "what next",
)
SECURITY_PICK_TERMS = (
    "which stock", "what stock", "should i buy", "buy or sell", "stock pick",
    "invest in", "stock to pick", "recommend etf", "recommend a stock",
    "portfolio for me", "invest my money", "which etf", "pick an etf",
)


def _topic(question):
    normalized = question.casefold()
    for name, terms in TOPICS.items():
        if any(term in normalized for term in terms):
            return name
    return None


def _history_key(user):
    return "seedcast_coach_v1_" + str(user.pk)


def history_for_user(session, user):
    history = session.get(_history_key(user), [])
    # Never return arbitrary session content without validating its shape.
    if not isinstance(history, list):
        return []
    return [turn for turn in history[-MAX_TURNS:] if isinstance(turn, dict)
            and isinstance(turn.get("question"), str)
            and isinstance(turn.get("text"), str)
            and isinstance(turn.get("title"), str)
            and isinstance(turn.get("sources"), list)]


def clear_history(session, user):
    session.pop(_history_key(user), None)
    session.modified = True


def _resolve_followup(question, history):
    """Map vague follow-ups only to explicit previous topics; no guessed values."""
    normalized = question.casefold().strip().rstrip("?.!")
    if not history:
        return question
    if any(term in normalized for term in SECURITY_PICK_TERMS):
        return question
    if _topic(normalized) or find_term(question):
        return question
    if normalized not in FOLLOW_UP_PHRASES:
        return question
    topic = history[-1].get("topic")
    prompts = {
        "surplus": "What is my latest surplus?",
        "split": "How was my Seed Split allocation calculated?",
        "spending": "Explain my spending and recurring transactions.",
        "goal": "Am I on track for my goal?",
        "forecast": "Explain the saved market forecast.",
        "education": "Explain financial tips about emergency fund and high interest credit card debt.",
    }
    return prompts.get(topic, question)


def answer_in_conversation(user, session, question, use_gemini=False):
    history = history_for_user(session, user)
    actual_prompt = _resolve_followup(question, history)
    answer = answer_question(user, actual_prompt)
    term_key = find_term(actual_prompt)
    topic = "glossary:" + term_key if term_key else _topic(actual_prompt)
    normalized = question.casefold().strip().rstrip("?.!")
    if history and normalized in ("why", "how so", "explain more", "tell me more"):
        previous = history[-1].get("topic")
        if isinstance(previous, str) and previous.startswith("glossary:"):
            key = previous.split(":", 1)[1]
            title, explanation = educational_answer(key)
            answer = GuideAnswer(
                "More about " + title,
                explanation + " You can also explore related terms in the Financial Glossary.",
                ("Seedcast educational glossary",),
            )
            topic = previous
        if previous == "surplus":
            profile = getattr(user, "financial_profile", None)
            budget = profile.monthly_budgets.first() if profile else None
            if budget:
                answer = GuideAnswer(
                    "How your surplus is calculated",
                    (
                        f"Income (USD {budget.income:,.2f}) minus fixed expenses "
                        f"(USD {budget.fixed_expenses:,.2f}), flexible expenses "
                        f"(USD {budget.flexible_expenses:,.2f}), and debt payments "
                        f"(USD {budget.debt_payments:,.2f}) equals monthly surplus "
                        f"(USD {budget.surplus:,.2f}). These figures come from your "
                        "latest saved monthly budget."
                    ),
                    ("Latest saved MonthlyBudget", "Surplus arithmetic: income minus all expenses"),
                )
                topic = "surplus"
        elif previous == "split":
            profile = getattr(user, "financial_profile", None)
            budget = profile.monthly_budgets.first() if profile else None
            if profile and budget:
                from money.allocation import seed_split_for_budget
                split = seed_split_for_budget(profile, budget)
                if split.has_split:
                    reasons = "; ".join(bucket.reason for bucket in split.buckets)
                    answer = GuideAnswer(
                        "Why your Seed Split looks this way",
                        f"Your surplus is USD {split.surplus:,.2f}. {reasons} "
                        "These percentages are fixed educational rules, not a learned model.",
                        ("Latest saved FinancialProfile", "Latest saved MonthlyBudget",
                         "Seed Split rule explanations"),
                    )
                    topic = "split"
    provider_status = "local"
    # External calls are opt-in per question, and never made for refusals.
    if use_gemini and gemini_configured() and not answer.refused:
        today = timezone.localdate().isoformat()
        quota_key = "seedcast_gemini_demo_quota_" + str(user.pk)
        quota = session.get(quota_key, {})
        calls = int(quota.get("calls", 0)) if isinstance(quota, dict) and quota.get("date") == today else 0
        if calls < DAILY_SESSION_LIMIT:
            # Count failures too, preventing repeated calls if the provider fails.
            session[quota_key] = {"date": today, "calls": calls + 1}
            session.modified = True
            try:
                answer = explain_with_gemini(question, answer)
                provider_status = "gemini"
            except GeminiError:
                # Keep proven, local explanations available to booth visitors.
                provider_status = "fallback"
        else:
            provider_status = "limit"

    # For unsupported requests, do not incorrectly claim to know the topic.
    if answer.refused:
        topic = None
    turn = {
        "question": question,
        "title": answer.title,
        "text": answer.text,
        "sources": list(answer.sources),
        "refused": bool(answer.refused),
        "provider_status": provider_status,
        "topic": topic,
    }
    history.append(turn)
    session[_history_key(user)] = history[-MAX_TURNS:]
    session.modified = True
    return answer, session[_history_key(user)]
