import logging

from django.conf import settings
from groq import Groq, GroqError

from .constants import AI_MAX_TOKENS
from .exceptions import AIError

logger = logging.getLogger(__name__)

UNAVAILABLE = "AI зараз недоступний. Спробуйте пізніше."


def ask_ai(messages: list[dict]) -> str:
    """Send the chat to Groq. Any problem becomes a short AIError."""
    if not (settings.AI_API_KEY and settings.AI_MODEL):
        logger.error("AI is not configured (AI_API_KEY / AI_MODEL)")
        raise AIError(UNAVAILABLE)

    client = Groq(
        api_key=settings.AI_API_KEY,
        timeout=settings.AI_TIMEOUT,
        max_retries=1,
    )
    try:
        response = client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=messages,
            temperature=0.2,
            max_tokens=AI_MAX_TOKENS,
        )
    except GroqError:
        # Details go to the log only. The user sees a short text.
        logger.exception("AI request failed")
        raise AIError(UNAVAILABLE) from None

    answer = response.choices[0].message.content if response.choices else ""
    if not (answer or "").strip():
        logger.error("AI returned an empty answer")
        raise AIError(UNAVAILABLE)
    return answer.strip()