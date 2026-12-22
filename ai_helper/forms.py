from django import forms

from accounts.text import PROFILE_MAX_LENGTH, clean_resume_text

from .constants import MAX_VACANCY_TEXT


class ResumeForm(forms.Form):
    # The outer max_length is only a cheap guard against huge input.
    # The real limit is checked AFTER cleaning (browsers and servers count line breaks differently).
    resume_text = forms.CharField(
        required=False,
        max_length=PROFILE_MAX_LENGTH * 5,
        widget=forms.Textarea(attrs={"rows": 12, "cols": 80, "maxlength": PROFILE_MAX_LENGTH}),
    )

    # Optional: the user pastes the vacancy description. It is never saved.
    vacancy_text = forms.CharField(
        required=False,
        max_length=MAX_VACANCY_TEXT * 3,  # cheap guard against huge input
        widget=forms.Textarea(attrs={"rows": 8, "cols": 80, "maxlength": MAX_VACANCY_TEXT}),
    )

    def clean_resume_text(self):
        text = clean_resume_text(self.cleaned_data["resume_text"])
        if len(text) > PROFILE_MAX_LENGTH:
            raise forms.ValidationError(f"Максимум {PROFILE_MAX_LENGTH} символів.")
        return text

    def clean_vacancy_text(self):
        # The text of an ad is public: no contact cleaning, only normal line breaks.
        text = self.cleaned_data["vacancy_text"].replace("\r\n", "\n").replace("\r", "\n").strip()
        if len(text) > MAX_VACANCY_TEXT:
            raise forms.ValidationError(f"Максимум {MAX_VACANCY_TEXT} символів.")
        return text


class QuestionForm(forms.Form):
    # A textarea, not an input: Enter must not submit the form (it would press "Проаналізувати").
    question = forms.CharField(
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3, "cols": 80}),
    )
