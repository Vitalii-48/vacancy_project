import pytest

from accounts.forms import RegisterForm


@pytest.mark.django_db
def test_form_email_lower():
    form = RegisterForm(data={
        "username": "tester",
        "email": "TEST@GMAIL.COM",
        "password1": "TestPass123!",
        "password2": "TestPass123!",
    })

    assert form.is_valid() is True
    assert form.cleaned_data["email"] == "test@gmail.com"


@pytest.mark.django_db
def test_form_duplicate_email(user):
    form = RegisterForm(data={
        "username": "tester",
        "email": "TEST@GMAIL.COM",
        "password1": "TestPass123!",
        "password2": "TestPass123!",
    })

    assert form.is_valid() is False
    assert "email" in form.errors
