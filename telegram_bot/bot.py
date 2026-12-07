from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand
from django.conf import settings
from functools import lru_cache

from .handlers import profile, start, vacancies


COMMANDS = [
    BotCommand(command="vacancies", description="Вакансії"),
    BotCommand(command="me", description="Мій акаунт"),
    BotCommand(command="start", description="Підключити акаунт"),
    BotCommand(command="unlink", description="Відключити акаунт"),
]

@lru_cache(maxsize=1)  # the dispatcher is made once, every next call returns the same one
def create_bot() -> Bot:
    """Create the bot object. It sends messages to Telegram."""
    return Bot(token=settings.TELEGRAM_BOT_TOKEN)


def create_dispatcher() -> Dispatcher:
    """Create the dispatcher and connect all routers to it."""
    dp = Dispatcher()
    dp.include_router(start.router)
    dp.include_router(profile.router)
    dp.include_router(vacancies.router)
    return dp


async def setup_commands(bot: Bot) -> None:
    """Send the menu list to Telegram. Telegram remembers it."""
    await bot.set_my_commands(COMMANDS)