from datetime import timedelta

import pytest

from django.utils import timezone
from django.urls import reverse

from jobs.models import ParseRun, UserVacancy, Vacancy
from jobs.services import set_vacancy_status


DOU = Vacancy.Source.DOU.value

# Names of the actions that set_vacancy_status accepts.
APPLIED = "applied"
IRRELEVANT = "irrelevant"
RESET = "reset"


@pytest.fixture()
def vacancy():
    return Vacancy.objects.create(
        title="Junior Python Developer",
        company="Middels",
        link="https://jobs.middels.edu/",
        location="Віддалено",
        source=Vacancy.Source.DOU.value,
    )

@pytest.fixture()
def second_vacancy():
    return Vacancy.objects.create(
        title="Junior Developer",
        company="Roundls",
        link="https://jobs.roundls.edu/",
        location="Дистанційно",
        source=Vacancy.Source.WORK.value,
    )


def make_vacancy(link, *, published_days_ago=None, saved_days_ago=0):
    """A vacancy with a known (or unknown) publication date and a chosen save date."""
    published_on = None
    if published_days_ago is not None:
        published_on = timezone.localdate() - timedelta(days=published_days_ago)
    vacancy = Vacancy.objects.create(
        title="Junior Python Developer", company="Co", link=link,
        source=DOU, published_on=published_on,
    )
    # created_at is set automatically, so move it with an update.
    Vacancy.objects.filter(pk=vacancy.pk).update(
        created_at=timezone.now() - timedelta(days=saved_days_ago)
    )
    return vacancy


def listed_links(client, **params):
    response = client.get(reverse("home"), {"source": DOU, **params})
    return {v.link for v in response.context["page_obj"]}


@pytest.mark.django_db
class TestVacancyList:
    """The home page: sources and status filter."""

    def test_guest_sees_single_vacancy_when_multiple_sources_exist(self, client, vacancy, second_vacancy
    ):

        response = client.get(reverse("home"))

        assert response.status_code == 200
        assert response.context["source"] == Vacancy.Source.DOU
        assert len(response.context["page_obj"]) == 1
        assert Vacancy.objects.count() == 2

    def test_invalid_status_falls_back_to_all(self, client, user):
        client.force_login(user)
        response = client.get(reverse("home"), {"status": "invalid_status"})

        assert response.context["status"] == "all"

    def test_all_sources_are_listed_and_local_ones_are_marked(self, client, user):
        client.force_login(user)

        response = client.get(reverse("home"))

        labels = dict(response.context["sources"])
        assert len(labels) == 4
        assert "лише локально" in labels["Work.ua"]


@pytest.mark.django_db
class TestSetStatus:
    """Buttons that change the vacancy status."""

    def test_unknown_action_returns_400(self, client, user, vacancy):
        client.force_login(user)
        response = client.post(reverse("set_status", args=[vacancy.pk]),
                            {"action": "unknown"})

        assert response.status_code == 400

    def test_valid_action_redirects(self, client, user, vacancy):
        client.force_login(user)
        response = client.post(reverse("set_status", args=[vacancy.pk]),
                            {"action": "applied"})

        assert response.status_code == 302

    def test_guest_cannot_set_status(self, client, vacancy):
        response = client.post(reverse("set_status", args=[vacancy.pk]), {"action": "applied"})

        # Success also returns 302, so check where it leads and that nothing was saved.
        assert response.url.startswith(reverse("login"))
        assert not UserVacancy.objects.exists()

    def test_missing_vacancy_returns_404(self, client, user, vacancy):
        client.force_login(user)
        missing_id = vacancy.pk + 1
        response = client.post(
            reverse("set_status", args=[missing_id]),
            {"action": "applied"},
        )

        assert response.status_code == 404

    def test_set_status_redirects_to_safe_next(self, client, user, vacancy):
        client.force_login(user)
        response = client.post(
            reverse("set_status", args=[vacancy.pk]),
            {"action": "applied", "next": "/?source=dou"},
        )

        assert response.status_code == 302
        assert response["Location"] == "/?source=dou"

    def test_set_status_blocks_external_next(self, client, user, vacancy):
        client.force_login(user)
        response = client.post(
            reverse("set_status", args=[vacancy.pk]),
            {"action": "applied", "next": "https://evil.com"},
        )

        assert response.status_code == 302
        assert response["Location"] == reverse("home")


@pytest.mark.django_db
class TestRunParse:
    """Update buttons and local-only sources."""

    def test_local_source_page_has_no_update_button(self, client, user):
        client.force_login(user)

        response = client.get(reverse("home"), {"source": "Work.ua"})

        content = response.content.decode()
        assert response.context["is_local_source"] is True
        assert "лише локально" in content
        assert '<input type="hidden" name="source" value="Work.ua">' not in content

    def test_server_refuses_to_parse_a_local_source(self, client):
        response = client.post(reverse("run_parse"), {"source": "Work.ua"})

        assert response.status_code == 302
        assert ParseRun.objects.count() == 0


@pytest.mark.django_db
class TestPeriodFilter:
    """The period select and vacancy dates."""

    def test_period_filter_uses_publication_date(self, client):
        make_vacancy("https://a.test/1", published_days_ago=2)
        make_vacancy("https://a.test/2", published_days_ago=10)
        make_vacancy("https://a.test/3", published_days_ago=40)

        assert listed_links(client, period="week") == {"https://a.test/1"}
        assert listed_links(client, period="two_weeks") == {"https://a.test/1", "https://a.test/2"}
        assert listed_links(client, period="month") == {"https://a.test/1", "https://a.test/2"}

    def test_today_and_yesterday_period(self, client):
        make_vacancy("https://a.test/1", published_days_ago=1)
        make_vacancy("https://a.test/2", published_days_ago=2)

        assert listed_links(client, period="two_days") == {"https://a.test/1"}

    def test_unknown_date_falls_back_to_saved_date(self, client):
        make_vacancy("https://a.test/1", saved_days_ago=2)
        make_vacancy("https://a.test/2", saved_days_ago=20)

        assert listed_links(client, period="week") == {"https://a.test/1"}
        assert listed_links(client, period="month") == {"https://a.test/1", "https://a.test/2"}

    def test_invalid_period_gives_default(self, client):
        response = client.get(reverse("home"), {"source": DOU, "period": "bad"})

        assert response.context["period"] == "week"

    def test_applied_status_ignores_period(self, client, user):
        old = make_vacancy("https://a.test/1", published_days_ago=40)
        set_vacancy_status(user, old, "applied")
        client.force_login(user)

        response = client.get(reverse("home"), {"source": DOU, "status": "applied", "period": "week"})

        assert [v.link for v in response.context["page_obj"]] == ["https://a.test/1"]

    def test_estimated_date_is_marked_with_a_footnote(self, client):
        make_vacancy("https://a.test/1", saved_days_ago=1)

        content = client.get(reverse("home"), {"source": DOU}).content.decode()

        assert "дата додавання в базу" in content

    def test_known_date_has_no_footnote(self, client):
        make_vacancy("https://a.test/1", published_days_ago=1)

        content = client.get(reverse("home"), {"source": DOU}).content.decode()

        assert "дата додавання в базу" not in content

    def test_period_is_kept_in_pagination_links(self, client):
        for number in range(21):
            make_vacancy(f"https://a.test/{number}", published_days_ago=1)

        content = client.get(reverse("home"), {"source": DOU, "period": "month"}).content.decode()

        assert "period=month&page=2" in content