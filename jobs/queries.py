from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone

from jobs.models import Vacancy, UserVacancy, ParseRun
from jobs.sources import LOCAL_ONLY_NOTE, LOCAL_SOURCES, ALL_SOURCES

# Allowed values of the status filter.
VALID_STATUSES = {"all", "applied", "unapplied", "irrelevant"}


# Period filter of the list: key -> (label for people, days back).
# "Today and yesterday" is 1 day back.
PERIODS = {
    "two_days": ("Сьогодні і вчора", 1),
    "week": ("7 днів", 7),
    "two_weeks": ("14 днів", 14),
    "month": ("30 днів", 30),
}
DEFAULT_PERIOD = "week"


def _within_days(qs, days: int | None):
    """Keep vacancies of the last `days` days (by the date people see)."""
    if days is None:
        return qs
    cutoff = timezone.localdate() - timedelta(days=days)
    return qs.filter(list_date__gte=cutoff)


def get_vacancies(user=None, source: str | None = None, status: str = "all", days: int | None = None):
    """Vacancies, newest first. A logged-in user can filter by status.

    The date is the publication date, or the date we saved the vacancy if it is unknown.
    """
    qs = Vacancy.objects.annotate(
        list_date=Coalesce("published_on", TruncDate("created_at"))
    )
    if source:
        qs = qs.filter(source=source)
    qs = qs.order_by("-list_date", "-created_at")

    # A guest has no statuses, so no status filter.
    if user is None or not user.is_authenticated:
        return _within_days(qs, days)

    states = UserVacancy.objects.filter(user=user, vacancy=OuterRef("pk"))
    qs = qs.annotate(
        user_applied=Exists(states.filter(applied=True)),
        user_irrelevant=Exists(states.filter(is_irrelevant=True)),
    )

    if status == "applied":
        # No period here: a vacancy I applied to must not disappear from the list.
        return qs.filter(user_applied=True)

    qs = _within_days(qs, days)
    if status == "unapplied":
        return qs.filter(user_applied=False, user_irrelevant=False)
    if status == "irrelevant":
        return qs.filter(user_irrelevant=True)
    # "all": hide the irrelevant ones.
    return qs.filter(user_irrelevant=False)


def get_available_sources() -> list[tuple[str, str]]:
    """ALL sources, web ones first: [(value, label), ...].

    Local sources are always listed (you can view them), with a note in the label.
    """
    labels = dict(Vacancy.Source.choices)
    return [
        (value, f"{labels[value]} · {LOCAL_ONLY_NOTE}" if value in LOCAL_SOURCES else labels[value])
        for value in ALL_SOURCES
    ]


def get_last_run(source: str):
    """Latest parse run of a source, or None."""
    return ParseRun.objects.filter(source=source).first()


def get_vacancy_page(user, source, status, page, per_page=8):
    """Return (vacancies, page number, total pages) for one page."""
    paginator = Paginator(get_vacancies(user, source, status), per_page)
    page_obj = paginator.get_page(page)
    return list(page_obj), page_obj.number, paginator.num_pages


def get_vacancy(user, vacancy_id: int):
    """One vacancy with the user's status flags, or None."""
    states = UserVacancy.objects.filter(user=user, vacancy=OuterRef("pk"))
    return (
        Vacancy.objects.filter(pk=vacancy_id)
        .annotate(
            user_applied=Exists(states.filter(applied=True)),
            user_irrelevant=Exists(states.filter(is_irrelevant=True)),
        )
        .first()
    )
