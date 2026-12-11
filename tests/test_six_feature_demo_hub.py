"""Presentation-critical navigation smoke checks for the six-capability hub."""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from money.models import FinancialProfile, MonthlyBudget


class SixFeatureDemoHubTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="demo-hub-test", password="a-private-test-only-password"
        )
        self.client.force_login(self.user)

    def test_empty_account_has_six_usable_feature_links(self):
        response = self.client.get(reverse("money:dashboard"))
        self.assertEqual(response.status_code, 200)
        for label in (
            "Smart Transaction Tracking", "AI Financial Coach",
            "Adaptive Seed Split", "Financial Time Machine",
            "ETF &amp; Investment Explorer", "Personalized Financial Education",
        ):
            self.assertContains(response, label, html=False)
        self.assertContains(
            response, reverse("money:budget_create")
        )
        self.assertContains(response, "Add snapshot to calculate Seed Split")
        self.assertNotContains(response, 'href="#seed-split-heading"')

    def test_existing_snapshot_links_to_computed_seed_split(self):
        profile = FinancialProfile.objects.create(
            user=self.user, emergency_fund_months=2
        )
        MonthlyBudget.objects.create(
            profile=profile, month=date(2026, 11, 1),
            income=Decimal("2500"), fixed_expenses=Decimal("1000"),
            flexible_expenses=Decimal("500"), debt_payments=Decimal("100"),
        )
        response = self.client.get(reverse("money:dashboard"))
        self.assertContains(response, 'href="#seed-split-heading"')
        self.assertContains(response, 'id="seed-split-heading"')
        self.assertContains(response, "$900.00")

    def test_six_feature_destinations_render_for_signed_in_user(self):
        for name in (
            "planning:transactions", "guide:home",
            "planning:scenarios", "markets:explorer",
        ):
            with self.subTest(feature=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
