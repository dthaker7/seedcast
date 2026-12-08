# Seedcast roadmap

## Monday, November 16, 2026 milestone

The first-draft milestone was completed for the team's confirmed Monday, November 16, 2026 deadline.

| Task | Current status | Responsible member | Expected completion |
| --- | --- | --- | --- |
| Django core features | Money workflow merged with validation, user-isolation tests, and initial Seed Split rules | Parul, with shared setup by Dhruv | Complete Nov. 14 |
| Database and APIs | Market models, demo assets, Cast Explorer, and forecast/asset JSON endpoints merged and tested | Suriyavardhan | Complete Nov. 15 |
| AI integration | Architecture documented; frozen-data feasibility experiment records actual baseline/model metrics and runtime | Dhruv | Complete Nov. 15 |
| Evaluation and testing | Money, markets, and AI automated tests pass; final product evaluation records were subsequently added in December | Suriyavardhan | First-draft evidence complete Nov. 15 |
| Deployment | Local run path documented; hosting not required for first draft | Dhruv | Nov. 16 |
| Documentation | README, scope update, AI plan, compliance matrix, and four money-workflow screenshots added | Parul | Complete Nov. 16 |

## Final application status - December 8, 2026

| Product area | Implemented evidence | Remaining production work |
| --- | --- | --- |
| Money Snapshot and Seed Split | Authenticated profile and budget workflow, validation, user isolation, transparent allocation rules, and explainable health score | Additional usability testing |
| Cast Explorer and AI forecast | Cached CSV ingestion, per-ticker offline training, saved point/quantile forecast, price chart, JSON APIs, stale/unavailable states, measured report card | Licensed current market feed, more assets, walk-forward retraining and calibrated probabilities |
| Goal Simulator | User-owned create/read/update/delete workflow, validated scenarios, projected value, progress and gap | Optional connection to saved Seed Split amounts and richer scenario comparison |
| Grounded Plan Guide | Saved-value explanations for surplus, allocation, goals, and forecasts; missing-data handling and stock-pick refusal | Optional LLM phrasing layer with the same structured grounding boundary |
| Quality | 74 automated tests, migrations, reproducible demo command and no request-time training; classroom demo hosted on Render Free | Durable production storage, monitoring, broader evaluation and performance testing |

## Final ownership through December 8

### Parul: money and allocation

- Financial profile form, monthly Money Snapshot and validation (not a five-step wizard)
- Monthly Money Snapshot and health score
- Dashboard and Seed Split allocation rules
- User research notes and usability-test coordination
- Unit and form tests for money and allocation workflows

### Suriyavardhan: markets and grounded explanations

- Market data ingestion and cached/frozen dataset
- Cast Explorer, search/filtering, Stock Detail, and forecast JSON API
- Report Card metrics and automated evaluation support
- Deterministic Plan Guide using computed values supplied by the other apps (hosted LLM integration remains future work)
- Integration tests for market data, API failures, and copilot grounding

### Dhruv: predictive modeling and simulation

- Feature engineering, purged chronological holdout evaluation, and offline model training (walk-forward evaluation remains future work)
- Quantile forecasts, baselines, and saved inference interface
- Goal Simulator calculations; Time Machine historical simulation remains planned, not implemented
- Shared visual system based on the wireframes
- Model documentation, limitations, and deployment-cost analysis

## Integration contracts

- `money` owns the user's surplus, risk comfort, and saved allocation.
- `markets` owns assets, price history, stored forecasts, and market-facing APIs.
- `ai_feasibility` provides offline feature engineering and model training, while the management commands persist results using the `markets` Forecast model.
- The deterministic Plan Guide receives structured context from saved records and explains those values; it does not make independent investment predictions.
- No app imports another app's view or form. Cross-app behavior goes through models or service functions.

## Definition of done for every pull request

- Relevant migration included
- New behavior covered by at least one test
- `python manage.py check` passes
- `python manage.py test` passes
- No secrets, local database, large data, or model weights committed
- README or AI documentation updated when setup or behavior changes
- One teammate reviews before merge

