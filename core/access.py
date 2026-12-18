"""Point unique de contrôle d'accès aux données (risque R11).

En V1, chaque objet appartient à un seul utilisateur (D-014). Toute vue qui
lit ou modifie une donnée d'utilisateur DOIT passer par ces fonctions, pour
qu'un passage futur aux organisations ne touche qu'à ce fichier.
"""

from django.http import Http404


def owned_queryset(model, user):
    """Objets du modèle visibles par cet utilisateur."""
    if not user.is_authenticated:
        return model.objects.none()
    return model.objects.filter(owner=user)


def get_owned_or_404(model, user, **lookup):
    """Renvoie l'objet s'il appartient à l'utilisateur, sinon 404.

    On répond 404 et non 403 pour ne pas révéler l'existence de l'objet.
    """
    try:
        return owned_queryset(model, user).get(**lookup)
    except model.DoesNotExist as exc:
        raise Http404 from exc
