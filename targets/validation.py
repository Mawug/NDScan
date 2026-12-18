"""Validation des adresses de sites à analyser.

Objectif : empêcher qu'on utilise NDSCan contre un réseau interne (y compris
l'infrastructure de NDSCan elle-même) ou contre une cible mal formée.

Attention : la résolution DNS peut changer entre l'ajout du site et l'analyse
(« DNS rebinding »). Le moteur d'analyse devra rappeler check_host_is_public()
juste avant chaque analyse, et les conteneurs de scan ne devront pas avoir
accès au réseau interne.
"""

import ipaddress
import socket
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

ALLOWED_SCHEMES = {"http", "https"}


def _is_local_test_host(hostname):
    return hostname in settings.NDSCAN_LOCAL_TEST_HOSTS


def _ip_is_forbidden(ip):
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or (ip.version == 6 and ip.ipv4_mapped is not None and _ip_is_forbidden(ip.ipv4_mapped))
    )


def resolve(hostname):
    try:
        infos = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise ValidationError(_("Ce nom de domaine ne peut pas être résolu.")) from exc
    return {ipaddress.ip_address(info[4][0].split("%")[0]) for info in infos}


def check_host_is_public(hostname, resolver=resolve):
    """Lève ValidationError si l'hôte pointe vers une adresse non publique."""
    if settings.NDSCAN_ALLOW_PRIVATE_TARGETS and _is_local_test_host(hostname):
        return
    try:
        addresses = {ipaddress.ip_address(hostname)}
    except ValueError:
        addresses = resolver(hostname)
    if not addresses or any(_ip_is_forbidden(ip) for ip in addresses):
        raise ValidationError(_("Cette adresse pointe vers un réseau privé ou réservé : analyse refusée."))


def normalize_target_url(raw, resolver=resolve):
    """Renvoie (url_normalisée, nom_d_hôte) ou lève ValidationError."""
    raw = (raw or "").strip()
    if "://" not in raw:
        raw = "https://" + raw
    parts = urlsplit(raw)
    if parts.scheme.lower() not in ALLOWED_SCHEMES:
        raise ValidationError(_("Seules les adresses http et https sont acceptées."))
    if parts.username or parts.password:
        raise ValidationError(_("L'adresse ne doit pas contenir d'identifiants."))
    hostname = (parts.hostname or "").rstrip(".").lower()
    if not hostname:
        raise ValidationError(_("Adresse invalide."))
    try:
        hostname = hostname.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValidationError(_("Nom de domaine invalide.")) from exc
    check_host_is_public(hostname, resolver=resolver)
    try:
        port = parts.port
    except ValueError as exc:
        raise ValidationError(_("Port invalide.")) from exc
    netloc = hostname if port is None else f"{hostname}:{port}"
    return f"{parts.scheme.lower()}://{netloc}", hostname
