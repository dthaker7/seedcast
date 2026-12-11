"""Plaid Sandbox contract tests. All provider responses are mocked, never bank calls."""
from datetime import date
from decimal import Decimal
from unittest.mock import patch
import os

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import SandboxBankConnection, SyncedTransaction, Transaction
from .plaid_sync import apply_updates, decrypt_access_token, encrypt_access_token
from . import plaid_client


class SandboxTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="sandbox-test", password="safe-test-pass")
        self.other = get_user_model().objects.create_user(username="sandbox-other", password="safe-test-pass")
        self.client.force_login(self.user)
        self.env = patch.dict(os.environ, {
            "PLAID_SANDBOX_ENABLED": "true",
            "PLAID_ENV": "sandbox",
            "PLAID_CLIENT_ID": "sandbox-test-client",
            "PLAID_SANDBOX_SECRET": "sandbox-test-secret",
            "PLAID_TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode("ascii"),
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_credentials_not_written_as_plaintext(self):
        encrypted = encrypt_access_token("access-sandbox-example")
        self.assertNotIn("access-sandbox-example", encrypted)
        self.assertEqual(decrypt_access_token(encrypted), "access-sandbox-example")

    def test_disabled_environment_denies_api(self):
        with patch.dict(os.environ, {"PLAID_SANDBOX_ENABLED": "false"}):
            self.assertEqual(self.client.post(reverse("planning:sandbox_link_token")).status_code, 503)

    def test_link_and_exchange_requires_signed_in_user(self):
        with patch.object(plaid_client, "create_link_token", return_value="link-sandbox-test"):
            response = self.client.post(reverse("planning:sandbox_link_token"))
        self.assertEqual(response.json()["link_token"], "link-sandbox-test")
        with patch.object(plaid_client, "exchange_public_token",
                          return_value={"access_token": "access-sandbox-test", "item_id": "item-sandbox-test"}):
            response = self.client.post(reverse("planning:sandbox_exchange"),
                data='{"public_token":"public-sandbox-token"}', content_type="application/json")
        self.assertEqual(response.status_code, 200)
        record = SandboxBankConnection.objects.get(user=self.user)
        self.assertNotIn("access-sandbox-test", record.encrypted_access_token)
        self.assertEqual(self.client.post(reverse("planning:sandbox_link_token")).status_code, 400)
        self.client.logout()
        self.assertEqual(self.client.post(reverse("planning:sandbox_sync")).status_code, 302)

    def test_transaction_sync_updates_modifies_and_removes(self):
        link = SandboxBankConnection.objects.create(
            user=self.user, item_id="sandbox-item-1",
            encrypted_access_token=encrypt_access_token("access-sandbox-1"))
        tx = {"transaction_id": "tx-1", "date": "2026-01-12",
              "name": "Starbucks", "amount": 8.5, "pending": False}
        apply_updates(link, [tx], [], [], "cursor-1")
        self.assertEqual(SyncedTransaction.objects.filter(connection=link).count(), 1)
        row = Transaction.objects.get(user=self.user)
        self.assertEqual(row.amount, Decimal("-8.50"))
        self.assertEqual(row.category, "Dining")
        row.category = "Other"
        row.save(update_fields=["category"])
        apply_updates(link, [], [{**tx, "amount": 9}], [], "cursor-2")
        row.refresh_from_db()
        self.assertEqual(row.amount, Decimal("-9.00"))
        self.assertEqual(row.category, "Other")
        apply_updates(link, [], [], [{"transaction_id": "tx-1"}], "cursor-3")
        self.assertFalse(Transaction.objects.filter(pk=row.pk).exists())

    def test_sync_view_no_cross_user_leakage(self):
        link = SandboxBankConnection.objects.create(
            user=self.other, item_id="sandbox-item-other",
            encrypted_access_token=encrypt_access_token("sandbox-secret-other"))
        self.assertEqual(self.client.post(reverse("planning:sandbox_sync")).status_code, 400)
        self.assertTrue(SandboxBankConnection.objects.filter(pk=link.pk).exists())

    def test_disconnect_preserves_csv_transactions(self):
        row = Transaction.objects.create(user=self.user, date=date(2026, 1, 1),
                                         description="Manual CSV", amount=Decimal("-9.00"))
        link = SandboxBankConnection.objects.create(
            user=self.user, item_id="sandbox-item-1",
            encrypted_access_token=encrypt_access_token("access-sandbox-test"))
        with patch.object(plaid_client, "remove_item", return_value={"removed": True}):
            response = self.client.post(reverse("planning:sandbox_disconnect"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Transaction.objects.filter(pk=row.pk).exists())
        self.assertFalse(SandboxBankConnection.objects.filter(pk=link.pk).exists())

    def test_api_whitelists_sandbox_endpoints(self):
        with self.assertRaises(plaid_client.PlaidSandboxError):
            plaid_client.request("/accounts/balance/get", {})

    def test_sync_endpoint_creates_only_owned_sandbox_records(self):
        SandboxBankConnection.objects.create(
            user=self.user, item_id="sandbox-item-sync",
            encrypted_access_token=encrypt_access_token("access-sandbox-sync"))
        sample = {"transaction_id": "sync-tx-123", "date": "2026-01-15",
                  "name": "Grocery sample", "amount": 24.50, "pending": False}
        with patch.object(plaid_client, "transaction_updates", return_value=([sample], [], [], "cursor-new")):
            response = self.client.post(reverse("planning:sandbox_sync"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["added"], 1)
        row = Transaction.objects.get(user=self.user)
        self.assertEqual(row.amount, Decimal("-24.50"))
        self.assertFalse(Transaction.objects.filter(user=self.other).exists())

    def test_nonfinite_provider_amount_is_rejected(self):
        from .plaid_sync import normalize_provider_transaction
        with self.assertRaises(ValueError):
            normalize_provider_transaction({
                "transaction_id": "x-1", "date": "2026-01-01", "name": "Demo",
                "amount": "NaN", "pending": False
            })
