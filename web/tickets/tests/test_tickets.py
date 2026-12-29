import io
from datetime import timedelta
from unittest import mock

from azure.core.exceptions import ServiceRequestError
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from tickets.models import Ticket


def image_bytes(fmt="JPEG", size=(40, 30)):
    buffer = io.BytesIO()
    Image.new("RGB", size, "teal").save(buffer, fmt)
    return buffer.getvalue()


class Base(TestCase):
    def setUp(self):
        self.student = User.objects.create_user("ana", password="parola-lunga-1")
        self.other = User.objects.create_user("dan", password="parola-lunga-1")
        self.admin = User.objects.create_superuser("sef", password="parola-lunga-1")
        patcher = mock.patch("tickets.services.storage")
        self.storage = patcher.start()
        self.addCleanup(patcher.stop)
        self.client.force_login(self.student)

    def submit(self, content=None, name="poza.jpg", **overrides):
        data = {"title": "Proiector stricat", "room": "Amf. Haret", "category": "equipment"} | overrides
        data["photo"] = SimpleUploadedFile(name, image_bytes() if content is None else content, "image/jpeg")
        return self.client.post(reverse("ticket_create"), data)

    def ticket(self, **kwargs):
        defaults = dict(author=self.student, title="T", room="R", category="other", photo_blob="x.jpg")
        return Ticket.objects.create(**(defaults | kwargs))


class CreateTests(Base):
    def test_saves_blob_row_history_and_message(self):
        response = self.submit()
        ticket = Ticket.objects.get()
        self.assertRedirects(response, reverse("ticket_detail", args=[ticket.pk]))
        self.assertEqual((ticket.author, ticket.status, ticket.photo_state), (self.student, "new", "pending"))
        self.assertEqual(ticket.history.count(), 1)
        self.assertEqual(self.storage.upload_photo.call_args.args[0], ticket.photo_blob)
        self.storage.enqueue_photo.assert_called_once_with(ticket.pk, ticket.photo_blob)

    def assertRejected(self, response, text):
        self.assertContains(response, text, status_code=422)
        self.assertFalse(Ticket.objects.exists())
        self.storage.upload_photo.assert_not_called()

    def test_rejects_pdf_renamed_to_jpg(self):
        self.assertRejected(self.submit(b"%PDF-1.7 fals"), "nu este o imagine validă")

    def test_rejects_truncated_image(self):
        self.assertRejected(self.submit(image_bytes(size=(400, 300))[:900]), "nu este o imagine validă")

    def test_rejects_gif(self):
        self.assertRejected(self.submit(image_bytes("GIF")), "Format neacceptat")

    def test_extension_comes_from_content(self):
        self.submit(image_bytes("PNG"), name="poza.jpg")
        self.assertTrue(Ticket.objects.get().photo_blob.endswith(".png"))

    @override_settings(MAX_PHOTO_BYTES=100)
    def test_rejects_large_file(self):
        self.assertRejected(self.submit(), "depășește 5 MB")

    @override_settings(MAX_PHOTO_PIXELS=100)
    def test_rejects_too_many_pixels(self):
        self.assertRejected(self.submit(), "Rezoluția")

    def test_requires_title(self):
        self.assertRejected(self.submit(title=""), "obligatoriu")

    def test_storage_down_creates_nothing(self):
        self.storage.upload_photo.side_effect = ServiceRequestError("jos")
        self.assertEqual(self.submit().status_code, 503)
        self.assertFalse(Ticket.objects.exists())

    def test_database_error_removes_blob(self):
        with mock.patch("tickets.services.StatusChange.objects.create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.submit()
        self.assertFalse(Ticket.objects.exists())
        self.storage.delete_photo.assert_called_once()

    def test_queue_down_keeps_ticket_and_requeue_recovers(self):
        self.storage.enqueue_photo.side_effect = ServiceRequestError("jos")
        self.assertEqual(self.submit().status_code, 302)
        Ticket.objects.update(created_at=timezone.now() - timedelta(hours=1))
        self.storage.enqueue_photo.reset_mock(side_effect=True)
        call_command("requeue_pending", stdout=io.StringIO())
        self.storage.enqueue_photo.assert_called_once()


class AccessTests(Base):
    def test_login_required(self):
        self.client.logout()
        for name in ("ticket_list", "ticket_create"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 302)

    def test_student_cannot_see_others_ticket_or_photo(self):
        ticket = self.ticket(author=self.other, title="Secretul lui Dan")
        self.assertNotContains(self.client.get(reverse("ticket_list")), "Secretul lui Dan")
        self.assertEqual(self.client.get(reverse("ticket_detail", args=[ticket.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("ticket_photo", args=[ticket.pk, "original"])).status_code, 404)

    def test_admin_sees_all_and_filters(self):
        self.ticket(title="Alfa")
        self.ticket(title="Beta", status="resolved")
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("ticket_list")), "Alfa")
        response = self.client.get(reverse("ticket_list"), {"status": "resolved"})
        self.assertContains(response, "Beta")
        self.assertNotContains(response, "Alfa")


class StatusTests(Base):
    def change(self, ticket, status, **extra):
        return self.client.post(reverse("ticket_status", args=[ticket.pk]), {"status": status} | extra, follow=True)

    def test_student_forbidden(self):
        ticket = self.ticket()
        self.assertEqual(self.change(ticket, "in_progress").status_code, 403)

    def test_full_flow_keeps_history(self):
        ticket = self.ticket()
        self.client.force_login(self.admin)
        self.change(ticket, "in_progress", comment="Am comandat becul")
        self.change(ticket, "resolved")
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, "resolved")
        self.assertEqual([h.status for h in ticket.history.all()], ["in_progress", "resolved"])

    def test_cannot_skip_a_step(self):
        ticket = self.ticket()
        self.client.force_login(self.admin)
        self.assertContains(self.change(ticket, "resolved"), "Nu se poate trece")
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, "new")


class OperationsTests(Base):
    def test_health(self):
        # Host necunoscut, ca în verificările interne din App Service.
        self.assertEqual(self.client.get("/healthz", headers={"host": "169.254.1.1"}).status_code, 200)

    def test_health_reports_database_failure(self):
        with mock.patch("tickets.middleware.connection") as connection:
            connection.cursor.side_effect = RuntimeError
            self.assertEqual(self.client.get("/healthz").status_code, 503)

    def test_fault_page_hidden_unless_enabled_for_admin(self):
        self.client.force_login(self.admin)
        with override_settings(FAULT_INJECTION=False):
            self.assertEqual(self.client.get(reverse("fault")).status_code, 404)
        with override_settings(FAULT_INJECTION=True):
            with self.assertRaises(RuntimeError):
                self.client.get(reverse("fault"))
            self.client.force_login(self.student)
            self.assertEqual(self.client.get(reverse("fault")).status_code, 404)
