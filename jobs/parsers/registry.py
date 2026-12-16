from jobs.models import Vacancy
from jobs.parsers.dou import fetch_dou_rss
from jobs.parsers.jooble import fetch_joobl
from jobs.parsers.robota import fetch_robota
from jobs.parsers.work import fetch_work

# Run from the site (buttons, bot) and by run_web. Need no browser.
WEB_PARSERS = {
    Vacancy.Source.JOOBLE.value: fetch_joobl,
    Vacancy.Source.DOU.value: fetch_dou_rss,
}

# Need a real browser. Run only on your computer, by run_all.
LOCAL_PARSERS = {
    Vacancy.Source.ROBOTA.value: fetch_robota,
    Vacancy.Source.WORK.value: fetch_work,
}

# Everything together: for run_all and for the list of sources.
ALL_PARSERS = {**WEB_PARSERS, **LOCAL_PARSERS}