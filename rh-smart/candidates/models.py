from django.conf import settings
from django.db import models

from vacancies.models import Stage, Vacancy


class Candidate(models.Model):
    name = models.CharField("nome", max_length=200)
    email = models.EmailField("e-mail", blank=True)
    phone = models.CharField("telefone", max_length=50, blank=True)
    city = models.CharField("cidade", max_length=100, blank=True)
    summary = models.TextField("resumo", blank=True)
    experience_years = models.PositiveSmallIntegerField("anos de experiência", default=0)
    education = models.CharField("formação", max_length=300, blank=True)
    skills = models.TextField("competências", blank=True)
    original_file = models.FileField("arquivo original", upload_to="resumes/%Y/%m/", blank=True)
    origin = models.CharField("origem", max_length=30, default="manual")
    vacancy = models.ForeignKey(Vacancy, verbose_name="vaga", on_delete=models.SET_NULL, null=True, blank=True, related_name="candidates")
    current_stage = models.ForeignKey(Stage, verbose_name="etapa atual", on_delete=models.SET_NULL, null=True, blank=True, related_name="candidates")
    archived = models.BooleanField("arquivado", default=False)
    created_at = models.DateTimeField("data de criação", auto_now_add=True)
    updated_at = models.DateTimeField("data de atualização", auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class Resume(models.Model):
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="resumes")
    file = models.FileField("arquivo", upload_to="resumes/%Y/%m/")
    extracted_text = models.TextField("texto extraído", blank=True)
    original_name = models.CharField("nome original", max_length=255)
    file_type = models.CharField("tipo", max_length=20)
    sha256 = models.CharField("hash SHA-256", max_length=64, db_index=True)
    imported_at = models.DateTimeField("data de importação", auto_now_add=True)

    class Meta:
        unique_together = ("candidate", "sha256")
        ordering = ["-imported_at"]


class Movement(models.Model):
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="movements")
    vacancy = models.ForeignKey(Vacancy, on_delete=models.CASCADE, related_name="movements")
    previous_stage = models.ForeignKey(Stage, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    current_stage = models.ForeignKey(Stage, on_delete=models.PROTECT, related_name="+")
    responsible = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    observation = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class AccessRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        APPROVED = "approved", "Aprovado"
        REJECTED = "rejected", "Recusado"

    name = models.CharField("nome", max_length=200)
    email = models.EmailField("e-mail")
    role = models.CharField("cargo", max_length=200)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_access_requests")
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class EmailIntegration(models.Model):
    class Provider(models.TextChoices):
        GMAIL = "gmail", "Gmail"
        MICROSOFT = "microsoft", "Microsoft 365"

    class Status(models.TextChoices):
        DISCONNECTED = "disconnected", "Desconectado"
        CONNECTED = "connected", "Conectado"
        ERROR = "error", "Erro"

    provider = models.CharField(max_length=20, choices=Provider.choices)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="email_integrations")
    external_account = models.EmailField(blank=True)
    access_token = models.TextField(blank=True)
    refresh_token = models.TextField(blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    label_or_filter = models.CharField(max_length=255, blank=True)
    last_sync = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DISCONNECTED)
    imported_count = models.PositiveIntegerField(default=0)
    ignored_count = models.PositiveIntegerField(default=0)
    error_message = models.CharField(max_length=500, blank=True)

    class Meta:
        unique_together = ("provider", "user")


class AuditLog(models.Model):
    action = models.CharField(max_length=100)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    candidate = models.ForeignKey(Candidate, on_delete=models.SET_NULL, null=True, blank=True)
    detail = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class AccountProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="smarth_profile")
    google_subject = models.CharField(max_length=255, blank=True)