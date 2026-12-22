import pytest
from django.core.management import call_command

from jobs import services
from jobs.exceptions import ParserError
from jobs.models import ParseRun, Vacancy
from jobs.sources import ALL_SOURCES, WEB_SOURCES

WORK = Vacancy.Source.WORK.value


@pytest.fixture
def fake_parsers(monkeypatch):
    """Every parser returns nothing: no network, no browser."""
    for source in list(services.ALL_PARSERS):
        monkeypatch.setitem(services.ALL_PARSERS, source, lambda days: [])


@pytest.mark.django_db
def test_run_web_runs_only_web_sources(fake_parsers):
    call_command("run_web")

    assert set(ParseRun.objects.values_list("source", flat=True)) == set(WEB_SOURCES)


@pytest.mark.django_db
def test_run_all_runs_every_source(fake_parsers):
    call_command("run_all")

    assert set(ParseRun.objects.values_list("source", flat=True)) == set(ALL_SOURCES)


@pytest.mark.django_db
def test_a_failed_source_does_not_stop_the_others(fake_parsers, monkeypatch):
    def broken(days):
        raise ParserError("boom")

    monkeypatch.setitem(services.ALL_PARSERS, WORK, broken)

    call_command("run_all")

    assert ParseRun.objects.count() == len(ALL_SOURCES)
    assert ParseRun.objects.get(source=WORK).status == ParseRun.Status.FAILED
