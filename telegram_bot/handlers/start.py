from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message
from asgiref.sync import sync_to_async

from telegram_bot.exceptions import LinkError
from telegram_bot.queries import get_user_by_telegram_id
from telegram_bot.services import confirm_link
from telegram_bot.constants import ABOUT_TEXT

router = Router()
router.message.filter(F.chat.type == "private")


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject):
    """Handle /start. With a token, it links the account."""
    if message.from_user is None:
        return

    token = command.args
    if not token:
        user = await sync_to_async(get_user_by_telegram_id)(message.from_user.id)
        if user:
            await message.answer(f"Ви вже увійшли як {user.username}.")
        else:
            await message.answer(
                "Щоб підключити акаунт, відкрийте посилання "
                "зі сторінки «Telegram» на сайті."
            )
        return

    try:
        user = await sync_to_async(confirm_link)(token, message.from_user.id)
    except LinkError as e:
        await message.answer(str(e))
        return

    await message.answer(f"Telegram підключено до акаунта {user.username}.")


@router.message(Command("about"))
async def cmd_about(message: Message):
    """Short help. Open for everyone, also for not linked users."""
    await message.answer(ABOUT_TEXT)
