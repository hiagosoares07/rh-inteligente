from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from django.contrib.auth.forms import PasswordResetForm

from .models import AccountProfile, AccessRequest, AuditLog, Candidate, EmailIntegration, Movement, Resume


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "vacancy", "current_stage", "archived", "created_at")
    search_fields = ("name", "email", "skills")
    list_filter = ("archived", "vacancy")


@admin.register(AccessRequest)
class AccessRequestAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "role", "status", "created_at")
    list_filter = ("status",)
    actions = ("approve_access_requests",)

    @admin.action(description="Aprovar solicitações selecionadas")
    def approve_access_requests(self, request, queryset):
        user_model = get_user_model()
        recruiter_group, _ = Group.objects.get_or_create(name="Recrutador")
        for access_request in queryset.filter(status="pending"):
            user = user_model.objects.filter(email__iexact=access_request.email).first()
            if user is None:
                user = user_model.objects.create_user(
                    username=access_request.email,
                    email=access_request.email,
                    first_name=access_request.name,
                )
                user.set_unusable_password()
                user.save()
            user.groups.add(recruiter_group)
            if not user.has_usable_password():
                reset_form = PasswordResetForm({"email": access_request.email})
                if reset_form.is_valid():
                    reset_form.save(
                        request=request,
                        use_https=request.is_secure(),
                        from_email=None,
                        email_template_name="registration/password_reset_email.html",
                        subject_template_name="registration/password_reset_subject.txt",
                    )
            access_request.status = "approved"
            access_request.approver = request.user
            access_request.approved_at = timezone.now()
            access_request.save()


admin.site.register(Resume)
admin.site.register(Movement)
admin.site.register(EmailIntegration)
admin.site.register(AccountProfile)
admin.site.register(AuditLog)
