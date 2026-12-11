"""Manual local developer check for fresh daily bars + spot market snapshot."""
from django.core.management.base import BaseCommand, CommandError

from markets.current_research import run_private_research
from markets.research_quotes import ResearchFeedError


class Command(BaseCommand):
    help = "Internal research only: validate provider freshness and trend sample. Never print quotes or predictions."

    def add_arguments(self, parser):
        parser.add_argument("ticker", help="One of Seedcast's fixed curated symbols")

    def handle(self, *args, **options):
        try:
            result = run_private_research(options["ticker"])
        except ResearchFeedError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(
            f"Research connection verified for {result.ticker}. "
            f"Daily history through {result.daily_as_of.isoformat()} "
            f"({result.daily_freshness}); quote timestamp "
            f"{result.quote_as_of_utc.isoformat()} "
            f"({result.quote_freshness}); "
            f"completed historical trend samples: {result.study.sample_size}. "
            f"Conditional illustration available internally: "
            f"{'yes' if result.conditional_illustration is not None else 'no'}. "
            "No provider prices, inferred targets, or forecasts were displayed or saved."
        ))
