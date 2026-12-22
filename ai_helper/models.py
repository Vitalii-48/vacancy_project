from django.conf import settings
from django.db import models


class AiUsage(models.Model):
    """How many AI requests one user made on one day (the daily limit)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_usages",
    )
    day = models.DateField()
    count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        # One row per user per day. This index also serves lookups by user.
        # The name differs from the old one: in PostgreSQL index names must be unique.
        constraints = [
            models.UniqueConstraint(fields=["user", "day"], name="unique_aiusage_user_day"),
        ]

    def __str__(self):
        return f"{self.user} {self.day}: {self.count}"
