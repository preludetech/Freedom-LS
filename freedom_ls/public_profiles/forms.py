from django import forms

from freedom_ls.public_profiles.models import PublicProfile


class AboutForm(forms.ModelForm):
    class Meta:
        model = PublicProfile
        fields = ["blurb", "open_to_work"]
        labels = {"blurb": "Blurb", "open_to_work": "Open to work"}
