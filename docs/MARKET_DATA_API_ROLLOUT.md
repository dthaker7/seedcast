# Market data backfill and opt-in quote API

## Sequence

1. **Backfill** 10 approved US stocks and ETFs with verified, dated daily OHLCV history ending **December 10, 2026**, without ingesting any Dec 11 partial candles. Data importer uses daily close and volume only.
2. Verify corporate-action adjustment consistency. The frozen demo's adjusted closes cannot be mixed blindly with vendor raw closes; train separate models on consistent, properly adjusted series. This importer does NOT magically solve adjusted-price comparability.
3. Backtest each ETF or stock with a purged chronological test and walk-forward evaluation. **Do not treat the existing weak AAPL experiment as evidence of usable predictive skill.**
4. Train saved per-asset Gradient Boosting forecasts using `python manage.py train_forecast TICKER` after sufficient complete history exists.
5. **Live quotes**: connect a separately gated, cached, server-side Twelve Data quote endpoint. Do not mix intraday quotes with final daily candles or retrain on every page load. Quotes may be real-time or delayed depending on entitlement.
6. Only display fetched provider data to public visitors after written permission/licensing; the public Seedcast demo is not automatically licensed to redistribute data from a free personal/evaluation API.

## Credentials and entitlements

Store `TWELVEDATA_API_KEY` only in Render environment variables or an approved secret manager. Never in GitHub, frontend code, screenshots, chat, or URLs.

- `TWELVEDATA_API_ENABLED=true` allows server-side provider requests.
- `SEEDCAST_MARKET_PUBLIC_DISPLAY_LICENSED=true` must only be set after a valid public-display/redistribution agreement has been confirmed. Default false.
- No key is configured in the public Render service as of initial implementation. Historical data has not been imported yet; a code change alone cannot backfill it.
- API credit budgets and rate limits apply. Avoid per-user external requests, use a shared cache, and refresh no more frequently than appropriate for a quote display. One-process cache is not production-distributed caching.

## Commands

```bash
python manage.py backfill_market_history --symbols AAPL MSFT NVDA JNJ KO SPY VTI VXUS BND QQQ --dry-run
python manage.py backfill_market_history --symbols AAPL MSFT NVDA JNJ KO SPY VTI VXUS BND QQQ
python manage.py train_forecast SPY
```

Existing older frozen AAPL rows stay unchanged unless the operator explicitly passes `--replace-existing`, because the original historical series uses adjusted closes while the vendor may return unadjusted daily closes. If replacing those rows, first validate data conventions. Historical import always ends at Dec 10 2026, even when invoked later. Confirm row counts, coverage, provider source, gaps and volume before training.

## Data safety and limitations

- Validate data provider identifiers, numeric values, and date boundaries before persisting.
- Never claim current forecasts based only on data ending in 2017.
- A 21-session expected-return model is not a guaranteed outcome or stock recommendation.
- Live quotes and daily forecast training are independent: quote update every 15 min at most while markets are open; daily EOD import and retraining after source settles and only with suitable validation.
- A public site may embed vendor-provided TradingView widgets under their own terms as a separately managed approach, but that does not grant backend data rights.

Provider documents:
- https://support.twelvedata.com/en/articles/5214728-getting-historical-data
- https://twelvedata.com/docs/
- https://support.twelvedata.com/en/articles/12682324-end-of-day-eod-pricing-market-data
- https://support.twelvedata.com/en/articles/5332349-commercial-and-personal-usage
