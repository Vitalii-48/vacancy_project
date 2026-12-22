import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from jobs.models import UserVacancy, Vacancy

User = get_user_model()


@pytest.fixture
def admin_client(client):
    admin = User.objects.create_superuser("boss", "boss@example.com", "pass12345")
    client.force_login(admin)
    return client


@pytest.mark.django_db
class TestUserAdmin:
    def test_shows_counters(self, admin_client):
        user = User.objects.create_user("anna", "anna@example.com", "pass12345")
        vacancy = Vacancy.objects.create(title="t", company="c", link="https://x.com/1", source="DOU.ua")
        UserVacancy.objects.create(user=user, vacancy=vacancy, applied=True)

        response = admin_client.get(reverse("admin:auth_user_changelist"))

        assert response.status_code == 200
        row = next(u for u in response.context["cl"].result_list if u.username == "anna")
        assert (row._applied, row._irrelevant, row._runs) == (1, 0, 0)

    # Columns 8, 9, 10 (counting from 1 in "o=") are the three counters.
    @pytest.mark.parametrize("column", ["8", "9", "10", "-8", "-9", "-10"])
    def test_sort_by_counter_columns(self, admin_client, column):
        response = admin_client.get(reverse("admin:auth_user_changelist"), {"o": column})

        assert response.status_code == 200
