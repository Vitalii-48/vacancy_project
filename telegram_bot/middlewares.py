from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async

from telegram_bot.queries import get_user_by_telegram_id
from telegram_bot.constants import NOT_LINKED_TEXT


class AuthMiddleware(BaseMiddleware):
    """Find the site user by Telegram ID. Stop if there is none."""

    async def __call__(self, handler, event, data):
        tg_user = data.get("event_from_user")

        user = None
        if tg_user is not None:
            user = await sync_to_async(get_user_by_telegram_id)(tg_user.id)

        if user is None:
            if isinstance(event, CallbackQuery):
                await event.answer(NOT_LINKED_TEXT, show_alert=True)
            elif isinstance(event, Message):
                await event.answer(NOT_LINKED_TEXT)
            return None

        data["user"] = user
        return await handler(event, data)
