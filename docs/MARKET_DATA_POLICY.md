# Investment Explorer: free charting, research feed, and licensing boundaries

## Public-facing market charting — TradingView hosted widget

- Asset detail pages embed TradingView's officially published **free Advanced Chart widget**, limited to the 10 curated stocks/ETFs. The script and market data are hosted and delivered directly by TradingView.
- TradingView branding/link are always shown. Neither the script, content, nor quote values are copied, scraped, stored, proxied, or used in model training by Seedcast.
- The chart may show **real-time, delayed, or end-of-day** prices depending on the instrument/exchange and provider entitlement. Visitors must check TradingView's market status and chart time.
- An externally hosted chart is not the same thing as Seedcast having a freely licensed real-time quotation API. In particular, the cached AAPL bars/forecast remain **historical classroom research**, not current-market predictions.
- Curated ticker-to-exchange mapping lives in `markets/views.py`. New symbols must be reviewed and explicitly added rather than trusting a user-supplied string.
- Widgets need browser network access to `s3.tradingview.com` and TradingView services; if blocked by privacy/ad filters, the embedded chart may be unavailable. Provider-hosted UI is not guaranteed to load in every environment.
- Free widgets and attribution requirements: https://www.tradingview.com/widget-docs/widgets/charts/advanced-chart/ and https://www.tradingview.com/widget-docs/faq/general/

## Internal-only API research — Twelve Data (disabled by default)

Twelve Data Basic lists access to US equity/ETF real-time data at **8 API credits/minute, 800/day**. Importantly Basic is **internal non-display** and the terms forbid commercial use of Free Tier data and external redistribution/display without express permission. This adapter must NOT be exposed through the Seedcast public website or returned to visitors, even if they are logged in.

- `markets/research_quotes.py` contains an allowlisted symbol-only adapter for the official `https://api.twelvedata.com/quote` endpoint.
- No keys in source. Not called from public Django views. No prices added to `PriceBar` or used in the ML forecasting engine.
- It validates data status, ticker match, finite positive prices and an exchange timestamp.
- `python manage.py check_research_feed AAPL` is an internal command that checks API connectivity but displays **only timestamp/quote age**, never market prices. Avoid sharing derived data.
- Disabled unless ALL variables are provided through a local secure development environment:

  `TWELVEDATA_RESEARCH_ENABLED=true`
  `TWELVEDATA_RESEARCH_ONLY=true`
  `TWELVEDATA_API_KEY=<private free-tier key>`

- On absence, the integration fails closed. Do not add these environment variables to the public Render classroom service. Do not upload secrets to GitHub or chat.
- API quota is limited and subject to change; manual calls only. There are no refresh loops, scheduled polling, or streaming requests.
- Validate your subscription and exchange rights independently before using API data beyond internal research.

Official plan and legal terms:
- https://twelvedata.com/pricing
- https://twelvedata.com/terms

## What still needs a contract / provider

Commercial / external display of independently retrieved stock and ETF prices, price feeds for our own models, price comparison tables, or storing and sharing quote-derived indicators requires appropriate rights. Neither Twelve Data's free Basic tier nor Finnhub personal plan grants those rights automatically.

To build an investor-ready, public product, choose a provider and confirm licenses for quote retrieval, derived analytics, storage, public display, regional markets and redistribution. Do not call any stale or simulated prices live. A qualified adviser should review any personalized security-recommendation feature before launch.

**Architecture:** Provider-hosted live/delayed charts are for **visual browsing only**; local cached research models are for **explicitly dated historical exercises only**; internal provider APIs are for **private development only**.
