from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message
from asgiref.sync import sync_to_async

from telegram_bot.exceptions import LinkError
from telegram_bot.services import unlink_telegram
from telegram_bot.middlewares import AuthMiddleware

router = Router()
router.message.filter(F.chat.type == "private")
# Every handler in this router is protected.
router.message.middleware(AuthMiddleware())
router.callback_query.middleware(AuthMiddleware())


@router.message(Command("me"))
async def cmd_me(message: Message, user):
    """Show who the bot thinks you are. For testing the middleware."""
    await message.answer(f"Ви увійшли як {user.username}.")


@router.message(Command("unlink"))
async def cmd_unlink(message: Message, user):
    """Unlink this Telegram from the site account."""
    try:
        await sync_to_async(unlink_telegram)(user)
    except LinkError as e:
        await message.answer(str(e))  # our own text, safe to show
        return
    await message.answer("Telegram відключено від акаунта.")
