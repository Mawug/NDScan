from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("inscription/", views.signup, name="signup"),
    path("connexion/", views.NDSCanLoginView.as_view(), name="login"),
    path("deconnexion/", views.logout_view, name="logout"),
]
