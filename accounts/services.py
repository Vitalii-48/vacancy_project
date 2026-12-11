import hashlib
import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from .exceptions import LinkError, ProfileError
from .models import Profile, TelegramLink, TelegramLinkToken
from .text import PROFILE_MAX_LENGTH, clean_resume_text


# How long a link is valid.
TOKEN_LIFETIME = timedelta(minutes=15)


def _hash(token: str) -> str:
    """Scramble the token. The same token always gives the same hash."""
    return hashlib.sha256(token.encode()).hexdigest()


@transaction.atomic
def create_link_token(user) -> str:
    """Make a new one-time token for the user. Return the real token."""
    if TelegramLink.objects.filter(user=user).exists():
        raise LinkError("Telegram уже підключено до цього акаунта.")

    # Delete old unused tokens: only the newest link must work.
    TelegramLinkToken.objects.filter(user=user, used_at__isnull=True).delete()

    token = secrets.token_urlsafe(32)  # random and safe to put in a URL
    TelegramLinkToken.objects.create(
        user=user,
        token_hash=_hash(token),  # we save only the hash
        expires_at=timezone.now() + TOKEN_LIFETIME,
    )
    return token


@transaction.atomic
def confirm_link(token: str, telegram_id: int):
    """Link the Telegram ID to the account of the token. Return the user."""
    # select_for_update locks the row: two clicks cannot use one token.
    link_token = (
        TelegramLinkToken.objects.select_for_update()
        .select_related("user")
        .filter(token_hash=_hash(token))
        .first()
    )
    if link_token is None:
        raise LinkError("Невірне посилання.")
    if link_token.used_at is not None:
        raise LinkError("Це посилання вже використано.")
    if link_token.expires_at <= timezone.now():
        raise LinkError("Посилання прострочене. Створіть нове на сайті.")

    user = link_token.user
    if not user.is_active:
        raise LinkError("Акаунт вимкнено.")
    if TelegramLink.objects.filter(telegram_id=telegram_id).exists():
        raise LinkError("Цей Telegram уже прив'язано до іншого акаунта.")
    if TelegramLink.objects.filter(user=user).exists():
        raise LinkError("Telegram уже підключено до цього акаунта.")

    try:
        # Inner atomic = savepoint. A database error will not break the outer one.
        with transaction.atomic():
            TelegramLink.objects.create(user=user, telegram_id=telegram_id)
    except IntegrityError:
        # Two requests came at the same time and one was faster.
        raise LinkError("Не вдалося прив'язати. Спробуйте ще раз.") from None

    link_token.used_at = timezone.now()
    link_token.save(update_fields=["used_at"])
    return user


@transaction.atomic
def unlink_telegram(user) -> None:
    """Remove the link between the account and its Telegram."""
    deleted, _ = TelegramLink.objects.filter(user=user).delete()
    if not deleted:
        raise LinkError("Telegram не підключено.")

    # Old unused tokens must not work after unlinking.
    TelegramLinkToken.objects.filter(user=user, used_at__isnull=True).delete()


def save_profile(user, text: str) -> None:
    """Create or update the profile of this user. Always the cleaned text."""
    cleaned = clean_resume_text(text)
    if not cleaned:
        raise ProfileError("Текст профілю порожній.")
    if len(cleaned) > PROFILE_MAX_LENGTH:
        raise ProfileError(f"Максимум {PROFILE_MAX_LENGTH} символів.")
    # update_or_create is atomic: no duplicate rows on a double click.
    Profile.objects.update_or_create(user=user, defaults={"resume_text": cleaned})


def delete_profile(user) -> None:
    """Delete the profile. Safe to call when there is none."""
    Profile.objects.filter(user=user).delete()