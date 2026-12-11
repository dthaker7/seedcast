import json

from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from .models import Forecast, MarketAsset, PriceBar
from .growth_indicator import analyze_growth_history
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


def paper_portfolio(request):
    """Paper-only, no transactions, no quotes, no user data persistence."""
    form = PaperPortfolioForm(request.POST or None)
    result = None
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
        try:
            result = simulate_portfolio(
                data["principal"], allocations, returns,
                data.get("shock_pct") if data.get("shock_pct") is not None else 0,
            )
        except ValueError as exc:
            form.add_error(None, str(exc))
    return render(request, "markets/paper_portfolio.html", {
        "form": form, "result": result, "disclaimer": DISCLAIMER,
    })
