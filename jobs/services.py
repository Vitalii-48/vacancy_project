import logging
import threading
from datetime import timedelta

from django.contrib.sessions.models import Session
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from .constants import (
    CLEANUP_DAYS,
    DEFAULT_DAYS,
    PARSE_COOLDOWN,
    PARSE_RUN_KEEP_DAYS,
    PARSE_STUCK_AFTER,
)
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
            published_on=item.get("published_on"),
        )
        for link, item in unique.items()
        if link not in existing
    ]
    # One query for all new vacancies; ignore_conflicts skips duplicates.
    Vacancy.objects.bulk_create(new, ignore_conflicts=True)

    # Saved vacancies without a publication date get it when a parser finds one.
    to_fill = list(Vacancy.objects.filter(link__in=existing, published_on__isnull=True))
    for vacancy in to_fill:
        vacancy.published_on = unique[vacancy.link].get("published_on")
    Vacancy.objects.bulk_update([v for v in to_fill if v.published_on], ["published_on"])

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
        created_at__lt=now - PARSE_STUCK_AFTER,
    ).update(status=ParseRun.Status.FAILED, error="Timed out", finished_at=now)
    if closed:
        logger.warning("Closed stuck run(s) of %s", source)


def start_parse(user, source: str) -> ParseRun:
    """Start parsing ONE web source in a background thread. Always the maximum period."""
    # Local sources need a browser: the server never starts them.
    if source in LOCAL_SOURCES:
        raise ParseNotAllowed("Це джерело оновлюється лише локально.")
    # Accept only known sources.
    if source not in WEB_PARSERS:
        raise ParseNotAllowed("Невідоме джерело.")

    _close_stuck_runs(source)

    # The last run of this source must be old enough.
    now = timezone.now()
    last = ParseRun.objects.filter(source=source).first()
    if last and last.created_at > now - PARSE_COOLDOWN:
        seconds = (last.created_at + PARSE_COOLDOWN - now).total_seconds()
        raise ParseNotAllowed(
            f"Це джерело вже запускали нещодавно. Спробуйте через {int(seconds // 60 + 1)} хв."
        )

    # The database allows only one "running" row per source (see the constraint).
    is_logged_in = user is not None and user.is_authenticated
    started_by = user if is_logged_in else None
    try:
        with transaction.atomic():
            run = ParseRun.objects.create(source=source, started_by=started_by, days=DEFAULT_DAYS)
    except IntegrityError:
        raise ParseNotAllowed("Це джерело вже обробляється.") from None

    threading.Thread(target=_execute_run, args=(run.pk,), daemon=True).start()
    return run


def run_now(source: str) -> ParseRun:
    """Run ONE parser (web or local) right now, in this process.

    For the management commands. The run is saved in ParseRun, so the site
    shows "last update" for local sources too. No cooldown: the owner starts it.
    """
    if source not in ALL_PARSERS:
        raise ParseNotAllowed("Невідоме джерело.")

    _close_stuck_runs(source)
    try:
        with transaction.atomic():
            run = ParseRun.objects.create(source=source)
    except IntegrityError:
        raise ParseNotAllowed("Це джерело вже обробляється.") from None

    _execute_run(run.pk)  # never raises: the result is saved in the run
    return ParseRun.objects.get(pk=run.pk)


def _mark_failed(run: ParseRun, error: str) -> None:
    run.status = ParseRun.Status.FAILED
    run.new_count = 0
    run.error = error
    run.finished_at = timezone.now()
    run.save(update_fields=["status", "new_count", "error", "finished_at"])


def _execute_run(run_id: int) -> None:
    """Run the parser and save the result. Works in a background thread."""
    try:
        try:
            run = ParseRun.objects.get(pk=run_id)
        except ParseRun.DoesNotExist:
            logger.error("Run %s does not exist", run_id)
            return

        try:
            # The slow part (network) is OUTSIDE the transaction: no long-open transaction.
            items = ALL_PARSERS[run.source](days=run.days)

            # New vacancies and the "success" status are ONE operation: both are saved
            # or neither. Otherwise a crash between them leaves vacancies in the database
            # and a run that is later closed as "Timed out".
            with transaction.atomic():
                run.new_count = ingest_vacancies(run.source, items)
                run.status = ParseRun.Status.SUCCESS
                run.finished_at = timezone.now()
                run.save(update_fields=["status", "new_count", "finished_at"])
        except ParserError as e:
            # Our own message: safe to store and show.
            _mark_failed(run, str(e)[:255])
        except Exception:
            logger.exception("Unexpected error in run %s", run_id)
            _mark_failed(run, "Внутрішня помилка")  # no technical details for the user

        # Clean up old vacancies after every parser run.
        cleanup_quietly()
    finally:
        # Every thread has its own database connection: close it.
        connection.close()


def start_parse_all(user) -> tuple[list[str], list[str]]:
    """Start every source. Return (started labels, skipped messages)."""
    started, skipped = [], []
    for source in WEB_PARSERS:
        label = Vacancy.Source(source).label
        try:
            start_parse(user, source)
        except ParseNotAllowed as e:
            # One source on cooldown must not block the others.
            skipped.append(f"{label}: {e}")
        else:
            started.append(label)
    return started, skipped


def delete_old_vacancies(days: int = CLEANUP_DAYS) -> int:
    """Delete old vacancies that no user applied to. Return how many."""
    if days <= DEFAULT_DAYS:
        raise ValueError(f"days must be greater than  {DEFAULT_DAYS}")

    cutoff = timezone.now() - timedelta(days=days)
    _, details = (
        Vacancy.objects
        .filter(created_at__lt=cutoff)
        .exclude(user_states__applied=True)
        .delete()
    )
    return details.get("jobs.Vacancy", 0)


def delete_old_runs(days: int = PARSE_RUN_KEEP_DAYS) -> int:
    """Delete finished parse runs older than `days`. A running one is never deleted."""
    cutoff = timezone.now() - timedelta(days=days)
    deleted, _ = (
        ParseRun.objects
        .filter(created_at__lt=cutoff)
        .exclude(status=ParseRun.Status.RUNNING)
        .delete()
    )
    return deleted


def delete_expired_sessions() -> None:
    """Delete sessions that are already expired (one DELETE query)."""
    Session.objects.filter(expire_date__lt=timezone.now()).delete()


def cleanup_quietly() -> None:
    """Cleanup must never break a parse run: a failure only goes to the log.

    Every task has its own try, so one failing task does not stop the others.
    """
    for task in (delete_old_vacancies, delete_old_runs, delete_expired_sessions):
        try:
            task()
        except Exception:
            logger.exception("Cleanup failed: %s", task.__name__)
