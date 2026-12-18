from django.conf import settings


def ndscan(request):
    return {"ndscan_skip_ownership": settings.DEBUG and settings.NDSCAN_SKIP_OWNERSHIP_CHECK}
