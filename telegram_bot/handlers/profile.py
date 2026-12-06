from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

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