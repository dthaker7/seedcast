"""Validate private quote connectivity without displaying licensed market prices."""
from django.core.management.base import BaseCommand, CommandError

from markets.research_quotes import ResearchFeedError, fetch_research_quote


class Command(BaseCommand):
    help = "Internal research-only Twelve Data feed check. No quote values are displayed or saved."

    def add_arguments(self, parser):
        parser.add_argument("ticker", help="One of Seedcast's curated tickers")

    def handle(self, *args, **options):
        try:
            quote = fetch_research_quote(options["ticker"])
        except ResearchFeedError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(
            self.style.SUCCESS(
                f"Research feed verified for {quote.symbol}. "
                f"Provider timestamp (UTC): {quote.as_of_utc.isoformat()}. "
                f"Age: {quote.age_seconds()} seconds. "
                "No quote or historical forecast was stored."
            )
        )
