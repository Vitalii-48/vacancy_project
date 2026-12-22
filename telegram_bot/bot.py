from aiogram import Bot, Dispatcher
from django.conf import settings

from .constants import COMMANDS
from .handlers import profile, start, vacancies


def create_bot() -> Bot:
    """Create a NEW bot object. It sends messages to Telegram.

    Not cached on purpose: every Bot owns one HTTP session, and the caller closes it.
    A shared Bot would be closed by one request while another request still uses it.
    """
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
