import hmac
import json
import logging

from aiogram.types import Update
from django.conf import settings
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from pydantic import ValidationError

from .bot import create_bot, create_dispatcher

logger = logging.getLogger(__name__)

# One dispatcher for the whole process. Routers can be connected only once.
dp = create_dispatcher()


@csrf_exempt  # Telegram is not a browser, it has no CSRF token
@require_POST
async def telegram_webhook(request):
    """Take one update from Telegram and give it to aiogram."""
    # Check the secret first. Compare in constant time.
    expected = settings.TELEGRAM_WEBHOOK_SECRET
    received = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    # Compare bytes: compare_digest raises TypeError for a str with non-ASCII characters,
    # and a strange header must give 403, not a server error.
    if not expected or not hmac.compare_digest(received.encode(), expected.encode()):
        return HttpResponseForbidden()

    try:
        update = Update.model_validate(json.loads(request.body))
    except (ValueError, ValidationError):
        return HttpResponseBadRequest()

    bot = create_bot()  # a new bot for this request only
    try:
        await dp.feed_update(bot, update)
    except Exception:
        # Always answer 200. Otherwise Telegram sends the same update again and again.
        logger.exception("Error while handling update %s", update.update_id)
    finally:
        await bot.session.close()  # close the connection of this request

    return HttpResponse("ok")
