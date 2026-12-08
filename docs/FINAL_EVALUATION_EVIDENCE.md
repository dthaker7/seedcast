# Seedcast — Final Evaluation Evidence (December 8, 2026)

This document distinguishes *automated assertions* from a human usability study or a deployed performance test. The latest pre-documentation main-branch GitHub Actions run ([success, November 30](https://github.com/dthaker7/seedcast/actions/runs/46371323040)) executed Django checks, migration checks, and the suite. The documented AI numbers are from a separate reproducible offline experiment, not a live request.

## Six realistic, code-backed test scenarios

| Scenario | Input and expected result | Existing verification |
| --- | --- | --- |
| 1. Monthly budget and dashboard | $1,372 income, $780 fixed, $420 flexible, $60 debt → $112 surplus saved and displayed | `money/tests.py::MonthlyBudgetTests.test_user_can_submit_budget_and_see_result` asserts $112.00 and database record |
| 2. Invalid financial inputs | Negative amount, missing field, future date, duplicate month → form error, no unintended row | `money/tests.py::BudgetValidationTests` |
| 3. User data isolation | Post another user's profile ID → new budget belongs to signed-in user, not the posted owner | `money/tests.py::UserIsolationTests.test_posted_profile_id_cannot_redirect_budget_to_another_user` |
| 4. Market search and filtering | Query “apple”; filter ETF; no-match/unknown ticker → relevant list, empty state, 404 | `markets/tests.py::CastExplorerViewTests` |
| 5. Forecast missing / stale | No saved forecast → “Forecast not computed yet,” not fake 0%; old forecast flagged stale | `markets/tests.py::CastExplorerViewTests.test_missing_forecast_is_shown_as_not_computed`; `MarketModelTests.test_stale_forecast_detection` |
| 6. Grounded Plan Guide | Ask saved surplus → recorded dollar figures; ask which stock to buy → refusal; missing snapshot → will not guess | `guide/tests.py::GroundedGuideTests` |

These are six **automated test scenarios** supported by source and passing CI, not six recorded human interactions. Actual outputs, measured local latency, and team-agreed 1–10 quality scores for the evaluation scenarios are recorded in [`EVALUATION_PLAN.md`](EVALUATION_PLAN.md).

## Measured baseline vs AI model evaluation

Frozen AAPL sample: 506 daily observations from February 2015 to February 2017; 436 usable feature/label rows. Chronological split: 348 candidate train, 21 purged forward-label rows to avoid test overlap, **327 actual training** and **88 test** rows. Fixed baseline is the mean training return; the ML alternative is gradient boosting.

| Metric | Baseline | Gradient boosting | Interpretation |
| --- | ---: | ---: | --- |
| MAE | 0.054991 | 0.056230 | Model **2.25% worse** |
| RMSE | 0.065537 | 0.069410 | Model **5.91% worse** |
| Directional accuracy | 27.27% | 40.91% | Model **+13.64 percentage points** |
| R² | n/a | −0.662852 | Poor fit |

Offline run time **0.0527 seconds**, not API latency. Dataset canonical SHA-256: `04053fd4ab339dd81a2bd14153e4be4fd88ae209fbc7aca29bc1096a3cbe7f27`. Evidence: `README_AI.md`, `AI_STATUS.md`, `artifacts/ai_feasibility_results.json`, `tests/test_ai_feasibility.py`.

**Measured technique comparison:** Going from the constant baseline to gradient boosting improved *directional accuracy* but worsened both error measures. This is an observed improvement in one metric, **not** proof of a better overall model. The measured before/after product change is recorded separately below.

## Measured improvement: Cast Explorer query fix

**Before.** In the original markets app (commit `db09ac0`), `MarketAsset.latest_price` and `MarketAsset.latest_forecast` ran a new database query for every asset row, even though the view already prefetched prices and forecasts. Cast Explorer and the assets API therefore made one extra query per asset (an N+1 query pattern).

**Modification.** Commit `637bb2f` changed both properties to reuse the prefetched rows when they are available.

**After.** Measured on December 8, 2026 with the same local demo data (`python manage.py load_demo_market_data`, 10 assets), the original and current `markets/models.py`, Django's test client, and 30 requests per page after one warm-up request:

| Endpoint | Queries before | Queries after | Median before | Median after |
| --- | ---: | ---: | ---: | ---: |
| `/markets/` | 25 | 5 | 18.5 ms | 6.3 ms |
| `/markets/api/assets/` | 23 | 3 | 16.4 ms | 6.6 ms |

**Conclusion.** The change removed the per-asset queries and cut median local response time by about two-thirds on both endpoints. These are local development timings, not production latency.

## Two genuine failure cases

### Failure case 1: duplicate monthly snapshot crashed the site

- **What failed:** In the original money workflow (commit `c50f954`), submitting a second snapshot for a month that already had one raised `IntegrityError: UNIQUE constraint failed` and returned **HTTP 500**.
- **Why it failed:** The database enforces one budget per profile per month, but the form did not check for an existing month before saving.
- **User/product impact:** A user who re-entered a month saw a server error page instead of a helpful message, and the request failed.
- **Improvement:** Commit `891eaf3` added a month check to `MonthlyBudgetForm` that shows a form error instead of saving.
- **Evidence after retest (December 8, 2026):** The same duplicate submission now returns **HTTP 200** with the message "You already have a snapshot for …", and only one budget row exists. Covered by `money/tests.py::BudgetValidationTests.test_duplicate_month_shows_error_instead_of_crashing`.

### Failure case 2: forecast model is not reliable enough for current use

- **What failed:** On the 88-row chronological holdout, gradient boosting had higher error than the constant baseline (MAE 0.056230 vs 0.054991; RMSE 0.069410 vs 0.065537) and a negative R² (−0.662852).
- **Why it failed:** The model is trained on one ticker over about two years (2015 to 2017) with a small feature set; the data ends on February 16, 2017.
- **User/product impact:** The displayed forecast cannot be treated as accurate or current. Seedcast labels it stale and shows ranges and the baseline comparison instead of buy or sell signals.
- **Proposed improvement:** Walk-forward evaluation across more assets, a licensed current data source, and calibrated probabilities (see `README_AI.md`, Limitations).
- **Evidence after retest:** Re-running `python -m ai_feasibility` on December 8, 2026 reproduced the same metrics; the AAPL page and `/markets/api/forecasts/AAPL/` report `"status": "stale"`.

Supporting negative tests also cover rejected negative amounts (`BudgetValidationTests.test_negative_amount_is_rejected_and_not_saved`) and a missing forecast shown as "Forecast not computed yet" instead of 0% (`CastExplorerViewTests.test_missing_forecast_is_shown_as_not_computed`).

## Reproduce

```powershell
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python -m ai_feasibility --output artifacts/ai_feasibility_results.json
```

## Still missing or unverified

The live classroom deployment (https://seedcast-classroom-demo.onrender.com) was checked on December 8, 2026; see `docs/FREE_TIER_DEPLOYMENT.md`. A human usability study, production request latency distribution, true 10,000-DAU load test, and probability calibration are not recorded. Do not replace these gaps with fabricated observations. The historical 2017 dataset and negative model R² make this a feasibility prototype, not a current market prediction. For hosting/security assumptions see `docs/PRODUCTION_READINESS.md`.
