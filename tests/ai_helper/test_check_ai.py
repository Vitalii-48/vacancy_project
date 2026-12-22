from io import StringIO
from unittest.mock import AsyncMock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from ai_helper.exceptions import AIError

ASK = "ai_helper.management.commands.check_ai.ask_ai"


def test_shows_the_model_and_the_answer(settings, monkeypatch):
    settings.AI_API_KEY = "key"
    settings.AI_MODEL = "test-model"
    monkeypatch.setattr(ASK, AsyncMock(return_value="привіт"))
    out = StringIO()

    call_command("check_ai", stdout=out)

    assert "test-model" in out.getvalue()
    assert "привіт" in out.getvalue()


def test_fails_when_the_model_is_empty(settings):
    settings.AI_API_KEY = "key"
    settings.AI_MODEL = ""

    with pytest.raises(CommandError, match="AI_MODEL"):
        call_command("check_ai")


def test_fails_when_the_ai_is_unavailable(settings, monkeypatch):
    settings.AI_API_KEY = "key"
    settings.AI_MODEL = "test-model"
    monkeypatch.setattr(ASK, AsyncMock(side_effect=AIError("AI зараз недоступний.")))

    with pytest.raises(CommandError, match="недоступний"):
        call_command("check_ai")
