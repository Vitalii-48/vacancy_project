from .models import Vacancy

# No browser needed: the site and the bot may start them (and `run_web`).
WEB_SOURCES = (Vacancy.Source.DOU.value, Vacancy.Source.JOOBLE.value)
# Need a real browser (Chrome): only `run_all` on the owner's computer starts them.
LOCAL_SOURCES = (Vacancy.Source.ROBOTA.value, Vacancy.Source.WORK.value)
# Web first. This order is used in lists and as the default for a guest.
ALL_SOURCES = WEB_SOURCES + LOCAL_SOURCES

LOCAL_ONLY_NOTE = "лише локально"


def sources_label(sources) -> str:
    """Names for buttons and texts: 'DOU.ua і Jooble'."""
    return " і ".join(Vacancy.Source(s).label for s in sources)
