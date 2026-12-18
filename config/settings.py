"""
Configuration Django de NDSCan.

Toute valeur sensible ou dépendante de l'environnement est lue depuis les
variables d'environnement (voir .env.example). Les valeurs par défaut sont
sûres pour la production : le mode développement doit être activé
explicitement avec NDSCAN_DEBUG=1.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        raise ImproperlyConfigured(f"La variable d'environnement {name} est obligatoire.")
    return value


def env_bool(name, default=False):
    return env(name, "1" if default else "0").lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


DEBUG = env_bool("NDSCAN_DEBUG", False)

# En développement, une clé jetable est tolérée ; en production elle est obligatoire.
SECRET_KEY = env("NDSCAN_SECRET_KEY", "dev-insecure-key-change-me" if DEBUG else None, required=True)

ALLOWED_HOSTS = env_list("NDSCAN_ALLOWED_HOSTS", "localhost,127.0.0.1" if DEBUG else "")
CSRF_TRUSTED_ORIGINS = env_list("NDSCAN_CSRF_TRUSTED_ORIGINS", "")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
    "accounts",
    "targets",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.ndscan",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Base de données : PostgreSQL via Docker Compose ; SQLite uniquement si aucune
# base n'est configurée (tests unitaires rapides, premier essai).
if env("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB"),
            "USER": env("POSTGRES_USER", required=True),
            "PASSWORD": env("POSTGRES_PASSWORD", required=True),
            "HOST": env("POSTGRES_HOST", "db"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "targets:list"
LOGOUT_REDIRECT_URL = "accounts:login"

# Argon2 en premier : hachage recommandé par l'OWASP pour les mots de passe.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Langues : français et anglais dès la V1 (D-016).
LANGUAGE_CODE = "fr"
LANGUAGES = [("fr", _("Français")), ("en", _("English"))]
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_I18N = True
TIME_ZONE = "UTC"
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Sessions et cookies.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = env_bool("NDSCAN_SSL_REDIRECT", not DEBUG)
SECURE_HSTS_SECONDS = 0 if DEBUG else 60 * 60 * 24 * 365
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# File d'attente des analyses (Celery + Redis).
CELERY_BROKER_URL = env("NDSCAN_REDIS_URL", "redis://redis:6379/0")
CELERY_TASK_ALWAYS_EAGER = env_bool("NDSCAN_CELERY_EAGER", False)
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1

# Cibles d'analyse.
# Par défaut, les adresses privées, locales et réservées sont refusées
# (empêche d'utiliser NDSCan contre un réseau interne). En phase locale
# (D-011, D-012), on autorise explicitement quelques hôtes de test.
NDSCAN_ALLOW_PRIVATE_TARGETS = env_bool("NDSCAN_ALLOW_PRIVATE_TARGETS", False)
NDSCAN_LOCAL_TEST_HOSTS = env_list("NDSCAN_LOCAL_TEST_HOSTS", "juice-shop,dvwa")

# Exception temporaire (D-023) : en phase de test locale, la preuve de
# propriété n'est pas exigée pour les analyses actives. Interdit hors mode
# développement : à désactiver avant toute publication.
NDSCAN_SKIP_OWNERSHIP_CHECK = env_bool("NDSCAN_SKIP_OWNERSHIP_CHECK", False)
if NDSCAN_SKIP_OWNERSHIP_CHECK and not DEBUG:
    raise ImproperlyConfigured("NDSCAN_SKIP_OWNERSHIP_CHECK n'est autorisé qu'avec NDSCAN_DEBUG=1.")

# Limites anti-abus (D-020, M9).
NDSCAN_MAX_TARGETS_PER_USER = int(env("NDSCAN_MAX_TARGETS_PER_USER", "10"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

# Chemin de l'interface d'administration (terminé par « / »).
NDSCAN_ADMIN_PATH = env("NDSCAN_ADMIN_PATH", "gestion/")
