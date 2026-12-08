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

These are six **automated test scenarios** supported by source and passing CI, not six recorded human interactions. Per-request latency and subjective 1–10 quality scores were not collected.

## Measured baseline vs AI model evaluation

Frozen AAPL sample: 506 daily observations from February 2015 to February 2017; 436 usable feature/label rows. Chronological split: 348 candidate train, 21 purged forward-label rows to avoid test overlap, **327 actual training** and **88 test** rows. Fixed baseline is the mean training return; the ML alternative is gradient boosting.

| Metric | Baseline | Gradient boosting | Interpretation |
| --- | ---: | ---: | --- |
| MAE | 0.054991 | 0.056230 | Model **2.25% worse** |
| RMSE | 0.065537 | 0.069410 | Model **5.91% worse** |
| Directional accuracy | 27.27% | 40.91% | Model **+13.64 percentage points** |
| R² | n/a | −0.662852 | Poor fit |

Offline run time **0.0527 seconds**, not API latency. Dataset canonical SHA-256: `04053fd4ab339dd81a2bd14153e4be4fd88ae209fbc7aca29bc1096a3cbe7f27`. Evidence: `README_AI.md`, `AI_STATUS.md`, `artifacts/ai_feasibility_results.json`, `tests/test_ai_feasibility.py`.

**Measured technique comparison:** Going from the constant baseline to gradient boosting improved *directional accuracy* but worsened both error measures. This is an observed improvement in one metric, **not** proof of a better overall model or of a before/after product iteration. A stricter P2-A3 improvement requirement may still need a separate measured change.

## Two reproducible negative/failure cases

1. **Negative income rejected.** `money/tests.py::BudgetValidationTests.test_negative_amount_is_rejected_and_not_saved` posts a negative amount and verifies a field error and zero saved budget rows. The failure would compromise surplus calculations if accepted; server-side form validation prevents it.
2. **Absent market forecast represented explicitly.** `markets/tests.py::CastExplorerViewTests.test_missing_forecast_is_shown_as_not_computed` verifies the UI displays an unavailable message rather than 0.0%. Without this behavior users could mistake missing output for a true zero return.

These are **negative tests of controlled conditions**, not field incidents or genuine outages.

## Reproduce

```powershell
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python -m ai_feasibility --output artifacts/ai_feasibility_results.json
```

## Still missing or unverified

A human usability study, live deployment smoke test, request latency distribution, true 10,000-DAU load test, probability calibration, and a measured before/after *product modification* are not recorded. Do not replace these gaps with fabricated observations. The historical 2017 dataset and negative model R² make this a feasibility prototype, not a current market prediction. For hosting/security assumptions see `docs/PRODUCTION_READINESS.md`.
