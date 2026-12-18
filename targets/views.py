from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core import audit
from core.access import get_owned_or_404, owned_queryset
from core.models import AuditEvent

from . import verification
from .forms import TargetForm
from .models import Target


@login_required
def target_list(request):
    targets = owned_queryset(Target, request.user)
    return render(request, "targets/list.html", {"targets": targets, "form": TargetForm()})


@login_required
@require_POST
def target_add(request):
    form = TargetForm(request.POST)
    targets = owned_queryset(Target, request.user)
    if targets.count() >= settings.NDSCAN_MAX_TARGETS_PER_USER:
        messages.error(request, _("Vous avez atteint le nombre maximal de sites."))
        return redirect("targets:list")
    if not form.is_valid():
        return render(request, "targets/list.html", {"targets": targets, "form": form}, status=400)
    try:
        with transaction.atomic():
            target = Target.objects.create(
                owner=request.user, url=form.cleaned_data["url"], hostname=form.cleaned_data["hostname"]
            )
    except IntegrityError:
        messages.info(request, _("Ce site est déjà dans votre liste."))
        return redirect("targets:list")
    audit.record(AuditEvent.Action.TARGET_ADDED, request, target_id=target.pk, url=target.url)
    return redirect("targets:detail", pk=target.pk)


@login_required
def target_detail(request, pk):
    target = get_owned_or_404(Target, request.user, pk=pk)
    return render(request, "targets/detail.html", {"target": target})


@login_required
@require_POST
def target_verify(request, pk):
    target = get_owned_or_404(Target, request.user, pk=pk)
    if target.is_verified:
        return redirect("targets:detail", pk=pk)
    method = verification.verify(target)
    audit.record(AuditEvent.Action.OWNERSHIP_CHECK, request, target_id=target.pk, success=bool(method))
    if method:
        audit.record(AuditEvent.Action.OWNERSHIP_VERIFIED, request, target_id=target.pk, method=method)
        messages.success(request, _("Propriété vérifiée. Les analyses actives sont maintenant disponibles."))
    else:
        messages.error(request, _("Vérification impossible pour l'instant. Vérifiez l'enregistrement DNS ou le fichier, puis réessayez."))
    return redirect("targets:detail", pk=pk)


@login_required
@require_POST
def target_delete(request, pk):
    target = get_owned_or_404(Target, request.user, pk=pk)
    audit.record(AuditEvent.Action.TARGET_DELETED, request, target_id=target.pk, url=target.url)
    target.delete()
    messages.success(request, _("Site supprimé."))
    return redirect("targets:list")
