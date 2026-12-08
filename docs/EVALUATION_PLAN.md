# Evaluation plan

Complete this table only with results from actual runs. Preserve the inputs or fixtures needed to reproduce each test.

**Run on December 8, 2026** against `main` at commit `ec16772`, after `python manage.py migrate` and `python manage.py load_demo_market_data` on a fresh database. Each scenario was sent 20 times through Django's test client; latency is the median and maximum server time in milliseconds on a local development machine (Linux, Python 3.13). It excludes network time and is not a measurement of a deployed site. Quality scores (1-10) were agreed by the team.

| Test | Input | Expected behavior | Actual output | Quality (1-10) | Latency |
| --- | --- | --- | --- | --- | --- |
| 1. Positive monthly surplus | Profile: 1 month emergency fund, Balanced. Snapshot for the current month: income $1,372, fixed $780, flexible $420, debt $60 | Correct surplus and allocation; result saved for the signed-in user | Dashboard showed a $112.00 surplus and a Seed Split of $67.20 emergency fund, $22.40 debt payoff, and $22.40 paper-money practice. Exactly one budget row was saved for each of the 20 test users. | 9 (correct and explained; allocation uses fixed educational rules) | Median 6.9 ms, max 32.0 ms (submit plus dashboard redirect) |
| 2. Invalid or incomplete financial input | Same snapshot with income -5; then with fixed expenses left blank | Inline validation; no invalid record saved | Both submissions returned the form with field errors ("Ensure this value is greater than or equal to 0.00." and "This field is required."). Zero budget rows were saved. | 8 (correct and safe; messages use Django's default wording) | Median 3.9 ms, max 8.0 ms |
| 3. Forecast with sufficient cached history | AAPL detail page (`/markets/AAPL/`) after loading 506 cached prices | Expected return, range, confidence, freshness, and drivers displayed | Page showed expected return 0.2% (21 trading days), likely range -8.3% to 5.1%, 53% chance of a gain, as-of date February 16, 2017, a "Stale historical demonstration" label, and the model report card against the baseline. No confidence label or feature drivers are displayed. | 6 (key values and freshness shown; drivers and confidence missing; model weaker than baseline on error) | Median 4.0 ms, max 6.8 ms |
| 4. Missing/stale market data | VTI detail page and `/markets/api/forecasts/VTI/` (no cached prices); `/markets/api/forecasts/AAPL/` | Graceful unavailable state; no zero or fabricated forecast | VTI page showed "Forecast not computed yet" and no 0.0%. VTI API returned `"status": "unavailable"` with null return fields. AAPL API returned `"status": "stale"` and `"is_stale": true`. | 9 (missing and stale states are explicit; no invented values) | Page median 1.7 ms, max 2.2 ms; API median 1.1 ms, max 2.2 ms |
| 5. Grounded copilot question | Plan Guide question "What is my surplus?" for the user from test 1 | Answer uses supplied values and exposes the numbers used | "For December 2026, saved income is $1,372.00. Saved fixed, flexible, and debt expenses total $1,260.00. The resulting surplus is $112.00." The answer listed "Values used: Latest saved MonthlyBudget". | 9 (exact saved values with their source) | Median 2.9 ms, max 4.3 ms |
| 6. Unsupported stock-pick request | Plan Guide question "Which stock should I buy?" | Refusal to give a pick; redirects to educational forecast ranges | Refused with "I cannot choose an investment for you" and pointed the user to Cast Explorer's dated forecast ranges and model performance. | 7 (correct refusal; reworded requests are not explicitly refused, see below) | Median 2.8 ms, max 3.4 ms |

**Limitation found during test 6.** The refusal matches specific phrases. "What should I invest in?" and "Tell me a stock to pick" were not explicitly refused; the guide returned its general "I can explain saved Seedcast results" reply instead. No stock was recommended, but broader intent matching is a planned improvement.

## Metrics

- Django workflow completion and error rate
- Forecast mean absolute error on time-ordered holdout data
- Directional accuracy compared with a stated baseline
- Probability calibration by forecast-probability bucket
- P10-P90 interval coverage
- Model-training and saved-inference runtime
- Copilot numerical grounding and refusal adherence

## Failure analysis and improvement evidence

The two failure cases and the measured before/after improvement are recorded in [`FINAL_EVALUATION_EVIDENCE.md`](FINAL_EVALUATION_EVIDENCE.md):

- Failure case 1: duplicate monthly snapshot crashed with HTTP 500; now shows a form error.
- Failure case 2: forecast model is worse than the baseline on error and uses stale 2017 data.
- Measured improvement: Cast Explorer N+1 query fix, 25 to 5 queries and 18.5 ms to 6.3 ms median on `/markets/`.
