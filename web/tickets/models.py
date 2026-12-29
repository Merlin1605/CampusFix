from django.conf import settings
from django.db import models


class Ticket(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Nouă"
        IN_PROGRESS = "in_progress", "În lucru"
        RESOLVED = "resolved", "Rezolvată"

    class Category(models.TextChoices):
        ELECTRIC = "electric", "Electric"
        HEATING = "heating", "Încălzire"
        EQUIPMENT = "equipment", "Echipamente"
        FURNITURE = "furniture", "Mobilier"
        OTHER = "other", "Altele"

    class PhotoState(models.TextChoices):
        PENDING = "pending", "În procesare"
        READY = "ready", "Procesată"
        FAILED = "failed", "Procesare eșuată"

    # Singurele treceri de status permise.
    TRANSITIONS = {
        Status.NEW: [Status.IN_PROGRESS],
        Status.IN_PROGRESS: [Status.RESOLVED],
        Status.RESOLVED: [Status.IN_PROGRESS],
    }

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="tickets")
    title = models.CharField("titlu", max_length=120)
    room = models.CharField("sală", max_length=40)
    category = models.CharField("categorie", max_length=20, choices=Category.choices)
    description = models.TextField("descriere", max_length=2000, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)

    photo_blob = models.CharField(max_length=100, editable=False)
    # Următoarele două coloane sunt scrise de Azure Function.
    thumbnail_blob = models.CharField(max_length=100, blank=True, default="", editable=False)
    photo_state = models.CharField(
        max_length=20, choices=PhotoState.choices, default=PhotoState.PENDING, editable=False
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"])]
        verbose_name = "sesizare"
        verbose_name_plural = "sesizări"

    def __str__(self):
        return f"#{self.pk} {self.title}"

    @property
    def next_statuses(self):
        return [self.Status(s) for s in self.TRANSITIONS[self.status]]


class StatusChange(models.Model):
    """Istoricul statusurilor: cine a schimbat, când și cu ce comentariu."""

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="history")
    status = models.CharField(max_length=20, choices=Ticket.Status.choices)
    comment = models.CharField(max_length=300, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["changed_at", "pk"]
