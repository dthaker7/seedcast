# INFO 490 assignment compliance matrix

This file is the team's source of truth for requirements. A requirement is marked complete only when its evidence exists in the repository or deployed application.

Status values:

- **Complete:** implemented and supported by repository evidence.
- **In progress:** assigned and partially implemented.
- **Planned:** not implemented yet.

## First-draft milestone

| Requirement | Status | Owner | Evidence required |
| --- | --- | --- | --- |
| Updated one-page product scope | Complete | Parul | `docs/FIRST_DRAFT_SCOPE.md` |
| Functional Django project and at least one app | Complete | Shared | `config/`, `money/`, `manage.py` |
| At least two meaningful models | Complete | Parul | `FinancialProfile`, `MonthlyBudget` |
| At least one model relationship | Complete | Parul | User one-to-one profile; profile one-to-many budgets |
| Working views, templates, and URLs | Complete | Parul | Signup, profile, budget, and dashboard routes/templates |
| Functional form and validation | Complete | Parul | Profile and monthly-budget model forms |
| Database-backed visible workflow | Complete | Parul | Budget submission redirects to a dashboard result |
| Initial AI feature and technique identified | Complete | Dhruv | `README_AI.md` |
| AI input, output, and Django interaction documented | Complete | Dhruv | `README_AI.md` workflow section |
| Initial experiment or feasibility evidence | Complete | Dhruv | Frozen dataset, repeatable command, tests, actual metrics, and runtime in `README_AI.md` |
| Development status and roadmap | Complete | Shared | `ROADMAP.md` |
| Reproducible README | Complete | Shared | `README.md`, `.env.example`, `requirements.txt` |
| Instructor-accessible GitHub repository | Complete | Dhruv | Public `dthaker7/seedcast` repository |

## Part 1: Product scope and user experience

| Requirement | Status | Owner | Definition of done |
| --- | --- | --- | --- |
| Name, problem, target users, value, features | Complete | Parul | Scope document remains consistent with the product |
| At least three meaningful features | Complete | All | Money/Seed Split, Cast Explorer/model report card, and Goal Simulator work end to end |
| Clear navigation and consistent design | Complete for current app | Dhruv | Shared responsive layout and navigation across money, markets, and goals |
| Functional forms and user feedback | Complete for current app | All | Money and goal forms validate input; success, error, missing-data, and empty states are tested |
| Complete end-to-end workflow | Complete for current app | All | Signup to saved plan; cached data to saved forecast/UI/API; saved goal to projected result |
| Product differentiation | Complete | Parul | Money-first flow and uncertainty/report-card explanation in scope/README |

## Part 2: Django application development

| Requirement | Status | Owner | Definition of done |
| --- | --- | --- | --- |
| Meaningful models, relationships, migrations, CRUD | Complete for current app | All | Money, markets, and goal models include relationships and migrations; goal scenarios support full CRUD |
| Views, templates, inheritance, URLs | Complete for current app | All | Every implemented product area has named routes, inherited templates, and tested views |
| Forms, validation, processing, errors | Complete for current app | All | Profile, budget, and goal inputs are validated and tested |
| Authentication, protected routes, user isolation | Complete | Parul | `money/tests.py` `UserIsolationTests`: other users' snapshots hidden, posted profile ids ignored, profile edits scoped to the signed-in user, anonymous users redirected to login |
| Meaningful JSON/external API | Complete | Suriyavardhan | Asset and forecast JSON endpoints include unavailable/stale states and 404 handling |
| Data-oriented feature | Complete | Suriyavardhan | Search, filtering, cached price chart, detail view, and model report card |

## Part 3: AI integration

| Requirement | Status | Owner | Definition of done |
| --- | --- | --- | --- |
| Meaningful AI feature inside Django | Complete | Dhruv | Offline model command saves Forecast records consumed by the detail page and JSON API |
| Model-selection rationale | Complete | Dhruv | `README_AI.md` compares gradient boosting with neural and hosted-LLM alternatives |
| Full input-to-output workflow | Complete | Dhruv | Cached CSV/PriceBar to features, model, validation, database, UI and API |
| Integration depth | Complete | Dhruv and Suriyavardhan | AI uses cached market data and persists results through Django models |
| Reliability and graceful failure | Complete for current app | Dhruv | Missing, stale, insufficient, invalid and unavailable paths are explicit and tested |
| Grounded explanation behavior | Complete | Suriyavardhan | Deterministic Plan Guide uses saved structured context, cites values used, handles missing data, and refuses stock picks |

## Part 4: evaluation, testing, and improvement

| Requirement | Status | Owner | Definition of done |
| --- | --- | --- | --- |
| Relevant evaluation metrics | Complete | Dhruv | Final MAE, RMSE, directional accuracy, R-squared, and runtime recorded against a baseline; reproduced from `python -m ai_feasibility` on December 8, 2026 |
| Five realistic tests | Complete | Suriyavardhan | Six scenarios in `docs/EVALUATION_PLAN.md` with actual output, team-agreed quality scores, and measured local latency (December 8, 2026) |
| Two genuine failure cases | Complete | All | Duplicate-month snapshot crash (HTTP 500 to form error) and model worse than baseline on stale 2017 data; see `docs/FINAL_EVALUATION_EVIDENCE.md` |
| One measured improvement | Complete | All | Cast Explorer N+1 query fix: 25 to 5 queries and 18.5 ms to 6.3 ms median on `/markets/`; see `docs/FINAL_EVALUATION_EVIDENCE.md` |
| Automated application tests | Complete for current app | All | 74 money, markets, goals, guide, and AI tests pass locally; CI required before merge |

## Part 5: deployment and production readiness

| Requirement | Status | Owner | Definition of done |
| --- | --- | --- | --- |
| Working deployment | Complete | Dhruv | Deployed on Render Free on December 8, 2026 at https://seedcast-classroom-demo.onrender.com; signup, profile, monthly snapshot, dashboard Seed Split, goals, Plan Guide, Cast Explorer, AAPL forecast page and forecast API verified on the live site |
| Infrastructure requirements | Complete | Dhruv | `docs/PRODUCTION_READINESS.md` section 2 |
| Two-option cost comparison | Complete | Dhruv | `docs/PRODUCTION_READINESS.md` section 3: Render Free ($0) vs Render Starter ($7/month), with sources |
| 10,000-DAU scalability analysis | Complete | Dhruv | `docs/PRODUCTION_READINESS.md` section 4 |
| Security and reliability | Complete | All | `DJANGO_SECRET_KEY` required when `DJANGO_DEBUG=False`, secure cookies and HTTPS settings, CSRF, form validation, login protection, user-isolation tests; rate limiting and monitoring discussed in `docs/PRODUCTION_READINESS.md` section 5, not implemented |

## Part 6: documentation and reproducibility

| Requirement | Status | Owner | Definition of done |
| --- | --- | --- | --- |
| Code, migrations, AI code, requirements, gitignore, README | Complete for current app | All | Implementation, migrations, pinned dependencies and reproducible commands are present |
| Complete README setup instructions | Complete for prototype | Shared | A clean clone can install, migrate, test, and run |
| AI documentation | Complete | Dhruv | `README_AI.md` records model choice, preprocessing, Django workflow, actual results, limitations, and safety boundaries |
| Readable, separated, non-duplicated code | Complete | All | Separate `money`, `markets`, `goals`, and `guide` apps; GitHub Actions CI passes on `main` |
| No exposed credentials or model weights | Complete for current repository | All | `.gitignore`; secret review before every merge |

## Evidence rules

- Never mark a feature complete because a document says it is planned.
- Do not enter invented evaluation scores, model accuracy, latency, costs, or user-test results.
- Each completed functional requirement needs code plus a test, screenshot, command output, or deployed demonstration.
- Each teammate must contribute technical commits across Django models, views/services, tests, or AI/data integration.
- Keep `.env`, API keys, `db.sqlite3`, private user data, large datasets, and model weights out of Git.

