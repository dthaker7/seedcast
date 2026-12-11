# Paper Portfolio Lab — Investment Explorer (educational sandbox)

Entry point: `/markets/paper-portfolio/` on Seedcast. Accessible without login; no transactions, database writes, or real trades.

## What is supported
- Choose **two or three distinct, active ETFs** from Seedcast's curated universe.
- Enter a hypothetical principal (positive, up to USD 1 billion), per-fund allocation weights summing to exactly 100%, and **user-created** one-year return assumptions (-100% to +100%).
- Compute weighted one-year return, hypothetical ending balance, gain/loss, each fund's initial and end value, and a same-percentage additional loss applied after the user-entered return.
- Show simple weight-concentration index (sum of squared percentage allocations). This is not volatility, historical risk, correlation, beta, Value at Risk, or proof of diversification.
- Display accessible weight bars and transparent assumptions. No fees, dividend reinvestment, inflation, taxes, rebalancing, or contributions.
- The form validates duplicate symbols, inactive/unlisted assets, percentages, finite Decimal inputs, and out-of-range investment amounts.

## Critical product limitations
- **The user must provide every return and shock.** Defaults in the form are illustrative starting numbers and must never be presented as forecasts, historical returns, market consensus, or recommended allocations.
- The provider-hosted TradingView charts are visually separate from the paper simulator. It never scrapes them, fetches data from them, or computes indicators from those charts.
- No live-data API is used by this simulator. The optional Twelve Data adapter remains internal-only and disabled by default.
- Different ETFs may overlap heavily. Holding more funds or a lower weight-concentration index does not establish a lower-risk or adequately diversified portfolio.
- One-year simple-return arithmetic does not represent realistic paths, taxes, distributions, fees, liquidity, timing, or asset correlations.
- The simulator neither provides investment advice nor determines which ETF or combination a person should purchase.

## Next responsible enhancements
1. Add user-input scenario presets explicitly labeled *hypothetical* (e.g. mild, flat, severe), without claiming calibrated probabilities.
2. Add optional manually entered expense ratios and fee drag, while identifying sources, effective dates and cost assumptions.
3. Add persistence only once user-controlled deletion, disclosure, rate limiting and durable database storage are ready.
4. To use actual current or historical market figures in native calculations for public visitors, confirm the provider's display, derived-data, storage and redistribution license first.

The free third-party TradingView chart remains the public market-viewing surface; the simulation is independent educational math.
