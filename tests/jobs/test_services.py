from datetime import date,timedelta
from unittest.mock import Mock

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from jobs import services
from jobs.constants import CLEANUP_DAYS, DEFAULT_DAYS, PARSE_RUN_KEEP_DAYS
from jobs.exceptions import ParseNotAllowed, ParserError
from jobs.models import Vacancy, UserVacancy, ParseRun
from jobs.services import (
    ingest_vacancies,
    set_vacancy_status,
    start_parse,
    _execute_run,
    start_parse_all
)



User = get_user_model()

DOU = Vacancy.Source.DOU.value

# Names of the actions that set_vacancy_status accepts.
APPLIED = "applied"
IRRELEVANT = "irrelevant"
RESET = "reset"

# Two vacancies, as a parser would return them.
PARSED_ITEMS = [
    {
    "title": "Junior Python Developer",
    "company": "Middels",
    "link": "https://jobs.middels.edu/",
    "location": "Віддалено",
    },
    {
    "title": "Junior Python ",
    "company": "Roundls",
    "link": "https://jobs.roundls.edu/",
    "location": "Віддалено",
    }
]


@pytest.fixture()
def user():
    return User.objects.create_user(
        username="test", email="test@gmail.com", password="testpass",
    )


@pytest.fixture
def other_user():
    return User.objects.create_user(
        username="user2", email="user2@example.com", password="testpass"
    )


@pytest.fixture()
def vacancy():
    return Vacancy.objects.create(
        title="Junior Python Developer",
        company="Middels",
        link="https://jobs.middels.edu/",
        location="Віддалено",
        source=DOU,
    )


@pytest.fixture
def no_threads(monkeypatch):
    """Replace Thread, so no real background parsing starts."""
    fake_thread = Mock()
    monkeypatch.setattr(services.threading, "Thread", fake_thread)
    return fake_thread


@pytest.fixture
def recent_run():
    """A finished DOU run, just created: DOU is on cooldown."""
    return ParseRun.objects.create(source=DOU, status=ParseRun.Status.SUCCESS)


class TestIngestVacancies:
    @pytest.mark.django_db
    def test_saves_new_vacancies(self):
        count = ingest_vacancies(DOU, PARSED_ITEMS)
        assert count == 2
        assert Vacancy.objects.count() == 2

    @pytest.mark.django_db
    def test_skips_duplicates(self):
        ingest_vacancies(DOU, PARSED_ITEMS)
        count_dubl = ingest_vacancies(DOU, PARSED_ITEMS)
        assert count_dubl == 0
        assert Vacancy.objects.count() == 2


class TestSetVacaancyStatus:
    @pytest.mark.django_db
    def test_applied(self, user, vacancy, action=APPLIED):
        set_vacancy_status(user=user, vacancy=vacancy, action=action)

        state = UserVacancy.objects.get(user=user, vacancy=vacancy)
        assert state.applied is True
        assert state.is_irrelevant is False

    @pytest.mark.django_db
    def test_change_vacancy_status(self, user, vacancy):
        set_vacancy_status(user=user, vacancy=vacancy, action=APPLIED)
        set_vacancy_status(user=user, vacancy=vacancy, action=IRRELEVANT)

        state = UserVacancy.objects.get(user=user, vacancy=vacancy)
        assert state.applied is False
        assert state.is_irrelevant is True
        assert UserVacancy.objects.count() == 1

    @pytest.mark.django_db
    def test_reset(self, user, vacancy):
        set_vacancy_status(user=user, vacancy=vacancy, action=APPLIED)
        set_vacancy_status(user=user, vacancy=vacancy, action=RESET)

        state = UserVacancy.objects.get(user=user, vacancy=vacancy)
        assert state.applied is False
        assert state.is_irrelevant is False

    @pytest.mark.django_db
    def test_statuses_are_separate_for_each_user(self, user, other_user, vacancy):
        set_vacancy_status(user=user, vacancy=vacancy, action=APPLIED)
        set_vacancy_status(user=other_user, vacancy=vacancy, action=IRRELEVANT)

        first = UserVacancy.objects.get(user=user, vacancy=vacancy)
        second = UserVacancy.objects.get(user=other_user, vacancy=vacancy)
        assert UserVacancy.objects.count() == 2
        assert first.applied is True
        assert first.is_irrelevant is False
        assert second.applied is False
        assert second.is_irrelevant is True


class TestStartParse:
    @pytest.mark.django_db
    def test_run_always_collects_the_maximum_period(self, user, no_threads):
        run = start_parse(user=user, source=DOU)

        run = ParseRun.objects.get(pk=run.pk)
        assert run.days == DEFAULT_DAYS
        assert run.started_by == user

    def test_start_parser_rejects_unknown_source(self):
        with pytest.raises(ParseNotAllowed):
            start_parse(None, "unknown")

    @pytest.mark.django_db
    def test_start_parse_rejects_run_during_cooldown(self,user):
        ParseRun.objects.create(
            source=DOU,
            started_by=user,
            status=ParseRun.Status.SUCCESS,
        )
        with pytest.raises(ParseNotAllowed):
            start_parse(user=user, source=DOU)

    @pytest.mark.django_db
    def test_cooldown_uses_its_own_constant_not_the_stuck_limit(self, user, monkeypatch):
        monkeypatch.setattr(services, "PARSE_COOLDOWN", timedelta(minutes=10))
        run = ParseRun.objects.create(source=DOU, status=ParseRun.Status.SUCCESS)
        ParseRun.objects.filter(pk=run.pk).update(created_at=timezone.now() - timedelta(minutes=7))

        with pytest.raises(ParseNotAllowed):  # 7 min < 10 min cooldown
            start_parse(user=user, source=DOU)

    @pytest.mark.django_db
    def test_start_parse_creates_running_record(self, monkeypatch, user):
        monkeypatch.setattr(services.threading, "Thread", Mock())
        run = start_parse(user=user, source=DOU)
        assert ParseRun.objects.get(pk=run.pk).status == ParseRun.Status.RUNNING
        assert ParseRun.objects.count() == 1


class TestExecuteRun:
    @pytest.mark.django_db
    def test_marks_run_as_success(self, monkeypatch):
        def fake_parser(days):
            return PARSED_ITEMS

        monkeypatch.setitem(services.ALL_PARSERS, DOU, fake_parser)
        run = ParseRun.objects.create(source=DOU)

        _execute_run(run.pk)

        run = ParseRun.objects.get(pk=run.pk)
        assert run.status == ParseRun.Status.SUCCESS
        assert run.new_count == 2
        assert run.finished_at is not None

    @pytest.mark.django_db
    def test_returns_error_and_failed_record(self, monkeypatch):
        def fake_parser(days):
            raise ParserError("test error")

        monkeypatch.setitem(services.ALL_PARSERS, DOU, fake_parser)
        run = ParseRun.objects.create(source=DOU)
        _execute_run(run.pk)
        run = ParseRun.objects.get(pk=run.pk)

        assert run.status == ParseRun.Status.FAILED
        assert run.error == "test error"
        assert run.finished_at is not None

    @pytest.mark.django_db
    def test_hides_technical_details_on_unexpected_error(self, monkeypatch):
        def fake_parser(days):
            raise ValueError("secret technical details")

        monkeypatch.setitem(services.ALL_PARSERS, DOU, fake_parser)
        run = ParseRun.objects.create(source=DOU)

        _execute_run(run.pk)

        run = ParseRun.objects.get(pk=run.pk)
        assert run.status == ParseRun.Status.FAILED
        assert run.error == "Внутрішня помилка"
        assert "secret" not in run.error
        assert run.finished_at is not None


class TestExecuteRunTransaction:
    @pytest.mark.django_db
    def test_vacancies_and_success_status_are_saved_together(self, monkeypatch):
        """If saving the run fails, the new vacancies must not stay in the database."""
        monkeypatch.setitem(services.ALL_PARSERS, DOU, lambda days: PARSED_ITEMS)
        run = ParseRun.objects.create(source=DOU)
        original_save = ParseRun.save

        def save_fails_on_success(self, *args, **kwargs):
            if self.status == ParseRun.Status.SUCCESS:
                raise RuntimeError("database is gone")
            return original_save(self, *args, **kwargs)

        monkeypatch.setattr(ParseRun, "save", save_fails_on_success)

        _execute_run(run.pk)

        run = ParseRun.objects.get(pk=run.pk)
        assert Vacancy.objects.count() == 0  # rolled back with the run
        assert run.status == ParseRun.Status.FAILED
        assert run.new_count == 0
        assert run.error == "Внутрішня помилка"

    @pytest.mark.django_db
    def test_missing_run_does_not_crash_the_thread(self):
        _execute_run(999999)  # must just return


class TestStartParseAll:
    @pytest.mark.django_db
    def test_skips_cooldown_source_and_starts_others(
        self, user, recent_run,no_threads
    ):
        started, skipped = start_parse_all(user=user)

        assert "DOU.ua" in skipped[0]
        assert started == ["Jooble"]

    def test_start_parse_rejects_local_source(self):
        with pytest.raises(ParseNotAllowed, match="локально"):
            start_parse(None, Vacancy.Source.WORK.value)


class TestDeleteVacancies:
    @pytest.mark.django_db
    def test_execute_run_calls_cleanup(self, monkeypatch):
        monkeypatch.setitem(services.ALL_PARSERS, DOU, lambda days: [])
        cleanup = Mock(return_value=0)
        monkeypatch.setattr(services, "cleanup_quietly", cleanup)
        run = ParseRun.objects.create(source=DOU)

        _execute_run(run.pk)

        cleanup.assert_called_once()


@pytest.mark.django_db
class TestDeleteOldVacancies:
    @staticmethod
    def _make(link, age_days):
        """Create a vacancy that was saved `age_days` days ago."""
        vacancy = Vacancy.objects.create(title="t", company="c", link=link, source=DOU)
        # auto_now_add cannot be set in create(), so move the date with update().
        Vacancy.objects.filter(pk=vacancy.pk).update(
            created_at=timezone.now() - timedelta(days=age_days)
        )
        return vacancy

    def test_deletes_only_old_vacancies(self):
        old = self._make("https://x.com/old", CLEANUP_DAYS + 1)
        fresh = self._make("https://x.com/fresh", 1)

        deleted = services.delete_old_vacancies()

        assert deleted == 1
        assert not Vacancy.objects.filter(pk=old.pk).exists()
        assert Vacancy.objects.filter(pk=fresh.pk).exists()

    def test_keeps_old_vacancy_with_applied_status(self, user):
        old = self._make("https://x.com/applied", CLEANUP_DAYS + 1)
        UserVacancy.objects.create(user=user, vacancy=old, applied=True)

        assert services.delete_old_vacancies() == 0
        assert Vacancy.objects.filter(pk=old.pk).exists()

    def test_refuses_period_shorter_than_site_period(self):
        with pytest.raises(ValueError):
            services.delete_old_vacancies(days=DEFAULT_DAYS)


class TestRunNow:
    @pytest.mark.django_db
    def test_saves_a_successful_run(self, monkeypatch):
        monkeypatch.setitem(services.ALL_PARSERS, DOU, lambda days: PARSED_ITEMS)

        run = services.run_now(DOU)

        assert run.status == ParseRun.Status.SUCCESS
        assert run.new_count == 2

    @pytest.mark.django_db
    def test_works_for_a_local_source(self, monkeypatch):
        work = Vacancy.Source.WORK.value
        monkeypatch.setitem(services.ALL_PARSERS, work, lambda days: [])

        run = services.run_now(work)

        assert run.source == work
        assert run.status == ParseRun.Status.SUCCESS

    @pytest.mark.django_db
    def test_parser_error_is_saved_not_raised(self, monkeypatch):
        def broken(days):
            raise ParserError("test error")

        monkeypatch.setitem(services.ALL_PARSERS, DOU, broken)

        run = services.run_now(DOU)

        assert run.status == ParseRun.Status.FAILED
        assert run.error == "test error"

    def test_rejects_unknown_source(self):
        with pytest.raises(ParseNotAllowed):
            services.run_now("unknown")


class TestIngestPublishedOn:
    @pytest.mark.django_db
    def test_saves_the_publication_date(self):
        ingest_vacancies(DOU, [{**PARSED_ITEMS[0], "published_on": date(2026, 12, 10)}])

        assert Vacancy.objects.get().published_on == date(2026, 12, 10)

    @pytest.mark.django_db
    def test_fills_the_missing_date_of_a_saved_vacancy(self):
        ingest_vacancies(DOU, PARSED_ITEMS[:1])
        assert Vacancy.objects.get().published_on is None

        count = ingest_vacancies(DOU, [{**PARSED_ITEMS[0], "published_on": date(2026, 12, 10)}])

        assert count == 0
        assert Vacancy.objects.get().published_on == date(2026, 12, 10)

    @pytest.mark.django_db
    def test_does_not_overwrite_a_known_date(self):
        ingest_vacancies(DOU, [{**PARSED_ITEMS[0], "published_on": date(2026, 12, 10)}])

        ingest_vacancies(DOU, [{**PARSED_ITEMS[0], "published_on": date(2026, 12, 15)}])

        assert Vacancy.objects.get().published_on == date(2026, 12, 10)


@pytest.mark.django_db
class TestDeleteOldRuns:
    @staticmethod
    def _make(status, age_days):
        run = ParseRun.objects.create(source=DOU, status=status)
        ParseRun.objects.filter(pk=run.pk).update(
            created_at=timezone.now() - timedelta(days=age_days)
        )
        return run

    def test_deletes_only_old_finished_runs(self):
        old = self._make(ParseRun.Status.SUCCESS, PARSE_RUN_KEEP_DAYS + 1)
        old_failed = self._make(ParseRun.Status.FAILED, PARSE_RUN_KEEP_DAYS + 1)
        fresh = self._make(ParseRun.Status.SUCCESS, 1)

        assert services.delete_old_runs() == 2
        assert not ParseRun.objects.filter(pk__in=[old.pk, old_failed.pk]).exists()
        assert ParseRun.objects.filter(pk=fresh.pk).exists()

    def test_never_deletes_a_running_run(self):
        running = self._make(ParseRun.Status.RUNNING, PARSE_RUN_KEEP_DAYS + 5)

        assert services.delete_old_runs() == 0
        assert ParseRun.objects.filter(pk=running.pk).exists()

    def test_one_failing_task_does_not_stop_the_other(self, monkeypatch):
        calls = []

        def broken():
            raise RuntimeError("boom")

        broken.__name__ = "delete_old_vacancies"
        monkeypatch.setattr(services, "delete_old_vacancies", broken)
        monkeypatch.setattr(services, "delete_old_runs", lambda: calls.append("runs"))

        services.cleanup_quietly()  # must not raise

        assert calls == ["runs"]
