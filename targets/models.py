import secrets

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


def new_token():
    return secrets.token_urlsafe(24)


class Target(models.Model):
    """Site déclaré par un utilisateur (M2)."""

    class Method(models.TextChoices):
        DNS = "dns", _("Enregistrement DNS TXT")
        FILE = "file", _("Fichier sur le site")

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="targets")
    url = models.URLField(_("adresse"), max_length=300)
    hostname = models.CharField(max_length=253, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    verification_token = models.CharField(max_length=64, default=new_token, editable=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_method = models.CharField(max_length=10, choices=Method.choices, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["owner", "url"], name="unique_target_per_owner")]

    def __str__(self):
        return self.url

    @property
    def is_verified(self):
        return self.verified_at is not None

    @property
    def active_scans_allowed(self):
        """Seul critère à utiliser avant toute analyse active (D-009).

        L'exception NDSCAN_SKIP_OWNERSHIP_CHECK (D-023) ne vaut qu'en
        développement ; les réglages refusent de démarrer sinon.
        """
        return self.is_verified or (settings.DEBUG and settings.NDSCAN_SKIP_OWNERSHIP_CHECK)

    @property
    def dns_record_name(self):
        return f"_ndscan-verification.{self.hostname}"

    @property
    def dns_record_value(self):
        return f"ndscan-verification={self.verification_token}"

    @property
    def file_url(self):
        return f"{self.url}/.well-known/ndscan-verification.txt"
