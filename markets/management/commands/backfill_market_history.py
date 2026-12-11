"""Import dated daily bars only through December 10, 2026.

Never silently rewrite older local frozen AAPL rows: incoming rows replace
overlapping old demo dates only after explicit --replace-existing authorization.
"""
from datetime import date
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from markets.models import MarketAsset, PriceBar
from markets.market_data_provider import ALLOWED_SYMBOLS, MarketDataError, fetch_daily_history

START = date(2016, 12, 9)
END = date(2026, 12, 10)


class Command(BaseCommand):
    help = "Backfill licensed daily market bars through Dec 10, 2026 (no quotes)."

    def add_arguments(self, parser):
        parser.add_argument("--symbols", nargs="+", default=sorted(ALLOWED_SYMBOLS))
        parser.add_argument("--replace-existing", action="store_true")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, symbols, replace_existing, dry_run, **kwargs):
        normalized = [s.upper().strip() for s in symbols]
        if not normalized or len(normalized) != len(set(normalized)):
            raise CommandError("Provide unique symbols.")
        if set(normalized) - ALLOWED_SYMBOLS:
            raise CommandError("Unapproved market symbol.")
        for symbol in normalized:
            try:
                asset = MarketAsset.objects.get(ticker=symbol, is_active=True)
                bars = fetch_daily_history(symbol, start_date=START, end_date=END)
            except MarketAsset.DoesNotExist as exc:
                raise CommandError(f"Asset not configured: {symbol}") from exc
            except MarketDataError as exc:
                raise CommandError(f"Data import failed for {symbol}: {exc}") from exc

            if not bars or bars[-1][0] != END:
                raise CommandError(f"{symbol}: source history does not contain a December 10, 2026 closing bar.")
            current = set(PriceBar.objects.filter(
                asset=asset, date__in=[bar[0] for bar in bars]
            ).values_list("date", flat=True))
            new_bars = [bar for bar in bars if bar[0] not in current]
            self.stdout.write(f"{symbol}: {len(bars)} verified bars, "
                              f"{len(new_bars)} new, {len(current)} overlapping")
            if dry_run:
                continue
            with transaction.atomic():
                PriceBar.objects.bulk_create([
                    PriceBar(asset=asset, date=day, close=close, volume=volume,
                             source="twelvedata-eod")
                    for day, close, volume in new_bars
                ], batch_size=500)
                if replace_existing:
                    for day, close, volume in bars:
                        if day in current:
                            PriceBar.objects.filter(asset=asset, date=day).update(
                                close=close, volume=volume, source="twelvedata-eod"
                            )
        self.stdout.write(self.style.SUCCESS(
            "Historical backfill complete. Train a fresh forecast separately; "
            "review adjustment method and licensing first."
        ))
