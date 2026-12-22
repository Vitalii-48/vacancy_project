from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import CallbackQuery, Message
from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model

from telegram_bot.models import TelegramLink
from telegram_bot.middlewares import NOT_LINKED_TEXT, AuthMiddleware

User = get_user_model()

TG_ID = 111111


@pytest.fixture
def user():
    return User.objects.create_user(
        username="test", email="test@gmail.com", password="testpass",
    )


def make_message():
    """A fake Message. spec makes isinstance(event, Message) true."""
    event = MagicMock(spec=Message)
    event.answer = AsyncMock()
    return event


def make_callback():
    """A fake CallbackQuery (a click on a button)."""
    event = MagicMock(spec=CallbackQuery)
    event.answer = AsyncMock()
    return event


def run_middleware(handler, event, data):
    """Run the async middleware from a normal (sync) test."""
    middleware = AuthMiddleware()

    async def run():
        return await middleware(handler, event, data)

    return async_to_sync(run)()


@pytest.mark.django_db
def test_linked_user_reaches_the_handler(user):
    TelegramLink.objects.create(user=user, telegram_id=TG_ID)
    handler = AsyncMock(return_value="handled")
    event = make_message()
    data = {"event_from_user": SimpleNamespace(id=TG_ID)}

    result = run_middleware(handler, event, data)

    assert result == "handled"
    handler.assert_awaited_once_with(event, data)
    assert data["user"] == user  # the handler receives the site user


@pytest.mark.django_db
def test_unlinked_user_is_stopped_on_message():
    handler = AsyncMock()
    event = make_message()
    data = {"event_from_user": SimpleNamespace(id=TG_ID)}

    result = run_middleware(handler, event, data)

    assert result is None
    handler.assert_not_awaited()
    event.answer.assert_awaited_once_with(NOT_LINKED_TEXT)


@pytest.mark.django_db
def test_unlinked_user_is_stopped_on_button_click():
    handler = AsyncMock()
    event = make_callback()
    data = {"event_from_user": SimpleNamespace(id=TG_ID)}

    result = run_middleware(handler, event, data)

    assert result is None
    handler.assert_not_awaited()
    # A button click is answered with a popup.
    event.answer.assert_awaited_once_with(NOT_LINKED_TEXT, show_alert=True)


@pytest.mark.django_db
def test_inactive_user_is_stopped(user):
    TelegramLink.objects.create(user=user, telegram_id=TG_ID)
    user.is_active = False
    user.save()
    handler = AsyncMock()
    event = make_message()
    data = {"event_from_user": SimpleNamespace(id=TG_ID)}

    run_middleware(handler, event, data)

    handler.assert_not_awaited()


@pytest.mark.django_db
def test_update_without_telegram_user_is_stopped():
    handler = AsyncMock()
    event = make_message()

    run_middleware(handler, event, data={})

    handler.assert_not_awaited()
