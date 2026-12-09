from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.models import Group
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from google.auth.transport import requests
from google.oauth2 import id_token
from google_auth_oauthlib.flow import Flow

from candidates.models import AccountProfile, AccessRequest


def _client_config():
    return {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }


@require_http_methods(["GET"])
def google_connect(request):
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        messages.error(request, "Google Workspace não está configurado.")
        return redirect("accounts:login")
    flow = Flow.from_client_config(
        _client_config(),
        scopes=["openid", "https://www.googleapis.com/auth/userinfo.email", "https://www.googleapis.com/auth/userinfo.profile"],
        redirect_uri=request.build_absolute_uri("/conta/google/callback/"),
    )
    authorization_url, state = flow.authorization_url(access_type="online", include_granted_scopes="true", prompt="select_account")
    request.session["google_oauth_state"] = state
    return redirect(authorization_url)


@require_http_methods(["GET"])
def google_callback(request):
    state = request.session.pop("google_oauth_state", None)
    if not state or state != request.GET.get("state"):
        messages.error(request, "Falha de segurança na autenticação Google.")
        return redirect("accounts:login")
    if request.GET.get("error"):
        messages.error(request, "A autenticação Google foi recusada.")
        return redirect("accounts:login")

    flow = Flow.from_client_config(
        _client_config(),
        scopes=["openid", "https://www.googleapis.com/auth/userinfo.email", "https://www.googleapis.com/auth/userinfo.profile"],
        redirect_uri=request.build_absolute_uri("/conta/google/callback/"),
        state=state,
    )
    try:
        flow.fetch_token(authorization_response=request.build_absolute_uri())
        claims = id_token.verify_oauth2_token(flow.credentials.id_token, requests.Request(), settings.GOOGLE_CLIENT_ID)
    except Exception:
        messages.error(request, "Não foi possível validar a conta Google.")
        return redirect("accounts:login")

    email = (claims.get("email") or "").strip().lower()
    if not email or claims.get("email_verified") is not True:
        messages.error(request, "Não foi possível identificar um e-mail Google válido.")
        return redirect("accounts:login")
    domain = email.rsplit("@", 1)[-1]
    if not settings.GOOGLE_AUTHORIZED_DOMAINS or domain not in settings.GOOGLE_AUTHORIZED_DOMAINS:
        messages.error(request, "Domínio Google não autorizado.")
        return redirect("accounts:login")

    user_model = get_user_model()
    user = user_model.objects.filter(email__iexact=email).first()
    approved = (
        user is not None
        and (user.is_superuser or AccessRequest.objects.filter(email__iexact=email, status="approved").exists())
    )
    if user is None or not approved:
        messages.error(request, "A conta Google ainda não possui acesso aprovado.")
        return redirect("accounts:login")
    if not user.is_active or not (
        user.is_superuser or user.groups.filter(name__in=("Administrador", "Recrutador", "Visualizador")).exists()
    ):
        messages.error(request, "A conta não possui acesso aprovado.")
        return redirect("accounts:login")

    profile, _ = AccountProfile.objects.get_or_create(user=user)
    profile.google_subject = claims.get("sub", "")
    profile.save(update_fields=["google_subject"])
    login(request, user, backend="accounts.backends.EmailBackend")
    request.session.set_expiry(0)
    return redirect("candidates:dashboard")
