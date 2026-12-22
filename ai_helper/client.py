import logging

from django.conf import settings
from openai import AsyncOpenAI, OpenAIError, RateLimitError

from .constants import AI_MAX_TOKENS
from .exceptions import AIError

logger = logging.getLogger(__name__)

UNAVAILABLE = "AI зараз недоступний. Спробуйте пізніше."
TRUNCATED_NOTE = "\n\n(Відповідь обрізано через ліміт довжини.)"
BUSY = "AI зараз перевантажений. Спробуйте за хвилину."


async def ask_ai(messages: list[dict]) -> str:
    """Send the chat to the AI provider. Any problem becomes a short AIError."""
    if not (settings.AI_API_KEY and settings.AI_MODEL):
        logger.error("AI is not configured (AI_API_KEY / AI_MODEL)")
        raise AIError(UNAVAILABLE)

    # OpenAI-compatible API: Groq, OpenRouter and others differ only by AI_BASE_URL.
    # The async client does not block the server while it waits for the provider.
    try:
        async with AsyncOpenAI(
            api_key=settings.AI_API_KEY,
            base_url=settings.AI_BASE_URL,
            timeout=settings.AI_TIMEOUT,
            max_retries=1,
        ) as client:
            response = await client.chat.completions.create(
                model=settings.AI_MODEL,
                messages=messages,
                temperature=0.2,
                max_tokens=AI_MAX_TOKENS,
            )
    except RateLimitError:
        logger.warning("AI rate limit reached")
        raise AIError(BUSY) from None
    except OpenAIError:
        # Details go to the log only. The user sees a short text.
        logger.exception("AI request failed")
        raise AIError(UNAVAILABLE) from None

    choice = response.choices[0] if response.choices else None
    answer = ((choice.message.content if choice else "") or "").strip()
    if not answer:
        logger.error("AI returned an empty answer")
        raise AIError(UNAVAILABLE)
    if choice.finish_reason == "length":
        # The model ran out of tokens (a reasoning model spends some of them on thinking).
        logger.warning("AI answer was cut by max_tokens")
        answer += TRUNCATED_NOTE
    return answer
