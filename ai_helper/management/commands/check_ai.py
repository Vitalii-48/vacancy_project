from asgiref.sync import async_to_sync
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ai_helper.client import ask_ai
from ai_helper.exceptions import AIError


class Command(BaseCommand):
    help = "Send one test message to the AI provider: shows whether the key and the model work"

    def handle(self, *args, **options):
        if not settings.AI_API_KEY:
            raise CommandError("AI_API_KEY порожній.")
        if not settings.AI_MODEL:
            raise CommandError("AI_MODEL порожній.")

        self.stdout.write(f"Модель: {settings.AI_MODEL}")
        try:
            answer = async_to_sync(ask_ai)([{"role": "user", "content": "Скажи одне слово: привіт."}])
        except AIError as e:
            # The real reason is in the log lines above this message.
            raise CommandError(f"{e} Причину дивіться у логах вище.") from None
        self.stdout.write(self.style.SUCCESS(f"Відповідь AI: {answer}"))
