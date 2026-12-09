from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods
from django.utils.http import url_has_allowed_host_and_scheme

from candidates.models import AccessRequest


def _login_key(request, email):
    return f"login_attempts:{request.META.get('REMOTE_ADDR', 'unknown')}:{email.lower()}"


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("candidates:dashboard")

    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        key = _login_key(request, email)
        attempts = cache.get(key, 0)
        if attempts >= 5:
            messages.error(request, "Muitas tentativas. Aguarde alguns minutos.")
            return render(request, "accounts/login.html", status=429)

        user = authenticate(request, email=email, password=password)
        if user is None:
            cache.set(key, attempts + 1, timeout=900)
            messages.error(request, "E-mail ou senha inválidos.")
            return render(request, "accounts/login.html", status=401)

        cache.delete(key)
        login(request, user)
        request.session.set_expiry(0)
        next_url = request.POST.get("next") or request.GET.get("next")
        if not url_has_allowed_host_and_scheme(next_url or "", allowed_hosts={request.get_host()}):
            next_url = reverse(settings.LOGIN_REDIRECT_URL)
        return redirect(next_url)

    return render(request, "accounts/login.html")


@require_http_methods(["POST"])
def logout_view(request):
    logout(request)
    return redirect("accounts:login")


@require_http_methods(["GET", "POST"])
def access_request_view(request):
    if request.method == "POST":
        key = f"access_request:{request.META.get('REMOTE_ADDR', 'unknown')}"
        attempts = cache.get(key, 0)
        if attempts >= 5:
            messages.error(request, "Muitas solicitações. Aguarde alguns minutos.")
            return render(request, "accounts/access_request.html", status=429)
        cache.set(key, attempts + 1, timeout=900)
        name = request.POST.get("name", "").strip()
        email = request.POST.get("email", "").strip()
        role = request.POST.get("role", "").strip()
        if not name or not email or not role:
            messages.error(request, "Preencha todos os campos.")
            return render(request, "accounts/access_request.html", status=400)
        AccessRequest.objects.create(name=name, email=email, role=role)
        messages.success(request, "Solicitação enviada. Aguarde a aprovação do administrador.")
        return redirect("accounts:access_request")
    return render(request, "accounts/access_request.html")


@require_http_methods(["GET"])
def profile(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    return render(request, "accounts/profile.html")
