from jobs.models import Vacancy
from jobs.parsers.registry import ALL_PARSERS, LOCAL_PARSERS, WEB_PARSERS
from jobs.queries import get_available_sources
from jobs.sources import LOCAL_SOURCES, WEB_SOURCES


def test_every_source_has_a_parser():
    assert set(WEB_PARSERS) == set(WEB_SOURCES)
    assert set(LOCAL_PARSERS) == set(LOCAL_SOURCES)
    assert set(ALL_PARSERS) == set(Vacancy.Source.values)


def test_source_is_web_or_local_not_both():
    assert not set(WEB_SOURCES) & set(LOCAL_SOURCES)


def test_list_shows_all_sources_and_marks_local():
    sources = dict(get_available_sources())

    assert set(sources) == set(Vacancy.Source.values)
    assert "лише локально" in sources["Work.ua"]
    assert "лише локально" in sources["Robota.ua"]
    assert "лише локально" not in sources["DOU.ua"]
