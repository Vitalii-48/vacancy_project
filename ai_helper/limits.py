from datetime import date

from django.db.models import F
from django.utils import timezone

from .constants import AI_DAILY_LIMIT
from .exceptions import AIQuotaExceeded
from .models import AiUsage


def remaining_requests(user) -> int:
    """How many AI requests the user can still make today."""
    used = (
        AiUsage.objects.filter(user=user, day=timezone.localdate())
        .values_list("count", flat=True)
        .first()
    ) or 0
    return max(AI_DAILY_LIMIT - used, 0)


def spend_request(user) -> date:
    """Take one request from today's limit. Return the day that was charged."""
    day = timezone.localdate()
    # get_or_create handles two requests creating the row at the same time.
    AiUsage.objects.get_or_create(user=user, day=day)
    # One atomic UPDATE: the counter can never go above the limit.
    updated = AiUsage.objects.filter(
        user=user, day=day, count__lt=AI_DAILY_LIMIT
    ).update(count=F("count") + 1)
    if not updated:
        raise AIQuotaExceeded("Денний ліміт AI-запитів вичерпано. Спробуйте завтра.")
    return day


def refund_request(user, day: date) -> None:
    """Give one request back (the AI failed). Uses the charged day, not today."""
    AiUsage.objects.filter(user=user, day=day, count__gt=0).update(count=F("count") - 1)