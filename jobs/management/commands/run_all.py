from django.core.management.base import BaseCommand

from jobs.sources import ALL_SOURCES

from ._runner import run_and_report


class Command(BaseCommand):
    help = "Run ALL parsers, including Work.ua and Robota.ua (needs Chrome: run it on your own computer)"

    def handle(self, *args, **options):
        run_and_report(self, ALL_SOURCES)
