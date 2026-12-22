from importlib import import_module

from jobs.models import Vacancy
from jobs.parsers.dou import fetch_dou_rss
from jobs.parsers.jooble import fetch_joobl


def _lazy(module_name: str, func_name: str):
    """Return a function that imports the parser only when it is called.

    Local parsers need selenium / playwright, which are not installed on the
    server. A lazy import keeps the site working without them.
    """

    def run(days: int):
        func = getattr(import_module(module_name), func_name)
        return func(days=days)

    return run


# Run from the site (buttons, bot) and by run_web. Need no browser.
WEB_PARSERS = {
    Vacancy.Source.JOOBLE.value: fetch_joobl,
    Vacancy.Source.DOU.value: fetch_dou_rss,
}

# Need a real browser. Run only on your computer, by run_all.
LOCAL_PARSERS = {
    Vacancy.Source.ROBOTA.value: _lazy("jobs.parsers.robota", "fetch_robota"),
    Vacancy.Source.WORK.value: _lazy("jobs.parsers.work", "fetch_work"),
}

# Everything together: for run_all and for the list of sources.
ALL_PARSERS = {**WEB_PARSERS, **LOCAL_PARSERS}
