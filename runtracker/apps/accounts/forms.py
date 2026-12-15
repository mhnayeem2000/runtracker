from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import UserProfile
from .services import sanitize_image

User = get_user_model()


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=60, required=False)

    class Meta:
        model = User
        fields = ("username", "first_name", "email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        qs = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("This email is already used.")
        return email


class ProfileForm(forms.ModelForm):
    date_of_birth = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    weekly_goal_km = forms.IntegerField(
        min_value=1, max_value=300, required=False,
        label="Weekly distance goal (km)",
        help_text="Your dashboard tracks completed runs against this target.",
        widget=forms.NumberInput(attrs={"min": 1, "max": 300, "step": 1}),
    )

    class Meta:
        model = UserProfile
        fields = ("profile_picture", "date_of_birth", "gender", "bio", "preferred_unit", "weekly_goal_km",
                  "height_cm", "weight_kg", "hide_start_end", "privacy_zone_meters")
        widgets = {"bio": forms.Textarea(attrs={"rows": 3})}

    def clean_weekly_goal_km(self):
        value = self.cleaned_data.get("weekly_goal_km")
        return value if value is not None else self.instance.weekly_goal_km

    def clean_height_cm(self):
        value = self.cleaned_data["height_cm"]
        if value is not None and not 100 <= value <= 250:
            raise forms.ValidationError("Enter a height between 100 and 250 cm.")
        return value

    def clean_weight_kg(self):
        value = self.cleaned_data["weight_kg"]
        if value is not None and not 20 <= value <= 400:
            raise forms.ValidationError("Enter a weight between 20 and 400 kg.")
        return value

    def clean_privacy_zone_meters(self):
        v = self.cleaned_data["privacy_zone_meters"]
        if v > 2000:
            raise forms.ValidationError("Maximum is 2000 m.")
        return v

    def clean_profile_picture(self):
        pic = self.cleaned_data.get("profile_picture")
        if pic and hasattr(pic, "content_type"):  # a fresh upload
            return sanitize_image(pic)
        return pic
