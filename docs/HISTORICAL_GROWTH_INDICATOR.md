# Historical Trend Growth Estimate — formula and limitations

This is a new **historical conditional growth estimate** shown on the `/markets/<ticker>/` asset detail page, separate from TradingView charts, frozen historical ML predictions and the paper-portfolio simulator.

## Original TradingView inspiration

Earlier "India Swing – Trend Pullback Candidate" Pine strategy used EMA20/50/200 trend concepts, RSI14, Supertrend, ATR14 stops, daily pivot/reclaim, relative strength and volume filters. This Seedcast feature is **NOT** that original full strategy and does not reproduce its backtesting results. `PriceBar` currently has **close, volume, date** but no adjusted OHLC values. Accurate Supertrend, ATR stop and pivot calculations and trade fills require richer OHLC market data and explicit historical timing; claiming an exact Pine strategy reproduction would be misleading.

## Exact formula implemented

For each cached historical close series in ascending date order, at least **220** records:

- EMA20, EMA50, EMA200 (exponential moving average alpha = 2/(N+1), initialized to the first close).
- Wilder RSI14 from the prior 14 close changes, smoothed thereafter.
- 20-session momentum (%) = 100 × (today close / close 20 observations ago − 1).
- A bullish *trend filter* is met if last historical close > EMA50, EMA20 > EMA50 > EMA200, momentum20 > 0, and RSI14 in [45,75].
- Study fully completed 21-trading-session forward returns only at *historical* timestamps where this filter held, then advance the historical signal cursor at least 21 records to avoid overlapping signal outcome windows. Remaining signals cannot use the future.
- The **historical observed outcome** after one filter match is 100 × (close at signal+21 / close at signal − 1).
- When the *latest cached* bar passes the same filter AND at least three completed nonoverlapping historical matches exist, the displayed **conditional historical estimate** is the median of those matched returns, with empirical 10th/90th percentiles; a sample-price illustration is the **latest saved historical close** times (1 + median/100).
- Do not show a percentage estimate if the last saved bar fails the trend filter or the history has too few completed matches.
- Display full source dates, lookback, number of matches and explicit no-guarantee disclaimer.

## Integrity / limitations

- **NOT live**: the last cached bar may be from 2017. TradingView's external browser-hosted widget does not supply prices to this estimator, and using its displayed chart prices via scraping is prohibited.
- **NOT an independently validated statistical model or out-of-sample predictive backtest**: retrospective distribution conditions on a historical signal, with no fee, slippage, trade execution, risk adjustment or calibrated probability. Only 3 matches minimum is enough to show a calculation but NOT enough to claim reliable predictive power.
- **NOT the original TradingView Pine Script**: missing OHLC, relative-strength benchmark and volume/pivot logic; original Pine script must be supplied/reviewed and suitable licensed data obtained for faithful replication.
- Historical sample dates are the only meaning of the estimate. The user must never interpret a projected historical-price illustration as a quote for today.
- Fixed parameters could overfit a dataset and can yield wrong outcomes, including substantial losses.
- Source code: `markets/growth_indicator.py`; tests: `markets/test_growth_indicator.py`.

**REQUIRED DISCLAIMER:** We do not guarantee any growth, profit, return, accuracy, or investment result. Estimates are calculated from a transparent formula applied to historical prices and are not promises or reliable forecasts of future performance. Past returns are not indicative of future results; loss of principal is possible.

## Before claiming forward predictive accuracy

Obtain properly licensed, current **OHLCV** daily history including applicable exchange permissions. Validate signal interpretation against the user's actual Pine script; apply rolling walk-forward tests with a strict forward horizon and transaction costs; compare against a buy-and-hold/zero-return baseline; report sample size, MAE, directional accuracy, drawdown, fees and out-of-sample date windows. Current feature is explicitly an educational study, not a trading algorithm.
