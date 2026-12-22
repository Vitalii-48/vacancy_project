import asyncio

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.urls import reverse

from telegram_bot.bot import create_bot, setup_commands


class Command(BaseCommand):
    help = "Tell Telegram where to send updates (webhook)"

    def add_arguments(self, parser):
        parser.add_argument("base_url", help="Site address, e.g. https://vacancy-project.onrender.com")

    def handle(self, *args, **options):
        base_url = options["base_url"].rstrip("/")
        if not base_url.startswith("https://"):
            raise CommandError("Telegram accepts only https addresses.")
        if not settings.TELEGRAM_WEBHOOK_SECRET:
            raise CommandError("TELEGRAM_WEBHOOK_SECRET is empty.")

        url = base_url + reverse("telegram_webhook")
        asyncio.run(self._set(url))
        self.stdout.write(self.style.SUCCESS(f"Webhook set: {url}"))

    async def _set(self, url):
        bot = create_bot()
        try:
            await bot.set_webhook(
                url,
                secret_token=settings.TELEGRAM_WEBHOOK_SECRET,
                # We use only messages and button clicks.
                allowed_updates=["message", "callback_query"],
            )
            await setup_commands(bot)  # menu list
        finally:
            await bot.session.close()
