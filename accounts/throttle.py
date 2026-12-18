"""Limitation des tentatives de connexion (protection contre la force brute).

Utilise le cache Django. En production, configurer un cache partagé (Redis)
pour que la limite s'applique à tous les processus.
"""

from django.core.cache import cache

MAX_ATTEMPTS = 5
WINDOW_SECONDS = 15 * 60


def _key(email, ip):
    return f"login-fail:{(email or '').lower()}:{ip}"


def is_locked(email, ip):
    return cache.get(_key(email, ip), 0) >= MAX_ATTEMPTS


def register_failure(email, ip):
    key = _key(email, ip)
    cache.add(key, 0, WINDOW_SECONDS)
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, WINDOW_SECONDS)


def reset(email, ip):
    cache.delete(_key(email, ip))
