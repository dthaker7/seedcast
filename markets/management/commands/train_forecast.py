"""Train the forecasting pipeline from cached PriceBar records."""

from datetime import date
from decimal import Decimal

import pandas as pd
from django.core.management.base import BaseCommand, CommandError

from ai_feasibility.experiment import predict_latest_from_market_data
from markets.models import Forecast, MarketAsset


class Command(BaseCommand):
    help = "Train from one asset's cached prices and save its latest forecast."

    def add_arguments(self, parser):
        parser.add_argument("ticker")

    def handle(self, *args, ticker, **options):
        ticker = ticker.strip().upper()
        try:
            asset = MarketAsset.objects.get(ticker=ticker, is_active=True)
        except MarketAsset.DoesNotExist as error:
            raise CommandError(f"Unknown active ticker: {ticker}") from error

        rows = list(
            asset.prices.exclude(volume__isnull=True)
            .order_by("date")
            .values("date", "close", "volume", "source")
        )
        if len(rows) < 171:
            raise CommandError(
                f"{ticker} has {len(rows)} complete price rows; at least 171 are required."
            )
        frame = pd.DataFrame(
            {
                "Date": pd.to_datetime([row["date"] for row in rows]),
                "adjusted_close": [float(row["close"]) for row in rows],
                "volume": [int(row["volume"]) for row in rows],
            }
        )
        prediction = predict_latest_from_market_data(frame)
        model_version = f"{prediction.model_version}-{ticker.lower()}"
        forecast, created = Forecast.objects.update_or_create(
            asset=asset,
            as_of_date=date.fromisoformat(prediction.as_of_date),
            horizon_trading_days=prediction.horizon_trading_days,
            model_version=model_version,
            defaults={
                "expected_return": Decimal(str(prediction.expected_return)),
                "p10_return": Decimal(str(prediction.p10_return)),
                "p90_return": Decimal(str(prediction.p90_return)),
                "probability_positive": Decimal(str(prediction.probability_positive)),
                "data_source": rows[-1].get("source", "cached-price-bars") or "cached-price-bars",
            },
        )
        verb = "created" if created else "updated"
        self.stdout.write(
            self.style.SUCCESS(
                f"Forecast {verb} for {ticker} as of {forecast.as_of_date}: "
                f"{prediction.expected_return:.2%} expected return."
            )
        )
