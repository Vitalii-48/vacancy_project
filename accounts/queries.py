from .models import Profile


def get_profile_text(user) -> str | None:
    """Saved resume text of this user, or None."""
    return Profile.objects.filter(user=user).values_list("resume_text", flat=True).first()
