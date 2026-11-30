from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import SavingsGoal


class GoalModelTests(TestCase):
    def test_zero_return_projection(self):
        user = get_user_model().objects.create_user("alex", password="test-password-123")
        goal = SavingsGoal(
            user=user,
            name="Emergency reserve",
            target_amount=Decimal("5000"),
            current_savings=Decimal("1000"),
            monthly_contribution=Decimal("200"),
            horizon_months=12,
            annual_return_rate=Decimal("0"),
        )
        self.assertEqual(goal.projected_value, Decimal("3400.00"))
        self.assertEqual(goal.progress_percent, Decimal("68.0"))
        self.assertFalse(goal.is_on_track)


class GoalViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("casey", password="test-password-123")
        self.other = get_user_model().objects.create_user("other", password="test-password-123")
        self.client.login(username="casey", password="test-password-123")

    def test_create_goal_and_show_result(self):
        response = self.client.post(
            reverse("goals:list"),
            {
                "name": "Laptop",
                "target_amount": "2000",
                "current_savings": "500",
                "monthly_contribution": "150",
                "horizon_months": "10",
                "annual_return_rate": "0",
            },
        )
        goal = SavingsGoal.objects.get(user=self.user)
        self.assertRedirects(response, reverse("goals:detail", args=[goal.pk]))
        detail = self.client.get(reverse("goals:detail", args=[goal.pk]))
        self.assertContains(detail, "2000.00")
        self.assertContains(detail, "On track")

    def test_rejects_empty_savings_plan(self):
        response = self.client.post(
            reverse("goals:list"),
            {
                "name": "Trip",
                "target_amount": "1000",
                "current_savings": "0",
                "monthly_contribution": "0",
                "horizon_months": "12",
                "annual_return_rate": "0",
            },
        )
        self.assertContains(response, "Enter current savings or a monthly contribution")
        self.assertFalse(SavingsGoal.objects.exists())

    def test_goal_detail_is_user_scoped(self):
        goal = SavingsGoal.objects.create(
            user=self.other,
            name="Private",
            target_amount=Decimal("1000"),
            current_savings=Decimal("100"),
            monthly_contribution=Decimal("50"),
            horizon_months=12,
        )
        self.assertEqual(self.client.get(reverse("goals:detail", args=[goal.pk])).status_code, 404)

    def test_owner_can_edit_and_delete_goal(self):
        goal = SavingsGoal.objects.create(
            user=self.user,
            name="Original",
            target_amount=Decimal("1000"),
            current_savings=Decimal("100"),
            monthly_contribution=Decimal("50"),
            horizon_months=12,
        )
        response = self.client.post(
            reverse("goals:edit", args=[goal.pk]),
            {
                "name": "Updated",
                "target_amount": "1200",
                "current_savings": "100",
                "monthly_contribution": "60",
                "horizon_months": "12",
                "annual_return_rate": "0",
            },
        )
        self.assertRedirects(response, reverse("goals:detail", args=[goal.pk]))
        goal.refresh_from_db()
        self.assertEqual(goal.name, "Updated")
        self.assertRedirects(
            self.client.post(reverse("goals:delete", args=[goal.pk])),
            reverse("goals:list"),
        )
        self.assertFalse(SavingsGoal.objects.filter(pk=goal.pk).exists())

    def test_other_user_cannot_edit_or_delete_goal(self):
        goal = SavingsGoal.objects.create(
            user=self.other,
            name="Private",
            target_amount=Decimal("1000"),
            current_savings=Decimal("100"),
            monthly_contribution=Decimal("50"),
            horizon_months=12,
        )
        self.assertEqual(self.client.get(reverse("goals:edit", args=[goal.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("goals:delete", args=[goal.pk])).status_code, 404)
        self.assertTrue(SavingsGoal.objects.filter(pk=goal.pk).exists())

    def test_login_required(self):
        self.client.logout()
        response = self.client.get(reverse("goals:list"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('goals:list')}")
