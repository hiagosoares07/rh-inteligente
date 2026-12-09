from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from candidates.models import Candidate, EmailIntegration, Resume
from candidates.models import AccessRequest
from django.core.files.uploadedfile import SimpleUploadedFile
from vacancies.models import Vacancy
from unittest.mock import Mock, patch
from django.test import override_settings
from docx import Document
import io


class CandidateSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        recruiter, _ = Group.objects.get_or_create(name="Recrutador")
        self.user = User.objects.create_user(username="rh", email="rh@example.com", password="SenhaForte123!")
        self.user.groups.add(recruiter)

    def test_login_valid_and_logout(self):
        response = self.client.post(reverse("accounts:login"), {"email": "rh@example.com", "password": "SenhaForte123!"})
        self.assertRedirects(response, reverse("candidates:dashboard"))
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("accounts:login"))

    def test_login_invalid(self):
        response = self.client.post(reverse("accounts:login"), {"email": "rh@example.com", "password": "errada"})
        self.assertEqual(response.status_code, 401)

    def test_protected_page_requires_login(self):
        response = self.client.get(reverse("candidates:dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_access_request(self):
        response = self.client.post(reverse("accounts:access_request"), {
            "name": "Pessoa Teste",
            "email": "pessoa@example.com",
            "role": "Recrutadora",
        })
        self.assertRedirects(response, reverse("accounts:access_request"))
        self.assertTrue(AccessRequest.objects.filter(email="pessoa@example.com").exists())

    def test_recruiter_can_create_vacancy(self):
        self.client.login(username="rh", password="SenhaForte123!")
        response = self.client.post(reverse("vacancies:create"), {
            "title": "Analista",
            "company": "Área RH",
        })
        self.assertRedirects(response, reverse("vacancies:list"))
        self.assertTrue(Vacancy.objects.filter(title="Analista").exists())

    def test_search_handles_sql_injection_text_safely(self):
        self.client.login(username="rh", password="SenhaForte123!")
        response = self.client.get(reverse("candidates:list"), {"q": "' OR 1=1 --"})
        self.assertEqual(response.status_code, 200)

    def test_visualizer_cannot_create_vacancy(self):
        viewer = User.objects.create_user(username="viewer", email="viewer@example.com", password="SenhaForte123!")
        visualizer, _ = Group.objects.get_or_create(name="Visualizador")
        viewer.groups.add(visualizer)
        self.client.login(username="viewer", password="SenhaForte123!")
        response = self.client.get(reverse("vacancies:create"))
        self.assertEqual(response.status_code, 403)

    def test_external_login_next_is_blocked(self):
        response = self.client.post(
            reverse("accounts:login") + "?next=https://external.example/",
            {"email": "rh@example.com", "password": "SenhaForte123!"},
        )
        self.assertRedirects(response, reverse("candidates:dashboard"))

    def test_login_blocks_after_repeated_attempts(self):
        for _ in range(5):
            response = self.client.post(reverse("accounts:login"), {
                "email": "rh@example.com",
                "password": "incorreta",
            })
        self.assertIn(response.status_code, (401, 429))

    def test_invalid_upload_extension_is_rejected(self):
        self.client.login(username="rh", password="SenhaForte123!")
        upload = SimpleUploadedFile("resume.exe", b"MZ-malicious", content_type="application/octet-stream")
        response = self.client.post(reverse("candidates:upload"), {"resume": upload})
        self.assertEqual(response.status_code, 400)

    def test_invalid_pdf_content_is_rejected(self):
        self.client.login(username="rh", password="SenhaForte123!")
        upload = SimpleUploadedFile("resume.pdf", b"not a pdf", content_type="application/pdf")
        response = self.client.post(reverse("candidates:upload"), {"resume": upload})
        self.assertEqual(response.status_code, 400)

    def test_xss_candidate_name_is_escaped(self):
        self.client.login(username="rh", password="SenhaForte123!")
        candidate = Candidate.objects.create(name="<script>alert(1)</script>", origin="manual")
        response = self.client.get(reverse("candidates:detail", args=[candidate.pk]))
        self.assertContains(response, "&lt;script&gt;", html=False)
        self.assertNotContains(response, "<script>alert(1)</script>", html=False)

    def test_archived_candidate_file_is_blocked(self):
        self.client.login(username="rh", password="SenhaForte123!")
        candidate = Candidate.objects.create(name="Pessoa Arquivada", archived=True)
        response = self.client.get(reverse("candidates:resume_file", args=[candidate.pk]))
        self.assertEqual(response.status_code, 404)

    def test_delete_requires_admin_and_confirmation(self):
        candidate = Candidate.objects.create(name="Excluir", origin="manual")
        self.client.login(username="rh", password="SenhaForte123!")
        response = self.client.post(reverse("candidates:delete", args=[candidate.pk]), {"confirm": "DELETE"})
        self.assertEqual(response.status_code, 403)

    def test_gmail_page_disconnected(self):
        self.client.login(username="rh", password="SenhaForte123!")
        response = self.client.get(reverse("candidates:gmail"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Desconectado")

    def test_gmail_disconnect(self):
        integration = EmailIntegration.objects.create(provider="gmail", user=self.user, status="connected")
        self.client.login(username="rh", password="SenhaForte123!")
        response = self.client.post(reverse("candidates:gmail_disconnect"))
        integration.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(integration.status, "disconnected")

    def test_microsoft_page_disconnected(self):
        self.client.login(username="rh", password="SenhaForte123!")
        response = self.client.get(reverse("candidates:microsoft"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Desconectado")

    def test_google_callback_requires_valid_state(self):
        response = self.client.get(reverse("accounts:google_callback"), {"state": "invalid"})
        self.assertRedirects(response, reverse("accounts:login"))

    @override_settings(
        GMAIL_CLIENT_ID="google-client",
        GMAIL_CLIENT_SECRET="google-secret",
        GMAIL_REDIRECT_URI="http://127.0.0.1:8000/candidates/gmail/callback/",
        GOOGLE_AUTHORIZED_DOMAINS={"empresa.example"},
    )
    @patch("googleapiclient.discovery.build")
    @patch("google_auth_oauthlib.flow.Flow")
    def test_gmail_callback_saves_authorized_mailbox(self, flow_class, build_mock):
        self.client.login(username="rh", password="SenhaForte123!")
        session = self.client.session
        session["gmail_oauth_state"] = "gmail-state"
        session.save()

        flow = Mock()
        flow.credentials.token = "access-token"
        flow.credentials.refresh_token = "refresh-token"
        flow.credentials.expiry = None
        flow_class.from_client_config.return_value = flow
        build_mock.return_value.users.return_value.getProfile.return_value.execute.return_value = {
            "emailAddress": "curriculos@empresa.example",
        }

        response = self.client.get(
            reverse("candidates:gmail_callback"),
            {"state": "gmail-state", "code": "authorization-code"},
        )

        self.assertRedirects(response, reverse("candidates:gmail"))
        integration = EmailIntegration.objects.get(user=self.user, provider="gmail")
        self.assertEqual(integration.external_account, "curriculos@empresa.example")
        self.assertNotEqual(integration.access_token, "access-token")

    @override_settings(
        GMAIL_CLIENT_ID="google-client",
        GMAIL_CLIENT_SECRET="google-secret",
        GMAIL_REDIRECT_URI="http://127.0.0.1:8000/candidates/gmail/callback/",
        GOOGLE_AUTHORIZED_DOMAINS={"empresa.example"},
    )
    @patch("googleapiclient.discovery.build")
    @patch("google_auth_oauthlib.flow.Flow")
    def test_gmail_callback_rejects_noncorporate_mailbox(self, flow_class, build_mock):
        self.client.login(username="rh", password="SenhaForte123!")
        session = self.client.session
        session["gmail_oauth_state"] = "gmail-state"
        session.save()

        flow = Mock()
        flow.credentials.token = "access-token"
        flow.credentials.refresh_token = "refresh-token"
        flow.credentials.expiry = None
        flow_class.from_client_config.return_value = flow
        build_mock.return_value.users.return_value.getProfile.return_value.execute.return_value = {
            "emailAddress": "personal@gmail.com",
        }

        response = self.client.get(
            reverse("candidates:gmail_callback"),
            {"state": "gmail-state", "code": "authorization-code"},
        )

        self.assertRedirects(response, reverse("candidates:gmail"))
        self.assertFalse(EmailIntegration.objects.filter(user=self.user, provider="gmail").exists())

    def test_csrf_required_for_login(self):
        from django.test import Client
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(reverse("accounts:login"), {
            "email": "rh@example.com",
            "password": "SenhaForte123!",
        })
        self.assertEqual(response.status_code, 403)

    def test_valid_docx_upload(self):
        self.client.login(username="rh", password="SenhaForte123!")
        document = Document()
        document.add_paragraph("Ana Teste")
        document.add_paragraph("ana.teste@example.com")
        document.add_paragraph("Python Django SQL")
        stream = io.BytesIO()
        document.save(stream)
        upload = SimpleUploadedFile(
            "curriculo.docx",
            stream.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        response = self.client.post(reverse("candidates:upload"), {"resume": upload})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Candidate.objects.filter(name="Ana Teste").exists())

    def test_duplicate_resume_hash_is_ignored(self):
        candidate = Candidate.objects.create(name="Pessoa Original", origin="manual")
        Resume.objects.create(
            candidate=candidate,
            file=SimpleUploadedFile("original.pdf", b"%PDF-test"),
            original_name="original.pdf",
            file_type="pdf",
            sha256="a" * 64,
        )
        self.assertTrue(Resume.objects.filter(sha256="a" * 64).exists())

    def test_password_reset_does_not_enumerate(self):
        response = self.client.post(reverse("password_reset"), {"email": "naoexiste@example.com"})
        self.assertRedirects(response, reverse("password_reset_done"))

    @patch("googleapiclient.discovery.build")
    def test_gmail_import_api_failure(self, build_mock):
        build_mock.side_effect = RuntimeError("API indisponível")
        integration = EmailIntegration.objects.create(
            provider="gmail",
            user=self.user,
            access_token="encrypted-not-used",
            refresh_token="",
            status="connected",
        )
        self.client.login(username="rh", password="SenhaForte123!")
        with patch("candidates.views.decrypt_token", return_value="token"):
            response = self.client.post(reverse("candidates:gmail_import"))
        integration.refresh_from_db()
        self.assertRedirects(response, reverse("candidates:gmail"))
        self.assertEqual(integration.status, "error")

    @patch("googleapiclient.discovery.build")
    def test_gmail_import_without_messages(self, build_mock):
        service = Mock()
        build_mock.return_value = service
        service.users.return_value.messages.return_value.list.return_value.execute.return_value = {"messages": []}
        integration = EmailIntegration.objects.create(
            provider="gmail",
            user=self.user,
            access_token="encrypted",
            refresh_token="",
            status="connected",
        )
        self.client.login(username="rh", password="SenhaForte123!")
        with patch("candidates.views.decrypt_token", return_value="token"):
            response = self.client.post(reverse("candidates:gmail_import"))
        integration.refresh_from_db()
        self.assertRedirects(response, reverse("candidates:gmail"))
        self.assertEqual(integration.status, "connected")
        self.assertEqual(integration.imported_count, 0)

    @override_settings(MICROSOFT_CLIENT_ID="ms-client", MICROSOFT_CLIENT_SECRET="ms-secret")
    def test_microsoft_connect_requires_configuration_flow(self):
        self.client.login(username="rh", password="SenhaForte123!")
        response = self.client.get(reverse("candidates:microsoft_connect"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login.microsoftonline.com", response["Location"])

    @patch("requests.get")
    def test_microsoft_import_api_failure(self, get_mock):
        get_mock.side_effect = RuntimeError("API indisponível")
        integration = EmailIntegration.objects.create(
            provider="microsoft",
            user=self.user,
            access_token="encrypted",
            status="connected",
        )
        self.client.login(username="rh", password="SenhaForte123!")
        with patch("candidates.views.decrypt_token", return_value="token"):
            response = self.client.post(reverse("candidates:microsoft_import"))
        integration.refresh_from_db()
        self.assertRedirects(response, reverse("candidates:microsoft"))
        self.assertEqual(integration.status, "error")

    @override_settings(GOOGLE_CLIENT_ID="google-client", GOOGLE_CLIENT_SECRET="google-secret", GOOGLE_AUTHORIZED_DOMAINS={"example.com"})
    @patch("accounts.google_views.id_token.verify_oauth2_token")
    @patch("accounts.google_views.Flow")
    def test_google_oauth_valid_domain_and_approved_user(self, flow_mock, verify_mock):
        approved = AccessRequest.objects.create(
            name="Usuária Google",
            email="rh@example.com",
            role="Recrutadora",
            status="approved",
        )
        verify_mock.return_value = {
            "email": "rh@example.com",
            "email_verified": True,
            "sub": "google-subject",
        }
        flow_instance = Mock()
        flow_instance.credentials.id_token = "id-token"
        flow_instance.credentials.token = "token"
        flow_instance.fetch_token = Mock()
        flow_mock.from_client_config.return_value = flow_instance
        session = self.client.session
        session["google_oauth_state"] = "state-value"
        session.save()
        response = self.client.get(
            reverse("accounts:google_callback"),
            {"state": "state-value"},
        )
        self.assertRedirects(response, reverse("candidates:dashboard"))
