"""Deterministic financial data tools. No external banking APIs or stock picking."""
import csv
import io
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from .models import Transaction

KEYWORDS = {
    "Groceries": ("grocery", "whole foods", "aldi", "kroger", "walmart", "trader joe"),
    "Dining": ("restaurant", "cafe", "coffee", "pizza", "chipotle", "starbucks", "doordash"),
    "Transport": ("uber", "lyft", "gas", "metro", "transit", "amtrak"),
    "Housing": ("rent", "landlord", "apartment"),
    "Utilities": ("electric", "internet", "water bill", "phone bill"),
    "Subscriptions": ("netflix", "spotify", "hulu", "subscription", "disney+"),
    "Healthcare": ("pharmacy", "doctor", "hospital"),
    "Education": ("university", "tuition", "textbook"),
}
CATEGORIES = set(KEYWORDS) | {"Other", "Income"}


def detect_category(description, amount):
    if amount >= 0:
        return "Income"
    description = description.casefold()
    for category, fragments in KEYWORDS.items():
        if any(fragment in description for fragment in fragments):
            return category
    return "Other"


def parse_csv_upload(upload):
    try:
        raw = upload.read().decode("utf-8-sig")
    except UnicodeError as exc:
        raise ValueError("CSV must be UTF-8.") from exc
    if "\x00" in raw:
        raise ValueError("CSV contains invalid characters.")
    reader = csv.DictReader(io.StringIO(raw))
    required = {"date", "description", "amount"}
    if not reader.fieldnames or not required.issubset({x.strip().lower() for x in reader.fieldnames}):
        raise ValueError("Required CSV headers are date,description,amount (optional category).")
    reader.fieldnames = [x.strip().lower() for x in reader.fieldnames]
    results = []
    for idx, row in enumerate(reader, 2):
        if idx > 501:
            raise ValueError("Maximum 500 rows per CSV.")
        try:
            when = date.fromisoformat((row.get("date") or "").strip())
            desc = (row.get("description") or "").strip()
            amount = Decimal((row.get("amount") or "").strip())
            if not amount.is_finite() or abs(amount) > Decimal("9999999999.99") or amount != amount.quantize(Decimal("0.01")):
                raise ValueError
            if not desc or len(desc) > 180 or when > date.today():
                raise ValueError
        except (ValueError, InvalidOperation, TypeError) as exc:
            raise ValueError(f"Invalid transaction on CSV line {idx}. Use YYYY-MM-DD and signed cents.") from exc
        category = (row.get("category") or "").strip().title()
        if category not in CATEGORIES:
            category = detect_category(desc, amount)
        results.append(Transaction(date=when, description=desc, amount=amount, category=category))
    if not results:
        raise ValueError("CSV contains no transactions.")
    return results


def transaction_summary(transactions):
    expenses = defaultdict(lambda: Decimal("0"))
    income = Decimal("0")
    merchants = defaultdict(set)
    months = defaultdict(lambda: {"income": Decimal("0"), "spending": Decimal("0")})
    for tx in transactions:
        if tx.amount < 0:
            expenses[tx.category] += -tx.amount
            months[tx.date.strftime("%Y-%m")]["spending"] += -tx.amount
            key = re.sub(r"[^a-z]+", " ", tx.description.casefold()).strip()
            if key:
                merchants[key].add(tx.date.strftime("%Y-%m"))
        else:
            income += tx.amount
            months[tx.date.strftime("%Y-%m")]["income"] += tx.amount
    spending = sum(expenses.values(), Decimal("0"))
    category_shares = [
        {"name": name, "amount": amount,
         "percent": (amount / spending * Decimal("100")).quantize(Decimal("0.1")) if spending else Decimal("0")}
        for name, amount in sorted(expenses.items(), key=lambda item: -item[1])
    ]
    recurring = [{"name": name.title(), "months": len(months)}
                 for name, months in merchants.items() if len(months) >= 2]
    recurring.sort(key=lambda row: (-row["months"], row["name"]))
    return {
        "income": income,
        "spending": spending,
        "net": income - spending,
        "categories": sorted(expenses.items(), key=lambda row: -row[1]),
        "category_shares": category_shares,
        "recurring": recurring[:8],
        "count": len(transactions),
        "monthly": [{"month": month, "income": values["income"], "spending": values["spending"], "net": values["income"] - values["spending"]} for month, values in sorted(months.items(), reverse=True)],
    }


def scenario_projection(start, contribution, months, annual_return):
    monthly_rate = Decimal(annual_return) / Decimal("1200")
    balance = Decimal(start)
    for _ in range(months):
        balance = balance * (1 + monthly_rate) + Decimal(contribution)
    return balance.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compare_scenarios(data, surplus):
    emergency = data["emergency_allocation"]
    debt = data["extra_debt_payment"]
    shock = data.get("monthly_expense_shock") or Decimal("0")
    available = max(Decimal("0"), surplus - shock)
    if emergency + debt > available:
        raise ValueError("Emergency plus extra debt allocation exceeds your monthly surplus.")
    remainder = available - emergency - debt
    monthly_interest_saved = (debt * data["debt_apr"] / Decimal("1200")).quantize(Decimal("0.01"))
    base = scenario_projection(data["current_savings"], data["monthly_goal_savings"],
                               data["months"], data["annual_return"])
    expanded = scenario_projection(data["current_savings"], data["monthly_goal_savings"] + remainder,
                                   data["months"], data["annual_return"])
    inflation = data.get("inflation_rate") or Decimal("0")
    inflation_factor = (Decimal("1") + inflation / Decimal("100")) ** (Decimal(data["months"]) / Decimal("12"))
    real_value = (expanded / inflation_factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    checkpoints = sorted({0, 1, int(data["months"]) // 4,
                          int(data["months"]) // 2,
                          3 * int(data["months"]) // 4,
                          int(data["months"])})
    timeline = []
    for month in checkpoints:
        if month > data["months"]:
            continue
        timeline.append({
            "month": month,
            "base": scenario_projection(data["current_savings"], data["monthly_goal_savings"],
                                        month, data["annual_return"]),
            "expanded": scenario_projection(
                data["current_savings"], data["monthly_goal_savings"] + remainder,
                month, data["annual_return"]
            ),
        })
    return {"emergency": emergency, "debt": debt, "remainder": remainder, "shock": shock,
            "available": available, "inflation": inflation,
            "expanded_in_today_dollars": real_value, "timeline": timeline,
            "monthly_interest_saved": monthly_interest_saved, "base": base, "expanded": expanded}


def educational_insights(profile, budget, summary):
    insights = []
    if budget and budget.surplus <= 0:
        insights.append("Saved monthly expenses meet or exceed income. Explore spending scenarios before new commitments.")
    if profile and profile.emergency_fund_months < 3:
        insights.append("Your emergency fund is below three months of expenses. A cash buffer can help absorb unexpected costs.")
    if summary["categories"]:
        category, amount = summary["categories"][0]
        insights.append(f"Your largest imported spending category is {category}, totaling USD {amount:,.2f}.")
    if summary["recurring"]:
        insights.append("Descriptions appearing in multiple months may be recurring purchases. Verify whether they are subscriptions.")
    if not insights:
        insights.append("Add a money snapshot or sample transactions to get data-grounded education.")
    return insights


def adaptive_education(profile, budget, debt_apr):
    """Explain trade-offs from saved facts; never allocate into specific investments."""
    result = []
    if not budget:
        return ["Create a Money Snapshot before comparing cash-flow scenarios."]
    if budget.surplus <= 0:
        return ["Your recorded monthly surplus is not positive. A spending or income scenario may be more useful than allocating additional money."]
    if profile and profile.emergency_fund_months < 3:
        result.append("Cash-buffer trade-off: your saved emergency reserves cover fewer than three months. Explore an emergency-savings scenario to understand your liquidity.")
    if debt_apr >= Decimal("18") and budget.debt_payments > 0:
        result.append("Debt-cost trade-off: at the APR you entered, extra payments could reduce borrowing costs. Compare this known interest cost with uncertain market outcomes.")
    if not result:
        result.append("Compare emergency reserves, borrowing costs and time horizon to understand different plans. Seedcast does not prescribe a security or portfolio.")
    result.append("Adjust the allocations yourself; all calculations are hypothetical and use saved values plus your assumptions.")
    return result


def adaptive_allocation_options(profile, budget, debt_apr=Decimal("0")):
    """Offer understandable cash/debt/goal trade-offs, never securities picks.

    Options are educational comparisons, NOT ranked recommendations.
    Each option preserves the exact surplus and rounds monetary values to cents.
    """
    if budget is None or budget.surplus <= 0:
        return []
    surplus = budget.surplus.quantize(Decimal("0.01"))
    months = profile.emergency_fund_months if profile else Decimal("0")
    has_debt = budget.debt_payments > 0
    apr = Decimal(debt_apr)

    def option(title, cash_share, debt_share, explanation):
        cash = (surplus * cash_share).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        debt = (surplus * debt_share).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {"title": title, "emergency": cash, "debt": debt,
                "goals": surplus - cash - debt, "explanation": explanation}

    if months < 3:
        standard_cash, buffer_cash, debt_cash = Decimal("0.60"), Decimal("0.70"), Decimal("0.25")
    elif months < 6:
        standard_cash, buffer_cash, debt_cash = Decimal("0.30"), Decimal("0.40"), Decimal("0.15")
    else:
        standard_cash, buffer_cash, debt_cash = Decimal("0"), Decimal("0.20"), Decimal("0.05")
    base_debt = Decimal("0.20") if has_debt else Decimal("0")
    buffer_debt = Decimal("0.15") if has_debt else Decimal("0")
    debt_focus_share = Decimal("0.55") if apr >= 15 else Decimal("0.35")
    if not has_debt:
        debt_focus_share = Decimal("0")
    return [
        option("Current educational Seed Split", standard_cash, base_debt,
               "Uses your saved emergency-fund months and whether debt payments exist."),
        option("Cash-buffer scenario", buffer_cash, buffer_debt,
               "Illustrates directing more of the monthly surplus toward liquid emergency savings."),
        option("Debt-cost scenario", debt_cash, debt_focus_share,
               "Illustrates larger extra debt payments when debt is present. The APR is a user-entered assumption."),
    ]
