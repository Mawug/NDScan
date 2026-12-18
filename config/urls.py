from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    # Chemin d'administration configurable : évite l'URL /admin/ attendue par les robots.
    path(settings.NDSCAN_ADMIN_PATH, admin.site.urls),
    path("compte/", include("accounts.urls")),
    path("sites/", include("targets.urls")),
    path("", RedirectView.as_view(pattern_name="targets:list", permanent=False)),
]
