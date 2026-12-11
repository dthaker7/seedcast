# Seedcast 2.0 delivery map — verified scope

The app remains an educational prototype. A component being included in source code is not proof of production fitness, licensed market data, or paid-provider connectivity.

## What runs without credentials

- CSV transaction import with size/row checks, signed amounts, safe per-user storage, duplicate skipping by (date, description, amount), category edits, month-wise cash flow, and recurring-description clues. Same-day legitimate repeated purchases can be treated as duplicates; this heuristic is a limitation.
- Goal Simulator and Financial Time Machine: user-entered assumptions, available monthly surplus, debt APR illustration, spending shock, hypothetical inflation-adjusted future values. The projections do not forecast financial markets.
- Adaptive education: explain cash-buffer, borrowing-cost, and scenario trade-offs from the user's saved records. It does not optimize for individual securities.
- Curated educational ETF comparison: name, broad category and description; *no live prices, fund fees, rankings or security recommendations*.
- Plan Guide: repeatable deterministic grounded responses, *not* a generative AI model. The separate historical gradient-boosting market prediction experiment remains limited to 2017 sample data.

## Tasks requiring the project owner's help

1. **Plaid Sandbox registration**: create an account, enable US Transactions Sandbox, and store PLAID_CLIENT_ID + PLAID_SECRET securely outside GitHub; confirm whether product will ultimately support US-only or other geographies. Sandbox must never request genuine bank passwords. Real bank connection requires provider approval and production controls.
2. **LLM choice and API access**: select an AI provider/model, agree on a spending cap and privacy/data-retention policy, and securely provision the API key. A model connection must be disabled until explicitly configured. Do not forward raw bank transactions by default. Privacy and safety testing is required before real use.
3. **Live ETF and stock data**: select and secure a licensed provider with appropriate caching and redistribution rights, and decide whether delayed quotations are sufficient. No paid data source should be activated without explicit approval.
4. **Real financial-data storage and access**: select/approve durable PostgreSQL, encryption/key management, recovery processes, privacy notice, account/data deletion, and test real-user consent. The current free demo's ephemeral SQLite is **not** approved for real statements or connected accounts.
5. **Regulatory/launch scope**: agree on target country and the boundary between financial education and individualized securities advice. Seek qualified legal/compliance review before allowing personalized security recommendations or portfolio allocation.
6. **Render release**: the existing live classroom deployment is owned by a teammate and intentionally unchanged. Coordinate a manual release after confirming that temporary user data may be reset. Do not upgrade paid plans.

## Testing and release gates

- GitHub Actions: Django checks, migrations, static assets, full tests.
- CSV: reject invalid inputs, isolate accounts, prevent accidental duplicate imports, permit corrections.
- Simulations: validate allocated surplus, negative values, interest assumptions and inflation math.
- Coach: refuse security picks, do not invent input records, clearly label sample/historical results.
- Security: threat model provider tokens, secret rotation, CSRF, authorization, user deletion, and financial privacy.
- Deployment: render health checks, migrations, automated/smoke tests and demo-account-only use.

Do not describe all six Seedcast 2.0 features as investor-ready. They are being implemented in incremental, independently testable stages.

## Added self-service planning improvements (December 10, 2026)

- Adaptive Seed Split now compares three educational allocations (current rules, liquidity buffer, debt-cost scenario), chosen based on saved emergency-fund months and optional debt APR; no investments are ranked, and all calculated buckets sum to the exact positive monthly surplus.
- Financial Time Machine includes intermediate monthly savings checkpoints and a plain-language table comparing the base and expanded contribution scenarios. All returns remain user assumptions, not AI predictions.
- Automated invariants cover exact surplus conservation, absence of debt allocations when debt is absent, and timeline start/end consistency.

## Financial Coach conversation preview

The existing `/guide/` Plan Guide now supports an eight-turn conversation stored in the user's Django session. The history is keyed to the authenticated user, limited to short questions and grounded response details, and can be removed via a POST-only clear action. Vague follow-ups such as "Why?" are resolved to the most recent supported topic; unknown requests receive a scope-limited response. Investment-pick requests are never transformed into an innocuous past question. Each response retains its source records or rules.

**Transparency:** this is a deterministic, rule-driven educational conversation experience. It is **not a generative AI Financial Coach**, does not provide live market forecasts or personalized stock picks, and does not send user data to an external model. Generative AI remains a separate gated integration requiring provider choice, user-approved API spend, privacy design, output evaluation and prompt-injection testing.

Automated tests cover history length, follow-up routing, user isolation, explicit clear action, unsupported questions, HTML escaping and investment-pick refusals.
