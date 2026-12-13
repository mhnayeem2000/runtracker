from django import forms

from apps.groups.selectors import groups_for

from .models import RunningActivity


class ActivityEditForm(forms.ModelForm):
    class Meta:
        model = RunningActivity
        fields = ("title", "visibility", "group")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group"].queryset = groups_for(user)
        self.fields["group"].required = False
        self.fields["visibility"].choices = [c for c in RunningActivity.VISIBILITY_CHOICES
                                             if c[0] != RunningActivity.VIS_PUBLIC]

    def clean(self):
        d = super().clean()
        if d.get("visibility") == "group" and not d.get("group"):
            raise forms.ValidationError("Choose a group to share this run with.")
        return d


class DateFilterForm(forms.Form):
    date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
