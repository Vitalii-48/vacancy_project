from datetime import timedelta


PARSE_STUCK_AFTER = timedelta(minutes=5)
PARSE_COOLDOWN = timedelta(minutes=5)

DEFAULT_DAYS = 30

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
)

CLEANUP_DAYS = 90

PARSE_RUN_KEEP_DAYS = 30
