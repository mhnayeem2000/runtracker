from django import forms

from apps.accounts.services import sanitize_image

from .models import GearProduct


class GearProductImageForm(forms.ModelForm):
    def clean_image(self):
        image = self.cleaned_data["image"]
        if image and hasattr(image, "content_type"):
            return sanitize_image(image)
        return image


class GearProductAdminForm(GearProductImageForm):
    class Meta:
        model = GearProduct
        fields = "__all__"


class GearProductCreateForm(GearProductImageForm):
    class Meta:
        model = GearProduct
        fields = ("title", "image", "price", "description", "is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
        self.fields["is_active"].widget.attrs["class"] = "form-check-input"
