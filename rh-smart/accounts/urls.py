from django.urls import path

from . import views
from .google_views import google_callback, google_connect

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("solicitar-acesso/", views.access_request_view, name="access_request"),
    path("perfil/", views.profile, name="profile"),
    path("google/", google_connect, name="google_connect"),
    path("google/callback/", google_callback, name="google_callback"),
]
