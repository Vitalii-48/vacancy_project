from datetime import timedelta


# A "running" parse older than this is considered dead and gets closed.
PARSE_STUCK_AFTER = timedelta(minutes=5)
# Minimum pause between two runs of the same source.
PARSE_COOLDOWN = timedelta(minutes=5)

# Vacancies are collected over this many days
DEFAULT_DAYS = 30

# User-Agent string used to identify the client as a web browser.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
)

CLEANUP_DAYS = 90

# Finished parse runs older than this are deleted.
PARSE_RUN_KEEP_DAYS = 30
