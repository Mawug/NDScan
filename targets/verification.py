"""Preuve de propriété d'un site (D-009).

Deux méthodes : un enregistrement DNS TXT, ou un fichier déposé à la racine du
site. Une seule réussite suffit.
"""

import http.client
import ssl
from urllib.parse import urlsplit

import dns.exception
import dns.resolver
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Target
from .validation import check_host_is_public

HTTP_TIMEOUT = 5
MAX_BYTES = 1024


def check_dns(target):
    try:
        answers = dns.resolver.resolve(target.dns_record_name, "TXT", lifetime=HTTP_TIMEOUT)
    except (dns.exception.DNSException,):
        return False
    expected = target.dns_record_value
    for record in answers:
        value = b"".join(record.strings).decode("utf-8", "replace").strip()
        if value == expected:
            return True
    return False


def check_file(target):
    """Télécharge le fichier de vérification sans suivre de redirection."""
    parts = urlsplit(target.file_url)
    try:
        check_host_is_public(parts.hostname)
    except ValidationError:
        return False
    conn_cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    kwargs = {"timeout": HTTP_TIMEOUT}
    if parts.scheme == "https":
        kwargs["context"] = ssl.create_default_context()
    conn = conn_cls(parts.hostname, parts.port, **kwargs)
    try:
        conn.request("GET", parts.path, headers={"User-Agent": "NDSCan-verification/1.0"})
        response = conn.getresponse()
        if response.status != 200:
            return False
        body = response.read(MAX_BYTES).decode("utf-8", "replace").strip()
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()
    return body == target.verification_token


def verify(target: Target, dns_check=None, file_check=None):
    """Tente les deux méthodes et enregistre la première qui réussit."""
    dns_check = dns_check or check_dns
    file_check = file_check or check_file
    for method, checker in ((Target.Method.DNS, dns_check), (Target.Method.FILE, file_check)):
        if checker(target):
            target.verified_at = timezone.now()
            target.verification_method = method
            target.save(update_fields=["verified_at", "verification_method"])
            return method
    return None
