from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from money.models import FinancialProfile, MonthlyBudget
from .models import Transaction
from .services import compare_scenarios, detect_category, parse_csv_upload, scenario_projection, transaction_summary


class CSVImportTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("planning", password="pw-safe-123")
        self.other = get_user_model().objects.create_user("other", password="pw-safe-123")
        self.client.force_login(self.user)

    def make_csv(self, rows):
        return SimpleUploadedFile("sample.csv", rows.encode(), content_type="text/csv")

    def test_import_signed_amounts_and_categories(self):
        response = self.client.post(reverse("planning:transactions"), {
            "file": self.make_csv("date,description,amount\n2026-01-03,Starbucks,-5.25\n2026-01-04,Paycheck,500.00\n")
        })
        self.assertEqual(response.status_code, 302)
        records = Transaction.objects.filter(user=self.user)
        self.assertEqual(records.count(), 2)
        self.assertEqual(records.get(description="Starbucks").category, "Dining")
        self.assertEqual(transaction_summary(records)["net"], Decimal("494.75"))

    def test_malformed_csv_is_not_partially_saved(self):
        response = self.client.post(reverse("planning:transactions"), {
            "file": self.make_csv("date,description,amount\n2026-01-03,Valid,-5.25\ninvalid,Bad,-20\n")
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid transaction on CSV line")
        self.assertFalse(Transaction.objects.exists())

    def test_other_users_records_are_not_visible_or_deletable(self):
        row = Transaction.objects.create(user=self.other, date=date(2026, 1, 1),
                                         description="Hidden merchant", amount=Decimal("-10.00"))
        self.assertNotContains(self.client.get(reverse("planning:transactions")), "Hidden merchant")
        self.assertEqual(self.client.post(reverse("planning:delete_transaction", args=[row.pk])).status_code, 404)
        self.assertTrue(Transaction.objects.filter(pk=row.pk).exists())

    def test_anonymous_import_redirects(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("planning:transactions")).status_code, 302)

    def test_future_date_and_invalid_amount_rejected(self):
        for row in ["2099-01-01,Shop,-5", "2026-01-01,Shop,NaN"]:
            response = self.client.post(reverse("planning:transactions"),
               {"file": self.make_csv("date,description,amount\n" + row + "\n")})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(Transaction.objects.count(), 0)

    def test_recurring_requires_distinct_months(self):
        Transaction.objects.create(user=self.user, date=date(2026, 1, 1), description="Netflix",
                                   amount=Decimal("-12.00"), category="Subscriptions")
        Transaction.objects.create(user=self.user, date=date(2026, 2, 1), description="Netflix",
                                   amount=Decimal("-12.00"), category="Subscriptions")
        summary = transaction_summary(self.user.imported_transactions.all())
        self.assertEqual(summary["recurring"][0]["months"], 2)


class ScenarioTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("scenario", password="pw-safe-123")
        p = FinancialProfile.objects.create(user=self.user)
        MonthlyBudget.objects.create(profile=p, month=date(2026, 1, 1),
            income=Decimal("1000"), fixed_expenses=Decimal("500"),
            flexible_expenses=Decimal("250"), debt_payments=Decimal("50"))
        self.client.force_login(self.user)

    def payload(self, **kw):
        data = {"emergency_allocation": "100", "extra_debt_payment": "50",
                "debt_apr": "24", "current_savings": "500", "monthly_goal_savings": "100",
                "months": "12", "annual_return": "0"}
        data.update(kw)
        return data

    def test_time_machine_projects_and_limits_allocations(self):
        response = self.client.post(reverse("planning:scenarios"), self.payload())
        self.assertEqual(response.status_code, 200)
        result = response.context["result"]
        self.assertEqual(result["remainder"], Decimal("50"))
        self.assertEqual(result["monthly_interest_saved"], Decimal("1.00"))
        self.assertEqual(result["base"], Decimal("1700.00"))
        self.assertEqual(result["expanded"], Decimal("2300.00"))

    def test_cannot_allocate_more_than_surplus(self):
        response = self.client.post(reverse("planning:scenarios"),
                                    self.payload(emergency_allocation="300"))
        self.assertIsNone(response.context["result"])
        self.assertTrue(response.context["form"].non_field_errors())

    def test_educational_etf_guide_is_public(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("planning:etf_guide")).status_code, 200)


class ImprovedTransactionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("edituser", password="safe-password-321")
        self.other = get_user_model().objects.create_user("editother", password="safe-password-321")
        self.client.force_login(self.user)

    def test_duplicate_import_is_idempotent(self):
        csv = "date,description,amount\\n2026-01-03,Netflix,-15.49\\n"
        for _ in range(2):
            response = self.client.post(reverse("planning:transactions"), {
                "file": SimpleUploadedFile("demo.csv", csv.encode(), content_type="text/csv")
            })
            self.assertEqual(response.status_code, 302)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 1)

    def test_category_edit_changes_owner_only(self):
        row = Transaction.objects.create(user=self.user, date=date(2026, 1, 1),
                                         description="Sample purchase", amount=Decimal("-12"))
        response = self.client.post(reverse("planning:update_category", args=[row.pk]), {"category": "Groceries"})
        self.assertEqual(response.status_code, 302)
        row.refresh_from_db()
        self.assertEqual(row.category, "Groceries")
        self.assertEqual(self.client.post(reverse("planning:update_category", args=[row.pk]), {"category": "Not a category"}).status_code, 302)
        row.refresh_from_db()
        self.assertEqual(row.category, "Groceries")
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse("planning:update_category", args=[row.pk]), {"category": "Dining"}).status_code, 404)

    def test_monthly_net_totals(self):
        records = [
            Transaction(user=self.user, date=date(2026, 1, 1), description="Pay", amount=Decimal("100")),
            Transaction(user=self.user, date=date(2026, 1, 2), description="Groceries", amount=Decimal("-25"), category="Groceries"),
            Transaction(user=self.user, date=date(2026, 2, 1), description="Pay", amount=Decimal("200")),
        ]
        summary = transaction_summary(records)
        self.assertEqual(summary["monthly"][0]["month"], "2026-02")
        self.assertEqual(summary["monthly"][1]["net"], Decimal("75"))


class ImprovedScenarioTests(ScenarioTests):
    def test_shock_reduces_available_allocation(self):
        response = self.client.post(reverse("planning:scenarios"), self.payload(monthly_expense_shock="80"))
        self.assertIsNone(response.context["result"])
        response = self.client.post(reverse("planning:scenarios"), self.payload(monthly_expense_shock="25"))
        self.assertEqual(response.context["result"]["available"], Decimal("175"))
        self.assertEqual(response.context["result"]["remainder"], Decimal("25"))

    def test_purchasing_power_adjustment(self):
        result = self.client.post(reverse("planning:scenarios"), self.payload(inflation_rate="3")).context["result"]
        self.assertLess(result["expanded_in_today_dollars"], result["expanded"])
        zero_inflation = self.client.post(reverse("planning:scenarios"), self.payload(inflation_rate="0")).context["result"]
        self.assertEqual(zero_inflation["expanded_in_today_dollars"], zero_inflation["expanded"])
