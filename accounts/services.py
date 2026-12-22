from .exceptions import ProfileError
from .models import Profile
from .text import PROFILE_MAX_LENGTH, clean_resume_text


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
