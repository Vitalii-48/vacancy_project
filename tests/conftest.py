import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.fixture
def user(db):
    """Main test user."""
    return User.objects.create_user(
        username="test", email="test@gmail.com", password="testpass"
    )


@pytest.fixture
def other_user(db):
    """Second user, to check that data is separated."""
    return User.objects.create_user(
        username="user2", email="user2@example.com", password="testpass"
    )