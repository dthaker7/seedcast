"""Shared, deterministic financial education used in the UI and chat.

Definitions are general education, never personalized advice or predictions.
"""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Term:
    name: str
    definition: str
    example: str
    category: str


TERMS = {
    "surplus": Term("Monthly surplus", "Money left from monthly income after fixed expenses, flexible expenses and debt payments.", "If income is $2,000 and all expenses total $1,600, the monthly surplus is $400.", "Budgeting"),
    "income": Term("Income", "Money received during a period, such as pay from work or other earnings.", "A $500 weekly paycheck is income; convert it to a monthly amount before comparing with monthly expenses.", "Budgeting"),
    "fixed expenses": Term("Fixed expenses", "Costs that are usually similar each month, such as rent or a recurring insurance bill.", "If monthly rent stays at $800, it is usually a fixed expense.", "Budgeting"),
    "flexible expenses": Term("Flexible expenses", "Costs that change from month to month, such as groceries, dining or entertainment.", "Spending $100 one month and $150 the next on dining is a flexible expense.", "Budgeting"),
    "emergency fund": Term("Emergency fund", "Money set aside for unexpected essential costs or a loss of income, usually in an accessible savings account.", "If essential spending is $1,000 per month, $3,000 would cover three months at that spending level.", "Saving"),
    "seed split": Term("Seed Split", "Seedcast's educational rules for dividing a positive monthly surplus among emergency savings, extra debt payments and paper-money practice.", "A Seed Split is a hypothetical breakdown, not an order to move or invest money.", "Planning"),
    "allocation": Term("Allocation", "How a total amount is divided among purposes or assets, often shown as percentages.", "A hypothetical $100 split into $60 savings and $40 elsewhere is a 60%/40% allocation.", "Planning"),
    "interest": Term("Interest", "Money paid to borrow or money earned on some deposits, usually quoted as a percentage.", "At 5% simple annual interest, $100 earns $5 in one year, before taxes or fees.", "Borrowing"),
    "apr": Term("APR", "Annual Percentage Rate, a yearly measure of borrowing cost that can include certain lender fees.", "A loan's APR helps compare borrowing costs; it is not the same as the amount paid every month.", "Borrowing"),
    "compound interest": Term("Compound interest", "Interest calculated on the original amount plus interest already added.", "At 10% annually, $100 becomes $110 after one year and $121 after two years if interest compounds yearly.", "Saving"),
    "inflation": Term("Inflation", "A general increase in prices over time that reduces how much a fixed amount of money can buy.", "With 3% inflation, an item costing $100 might cost about $103 a year later.", "Planning"),
    "liquidity": Term("Liquidity", "How easily an asset can be converted into spendable cash without a large loss in value.", "Cash in a checking account is typically more liquid than a house.", "Planning"),
    "risk tolerance": Term("Risk tolerance", "A person's willingness and financial ability to accept uncertainty or investment losses.", "Two people with similar savings may feel differently about a temporary investment decline.", "Investing"),
    "etf": Term("ETF", "Exchange-traded fund: a fund that holds a collection of investments and whose shares trade on an exchange.", "A broad-market ETF may hold shares in many companies rather than just one.", "Investing"),
    "diversification": Term("Diversification", "Spreading investments across different holdings to reduce dependence on any one outcome; it cannot eliminate market risk.", "Holding many companies across industries is more diversified than owning just one stock.", "Investing"),
    "portfolio": Term("Portfolio", "A collection of financial assets held by a person or represented in a paper-money simulation.", "A practice portfolio might contain two ETFs with different weights.", "Investing"),
    "expense ratio": Term("Expense ratio", "An investment fund's annual operating expenses expressed as a percentage of its assets.", "A 0.10% expense ratio corresponds to about $1 per year for each $1,000 invested, before changes in account value.", "Investing"),
    "volatility": Term("Volatility", "How much and how frequently a market price or return fluctuates over a period.", "A fund whose daily price changes sharply may have higher volatility than one whose price is relatively stable.", "Investing"),
    "expected return": Term("Expected return", "A forecast or assumption about investment gain or loss over a specified period; it is not guaranteed.", "A model's estimated +2% return over 21 sessions can be wrong and the actual return can be negative.", "Forecasting"),
    "forecast": Term("Forecast", "An estimate of a future outcome based on a model, assumptions or historical information.", "A forecast built on 2017 data cannot be presented as a live 2026 prediction.", "Forecasting"),
    "p10": Term("P10 and P90", "Forecast quantiles describing lower and upper model-estimated outcomes. They are not automatically calibrated confidence intervals.", "A P10 of -5% and P90 of +6% represent model-estimated outcome points, not a guarantee returns stay between them.", "Forecasting"),
    "backtesting": Term("Backtesting", "Evaluating a method using historical data while taking care to avoid information that was unavailable at the time.", "A strategy that looked good on past prices may fail on new prices.", "Forecasting"),
    "principal": Term("Principal", "The original money borrowed or invested before interest, gains or losses.", "If you start a paper portfolio with $500, that $500 is the starting principal.", "Saving"),
    "debt-to-income ratio": Term("Debt-to-income ratio", "Monthly debt payments divided by monthly gross income, typically expressed as a percentage.", "If monthly debt payments are $200 and gross monthly income is $2,000, the ratio is 10%.", "Borrowing"),
}

ALIASES = {
    "monthly surplus": "surplus", "leftover": "surplus", "etfs": "etf",
    "exchange traded fund": "etf", "exchange-traded fund": "etf",
    "annual percentage rate": "apr", "risk comfort": "risk tolerance",
    "p90": "p10", "p10/p90": "p10", "quantile": "p10",
    "compound growth": "compound interest", "diversify": "diversification",
    "fund fee": "expense ratio", "model prediction": "forecast",
}


def find_term(question):
    """Resolve only explicit educational requests, never hijack account queries."""
    query = re.sub(r"\s+", " ", question.strip().casefold()).strip(" ?.!")
    if len(query) > 180:
        return None
    prefixes = ("what is ", "what are ", "what does ", "define ", "definition of ",
                "explain ", "teach me about ", "meaning of ", "how does ")
    if not query.startswith(prefixes):
        return None
    for key in sorted((*TERMS, *ALIASES), key=len, reverse=True):
        pattern = r"(?<!\w)" + re.escape(key) + r"(?!\w)"
        if re.search(pattern, query):
            # Don't answer a personal request as a generic definition.
            if re.search(r"\b(my|mine|our|should i|for me|saved|latest|recorded|aapl|apple)\b", query):
                return None
            return ALIASES.get(key, key)
    return None


def educational_answer(key):
    item = TERMS[key]
    return item.name, (f"{item.definition} Example: {item.example} "
                       "This is general financial education, not a personalized recommendation.")
