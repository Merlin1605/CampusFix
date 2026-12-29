import warnings

from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from PIL import Image

from .models import Ticket

# Formatul e stabilit din conținutul fișierului, nu din extensie sau din Content-Type.
PHOTO_FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"), "WEBP": ("webp", "image/webp")}


class TicketForm(forms.ModelForm):
    photo = forms.FileField(
        label="Poză",
        help_text="JPG, PNG sau WEBP, maximum 5 MB.",
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        error_messages={"required": "Adaugă o poză cu problema.", "empty": "Fișierul este gol."},
    )

    class Meta:
        model = Ticket
        fields = ["title", "room", "category", "description"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Proiectorul nu pornește"}),
            "room": forms.TextInput(attrs={"placeholder": "Amf. Haret"}),
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def clean_photo(self):
        photo = self.cleaned_data["photo"]
        if photo.size > settings.MAX_PHOTO_BYTES:
            raise forms.ValidationError("Poza depășește 5 MB.", code="too_large")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", Image.DecompressionBombWarning)
                with Image.open(photo) as image:
                    fmt, (width, height) = image.format, image.size
                    if fmt in PHOTO_FORMATS and width * height <= settings.MAX_PHOTO_PIXELS:
                        image.load()  # decodare completă: prinde și fișierele trunchiate
        except Exception:
            raise forms.ValidationError(
                "Fișierul nu este o imagine validă, chiar dacă are extensie de imagine.", code="invalid_image"
            )
        if fmt not in PHOTO_FORMATS:
            raise forms.ValidationError("Format neacceptat. Folosește JPG, PNG sau WEBP.", code="bad_format")
        if width * height > settings.MAX_PHOTO_PIXELS:
            raise forms.ValidationError("Rezoluția pozei este prea mare.", code="too_many_pixels")
        photo.seek(0)
        self.photo_extension, self.photo_content_type = PHOTO_FORMATS[fmt]
        return photo


class StatusForm(forms.Form):
    status = forms.ChoiceField(choices=Ticket.Status.choices)
    comment = forms.CharField(max_length=300, required=False)


class RegisterForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        fields = ("username",)
