from .models import AuditEvent


def client_ip(request):
    # Derrière un proxy inverse, configurer celui-ci pour fournir REMOTE_ADDR
    # correct ; on ne fait pas confiance à X-Forwarded-For par défaut.
    return request.META.get("REMOTE_ADDR") if request else None


def record(action, request=None, user=None, **detail):
    if user is None and request is not None and request.user.is_authenticated:
        user = request.user
    return AuditEvent.objects.create(
        action=action, user=user, ip_address=client_ip(request), detail=detail
    )
