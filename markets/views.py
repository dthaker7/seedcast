import json
import os

from django.core.cache import cache
from decimal import Decimal
from django.utils import timezone

from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from .models import Forecast, MarketAsset, PriceBar
from .growth_indicator import analyze_growth_history
from .market_data_provider import fetch_quote, MarketDataError, ALLOWED_SYMBOLS
from .portfolio import simulate_portfolio
from .portfolio_forms import PaperPortfolioForm

DISCLAIMER = "Educational paper-money simulation only. Not investment advice."

# Only verified curated ticker/exchange combinations may be embedded.
TRADINGVIEW_SYMBOLS = {
    "AAPL": "NASDAQ:AAPL", "MSFT": "NASDAQ:MSFT", "NVDA": "NASDAQ:NVDA",
    "JNJ": "NYSE:JNJ", "KO": "NYSE:KO", "SPY": "AMEX:SPY",
    "VTI": "AMEX:VTI", "VXUS": "NASDAQ:VXUS", "BND": "NASDAQ:BND",
    "QQQ": "NASDAQ:QQQ",
}


def _filtered_assets(request):
    assets = MarketAsset.objects.filter(is_active=True).prefetch_related("forecasts", "prices")
    query = request.GET.get("q", "").strip()
    asset_type = request.GET.get("type", "").strip()
    if query:
        assets = assets.filter(Q(ticker__icontains=query) | Q(name__icontains=query))
    if asset_type in MarketAsset.AssetType.values:
        assets = assets.filter(asset_type=asset_type)
    else:
        asset_type = ""
    return assets, query, asset_type


@require_GET
def explorer(request):
    """Cast Explorer: browse curated assets and their latest saved forecast."""
    assets, query, asset_type = _filtered_assets(request)
    return render(
        request,
        "markets/explorer.html",
        {
            "assets": assets,
            "query": query,
            "asset_type": asset_type,
            "asset_types": MarketAsset.AssetType.choices,
            "disclaimer": DISCLAIMER,
            "price_count": PriceBar.objects.count(),
            "forecast_count": Forecast.objects.filter(expected_return__isnull=False).count(),
        },
    )


def _price_chart(prices):
    chronological = list(reversed(list(prices)))
    if len(chronological) < 2:
        return None
    values = [float(bar.close) for bar in chronological]
    low, high = min(values), max(values)
    spread = high - low or 1
    points = []
    for index, value in enumerate(values):
        x = index / (len(values) - 1) * 100
        y = 92 - (value - low) / spread * 84
        points.append(f"{x:.2f},{y:.2f}")
    return {
        "points": " ".join(points),
        "low": low,
        "high": high,
        "start": chronological[0].date,
        "end": chronological[-1].date,
    }


def _evaluation_result():
    path = settings.BASE_DIR / "artifacts" / "ai_feasibility_results.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@require_GET
def asset_detail(request, ticker):
    asset = get_object_or_404(MarketAsset, ticker=ticker.upper(), is_active=True)
    prices = list(asset.prices.all()[:90])
    growth_history = list(asset.prices.order_by("date").values("date", "close")[:5000])
    growth_study = analyze_growth_history(growth_history)
    return render(
        request,
        "markets/asset_detail.html",
        {
            "asset": asset,
            "forecast": asset.latest_forecast,
            "growth_study": growth_study,
            "prices": prices[:30],
            "price_chart": _price_chart(prices),
            "evaluation": _evaluation_result() if asset.ticker == "AAPL" else None,
            "tradingview_symbol": TRADINGVIEW_SYMBOLS.get(asset.ticker),
            "disclaimer": DISCLAIMER,
        },
    )


@require_GET
def api_assets(request):
    """JSON list of curated assets (respects the same ?q= and ?type= filters)."""
    assets, _, _ = _filtered_assets(request)
    results = []
    for asset in assets:
        forecast = asset.latest_forecast
        price = asset.latest_price
        results.append(
            {
                "ticker": asset.ticker,
                "name": asset.name,
                "asset_type": asset.asset_type,
                "sector": asset.sector,
                "latest_close": None if price is None else float(price.close),
                "latest_close_date": None if price is None else price.date.isoformat(),
                "has_forecast": bool(forecast and forecast.is_computed),
            }
        )
    return JsonResponse({"count": len(results), "results": results, "disclaimer": DISCLAIMER})


@require_GET
def api_forecast(request, ticker):
    """Latest saved forecast for one ticker, in the TEAM_SETUP.md contract shape.

    - Unknown ticker -> 404 with an error message.
    - Known ticker without a saved forecast -> 200 with every prediction field
      null and status "unavailable" (never a zero or invented number).
    """
    asset = MarketAsset.objects.filter(ticker=ticker.upper(), is_active=True).first()
    if asset is None:
        return JsonResponse({"error": f"Unknown ticker '{ticker.upper()}'."}, status=404)

    forecast = asset.latest_forecast
    if forecast is None:
        payload = {
            "ticker": asset.ticker,
            "as_of_date": None,
            "horizon_trading_days": None,
            "expected_return": None,
            "p10_return": None,
            "p90_return": None,
            "probability_positive": None,
            "model_version": None,
            "data_source": None,
            "status": "unavailable",
            "is_stale": None,
        }
    else:
        payload = forecast.to_contract_dict()
        stale = forecast.is_stale()
        payload["is_stale"] = stale
        if not forecast.is_computed:
            payload["status"] = "unavailable"
        else:
            payload["status"] = "stale" if stale else "ok"
    payload["units"] = "Returns are decimals: 0.01 means 1%."
    payload["disclaimer"] = DISCLAIMER
    return JsonResponse(payload)


@require_GET
def api_live_quote(request, ticker):
    """Licensed-only provider quote, cached for fifteen minutes.

    This endpoint never leaks a provider key and does not create daily PriceBar
    rows from incomplete intraday quotes.
    """
    symbol = ticker.strip().upper()
    if symbol not in ALLOWED_SYMBOLS or not MarketAsset.objects.filter(
        ticker=symbol, is_active=True
    ).exists():
        return JsonResponse({"error": "Unknown approved symbol."}, status=404)
    if (os.getenv("TWELVEDATA_API_ENABLED", "").lower() != "true"
            or os.getenv("SEEDCAST_MARKET_PUBLIC_DISPLAY_LICENSED", "").lower() != "true"):
        return JsonResponse({"status": "disabled",
                             "message": "Licensed live market quotes are not enabled."},
                            status=503)
    key = "seedcast:provider:quote:v1:" + symbol
    quote = cache.get(key)
    if quote is None:
        try:
            quote = fetch_quote(symbol)
        except MarketDataError:
            return JsonResponse({"status": "unavailable",
                                 "message": "Market quote is unavailable."}, status=503)
        cache.set(key, quote, 900)
    response = JsonResponse(quote)
    response["Cache-Control"] = "private, max-age=60"
    return response


def paper_portfolio(request):
    """Paper-only, no transactions, no quotes, no user data persistence."""
    form = PaperPortfolioForm(request.POST or None)
    result = None
    model_outlook = None
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        allocations = {
            data["first"]: data["first_weight"],
            data["second"]: data["second_weight"],
        }
        returns = {
            data["first"]: data["first_return"],
            data["second"]: data["second_return"],
        }
        if data.get("third"):
            allocations[data["third"]] = data["third_weight"]
            returns[data["third"]] = data["third_return"]
        model_outlook = build_portfolio_model_outlook(
            data["principal"], allocations
        )
        try:
            result = simulate_portfolio(
                data["principal"], allocations, returns,
                data.get("shock_pct") if data.get("shock_pct") is not None else 0,
            )
        except ValueError as exc:
            form.add_error(None, str(exc))
    return render(request, "markets/paper_portfolio.html", {
        "form": form, "result": result, "model_outlook": model_outlook, "disclaimer": DISCLAIMER,
    })


def build_portfolio_model_outlook(principal, allocations):
    """Show a 21-session historical-data ML estimate only when ALL fund forecasts
    are computed, fresh, comparable and accompanied by actual saved market data.

    Never convert a 21-session forecast into a yearly forecast. Never silently
    substitute user-entered return assumptions for a model's output.
    """
    tickers = list(allocations)
    assets = {a.ticker: a for a in MarketAsset.objects.filter(
        ticker__in=tickers, is_active=True, asset_type=MarketAsset.AssetType.ETF
    )}
    if len(assets) != len(tickers):
        return {"available": False, "reason": "One or more selected ETFs are unavailable."}
    rows = []
    for ticker in tickers:
        asset = assets[ticker]
        forecast = asset.latest_forecast
        price = asset.latest_price
        if not forecast or not forecast.is_computed or forecast.is_stale() or not price:
            return {"available": False,
                    "reason": "Fresh, historical-data model forecasts are not available for all selected ETFs."}
        if price.date != forecast.as_of_date:
            return {"available": False,
                    "reason": "A model forecast does not match its saved market price date."}
        if forecast.horizon_trading_days != 21 or forecast.p10_return is None or forecast.p90_return is None:
            return {"available": False,
                    "reason": "Comparable 21-trading-day model ranges are missing."}
        rows.append((ticker, forecast, Decimal(allocations[ticker]) / Decimal("100")))
    # All forecasts must share an observation date; otherwise aggregation is misleading.
    dates = {f.as_of_date for _, f, _ in rows}
    if len(dates) != 1:
        return {"available": False, "reason": "Selected fund forecasts have different as-of dates."}
    expected = sum((weight * f.expected_return for _, f, weight in rows), Decimal("0"))
    principal = Decimal(principal)
    return {
        "available": True,
        "as_of_date": rows[0][1].as_of_date,
        "horizon": 21,
        "model_return_pct": (expected * 100).quantize(Decimal("0.01")),
        "estimated_value": (principal * (1 + expected)).quantize(Decimal("0.01")),
        "individual": [
            {
                "ticker": ticker,
                "as_of_date": f.as_of_date,
                "expected_return_pct": (f.expected_return * 100).quantize(Decimal("0.01")),
                "p10_return_pct": (f.p10_return * 100).quantize(Decimal("0.01")),
                "p90_return_pct": (f.p90_return * 100).quantize(Decimal("0.01")),
                "source": f.data_source,
                "model_version": f.model_version,
            } for ticker, f, _ in rows
        ],
    }
