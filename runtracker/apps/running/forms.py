from datetime import datetime

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from apps.groups.selectors import groups_for

from .models import RunningActivity, RunningGear


class ActivityEditForm(forms.ModelForm):
    class Meta:
        model = RunningActivity
        fields = ("title", "visibility", "group", "gear")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group"].queryset = groups_for(user)
        self.fields["group"].required = False
        gears = RunningGear.objects.filter(user=user, gear_type=RunningGear.SHOES) if user else RunningGear.objects.none()
        if self.instance.gear_id:
            gears = gears.filter(Q(is_retired=False) | Q(pk=self.instance.gear_id))
        else:
            gears = gears.filter(is_retired=False)
        self.fields["gear"].queryset = gears
        self.fields["gear"].required = False
        self.fields["visibility"].choices = [c for c in RunningActivity.VISIBILITY_CHOICES
                                             if c[0] != RunningActivity.VIS_PUBLIC]

    def clean(self):
        d = super().clean()
        if d.get("visibility") == "group" and not d.get("group"):
            raise forms.ValidationError("Choose a group to share this run with.")
        return d


class RunningGearForm(forms.ModelForm):
    target_distance_km = forms.IntegerField(
        required=False, min_value=200, max_value=2000, initial=700,
        label="Replace shoes after (km)",
        widget=forms.NumberInput(attrs={
            "class": "form-control", "min": 200, "max": 2000, "step": 50,
        }),
    )

    class Meta:
        model = RunningGear
        fields = ("name", "gear_type", "target_distance_km")
        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control", "placeholder": "e.g. Daily trainers, race watch",
            }),
            "gear_type": forms.Select(attrs={"class": "form-select"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        gear_type = cleaned_data.get("gear_type")
        if self.instance.pk and gear_type and gear_type != self.instance.gear_type and self.instance.runs.exists():
            self.add_error("gear_type", "A gear type cannot be changed after the item is assigned to a run.")
        if gear_type == RunningGear.SHOES:
            if cleaned_data.get("target_distance_km") is None:
                self.add_error("target_distance_km", "Set a mileage limit for your shoes.")
        else:
            cleaned_data["target_distance_km"] = None
        return cleaned_data


class DateFilterForm(forms.Form):
    date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))


class HistoryMonthForm(forms.Form):
    month = forms.CharField(required=False, max_length=7)

    def clean_month(self):
        value = self.cleaned_data["month"]
        if not value:
            return None
        try:
            month = datetime.strptime(value, "%Y-%m").date().replace(day=1)
        except ValueError as exc:
            raise ValidationError("Choose a valid calendar month.") from exc
        if month.strftime("%Y-%m") != value or month > timezone.localdate().replace(day=1):
            raise ValidationError("Choose a valid calendar month.")
        return month
