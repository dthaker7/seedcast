import csv
from datetime import date
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import SandboxBankConnection, SyncedTransaction, Transaction


class PrivacyAndExportTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("privacy-user", password="strong-test-password")
        self.other = get_user_model().objects.create_user("privacy-other", password="strong-test-password")
        self.client.force_login(self.user)
        self.row = Transaction.objects.create(user=self.user, date=date(2026, 10, 2),
                                               description="=HYPERLINK(\"https://example.test\")",
                                               amount=Decimal("-12.34"), category="Other")
        self.other_row = Transaction.objects.create(user=self.other, date=date(2026, 10, 2),
                                                     description="Private other-user merchant",
                                                     amount=Decimal("-2.00"))

    def test_export_is_scoped_and_csv_formulas_escaped(self):
        response = self.client.get(reverse("planning:export_transactions"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        text = response.content.decode("utf-8")
        self.assertNotIn("Private other-user merchant", text)
        records = list(csv.DictReader(StringIO(text)))
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0]["description"].startswith("'="))
        self.assertEqual(records[0]["amount"], "-12.34")

    def test_export_anonymous_denied(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("planning:export_transactions")).status_code, 302)

    def test_clear_requires_post_and_maintains_other_users(self):
        url = reverse("planning:clear_csv_transactions")
        self.assertEqual(self.client.get(url).status_code, 405)
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Transaction.objects.filter(pk=self.row.pk).exists())
        self.assertTrue(Transaction.objects.filter(pk=self.other_row.pk).exists())

    def test_clear_preserves_linked_sandbox_records(self):
        bank = SandboxBankConnection.objects.create(
            user=self.user, item_id="fake-sandbox-item",
            encrypted_access_token="encrypted-placeholder-not-used"
        )
        synced = Transaction.objects.create(user=self.user, date=date(2026, 10, 3),
                                            description="Synthetic Plaid", amount=Decimal("-3.45"))
        mapping = SyncedTransaction.objects.create(connection=bank, transaction=synced,
                                                   provider_id="fake-transaction-1")
        self.client.post(reverse("planning:clear_csv_transactions"))
        self.assertFalse(Transaction.objects.filter(pk=self.row.pk).exists())
        self.assertTrue(Transaction.objects.filter(pk=synced.pk).exists())
        self.assertTrue(SyncedTransaction.objects.filter(pk=mapping.pk).exists())

    def test_visual_percentages_are_grounded_in_user_transactions(self):
        from .services import transaction_summary
        rows = [
            Transaction(user=self.user, date=date(2026, 10, 1), description="Food",
                        amount=Decimal("-25.00"), category="Groceries"),
            Transaction(user=self.user, date=date(2026, 10, 2), description="Coffee",
                        amount=Decimal("-75.00"), category="Dining"),
        ]
        summary = transaction_summary(rows)
        shares = {entry["name"]: entry["percent"] for entry in summary["category_shares"]}
        self.assertEqual(shares["Groceries"], Decimal("25.0"))
        self.assertEqual(shares["Dining"], Decimal("75.0"))
        self.assertEqual(sum(shares.values()), Decimal("100.0"))
