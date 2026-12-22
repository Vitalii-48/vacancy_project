import hashlib
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from telegram_bot.exceptions import LinkError
from telegram_bot.models import TelegramLink, TelegramLinkToken
from telegram_bot.queries import get_user_by_telegram_id, is_telegram_linked
from telegram_bot.services import confirm_link, create_link_token, unlink_telegram

User = get_user_model()

TG_ID = 111111
OTHER_TG_ID = 222222


@pytest.fixture
def user():
    return User.objects.create_user(
        username="test", email="test@gmail.com", password="testpass",
    )


@pytest.fixture
def other_user():
    return User.objects.create_user(
        username="user2", email="user2@example.com", password="testpass",
    )


class TestCreateLinkToken:
    @pytest.mark.django_db
    def test_saves_only_the_hash(self, user):
        token = create_link_token(user)

        row = TelegramLinkToken.objects.get(user=user)
        assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert row.token_hash != token  # the real token is never saved
        assert row.used_at is None
        assert row.expires_at > timezone.now()

    @pytest.mark.django_db
    def test_each_call_gives_a_different_token(self, user):
        first = create_link_token(user)
        second = create_link_token(user)

        assert first != second

    @pytest.mark.django_db
    def test_rejects_when_telegram_already_linked(self, user):
        TelegramLink.objects.create(user=user, telegram_id=TG_ID)

        with pytest.raises(LinkError):
            create_link_token(user)

        assert TelegramLinkToken.objects.count() == 0

    @pytest.mark.django_db
    def test_new_token_replaces_the_old_unused_one(self, user):
        old_token = create_link_token(user)
        new_token = create_link_token(user)

        assert TelegramLinkToken.objects.filter(user=user).count() == 1
        with pytest.raises(LinkError):
            confirm_link(old_token, TG_ID)  # the old link is dead
        confirm_link(new_token, TG_ID)  # the new one works


class TestConfirmLink:
    @pytest.mark.django_db
    def test_links_account_and_marks_token_used(self, user):
        token = create_link_token(user)

        result = confirm_link(token, TG_ID)

        assert result == user
        assert TelegramLink.objects.get(user=user).telegram_id == TG_ID
        assert TelegramLinkToken.objects.get(user=user).used_at is not None

    @pytest.mark.django_db
    def test_rejects_unknown_token(self):
        with pytest.raises(LinkError):
            confirm_link("not-a-real-token", TG_ID)

        assert TelegramLink.objects.count() == 0

    @pytest.mark.django_db
    def test_used_token_cannot_be_used_again(self, user):
        token = create_link_token(user)
        confirm_link(token, TG_ID)

        with pytest.raises(LinkError):
            confirm_link(token, OTHER_TG_ID)

        # Nothing changed after the second try.
        assert TelegramLink.objects.count() == 1
        assert TelegramLink.objects.get(user=user).telegram_id == TG_ID

    @pytest.mark.django_db
    def test_rejects_expired_token(self, user):
        token = create_link_token(user)
        TelegramLinkToken.objects.filter(user=user).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        with pytest.raises(LinkError):
            confirm_link(token, TG_ID)

        assert TelegramLink.objects.count() == 0

    @pytest.mark.django_db
    def test_rejects_inactive_user(self, user):
        token = create_link_token(user)
        user.is_active = False
        user.save()

        with pytest.raises(LinkError):
            confirm_link(token, TG_ID)

        assert TelegramLink.objects.count() == 0

    @pytest.mark.django_db
    def test_rejects_telegram_linked_to_another_account(self, user, other_user):
        TelegramLink.objects.create(user=other_user, telegram_id=TG_ID)
        token = create_link_token(user)

        with pytest.raises(LinkError):
            confirm_link(token, TG_ID)

        assert not TelegramLink.objects.filter(user=user).exists()
        # The token is not spent, because the whole operation failed.
        assert TelegramLinkToken.objects.get(user=user).used_at is None

    @pytest.mark.django_db
    def test_rejects_when_account_already_has_telegram(self, user):
        token = create_link_token(user)
        # Telegram was linked by another way after the token was made.
        TelegramLink.objects.create(user=user, telegram_id=OTHER_TG_ID)

        with pytest.raises(LinkError):
            confirm_link(token, TG_ID)

        assert TelegramLink.objects.get(user=user).telegram_id == OTHER_TG_ID
        assert TelegramLinkToken.objects.get(user=user).used_at is None


class TestQueries:
    @pytest.mark.django_db
    def test_is_telegram_linked(self, user):
        assert is_telegram_linked(user) is False

        TelegramLink.objects.create(user=user, telegram_id=TG_ID)

        assert is_telegram_linked(user) is True

    @pytest.mark.django_db
    def test_finds_user_by_telegram_id(self, user):
        TelegramLink.objects.create(user=user, telegram_id=TG_ID)

        assert get_user_by_telegram_id(TG_ID) == user

    @pytest.mark.django_db
    def test_returns_none_for_unknown_telegram_id(self):
        assert get_user_by_telegram_id(TG_ID) is None

    @pytest.mark.django_db
    def test_returns_none_for_inactive_user(self, user):
        TelegramLink.objects.create(user=user, telegram_id=TG_ID)
        user.is_active = False
        user.save()

        assert get_user_by_telegram_id(TG_ID) is None


class TestUnlinkTelegram:
    @pytest.mark.django_db
    def test_removes_the_link(self, user):
        TelegramLink.objects.create(user=user, telegram_id=TG_ID)

        unlink_telegram(user)

        assert not TelegramLink.objects.filter(user=user).exists()

    @pytest.mark.django_db
    def test_rejects_when_not_linked(self, user):
        with pytest.raises(LinkError):
            unlink_telegram(user)

    @pytest.mark.django_db
    def test_no_token_of_the_user_is_left_after_unlinking(self, user):
        token = create_link_token(user)
        confirm_link(token, TG_ID)  # the token is now used

        unlink_telegram(user)

        assert not TelegramLinkToken.objects.filter(user=user).exists()

    @pytest.mark.django_db
    def test_tokens_of_other_users_are_not_touched(self, user, other_user):
        create_link_token(other_user)
        TelegramLink.objects.create(user=user, telegram_id=TG_ID)

        unlink_telegram(user)

        assert TelegramLinkToken.objects.filter(user=other_user).count() == 1

    @pytest.mark.django_db
    def test_unused_tokens_stop_working(self, user):
        # A token was made, then Telegram got linked another way.
        token = create_link_token(user)
        TelegramLink.objects.create(user=user, telegram_id=TG_ID)

        unlink_telegram(user)

        with pytest.raises(LinkError):
            confirm_link(token, OTHER_TG_ID)

    @pytest.mark.django_db
    def test_telegram_can_be_linked_to_another_account_after_unlink(
        self, user, other_user
    ):
        TelegramLink.objects.create(user=user, telegram_id=TG_ID)
        unlink_telegram(user)

        token = create_link_token(other_user)
        confirm_link(token, TG_ID)

        assert TelegramLink.objects.get(telegram_id=TG_ID).user == other_user
