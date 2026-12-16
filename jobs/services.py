import logging
import threading
from datetime import timedelta, datetime

from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from .constants import  CLEANUP_DAYS, DEFAULT_DAYS
from .exceptions import ParseNotAllowed, ParserError
from .models import ParseRun, UserVacancy, Vacancy
from .parsers.registry import ALL_PARSERS, WEB_PARSERS
from .sources import LOCAL_SOURCES

logger = logging.getLogger(__name__)

# What each button does with the two flags.
STATUS_FIELDS = {
    "applied": {"applied": True, "is_irrelevant": False},
    "irrelevant": {"applied": False, "is_irrelevant": True},
    "reset": {"applied": False, "is_irrelevant": False},
}

# Ttime for parser to work.
PARSE_TIMEOUT = timedelta(minutes=5)

# Period choices: key -> (label shown to the user, number of days back).
# Only these values are accepted, so nothing else can come from the form.
PERIODS = {
    "two_days": ("Сьогодні і вчора", 1),
    "week": ("7 днів", 7),
    "two_weeks": ("14 днів", 14),
    "month": ("Місяць (30 днів)", 30),
}
DEFAULT_PERIOD = next(
    key for key, (_, period_days) in PERIODS.items() if period_days == DEFAULT_DAYS
)
ALLOWED_DAYS = {period_days for _, period_days in PERIODS.values()}


@transaction.atomic
def ingest_vacancies(source: str, items: list[dict]) -> int:
    """Save new vacancies from a parser. Return how many are new."""
    # Remove duplicates inside the batch.
    unique = {item["link"]: item for item in items}

    # One query: which links are already in the database.
    existing = set(
        Vacancy.objects.filter(link__in=unique).values_list("link", flat=True)
    )
    new = [
        Vacancy(
            source=source,
            link=link,
            title=item["title"][:255],
            company=item["company"][:255],
            location=item.get("location", "Remote")[:255],
        )
        for link, item in unique.items()
        if link not in existing
    ]
    # One query for all new vacancies; ignore_conflicts skips duplicates.
    Vacancy.objects.bulk_create(new, ignore_conflicts=True)
    logger.info("Source %s: received %d, new %d", source, len(unique), len(new))
    return len(new)


@transaction.atomic
def set_vacancy_status(user, vacancy: Vacancy, action: str) -> None:
    """Set the status of a vacancy for ONE user."""
    # Create the row if it does not exist, otherwise update it.
    UserVacancy.objects.update_or_create(
        user=user,
        vacancy=vacancy,
        defaults=STATUS_FIELDS[action],
    )


def _close_stuck_runs(source: str) -> None:
    now = timezone.now()

    # Close stalled parse runs: a "running" row older than the limit is dead.
    closed = ParseRun.objects.filter(
        source=source,
        status=ParseRun.Status.RUNNING,
        created_at__lt=now - PARSE_TIMEOUT,
    ).update(status=ParseRun.Status.FAILED, error="Timed out", finished_at=now)
    if closed:
        logger.warning("Closed stuck run(s) of %s", source)


def start_parse(user, source: str, days: int = DEFAULT_DAYS) -> ParseRun:
    """Start parsing ONE source in a background thread."""
    # Local sources need a browser: the server never starts them.
    if source in LOCAL_SOURCES:
        raise ParseNotAllowed("Це джерело оновлюється лише локально.")

    # Accept only known sources.
    if source not in WEB_PARSERS:
        raise ParseNotAllowed("Невідоме джерело.")

    # Only logged-in users may change the period; guests always get the default.
    is_logged_in = user is not None and user.is_authenticated
    if not is_logged_in:
        days = DEFAULT_DAYS

    # Never trust the form: accept only the known periods.
    if days not in ALLOWED_DAYS:
        raise ParseNotAllowed("Невірний період.")

    _close_stuck_runs(source)

    # The last run of this source must be old enough.
    now = timezone.now()
    last = ParseRun.objects.filter(source=source).first()
    if last and last.created_at > now - PARSE_TIMEOUT:
        seconds = (last.created_at + PARSE_TIMEOUT - now).total_seconds()
        raise ParseNotAllowed(
            f"Це джерело вже запускали нещодавно. Спробуйте через {int(seconds // 60 + 1)} хв."
        )

    # The database allows only one "running" row per source (see the constraint).
    started_by = user if is_logged_in else None
    try:
        with transaction.atomic():
            run = ParseRun.objects.create(source=source, started_by=started_by, days=days)
    except IntegrityError:
        raise ParseNotAllowed("Це джерело вже обробляється.") from None

    threading.Thread(target=_execute_run, args=(run.pk,), daemon=True).start()
    return run


def run_now(source: str, days: int = DEFAULT_DAYS) -> ParseRun:
    """Run ONE parser (web or local) right now, in this process.

    For the management commands. The run is saved in ParseRun, so the site
    shows "last update" for local sources too. No cooldown: the owner starts it.
    """
    if source not in ALL_PARSERS:
        raise ParseNotAllowed("Невідоме джерело.")

    _close_stuck_runs(source)
    try:
        with transaction.atomic():
            run = ParseRun.objects.create(source=source, days=days)
    except IntegrityError:
        raise ParseNotAllowed("Це джерело вже обробляється.") from None

    _execute_run(run.pk)  # never raises: the result is saved in the run
    return ParseRun.objects.get(pk=run.pk)


def _execute_run(run_id: int) -> None:
    """Run the parser and save the result. Works in a background thread."""
    run = ParseRun.objects.get(pk=run_id)
    try:
        items = ALL_PARSERS[run.source](days=run.days)
        run.new_count = ingest_vacancies(run.source, items)
        run.status = ParseRun.Status.SUCCESS
    except ParserError as e:
        # Our own message: safe to store and show.
        run.status = ParseRun.Status.FAILED
        run.error = str(e)[:255]
    except Exception:
        logger.exception("Unexpected error in run %s", run_id)
        run.status = ParseRun.Status.FAILED
        run.error = "Внутрішня помилка"  # no technical details for the user
    finally:
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "new_count", "error", "finished_at"])

        # Clean up old vacancies after every parser run.
        cleanup_quietly()

        # Every thread has its own database connection: close it.
        connection.close()


def start_parse_all(user, days: int = DEFAULT_DAYS) -> tuple[list[str], list[str]]:
    """Start every source. Return (started labels, skipped messages)."""
    started, skipped = [], []
    for source in WEB_PARSERS:
        label = Vacancy.Source(source).label
        try:
            start_parse(user, source, days)
        except ParseNotAllowed as e:
            # One source on cooldown must not block the others.
            skipped.append(f"{label}: {e}")
        else:
            started.append(label)
    return started, skipped


def delete_old_vacancies(days: int = CLEANUP_DAYS) -> int:
    """Delete old vacancies that no user applied to. Return how many."""
    if days <= max(ALLOWED_DAYS):
        raise ValueError(f"days must be greater than {max(ALLOWED_DAYS)}")

    cutoff = timezone.now() - timedelta(days=days)
    _, details = (
        Vacancy.objects
        .filter(created_at__lt=cutoff)
        .exclude(user_states__applied=True)
        .delete()
    )
    return details.get("jobs.Vacancy", 0)


def cleanup_quietly() -> None:
    """Cleanup must never break a parse run: a failure only goes to the log."""
    try:
        delete_old_vacancies()
    except Exception:
        logger.exception("Cleanup failed")