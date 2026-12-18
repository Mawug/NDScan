import ipaddress
from unittest import mock

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from core.models import AuditEvent
from targets import verification
from targets.models import Target
from targets.validation import normalize_target_url

PUBLIC = {ipaddress.ip_address("93.184.216.34")}


def public_resolver(_host):
    return PUBLIC


class ValidationTests(SimpleTestCase):
    def test_adds_https_and_lowercases(self):
        self.assertEqual(
            normalize_target_url("WWW.Exemple.FR/page", resolver=public_resolver),
            ("https://www.exemple.fr", "www.exemple.fr"),
        )

    def test_keeps_explicit_port(self):
        url, _ = normalize_target_url("http://exemple.fr:8080", resolver=public_resolver)
        self.assertEqual(url, "http://exemple.fr:8080")

    def test_rejects_other_schemes(self):
        for raw in ["ftp://exemple.fr", "file:///etc/passwd", "javascript:alert(1)"]:
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                normalize_target_url(raw, resolver=public_resolver)

    def test_rejects_credentials(self):
        with self.assertRaises(ValidationError):
            normalize_target_url("https://user:pass@exemple.fr", resolver=public_resolver)

    def test_rejects_private_and_reserved_ips(self):
        for raw in ["http://127.0.0.1", "http://10.0.0.5", "http://192.168.1.1", "http://169.254.169.254", "http://[::1]", "http://0.0.0.0"]:
            with self.subTest(raw=raw), self.assertRaises(ValidationError):
                normalize_target_url(raw)

    def test_rejects_hostname_resolving_to_private_ip(self):
        with self.assertRaises(ValidationError):
            normalize_target_url("intranet.exemple.fr", resolver=lambda h: {ipaddress.ip_address("10.1.2.3")})

    def test_rejects_if_any_address_is_private(self):
        mixed = lambda h: PUBLIC | {ipaddress.ip_address("192.168.0.10")}
        with self.assertRaises(ValidationError):
            normalize_target_url("exemple.fr", resolver=mixed)

    @override_settings(NDSCAN_ALLOW_PRIVATE_TARGETS=True, NDSCAN_LOCAL_TEST_HOSTS=["juice-shop"])
    def test_local_test_host_allowed_only_when_enabled(self):
        self.assertEqual(normalize_target_url("http://juice-shop:3000")[1], "juice-shop")
        with self.assertRaises(ValidationError):
            normalize_target_url("http://127.0.0.1")


@mock.patch("targets.forms.normalize_target_url", side_effect=lambda raw: normalize_target_url(raw, resolver=public_resolver))
class TargetViewTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice@example.com", "x")
        self.bob = User.objects.create_user("bob@example.com", "x")
        self.client.force_login(self.alice)

    def test_login_required(self, _m):
        self.client.logout()
        response = self.client.get(reverse("targets:list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_add_target(self, _m):
        response = self.client.post(reverse("targets:add"), {"url": "exemple.fr"})
        target = Target.objects.get()
        self.assertRedirects(response, reverse("targets:detail", args=[target.pk]))
        self.assertEqual(target.owner, self.alice)
        self.assertFalse(target.is_verified)
        self.assertTrue(AuditEvent.objects.filter(action="target_added").exists())

    def test_duplicate_target_not_created(self, _m):
        self.client.post(reverse("targets:add"), {"url": "exemple.fr"})
        self.client.post(reverse("targets:add"), {"url": "https://exemple.fr/"})
        self.assertEqual(Target.objects.count(), 1)

    @override_settings(NDSCAN_MAX_TARGETS_PER_USER=1)
    def test_target_quota(self, _m):
        self.client.post(reverse("targets:add"), {"url": "a.exemple.fr"})
        self.client.post(reverse("targets:add"), {"url": "b.exemple.fr"})
        self.assertEqual(Target.objects.count(), 1)

    def test_other_users_target_is_invisible(self, _m):
        bobs = Target.objects.create(owner=self.bob, url="https://bob.fr", hostname="bob.fr")
        self.assertEqual(self.client.get(reverse("targets:detail", args=[bobs.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("targets:delete", args=[bobs.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("targets:verify", args=[bobs.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("targets:list")), "bob.fr")
        self.assertTrue(Target.objects.filter(pk=bobs.pk).exists())

    def test_delete_requires_post(self, _m):
        t = Target.objects.create(owner=self.alice, url="https://a.fr", hostname="a.fr")
        self.assertEqual(self.client.get(reverse("targets:delete", args=[t.pk])).status_code, 405)

    def test_verify_view_success(self, _m):
        t = Target.objects.create(owner=self.alice, url="https://a.fr", hostname="a.fr")
        with mock.patch("targets.verification.check_dns", return_value=True):
            self.client.post(reverse("targets:verify", args=[t.pk]))
        t.refresh_from_db()
        self.assertTrue(t.is_verified)
        self.assertEqual(t.verification_method, "dns")
        self.assertTrue(AuditEvent.objects.filter(action="ownership_verified").exists())


class VerificationTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user("c@example.com", "x")
        self.target = Target.objects.create(owner=owner, url="https://c.fr", hostname="c.fr")

    def test_tokens_are_unique_and_long(self):
        other = Target.objects.create(owner=self.target.owner, url="https://d.fr", hostname="d.fr")
        self.assertNotEqual(self.target.verification_token, other.verification_token)
        self.assertGreaterEqual(len(self.target.verification_token), 32)

    def test_no_method_succeeds(self):
        self.assertIsNone(verification.verify(self.target, dns_check=lambda t: False, file_check=lambda t: False))
        self.target.refresh_from_db()
        self.assertFalse(self.target.is_verified)

    def test_file_method(self):
        self.assertEqual(verification.verify(self.target, dns_check=lambda t: False, file_check=lambda t: True), "file")

    def test_file_check_refuses_private_host(self):
        self.target.url = "http://127.0.0.1"
        self.assertFalse(verification.check_file(self.target))

    def test_dns_record_format(self):
        self.assertEqual(self.target.dns_record_name, "_ndscan-verification.c.fr")
        self.assertTrue(self.target.dns_record_value.startswith("ndscan-verification="))


class OwnershipSkipTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user("e@example.com", "x")
        self.target = Target.objects.create(owner=owner, url="https://e.fr", hostname="e.fr")

    @override_settings(DEBUG=False, NDSCAN_SKIP_OWNERSHIP_CHECK=False)
    def test_unverified_target_blocks_active_scans(self):
        self.assertFalse(self.target.active_scans_allowed)

    @override_settings(DEBUG=True, NDSCAN_SKIP_OWNERSHIP_CHECK=True)
    def test_skip_allows_active_scans_in_debug(self):
        self.assertTrue(self.target.active_scans_allowed)

    @override_settings(DEBUG=False, NDSCAN_SKIP_OWNERSHIP_CHECK=True)
    def test_skip_ignored_outside_debug(self):
        self.assertFalse(self.target.active_scans_allowed)

    def test_settings_refuse_skip_without_debug(self):
        import os, subprocess, sys
        env = {**os.environ, "NDSCAN_DEBUG": "0", "NDSCAN_SKIP_OWNERSHIP_CHECK": "1", "NDSCAN_SECRET_KEY": "x" * 50}
        result = subprocess.run(
            [sys.executable, "-c", "import django, os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; django.setup()"],
            env=env, capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("NDSCAN_SKIP_OWNERSHIP_CHECK", result.stderr)
