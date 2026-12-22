import asyncio

from django.core.management.base import BaseCommand

from telegram_bot.bot import create_bot, create_dispatcher, setup_commands


class Command(BaseCommand):
    help = "Run the Telegram bot with polling (local use only)"

    requires_system_checks = []

    def handle(self, *args, **options):
        asyncio.run(self._run())

    async def _run(self):
        bot = create_bot()
        dp = create_dispatcher()
        try:
            await setup_commands(bot)
            await dp.start_polling(bot)
        finally:
            await bot.session.close()  # always close the connection
