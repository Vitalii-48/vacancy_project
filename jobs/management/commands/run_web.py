from django.core.management.base import BaseCommand

from jobs.sources import WEB_SOURCES

from ._runner import run_and_report


class Command(BaseCommand):
    help = "Run the web parsers (no browser needed)"

    def handle(self, *args, **options):
        run_and_report(self, WEB_SOURCES)
