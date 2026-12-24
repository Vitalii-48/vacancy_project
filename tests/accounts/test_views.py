import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse


User = get_user_model()


@pytest.mark.django_db
def test_logged_in_user_goes_home(client, user):
    client.force_login(user)
    response = client.get(reverse("register"))

    assert response.status_code == 302
    assert response.url == reverse("home")


@pytest.mark.django_db
def test_guest_can_open_register_page(client):
    response = client.get(reverse("register"))

    assert response.status_code == 200


@pytest.mark.django_db
def test_register_also_logs_in(client):
    response = client.post(reverse("register"), {
    "username": "newuser",
    "email": "new@gmail.com",
    "password1": "TestPass123!",
    "password2": "TestPass123!",
})

    assert response.status_code == 302
    assert response.url == reverse("home")
    assert User.objects.filter(username="newuser").exists()
    assert response.wsgi_request.user.is_authenticated is True


@pytest.mark.django_db
def test_email_is_required(client):
    response = client.post(reverse("register"), {
        "username": "newuser",
        "email": "",
        "password1": "TestPass123!",
        "password2": "TestPass123!",
    })

    assert response.status_code == 200
    assert "email" in response.context["form"].errors
    assert not User.objects.filter(username="newuser").exists()
