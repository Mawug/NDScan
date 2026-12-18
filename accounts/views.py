from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from core import audit
from core.models import AuditEvent

from . import throttle
from .forms import LoginForm, SignupForm


def signup(request):
    if request.user.is_authenticated:
        return redirect("targets:list")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        audit.record(AuditEvent.Action.SIGNUP, request, user=user)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        translation.activate(user.preferred_language)
        messages.success(request, _("Bienvenue sur NDSCan."))
        return redirect("targets:list")
    return render(request, "accounts/signup.html", {"form": form})


class NDSCanLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        email = request.POST.get("username", "")
        ip = audit.client_ip(request)
        if throttle.is_locked(email, ip):
            form = self.get_form()
            form.add_error(None, _("Trop de tentatives. Réessayez dans quelques minutes."))
            return self.form_invalid(form)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        throttle.reset(form.get_user().email, audit.client_ip(self.request))
        audit.record(AuditEvent.Action.LOGIN, self.request)
        return response

    def form_invalid(self, form):
        if self.request.method == "POST":
            email = self.request.POST.get("username", "")
            throttle.register_failure(email, audit.client_ip(self.request))
            audit.record(AuditEvent.Action.LOGIN_FAILED, self.request, email=email[:254])
        return super().form_invalid(form)


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        audit.record(AuditEvent.Action.LOGOUT, request)
    logout(request)
    return redirect("accounts:login")
