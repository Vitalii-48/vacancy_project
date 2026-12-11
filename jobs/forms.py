from django import forms

from accounts.text import PROFILE_MAX_LENGTH, clean_resume_text


class ResumeForm(forms.Form):
    # The outer max_length is only a cheap guard against huge input.
    # The real limit is checked AFTER cleaning (browsers and servers count line breaks differently).
    resume_text = forms.CharField(
        required=False,
        max_length=PROFILE_MAX_LENGTH * 5,
        widget=forms.Textarea(attrs={"rows": 12, "cols": 80, "maxlength": PROFILE_MAX_LENGTH}),
    )

    def clean_resume_text(self):
        text = clean_resume_text(self.cleaned_data["resume_text"])
        if len(text) > PROFILE_MAX_LENGTH:
            raise forms.ValidationError(f"Максимум {PROFILE_MAX_LENGTH} символів.")
        return text


class QuestionForm(forms.Form):
    # A textarea, not an input: Enter must not submit the form (it would press "Проаналізувати").
    question = forms.CharField(
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3, "cols": 80}),
    )