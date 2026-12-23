from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from asgiref.sync import async_to_sync
from openai import OpenAIError, RateLimitError

from ai_helper import client as client_module
from ai_helper.client import TRUNCATED_NOTE, ask_ai
from ai_helper.exceptions import AIError

MESSAGES = [{"role": "user", "content": "hi"}]


def ask(messages=MESSAGES):
    """ask_ai is async: the tests call it through async_to_sync."""
    return async_to_sync(ask_ai)(messages)


@pytest.fixture(autouse=True)
def configured(settings):
    settings.AI_API_KEY = "test-key"
    settings.AI_BASE_URL = "https://api.example.com/v1"
    settings.AI_MODEL = "test-model"


def make_response(text, finish_reason="stop"):
    choice = SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish_reason)
    return SimpleNamespace(choices=[choice])


class FakeClient:
    """Looks like AsyncOpenAI: an async context manager with chat.completions.create."""

    def __init__(self, create):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        return False


def use_fake_openai(monkeypatch, create):
    """Replace the OpenAI client, so nothing goes to the network."""
    monkeypatch.setattr(client_module, "AsyncOpenAI", lambda **kwargs: FakeClient(create))


def test_base_url_is_passed_to_the_client(monkeypatch):
    received = {}

    def fake_client(**kwargs):
        received.update(kwargs)
        return FakeClient(AsyncMock(return_value=make_response("ok")))

    monkeypatch.setattr(client_module, "AsyncOpenAI", fake_client)

    ask()

    assert received["base_url"] == "https://api.example.com/v1"


def test_returns_the_clean_answer(monkeypatch):
    use_fake_openai(monkeypatch, AsyncMock(return_value=make_response("  Привіт  ")))

    assert ask() == "Привіт"


def test_marks_an_answer_cut_by_the_token_limit(monkeypatch):
    response = make_response("Half", finish_reason="length")
    use_fake_openai(monkeypatch, AsyncMock(return_value=response))

    assert ask() == "Half" + TRUNCATED_NOTE


def test_empty_answer_is_an_error(monkeypatch):
    use_fake_openai(monkeypatch, AsyncMock(return_value=make_response("")))

    with pytest.raises(AIError):
        ask()


def test_not_configured_does_not_call_the_provider(settings, monkeypatch):
    settings.AI_MODEL = ""
    provider = AsyncMock()
    monkeypatch.setattr(client_module, "AsyncOpenAI", provider)

    with pytest.raises(AIError):
        ask()

    provider.assert_not_called()


def test_provider_error_is_hidden_from_the_user(monkeypatch):
    use_fake_openai(monkeypatch, AsyncMock(side_effect=OpenAIError("secret details")))

    with pytest.raises(AIError) as error:
        ask()

    assert "secret" not in str(error.value)


def test_rate_limit_has_its_own_message(monkeypatch):
    response = httpx.Response(429, request=httpx.Request("POST", "https://api.example.com"))
    error = RateLimitError("too many requests", response=response, body=None)
    use_fake_openai(monkeypatch, AsyncMock(side_effect=error))

    with pytest.raises(AIError, match="перевантажений"):
        ask()
