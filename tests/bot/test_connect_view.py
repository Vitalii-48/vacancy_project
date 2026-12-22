import hashlib

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from telegram_bot.models import TelegramLink, TelegramLinkToken

User = get_user_model()

URL_NAME = "telegram_connect"


@pytest.fixture
def user():
    return User.objects.create_user(
        username="test", email="test@gmail.com", password="testpass",
    )


@pytest.mark.django_db
def test_guest_is_sent_to_login(client):
    response = client.get(reverse(URL_NAME))

    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


@pytest.mark.django_db
def test_guest_cannot_create_token(client):
    response = client.post(reverse(URL_NAME))

    assert response.status_code == 302
    assert TelegramLinkToken.objects.count() == 0


@pytest.mark.django_db
def test_get_shows_page_and_creates_no_token(client, user):
    client.force_login(user)

    response = client.get(reverse(URL_NAME))

    assert response.status_code == 200
    assert response.context["is_linked"] is False
    assert response.context["link_url"] is None
    # A page view must not change data. Only POST creates a token.
    assert TelegramLinkToken.objects.count() == 0


@pytest.mark.django_db
def test_post_creates_token_and_shows_link(client, user, settings):
    settings.TELEGRAM_BOT_USERNAME = "test_bot"
    client.force_login(user)

    response = client.post(reverse(URL_NAME))

    link_url = response.context["link_url"]
    assert link_url.startswith("https://t.me/test_bot?start=")
    # The token from the link must match the hash saved in the database.
    token = link_url.split("start=")[1]
    row = TelegramLinkToken.objects.get(user=user)
    assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()


@pytest.mark.django_db
def test_linked_user_gets_no_new_token(client, user):
    TelegramLink.objects.create(user=user, telegram_id=111111)
    client.force_login(user)

    response = client.post(reverse(URL_NAME))

    assert response.status_code == 200
    assert response.context["is_linked"] is True
    assert response.context["link_url"] is None
    assert TelegramLinkToken.objects.count() == 0


@pytest.mark.django_db
def test_unlink_removes_link(client, user):
    TelegramLink.objects.create(user=user, telegram_id=111111)
    client.force_login(user)

    response = client.post(reverse("telegram_unlink"))

    assert response.status_code == 302
    assert not TelegramLink.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_unlink_get_is_not_allowed(client, user):
    TelegramLink.objects.create(user=user, telegram_id=111111)
    client.force_login(user)

    response = client.get(reverse("telegram_unlink"))

    assert response.status_code == 405
    assert TelegramLink.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_guest_cannot_unlink(client):
    response = client.post(reverse("telegram_unlink"))

    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))
