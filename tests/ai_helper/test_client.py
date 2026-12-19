from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import httpx

from groq import GroqError, RateLimitError

from ai_helper import client as client_module
from ai_helper.client import TRUNCATED_NOTE, ask_ai
from ai_helper.exceptions import AIError

MESSAGES = [{"role": "user", "content": "hi"}]


@pytest.fixture(autouse=True)
def configured(settings):
    settings.AI_API_KEY = "test-key"
    settings.AI_MODEL = "test-model"


def make_response(text, finish_reason="stop"):
    choice = SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=finish_reason)
    return SimpleNamespace(choices=[choice])


def use_fake_groq(monkeypatch, create):
    """Replace the Groq client, so nothing goes to the network."""
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(client_module, "Groq", lambda **kwargs: fake)


def test_returns_the_clean_answer(monkeypatch):
    use_fake_groq(monkeypatch, Mock(return_value=make_response("  Привіт  ")))

    assert ask_ai(MESSAGES) == "Привіт"


def test_marks_an_answer_cut_by_the_token_limit(monkeypatch):
    use_fake_groq(monkeypatch, Mock(return_value=make_response("Half", finish_reason="length")))

    assert ask_ai(MESSAGES) == "Half" + TRUNCATED_NOTE


def test_empty_answer_is_an_error(monkeypatch):
    use_fake_groq(monkeypatch, Mock(return_value=make_response("")))

    with pytest.raises(AIError):
        ask_ai(MESSAGES)


def test_not_configured_does_not_call_the_provider(settings, monkeypatch):
    settings.AI_MODEL = ""
    groq = Mock()
    monkeypatch.setattr(client_module, "Groq", groq)

    with pytest.raises(AIError):
        ask_ai(MESSAGES)

    groq.assert_not_called()


def test_provider_error_is_hidden_from_the_user(monkeypatch):
    use_fake_groq(monkeypatch, Mock(side_effect=GroqError("secret details")))

    with pytest.raises(AIError) as error:
        ask_ai(MESSAGES)

    assert "secret" not in str(error.value)


def test_rate_limit_has_its_own_message(monkeypatch):
    response = httpx.Response(429, request=httpx.Request("POST", "https://api.groq.com"))
    error = RateLimitError("too many requests", response=response, body=None)
    use_fake_groq(monkeypatch, Mock(side_effect=error))

    with pytest.raises(AIError, match="перевантажений"):
        ask_ai(MESSAGES)