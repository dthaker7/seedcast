"""Regression coverage for editing monthly snapshots without cross-account access."""
from datetime import date
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from money.models import FinancialProfile, MonthlyBudget


class SnapshotEditTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user("snapshot-editor", password="test-secret-123")
        self.other = User.objects.create_user("snapshot-other", password="test-secret-123")
        self.profile = FinancialProfile.objects.create(user=self.user)
        other_profile = FinancialProfile.objects.create(user=self.other)
        self.budget = MonthlyBudget.objects.create(
            profile=self.profile, month=date(2026, 10, 1),
            income=Decimal("1000"), fixed_expenses=Decimal("400"),
            flexible_expenses=Decimal("200"), debt_payments=Decimal("100"),
        )
        self.other_budget = MonthlyBudget.objects.create(
            profile=other_profile, month=date(2026, 9, 1),
            income=Decimal("9999"), fixed_expenses=Decimal("0"),
            flexible_expenses=Decimal("0"), debt_payments=Decimal("0"),
        )
        self.url = reverse("money:budget_edit", args=[self.budget.pk])

    def payload(self, **extra):
        data = {
            "month": "2026-10-14", "income": "1100.00",
            "fixed_expenses": "400.00", "flexible_expenses": "200.00",
            "debt_payments": "100.00",
        }
        data.update(extra)
        return data

    def test_edit_requires_login_and_ownership(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, self.payload()).status_code, 404)
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.income, Decimal("1000"))

    def test_edit_shows_current_values_and_dashboard_action(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertContains(response, "Edit your monthly snapshot")
        self.assertContains(response, "1000")
        dashboard = self.client.get(reverse("money:dashboard"))
        self.assertContains(dashboard, self.url)
        self.assertNotContains(dashboard, reverse("money:budget_edit", args=[self.other_budget.pk]))

    def test_save_updates_existing_row_and_recomputes_surplus(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload(), follow=True)
        self.assertContains(response, "Money snapshot updated")
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.month, date(2026, 10, 1))
        self.assertEqual(self.budget.income, Decimal("1100.00"))
        self.assertEqual(self.budget.surplus, Decimal("400.00"))
        self.assertEqual(MonthlyBudget.objects.filter(profile=self.profile).count(), 1)

    def test_edit_cannot_duplicate_another_snapshot_month(self):
        MonthlyBudget.objects.create(
            profile=self.profile, month=date(2026, 11, 1),
            income=Decimal("200"), fixed_expenses=Decimal("50"),
            flexible_expenses=Decimal("10"), debt_payments=Decimal("0"),
        )
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload(month="2026-11-11"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("month", response.context["form"].errors)
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.month, date(2026, 10, 1))

    def test_invalid_values_do_not_mutate_snapshot(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.payload(income="-1"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("income", response.context["form"].errors)
        self.budget.refresh_from_db()
        self.assertEqual(self.budget.income, Decimal("1000"))
