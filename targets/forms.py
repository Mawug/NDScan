from django import forms
from django.utils.translation import gettext_lazy as _

from .validation import normalize_target_url


class TargetForm(forms.Form):
    url = forms.CharField(
        label=_("Adresse de votre site"),
        max_length=300,
        widget=forms.TextInput(attrs={"placeholder": "https://www.exemple.fr"}),
    )

    def clean_url(self):
        url, hostname = normalize_target_url(self.cleaned_data["url"])
        self.cleaned_data["hostname"] = hostname
        return url
