from django import forms

from .models import GroupCompetition, RunningGroup


class GroupForm(forms.ModelForm):
    class Meta:
        model = RunningGroup
        fields = ("name", "description", "is_private")
        labels = {"is_private": "Private (invitation only, hidden from non-members)"}
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class InviteForm(forms.Form):
    email = forms.EmailField()


class CompetitionForm(forms.ModelForm):
    class Meta:
        model = GroupCompetition
        fields = ("name", "metric", "starts_on", "ends_on")
        widgets = {"starts_on": forms.DateInput(attrs={"type": "date"}),
                   "ends_on": forms.DateInput(attrs={"type": "date"})}

    def clean(self):
        d = super().clean()
        if d.get("starts_on") and d.get("ends_on") and d["ends_on"] < d["starts_on"]:
            raise forms.ValidationError("End date must be after the start date.")
        return d
