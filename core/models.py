from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class AuditEvent(models.Model):
    """Journal d'audit (M9) : qui a fait quoi, quand, depuis où.

    Les entrées ne sont jamais modifiées ni supprimées par l'application.
    """

    class Action(models.TextChoices):
        SIGNUP = "signup", _("Inscription")
        LOGIN = "login", _("Connexion")
        LOGIN_FAILED = "login_failed", _("Échec de connexion")
        LOGOUT = "logout", _("Déconnexion")
        TARGET_ADDED = "target_added", _("Site ajouté")
        TARGET_DELETED = "target_deleted", _("Site supprimé")
        OWNERSHIP_CHECK = "ownership_check", _("Vérification de propriété")
        OWNERSHIP_VERIFIED = "ownership_verified", _("Propriété vérifiée")

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    action = models.CharField(max_length=40, choices=Action.choices)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    detail = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.user_id}"
