from django.contrib.auth.hashers import identify_hasher
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from core.models import AuditEvent

STRONG = "Correct-Horse-42-Battery"


class SignupTests(TestCase):
    def post_signup(self, **overrides):
        data = {
            "email": "Alice@Example.com",
            "preferred_language": "fr",
            "password1": STRONG,
            "password2": STRONG,
            "accept_terms": "on",
        }
        data.update(overrides)
        return self.client.post(reverse("accounts:signup"), data)

    def test_signup_creates_user_with_argon2_and_logs_in(self):
        response = self.post_signup()
        self.assertRedirects(response, reverse("targets:list"))
        user = User.objects.get()
        self.assertEqual(user.email, "alice@example.com")
        self.assertEqual(identify_hasher(user.password).algorithm, "argon2")
        self.assertTrue(AuditEvent.objects.filter(action="signup", user=user).exists())

    def test_terms_must_be_accepted(self):
        response = self.post_signup(accept_terms="")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())

    def test_weak_password_rejected(self):
        self.post_signup(password1="password", password2="password")
        self.assertFalse(User.objects.exists())

    def test_duplicate_email_message_is_neutral(self):
        User.objects.create_user("alice@example.com", STRONG)
        response = self.post_signup()
        self.assertContains(response, "Impossible de créer ce compte")
        self.assertEqual(User.objects.count(), 1)


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user("bob@example.com", STRONG)

    def login(self, password):
        return self.client.post(reverse("accounts:login"), {"username": "bob@example.com", "password": password})

    def test_login_success_is_audited(self):
        response = self.login(STRONG)
        self.assertRedirects(response, reverse("targets:list"))
        self.assertTrue(AuditEvent.objects.filter(action="login").exists())

    def test_lockout_after_repeated_failures(self):
        for _ in range(5):
            self.login("wrong-password")
        response = self.login(STRONG)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Trop de tentatives")
        self.assertEqual(AuditEvent.objects.filter(action="login_failed").count(), 6)

    def test_logout_requires_post(self):
        self.login(STRONG)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), reverse("accounts:login"))


class SecurityHeadersTests(TestCase):
    def test_headers_present(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertIn("default-src 'self'", response["Content-Security-Policy"])
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
