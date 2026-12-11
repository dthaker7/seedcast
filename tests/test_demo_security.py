from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from money.auth_security import _key
from django.core.cache import cache


class DemoSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(
            username="privacy-demo", password="long-safe-test-password"
        )

    def test_privacy_notice_visible_anonymously(self):
        response = self.client.get(reverse("privacy_notice"))
        self.assertContains(response, "classroom research prototype")
        self.assertContains(self.client.get(reverse("signup")), "DO NOT ENTER REAL FINANCIAL")

    def test_login_failed_attempts_throttled(self):
        url = reverse("login")
        for _ in range(5):
            response = self.client.post(url, {"username": self.user.username, "password": "wrong"})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.post(url, {
            "username": self.user.username, "password": "long-safe-test-password"
        }).status_code, 429)

    def test_successful_login_resets_failed_counter(self):
        url = reverse("login")
        self.client.post(url, {"username": self.user.username, "password": "wrong"})
        response = self.client.post(url, {"username": self.user.username, "password": "long-safe-test-password"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(cache.get(_key(self.user.username, "127.0.0.1"), 0), 0)

    def test_account_delete_requires_password_and_exact_confirmation(self):
        self.client.force_login(self.user)
        url = reverse("account_delete")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {"confirmation": "DELETE", "password": "incorrect"}, follow=True)
        self.assertTrue(get_user_model().objects.filter(pk=self.user.pk).exists())
        self.client.post(url, {"confirmation": "delete", "password": "long-safe-test-password"}, follow=True)
        self.assertTrue(get_user_model().objects.filter(pk=self.user.pk).exists())
        self.client.post(url, {"confirmation": "DELETE", "password": "long-safe-test-password"}, follow=True)
        self.assertFalse(get_user_model().objects.filter(pk=self.user.pk).exists())

    def test_account_deletion_requires_login(self):
        self.assertEqual(self.client.get(reverse("account_delete")).status_code, 302)
