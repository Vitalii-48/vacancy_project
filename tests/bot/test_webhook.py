import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from django.urls import reverse

from telegram_bot import webhook as webhook_views

SECRET = "test-secret"
SECRET_HEADER = "HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN"
VALID_UPDATE = json.dumps({"update_id": 1})


@pytest.fixture(autouse=True)
def webhook_secret(settings):
    settings.TELEGRAM_WEBHOOK_SECRET = SECRET


@pytest.fixture
def fake_bot(monkeypatch):
    """Replace the real bot, so nothing goes to Telegram."""
    bot = SimpleNamespace(session=SimpleNamespace(close=AsyncMock()))
    monkeypatch.setattr(webhook_views, "create_bot", lambda: bot)
    return bot


@pytest.fixture
def fake_dp(monkeypatch):
    """Replace the real dispatcher, so no handler runs."""
    dp = SimpleNamespace(feed_update=AsyncMock())
    monkeypatch.setattr(webhook_views, "dp", dp)
    return dp


def post(client, body, secret=SECRET):
    extra = {SECRET_HEADER: secret} if secret is not None else {}
    return client.post(
        reverse("telegram_webhook"),
        data=body,
        content_type="application/json",
        **extra,
    )


def test_rejects_request_without_secret(client):
    assert post(client, VALID_UPDATE, secret=None).status_code == 403


def test_rejects_wrong_secret(client):
    assert post(client, VALID_UPDATE, secret="wrong").status_code == 403


def test_non_english_secret_gives_403(client):
    assert post(client, VALID_UPDATE, secret="секрет").status_code == 403


def test_rejects_all_when_secret_is_not_set(client, settings):
    settings.TELEGRAM_WEBHOOK_SECRET = ""

    assert post(client, VALID_UPDATE, secret="").status_code == 403


def test_get_is_not_allowed(client):
    response = client.get(reverse("telegram_webhook"))

    assert response.status_code == 405


def test_rejects_body_that_is_not_json(client):
    assert post(client, "this is not json").status_code == 400


def test_rejects_json_that_is_not_an_update(client):
    assert post(client, json.dumps({})).status_code == 400


def test_sends_update_to_the_bot(client, fake_bot, fake_dp):
    response = post(client, VALID_UPDATE)

    assert response.status_code == 200
    fake_dp.feed_update.assert_awaited_once()
    bot, update = fake_dp.feed_update.await_args.args
    assert bot is fake_bot
    assert update.update_id == 1
    fake_bot.session.close.assert_awaited_once()


def test_handler_error_still_returns_200(client, fake_bot, fake_dp):
    fake_dp.feed_update.side_effect = RuntimeError("boom")

    response = post(client, VALID_UPDATE)

    assert response.status_code == 200
    fake_bot.session.close.assert_awaited_once()


def test_every_request_gets_its_own_bot(settings):
    """A shared Bot would be closed by one request while another one still uses it."""
    from telegram_bot.bot import create_bot

    settings.TELEGRAM_BOT_TOKEN = "123456:abc"

    assert create_bot() is not create_bot()
