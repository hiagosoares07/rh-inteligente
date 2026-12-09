import hashlib
import os
import re
from pathlib import Path
import base64
import zipfile

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import FileResponse, Http404
from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from candidates.models import AuditLog, Candidate, EmailIntegration, Resume
from services.analysis.extractor import extract_basic
from services.documents.docx_reader import read_docx
from services.documents.pdf_reader import read_pdf
from vacancies.models import Vacancy
from services.gmail_crypto import decrypt_token, encrypt_token


def _can_manage_candidates(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name__in=("Administrador", "Recrutador")).exists()
    )


@login_required
def dashboard(request):
    candidates = Candidate.objects.filter(archived=False)
    vacancies = Vacancy.objects.filter(status=Vacancy.Status.OPEN)
    return render(request, "candidates/dashboard.html", {
        "candidate_count": candidates.count(),
        "vacancy_count": vacancies.count(),
        "recent_candidates": candidates[:8],
    })


@login_required
def candidate_list(request):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)

    query = request.GET.get("q", "").strip()
    vacancy_id = request.GET.get("vacancy")
    experience = request.GET.get("experience")
    stage_id = request.GET.get("stage")
    education = request.GET.get("education", "").strip()
    candidates = Candidate.objects.filter(archived=False).select_related("vacancy", "current_stage")
    if query:
        candidates = candidates.filter(
            Q(resumes__extracted_text__icontains=query)
            | Q(name__icontains=query)
            | Q(skills__icontains=query)
        ).distinct()
    if vacancy_id:
        candidates = candidates.filter(vacancy_id=vacancy_id)
    if experience:
        try:
            candidates = candidates.filter(experience_years__gte=int(experience))
        except (TypeError, ValueError):
            pass
    if stage_id:
        candidates = candidates.filter(current_stage_id=stage_id)
    if education:
        candidates = candidates.filter(education__icontains=education)
    return render(request, "candidates/list.html", {
        "candidates": candidates[:100],
        "vacancies": Vacancy.objects.all(),
        "query": query,
    })


@login_required
@require_http_methods(["GET", "POST"])
def upload_resume(request):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)

    if request.method == "POST":
        uploaded = request.FILES.get("resume")
        vacancy_id = request.POST.get("vacancy")
        if not uploaded:
            messages.error(request, "Selecione um arquivo PDF ou DOCX.")
            return render(request, "candidates/upload.html", {"vacancies": Vacancy.objects.all()}, status=400)

        from django.conf import settings
        extension = Path(uploaded.name).suffix.lower()
        safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", uploaded.name)
        if extension not in settings.ALLOWED_RESUME_EXTENSIONS:
            messages.error(request, "Formato inválido. Use PDF ou DOCX.")
            return render(request, "candidates/upload.html", {"vacancies": Vacancy.objects.all()}, status=400)
        if uploaded.size > settings.MAX_UPLOAD_SIZE:
            messages.error(request, "O arquivo excede o limite permitido.")
            return render(request, "candidates/upload.html", {"vacancies": Vacancy.objects.all()}, status=413)

        uploaded.seek(0)
        content = uploaded.read()
        if extension == ".pdf" and not content.startswith(b"%PDF"):
            messages.error(request, "O conteúdo enviado não é um PDF válido.")
            return render(request, "candidates/upload.html", {"vacancies": Vacancy.objects.all()}, status=400)
        if extension == ".docx":
            try:
                with zipfile.ZipFile(__import__("io").BytesIO(content)) as archive:
                    if "word/document.xml" not in archive.namelist():
                        raise zipfile.BadZipFile
            except (zipfile.BadZipFile, OSError):
                messages.error(request, "O conteúdo enviado não é um DOCX válido.")
                return render(request, "candidates/upload.html", {"vacancies": Vacancy.objects.all()}, status=400)
        sha256 = hashlib.sha256(content).hexdigest()
        try:
            uploaded.seek(0)
            text = read_pdf(uploaded) if extension == ".pdf" else read_docx(uploaded)
        except Exception:
            messages.error(request, "Não foi possível ler o arquivo enviado.")
            return render(request, "candidates/upload.html", {"vacancies": Vacancy.objects.all()}, status=400)

        data = extract_basic(text)
        vacancy = Vacancy.objects.filter(pk=vacancy_id).first() if vacancy_id else None
        existing_resume = Resume.objects.select_related("candidate").filter(sha256=sha256).first()
        if existing_resume:
            messages.info(request, "Currículo duplicado. Nenhum registro novo foi criado.")
            return redirect("candidates:detail", pk=existing_resume.candidate_id)

        candidate = Candidate.objects.create(
            name=data["name"] or os.path.splitext(safe_name)[0],
            email=data["email"],
            phone=data["phone"],
            skills=data["skills"],
            origin="manual",
            vacancy=vacancy,
        )
        uploaded.seek(0)
        candidate.original_file.save(safe_name, uploaded, save=True)
        candidate.save()
        Resume.objects.create(
            candidate=candidate,
            file=candidate.original_file,
            extracted_text=text,
            original_name=safe_name,
            file_type=extension.lstrip("."),
            sha256=sha256,
        )
        messages.success(request, "Currículo importado com sucesso.")
        return redirect("candidates:detail", pk=candidate.pk)

    return render(request, "candidates/upload.html", {"vacancies": Vacancy.objects.all()})


@login_required
def candidate_detail(request, pk):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)
    candidate = get_object_or_404(Candidate, pk=pk)
    if request.method == "POST":
        candidate.name = request.POST.get("name", candidate.name).strip() or candidate.name
        candidate.email = request.POST.get("email", candidate.email).strip()
        candidate.phone = request.POST.get("phone", candidate.phone).strip()
        candidate.skills = request.POST.get("skills", candidate.skills).strip()
        candidate.archived = request.POST.get("archived") == "1"
        stage_id = request.POST.get("stage")
        if stage_id:
            stage = candidate.vacancy.stages.filter(pk=stage_id).first() if candidate.vacancy else None
            if stage:
                from candidates.models import Movement
                previous = candidate.current_stage
                candidate.current_stage = stage
                Movement.objects.create(
                    candidate=candidate,
                    vacancy=candidate.vacancy,
                    previous_stage=previous,
                    current_stage=stage,
                    responsible=request.user,
                    observation=request.POST.get("observation", "").strip(),
                )
        candidate.save()
        AuditLog.objects.create(action="candidate_updated", user=request.user, candidate=candidate)
        messages.success(request, "Dados do candidato atualizados.")
        return redirect("candidates:detail", pk=candidate.pk)
    stages = candidate.vacancy.stages.all() if candidate.vacancy else []
    return render(request, "candidates/detail.html", {"candidate": candidate, "stages": stages})


@login_required
def resume_file(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk)
    if not _can_manage_candidates(request.user) or candidate.archived:
        raise Http404
    resume = candidate.resumes.first()
    if not resume:
        raise Http404
    return FileResponse(resume.file.open("rb"), as_attachment=True, filename=resume.original_name)


@login_required
@require_http_methods(["GET", "POST"])
def candidate_delete(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk)
    if not (request.user.is_superuser or request.user.groups.filter(name="Administrador").exists()):
        return render(request, "403.html", status=403)
    if request.method == "POST":
        if request.POST.get("confirm") != "DELETE":
            messages.error(request, "Confirme digitando DELETE.")
            return render(request, "candidates/delete.html", {"candidate": candidate}, status=400)
        AuditLog.objects.create(action="candidate_deleted", user=request.user, detail=f"candidate_id={candidate.pk}")
        candidate.delete()
        messages.success(request, "Candidato excluído.")
        return redirect("candidates:list")
    return render(request, "candidates/delete.html", {"candidate": candidate})


@login_required
def gmail_page(request):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)
    integration = EmailIntegration.objects.filter(user=request.user, provider="gmail").first()
    return render(request, "candidates/gmail.html", {"integration": integration})


@login_required
def gmail_connect(request):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)
    from django.conf import settings
    from google_auth_oauthlib.flow import Flow

    if not settings.GMAIL_CLIENT_ID or not settings.GMAIL_CLIENT_SECRET:
        messages.error(request, "Gmail OAuth não está configurado.")
        return redirect("candidates:gmail")

    client_config = {
        "web": {
            "client_id": settings.GMAIL_CLIENT_ID,
            "client_secret": settings.GMAIL_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }
    flow = Flow.from_client_config(
        client_config,
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        redirect_uri=settings.GMAIL_REDIRECT_URI,
    )
    authorization_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    request.session["gmail_oauth_state"] = state
    return redirect(authorization_url)


@login_required
def gmail_callback(request):
    from django.conf import settings
    from django.utils import timezone
    import datetime
    from google_auth_oauthlib.flow import Flow

    state = request.session.pop("gmail_oauth_state", None)
    if not state or state != request.GET.get("state"):
        messages.error(request, "Falha de segurança na autenticação do Gmail.")
        return redirect("candidates:gmail")
    if request.GET.get("error"):
        messages.error(request, "A conexão com o Gmail foi recusada.")
        return redirect("candidates:gmail")

    client_config = {
        "web": {
            "client_id": settings.GMAIL_CLIENT_ID,
            "client_secret": settings.GMAIL_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }
    flow = Flow.from_client_config(
        client_config,
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        redirect_uri=settings.GMAIL_REDIRECT_URI,
        state=state,
    )
    try:
        flow.fetch_token(authorization_response=request.build_absolute_uri())
    except Exception:
        messages.error(request, "Não foi possível concluir a autorização.")
        return redirect("candidates:gmail")

    credentials = flow.credentials
    try:
        from googleapiclient.discovery import build

        profile = build(
            "gmail",
            "v1",
            credentials=credentials,
            cache_discovery=False,
        ).users().getProfile(userId="me").execute()
    except Exception:
        messages.error(request, "Não foi possível validar a conta conectada do Gmail.")
        return redirect("candidates:gmail")

    mailbox = (profile.get("emailAddress") or "").strip().lower()
    mailbox_domain = mailbox.rsplit("@", 1)[-1] if "@" in mailbox else ""
    from django.conf import settings
    if not mailbox or mailbox_domain not in settings.GOOGLE_AUTHORIZED_DOMAINS:
        messages.error(request, "A caixa Gmail precisa pertencer a um domínio corporativo autorizado.")
        return redirect("candidates:gmail")

    integration, _ = EmailIntegration.objects.get_or_create(
        provider="gmail",
        user=request.user,
    )
    integration.access_token = encrypt_token(credentials.token or "")
    integration.refresh_token = encrypt_token(credentials.refresh_token or "")
    integration.expires_at = credentials.expiry.replace(tzinfo=datetime.timezone.utc) if credentials.expiry else None
    integration.status = "connected"
    integration.error_message = ""
    integration.external_account = mailbox
    integration.save()
    messages.success(request, "Gmail conectado.")
    return redirect("candidates:gmail")


@login_required
@require_http_methods(["POST"])
def gmail_disconnect(request):
    integration = EmailIntegration.objects.filter(user=request.user, provider="gmail").first()
    if integration:
        integration.access_token = ""
        integration.refresh_token = ""
        integration.status = "disconnected"
        integration.external_account = ""
        integration.save()
    messages.success(request, "Gmail desconectado.")
    return redirect("candidates:gmail")


@login_required
@require_http_methods(["POST"])
def gmail_filter(request):
    integration = EmailIntegration.objects.filter(user=request.user, provider="gmail").first()
    if not integration:
        integration = EmailIntegration.objects.create(provider="gmail", user=request.user)
    integration.label_or_filter = request.POST.get("filter", "").strip()[:255]
    integration.save(update_fields=["label_or_filter"])
    messages.success(request, "Filtro do Gmail atualizado.")
    return redirect("candidates:gmail")


@login_required
@require_http_methods(["POST"])
def gmail_import(request):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)
    integration = EmailIntegration.objects.filter(user=request.user, provider="gmail").first()
    if not integration or not integration.access_token or integration.status != "connected":
        messages.error(request, "Conecte o Gmail antes de importar.")
        return redirect("candidates:gmail")

    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from django.utils import timezone
        from google.auth.transport.requests import Request

        credentials = Credentials(
            token=decrypt_token(integration.access_token),
            refresh_token=decrypt_token(integration.refresh_token),
        )
        if integration.expires_at:
            from django.utils import timezone as django_timezone
            if integration.expires_at <= django_timezone.now():
                credentials.refresh(Request())
                integration.access_token = encrypt_token(credentials.token or "")
                integration.expires_at = credentials.expiry
                integration.save(update_fields=["access_token", "expires_at"])
        service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
        query = integration.label_or_filter or "has:attachment"
        response = service.users().messages().list(userId="me", q=query, labelIds=["INBOX"], maxResults=50).execute()

        imported = 0
        ignored = 0
        for item in response.get("messages", []):
            message = service.users().messages().get(userId="me", id=item["id"]).execute()
            for part in message.get("payload", {}).get("parts", []) or []:
                filename = part.get("filename", "")
                extension = Path(filename).suffix.lower()
                if extension not in (".pdf", ".docx") or not part.get("body", {}).get("attachmentId"):
                    continue
                attachment = service.users().messages().attachments().get(
                    userId="me",
                    messageId=item["id"],
                    id=part["body"]["attachmentId"],
                ).execute()
                content = base64.urlsafe_b64decode(attachment["data"])
                digest = hashlib.sha256(content).hexdigest()
                existing = Resume.objects.filter(sha256=digest).first()
                if existing:
                    ignored += 1
                    continue

                if extension == ".pdf":
                    text = read_pdf(__import__("io").BytesIO(content))
                else:
                    text = read_docx(__import__("io").BytesIO(content))
                data = extract_basic(text)
                candidate = Candidate.objects.create(
                    name=data["name"] or re.sub(r"\.[^.]+$", "", filename),
                    email=data["email"],
                    phone=data["phone"],
                    skills=data["skills"],
                    origin="gmail",
                )
                candidate.original_file.save(filename, ContentFile(content), save=True)
                Resume.objects.create(
                    candidate=candidate,
                    file=candidate.original_file,
                    extracted_text=text,
                    original_name=re.sub(r"[^A-Za-z0-9_.-]", "_", filename),
                    file_type=extension.lstrip("."),
                    sha256=digest,
                )
                imported += 1

        integration.last_sync = timezone.now()
        integration.imported_count = imported
        integration.ignored_count = ignored
        integration.status = "connected"
        integration.error_message = ""
        integration.save()
        messages.success(request, f"Importação concluída: {imported} importado(s), {ignored} duplicado(s).")
    except Exception:
        integration.status = "error"
        integration.error_message = "Falha ao acessar a API do Gmail."
        integration.save()
        messages.error(request, "Não foi possível importar os currículos do Gmail.")

    return redirect("candidates:gmail")


@login_required
def microsoft_page(request):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)
    integration = EmailIntegration.objects.filter(user=request.user, provider="microsoft").first()
    return render(request, "candidates/microsoft.html", {"integration": integration})


@login_required
def microsoft_connect(request):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)
    from django.conf import settings
    import msal

    if not settings.MICROSOFT_CLIENT_ID or not settings.MICROSOFT_CLIENT_SECRET:
        messages.error(request, "Microsoft 365 OAuth não está configurado.")
        return redirect("candidates:microsoft")
    app = msal.ConfidentialClientApplication(
        settings.MICROSOFT_CLIENT_ID,
        authority=f"https://login.microsoftonline.com/{settings.MICROSOFT_TENANT_ID}",
        client_credential=settings.MICROSOFT_CLIENT_SECRET,
    )
    flow = app.initiate_auth_code_flow(
        scopes=["Mail.Read", "User.Read"],
        redirect_uri=settings.MICROSOFT_REDIRECT_URI,
    )
    if not flow:
        messages.error(request, "Não foi possível iniciar a conexão Microsoft.")
        return redirect("candidates:microsoft")
    request.session["microsoft_auth_flow"] = flow
    return redirect(flow["auth_uri"])


@login_required
def microsoft_callback(request):
    from django.conf import settings
    import msal

    flow = request.session.pop("microsoft_auth_flow", None)
    if not flow:
        messages.error(request, "Falha de segurança na autenticação Microsoft.")
        return redirect("candidates:microsoft")
    app = msal.ConfidentialClientApplication(
        settings.MICROSOFT_CLIENT_ID,
        authority=f"https://login.microsoftonline.com/{settings.MICROSOFT_TENANT_ID}",
        client_credential=settings.MICROSOFT_CLIENT_SECRET,
    )
    result = app.acquire_token_by_auth_code_flow(flow, request.GET)
    if "error" in result or not result.get("access_token"):
        messages.error(request, "Não foi possível concluir a autorização Microsoft.")
        return redirect("candidates:microsoft")
    integration, _ = EmailIntegration.objects.get_or_create(provider="microsoft", user=request.user)
    integration.access_token = encrypt_token(result["access_token"])
    integration.refresh_token = encrypt_token(result.get("refresh_token", ""))
    integration.external_account = request.user.email
    integration.status = "connected"
    integration.error_message = ""
    integration.save()
    messages.success(request, "Microsoft 365 conectado.")
    return redirect("candidates:microsoft")


@login_required
@require_http_methods(["POST"])
def microsoft_disconnect(request):
    integration = EmailIntegration.objects.filter(user=request.user, provider="microsoft").first()
    if integration:
        integration.access_token = ""
        integration.refresh_token = ""
        integration.status = "disconnected"
        integration.external_account = ""
        integration.save()
    messages.success(request, "Microsoft 365 desconectado.")
    return redirect("candidates:microsoft")


@login_required
@require_http_methods(["POST"])
def microsoft_import(request):
    if not _can_manage_candidates(request.user):
        return render(request, "403.html", status=403)
    integration = EmailIntegration.objects.filter(user=request.user, provider="microsoft").first()
    if not integration or not integration.access_token or integration.status != "connected":
        messages.error(request, "Conecte o Microsoft 365 antes de importar.")
        return redirect("candidates:microsoft")

    try:
        import requests
        from django.utils import timezone

        access_token = decrypt_token(integration.access_token)
        response = requests.get(
            "https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"$filter": "hasAttachments eq true", "$top": "50", "$expand": "attachments"},
            timeout=30,
        )
        if response.status_code == 401:
            raise RuntimeError("expired token")
        response.raise_for_status()

        imported = ignored = 0
        for message in response.json().get("value", []):
            for attachment in message.get("attachments", []):
                filename = attachment.get("name", "")
                extension = Path(filename).suffix.lower()
                content_b64 = attachment.get("contentBytes")
                if extension not in (".pdf", ".docx") or not content_b64:
                    continue
                content = base64.b64decode(content_b64)
                digest = hashlib.sha256(content).hexdigest()
                if Resume.objects.filter(sha256=digest).exists():
                    ignored += 1
                    continue
                text = read_pdf(__import__("io").BytesIO(content)) if extension == ".pdf" else read_docx(__import__("io").BytesIO(content))
                data = extract_basic(text)
                candidate = Candidate.objects.create(
                    name=data["name"] or re.sub(r"\.[^.]+$", "", filename),
                    email=data["email"],
                    phone=data["phone"],
                    skills=data["skills"],
                    origin="microsoft",
                )
                safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", filename)
                candidate.original_file.save(safe_name, ContentFile(content), save=True)
                Resume.objects.create(
                    candidate=candidate,
                    file=candidate.original_file,
                    extracted_text=text,
                    original_name=safe_name,
                    file_type=extension.lstrip("."),
                    sha256=digest,
                )
                imported += 1
        integration.last_sync = timezone.now()
        integration.imported_count = imported
        integration.ignored_count = ignored
        integration.status = "connected"
        integration.error_message = ""
        integration.save()
        messages.success(request, f"Importação Microsoft concluída: {imported} importado(s), {ignored} duplicado(s).")
    except Exception:
        integration.status = "error"
        integration.error_message = "Falha ao acessar a API Microsoft Graph."
        integration.save()
        messages.error(request, "Não foi possível importar os currículos do Microsoft 365.")
    return redirect("candidates:microsoft")