import pytest

from accounts.forms import RegisterForm


@pytest.mark.django_db
def test_email_is_saved_in_lowercase():
    form = RegisterForm(data={
        "username": "tester",
        "email": "TEST@GMAIL.COM",
        "password1": "TestPass123!",
        "password2": "TestPass123!",
    })

    assert form.is_valid() is True
    assert form.cleaned_data["email"] == "test@gmail.com"


@pytest.mark.django_db
def test_same_email_is_rejected(user):
    form = RegisterForm(data={
        "username": "tester",
        "email": "TEST@GMAIL.COM",
        "password1": "TestPass123!",
        "password2": "TestPass123!",
    })

    assert form.is_valid() is False
    assert "email" in form.errors
