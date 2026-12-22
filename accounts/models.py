from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Cleaned resume text of one user. Used only for the AI helper."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    resume_text = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile of {self.user}"
