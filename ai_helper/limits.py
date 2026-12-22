from datetime import date, timedelta

from django.db.models import F
from django.utils import timezone

from .constants import AI_DAILY_LIMIT, AI_USAGE_KEEP_DAYS
from .exceptions import AIQuotaExceeded
from .models import AiUsage


async def remaining_requests(user) -> int:
    """How many AI requests the user can still make today."""
    used = (
        await AiUsage.objects.filter(user=user, day=timezone.localdate())
        .values_list("count", flat=True)
        .afirst()
    ) or 0
    return max(AI_DAILY_LIMIT - used, 0)


async def spend_request(user) -> date:
    """Take one request from today's limit. Return the day that was charged."""
    day = timezone.localdate()
    # get_or_create handles two requests creating the row at the same time.
    _, created = await AiUsage.objects.aget_or_create(user=user, day=day)
    if created:
        # The first request of the day: drop this user's old counters, so the table
        # does not grow forever (no cron job is needed).
        await AiUsage.objects.filter(
            user=user, day__lt=day - timedelta(days=AI_USAGE_KEEP_DAYS)
        ).adelete()
    # One atomic UPDATE: the counter can never go above the limit.
    updated = await AiUsage.objects.filter(
        user=user, day=day, count__lt=AI_DAILY_LIMIT
    ).aupdate(count=F("count") + 1)
    if not updated:
        raise AIQuotaExceeded("Денний ліміт AI-запитів вичерпано. Спробуйте завтра.")
    return day


async def refund_request(user, day: date) -> None:
    """Give one request back (the AI failed). Uses the charged day, not today."""
    await AiUsage.objects.filter(user=user, day=day, count__gt=0).aupdate(count=F("count") - 1)
