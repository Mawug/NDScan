from django.urls import path

from . import views

app_name = "targets"

urlpatterns = [
    path("", views.target_list, name="list"),
    path("ajouter/", views.target_add, name="add"),
    path("<int:pk>/", views.target_detail, name="detail"),
    path("<int:pk>/verifier/", views.target_verify, name="verify"),
    path("<int:pk>/supprimer/", views.target_delete, name="delete"),
]
