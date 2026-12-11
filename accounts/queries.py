from .models import Profile, TelegramLink


def is_telegram_linked(user) -> bool:
    """True if the user already has a linked Telegram."""
    return TelegramLink.objects.filter(user=user).exists()


def get_user_by_telegram_id(telegram_id: int):
    """Return the active user linked to this Telegram ID, or None."""
    link = (
        TelegramLink.objects.select_related("user")
        .filter(telegram_id=telegram_id, user__is_active=True)
        .first()
    )
    return link.user if link else None


def get_profile_text(user) -> str | None:
    """Saved resume text of this user, or None."""
    return Profile.objects.filter(user=user).values_list("resume_text", flat=True).first()