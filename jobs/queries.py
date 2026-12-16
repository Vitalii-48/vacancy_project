from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef

from .models import UserVacancy, Vacancy, ParseRun
from .sources import ALL_SOURCES, LOCAL_ONLY_NOTE, LOCAL_SOURCES

# Allowed values of the status filter.
VALID_STATUSES = {"all", "applied", "unapplied", "irrelevant"}


def get_vacancies(user=None, source: str | None = None, status: str = "all"):
    """Vacancies, newest first. A logged-in user can filter by status."""
    qs = Vacancy.objects.all()
    if source:
        qs = qs.filter(source=source)

    # A guest has no statuses, so no status filter.
    if user is None or not user.is_authenticated:
        return qs

    states = UserVacancy.objects.filter(user=user, vacancy=OuterRef("pk"))
    qs = qs.annotate(
        user_applied=Exists(states.filter(applied=True)),
        user_irrelevant=Exists(states.filter(is_irrelevant=True)),
    )

    if status == "applied":
        return qs.filter(user_applied=True)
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