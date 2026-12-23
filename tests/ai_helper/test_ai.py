import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from asgiref.sync import async_to_sync
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import AsyncClient
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from accounts.text import clean_resume_text
from ai_helper import service as ai_service
from ai_helper.constants import (
    AI_DAILY_LIMIT,
    AI_MAX_FOLLOWUPS,
    AI_USAGE_KEEP_DAYS,
    MAX_VACANCY_TEXT,
)
from ai_helper.exceptions import AIError, AIQuotaExceeded
from ai_helper.limits import refund_request, remaining_requests, spend_request
from ai_helper.models import AiUsage
from jobs.models import Vacancy

User = get_user_model()

@pytest.fixture(autouse=True)
def clean_cache():
    """The vacancy text cache lives in memory: every test starts with an empty one."""
    cache.clear()


def remaining(user):
    """The limit functions are async: tests call them through async_to_sync."""
    return async_to_sync(remaining_requests)(user)


def spend(user):
    return async_to_sync(spend_request)(user)


def refund(user, day):
    return async_to_sync(refund_request)(user, day)


RESUME = "Junior Python developer. Django, PostgreSQL, pytest."


@pytest.fixture
def vacancy():
    return Vacancy.objects.create(
        title="Junior Python Developer",
        company="Middels",
        link="https://jobs.dou.ua/companies/middels/vacancies/1/",
        source=Vacancy.Source.DOU.value,
    )


@pytest.fixture
def work_vacancy():
    return Vacancy.objects.create(
        title="Backend Developer (Python)",
        company="MixDigital",
        link="https://www.work.ua/jobs/8770264/",
        source=Vacancy.Source.WORK.value,
    )


@pytest.fixture
def ai(monkeypatch):
    """Fake AI and fake vacancy page: no network."""
    ask = AsyncMock(return_value="Підходить.")
    monkeypatch.setattr(ai_service, "ask_ai", ask)
    monkeypatch.setattr(ai_service, "fetch_vacancy_text", AsyncMock(return_value="Опис вакансії. " * 30))
    return ask


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """The vacancy page is never loaded for real in tests."""
    monkeypatch.setattr(ai_service, "fetch_vacancy_text", AsyncMock(return_value=None))


def page_url(vacancy):
    return reverse("ai_analyze", args=[vacancy.pk])


def post(client, vacancy, action, resume=RESUME, **extra):
    return client.post(page_url(vacancy), {"action": action, "resume_text": resume, **extra})


@pytest.mark.django_db
class TestResumeCleaning:
    """Contacts are removed from the resume text."""

    def test_clean_removes_email_phone_and_handle_but_keeps_year_ranges(self):
        text = "Python dev, me@mail.com, +380 50 123 45 67, @my_nick, 2020 - 2023 Django"

        result = clean_resume_text(text)

        assert "@" not in result
        assert "380" not in result
        assert "2020 - 2023 Django" in result


@pytest.mark.django_db
class TestDailyLimit:
    """The counter of AI requests per day."""

    def test_spend_stops_at_limit(self, user):
        for _ in range(AI_DAILY_LIMIT):
            spend(user)

        with pytest.raises(AIQuotaExceeded):
            spend(user)
        assert remaining(user) == 0

    def test_refund_gives_request_back(self, user):
        day = spend(user)
        refund(user, day)

        assert remaining(user) == AI_DAILY_LIMIT

    def test_first_request_of_the_day_removes_old_counters_of_this_user(self, user):
        other = User.objects.create_user(username="other", email="o@example.com", password="x")
        today = timezone.localdate()
        old = today - timedelta(days=AI_USAGE_KEEP_DAYS + 1)
        recent = today - timedelta(days=1)
        for owner, day in [(user, old), (user, recent), (other, old)]:
            AiUsage.objects.create(user=owner, day=day, count=3)

        spend(user)  # the first request today

        assert not AiUsage.objects.filter(user=user, day=old).exists()
        assert AiUsage.objects.filter(user=user, day=recent).exists()  # still inside the period
        assert AiUsage.objects.filter(user=other, day=old).exists()  # not this user's business
        assert AiUsage.objects.filter(user=user, day=today).exists()


@pytest.mark.django_db
class TestAccess:
    """Who can open the AI page and what they see."""

    def test_guest_is_sent_to_login(self, client, vacancy, ai):
        assert client.get(page_url(vacancy)).status_code == 302
        assert post(client, vacancy, "analyze").status_code == 302
        ai.assert_not_called()

    def test_unknown_action_is_rejected(self, client, user, vacancy):
        client.force_login(user)

        assert post(client, vacancy, "hack").status_code == 400

    def test_missing_vacancy_gives_404(self, client, user):
        client.force_login(user)

        assert client.get(reverse("ai_analyze", args=[999])).status_code == 404

    def test_page_never_shows_profile_of_another_user(self, client, user, other_user, vacancy):
        Profile.objects.create(user=other_user, resume_text="SECRET RESUME")
        client.force_login(user)

        response = client.get(page_url(vacancy))

        assert "SECRET RESUME" not in response.content.decode()


@pytest.mark.django_db
class TestAnalysis:
    """The first analysis of a vacancy."""

    def test_analyze_shows_answer_and_spends_one_request(self, client, user, vacancy, ai):
        client.force_login(user)

        response = post(client, vacancy, "analyze", vacancy_text="Опис вакансії. " * 30)

        assert "Підходить." in response.content.decode()
        assert remaining(user) == AI_DAILY_LIMIT - 1
        assert response.context["no_description"] is False

    def test_analyze_warns_when_vacancy_page_is_not_loaded(self, client, user, vacancy, ai, monkeypatch):
        monkeypatch.setattr(ai_service, "fetch_vacancy_text", AsyncMock(return_value=None))
        client.force_login(user)

        response = post(client, vacancy, "analyze")

        assert response.context["no_description"] is True

    def test_failed_ai_gives_the_request_back(self, client, user, vacancy, ai):
        ai.side_effect = AIError("AI зараз недоступний.")
        client.force_login(user)

        response = post(client, vacancy, "analyze")

        assert remaining(user) == AI_DAILY_LIMIT
        assert "AI зараз недоступний" in response.content.decode()
        assert response.context["has_chat"] is False

    def test_analyze_with_empty_text_costs_nothing(self, client, user, vacancy, ai):
        client.force_login(user)

        post(client, vacancy, "analyze", resume="   ")

        ai.assert_not_called()
        assert remaining(user) == AI_DAILY_LIMIT

    def test_no_ai_call_when_limit_is_used_up(self, client, user, vacancy, ai):
        for _ in range(AI_DAILY_LIMIT):
            spend(user)
        client.force_login(user)

        post(client, vacancy, "analyze")

        ai.assert_not_called()


@pytest.mark.django_db
class TestFollowUp:
    """Follow-up questions and the chat in the session."""

    def test_follow_up_needs_an_analysis_first(self, client, user, vacancy, ai):
        client.force_login(user)

        post(client, vacancy, "ask", question="Що таке ORM?")

        ai.assert_not_called()

    def test_follow_up_is_refused_when_profile_changed(self, client, user, vacancy, ai):
        client.force_login(user)
        post(client, vacancy, "analyze")

        post(client, vacancy, "ask", resume="Totally different text", question="Що таке ORM?")

        assert ai.call_count == 1  # only the analysis
        assert remaining(user) == AI_DAILY_LIMIT - 1  # the refused question is free

    def test_only_three_follow_ups_per_analysis(self, client, user, vacancy, ai):
        client.force_login(user)
        post(client, vacancy, "analyze")
        for _ in range(AI_MAX_FOLLOWUPS):
            post(client, vacancy, "ask", question="Що таке ORM?")

        post(client, vacancy, "ask", question="Ще одне?")

        assert ai.call_count == 1 + AI_MAX_FOLLOWUPS
        assert remaining(user) == AI_DAILY_LIMIT - 1 - AI_MAX_FOLLOWUPS

    def test_opening_the_page_erases_the_chat(self, client, user, vacancy, ai):
        client.force_login(user)
        post(client, vacancy, "analyze")

        response = client.get(page_url(vacancy))

        assert response.context["has_chat"] is False

    def test_follow_up_is_refused_when_vacancy_text_changed(self, client, user, vacancy, ai):
        client.force_login(user)
        post(client, vacancy, "analyze", vacancy_text="First text")

        post(client, vacancy, "ask", vacancy_text="Second text", question="Що таке ORM?")

        assert ai.call_count == 1
        assert remaining(user) == AI_DAILY_LIMIT - 1  # the refused question is free

    def test_follow_up_works_with_the_same_pasted_text(self, client, user, vacancy, ai):
        client.force_login(user)
        post(client, vacancy, "analyze", vacancy_text="Same text")

        post(client, vacancy, "ask", vacancy_text="Same text", question="Що таке ORM?")

        assert ai.call_count == 2

    def test_session_does_not_keep_resume_or_vacancy_text(self, client, user, vacancy, ai):
        client.force_login(user)

        post(client, vacancy, "analyze", vacancy_text="Secret vacancy text")

        stored = str(client.session["ai_chat"])
        assert RESUME not in stored
        assert "Secret vacancy text" not in stored

    def test_follow_up_sends_the_same_context_as_the_first_analysis(self, client, user, vacancy, ai):
        client.force_login(user)
        post(client, vacancy, "analyze", vacancy_text="Same text")

        post(client, vacancy, "ask", vacancy_text="Same text", question="Що таке ORM?")

        first, second = (call.args[0] for call in ai.call_args_list)
        assert second[1] == first[1]  # the same message with the vacancy and the resume
        assert second[-1] == {"role": "user", "content": "Що таке ORM?"}
        assert second[2]["role"] == "assistant"  # the first answer is kept in the chat


@pytest.mark.django_db
class TestProfile:
    """Saving and deleting the profile."""

    def test_save_profile_stores_cleaned_text(self, client, user, vacancy):
        client.force_login(user)

        response = post(
            client, vacancy, "profile_save",
            resume="Python dev me@mail.com", vacancy_text="Pasted text",
        )

        assert response.status_code == 200
        assert Profile.objects.get(user=user).resume_text == "Python dev"
        # The pasted vacancy text is not lost after saving the profile.
        assert response.context["form"]["vacancy_text"].value() == "Pasted text"

    def test_delete_profile(self, client, user, vacancy):
        Profile.objects.create(user=user, resume_text=RESUME)
        client.force_login(user)

        post(client, vacancy, "profile_delete")

        assert not Profile.objects.filter(user=user).exists()


@pytest.mark.django_db
class TestVacancyText:
    """The field with the vacancy text and its loading."""

    def test_pasted_vacancy_text_is_used_without_loading_the_page(self, client, user, vacancy, ai, monkeypatch):
        fetch = AsyncMock(return_value=None)
        monkeypatch.setattr(ai_service, "fetch_vacancy_text", fetch)
        client.force_login(user)

        response = post(client, vacancy, "analyze", vacancy_text="Pasted description of the job")

        fetch.assert_not_called()
        assert "Pasted description of the job" in ai.call_args.args[0][1]["content"]
        assert response.context["no_description"] is False

    def test_too_long_vacancy_text_is_rejected(self, client, user, vacancy, ai):
        client.force_login(user)

        post(client, vacancy, "analyze", vacancy_text="x" * (MAX_VACANCY_TEXT + 1))

        ai.assert_not_called()
        assert remaining(user) == AI_DAILY_LIMIT

    def test_dou_page_puts_the_loaded_text_into_the_field(self, client, user, vacancy, ai):
        client.force_login(user)

        response = client.get(page_url(vacancy))

        assert response.context["form"]["vacancy_text"].value().startswith("Опис вакансії.")
        assert response.context["vacancy_text_missing"] is False

    def test_page_warns_when_the_text_is_not_loaded(self, client, user, vacancy):
        client.force_login(user)  # no_network: the page returns nothing

        response = client.get(page_url(vacancy))

        assert response.context["vacancy_text_missing"] is True
        assert "Без тексту вакансії точне порівняння неможливе" in response.content.decode()

    def test_work_page_does_not_try_to_load_the_text(self, client, user, work_vacancy, monkeypatch):
        fetch = AsyncMock(return_value="Some text. " * 40)
        monkeypatch.setattr(ai_service, "fetch_vacancy_text", fetch)
        client.force_login(user)

        response = client.get(page_url(work_vacancy))

        fetch.assert_not_called()
        assert response.context["vacancy_text_missing"] is True

    def test_analyze_never_loads_the_page(self, client, user, vacancy, ai, monkeypatch):
        fetch = AsyncMock(return_value="Some text. " * 40)
        monkeypatch.setattr(ai_service, "fetch_vacancy_text", fetch)
        client.force_login(user)

        response = post(client, vacancy, "analyze")  # the field is empty

        fetch.assert_not_called()
        assert response.context["no_description"] is True

    def test_work_vacancy_with_pasted_text_has_a_description(self, client, user, work_vacancy, ai):
        client.force_login(user)

        response = post(client, work_vacancy, "analyze", vacancy_text="Pasted text")

        assert response.context["no_description"] is False

    def test_opening_the_page_again_does_not_load_the_vacancy_site_again(self, client, user, vacancy, monkeypatch):
        fetch = AsyncMock(return_value="Опис вакансії. " * 30)
        monkeypatch.setattr(ai_service, "fetch_vacancy_text", fetch)
        client.force_login(user)

        client.get(page_url(vacancy))
        client.get(page_url(vacancy))
        client.get(page_url(vacancy))

        fetch.assert_awaited_once()

    def test_failed_load_is_remembered_for_a_short_time(self, client, user, vacancy, monkeypatch):
        fetch = AsyncMock(return_value=None)
        monkeypatch.setattr(ai_service, "fetch_vacancy_text", fetch)
        client.force_login(user)

        client.get(page_url(vacancy))
        client.get(page_url(vacancy))

        fetch.assert_awaited_once()

    def test_every_vacancy_has_its_own_cached_text(self, client, user, vacancy, monkeypatch):
        other = Vacancy.objects.create(
            title="Other", company="C", link="https://jobs.dou.ua/companies/c/vacancies/2/",
            source=vacancy.source,
        )
        fetch = AsyncMock(return_value="Опис вакансії. " * 30)
        monkeypatch.setattr(ai_service, "fetch_vacancy_text", fetch)
        client.force_login(user)

        client.get(page_url(vacancy))
        client.get(page_url(other))

        assert fetch.await_count == 2


@pytest.mark.django_db
class TestPageBehaviour:
    """Double submit, cancelled requests, async handler."""

    def test_form_blocks_a_double_submit(self, client, user, vacancy):
        client.force_login(user)

        content = client.get(page_url(vacancy)).content.decode()

        assert "data-once" in content

    def test_cancelled_request_is_given_back(self, user):
        """A browser that disconnects cancels the task: the user must not pay for it."""

        async def run():
            with pytest.raises(asyncio.CancelledError):
                async with ai_service._charged(user):
                    raise asyncio.CancelledError()

        async_to_sync(run)()

        assert remaining(user) == AI_DAILY_LIMIT

    def test_page_works_under_the_async_handler(self, user, vacancy, ai):
        async def run():
            client = AsyncClient()
            await client.aforce_login(user)
            return await client.post(
                page_url(vacancy), {"action": "analyze", "resume_text": RESUME}
            )

        response = async_to_sync(run)()

        assert response.status_code == 200
        assert "Підходить." in response.content.decode()