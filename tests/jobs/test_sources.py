from jobs.models import Vacancy
from jobs.parsers.registry import ALL_PARSERS, LOCAL_PARSERS, WEB_PARSERS
from jobs.queries import get_available_sources
from jobs.sources import LOCAL_SOURCES, WEB_SOURCES


def test_registry_matches_source_groups():
    assert set(WEB_PARSERS) == set(WEB_SOURCES)
    assert set(LOCAL_PARSERS) == set(LOCAL_SOURCES)
    assert set(ALL_PARSERS) == set(Vacancy.Source.values)


def test_groups_do_not_overlap():
    assert not set(WEB_SOURCES) & set(LOCAL_SOURCES)


def test_source_list_has_every_source_and_marks_local_ones():
    sources = dict(get_available_sources())

    assert set(sources) == set(Vacancy.Source.values)
    assert "лише локально" in sources["Work.ua"]
    assert "лише локально" in sources["Robota.ua"]
    assert "лише локально" not in sources["DOU.ua"]
