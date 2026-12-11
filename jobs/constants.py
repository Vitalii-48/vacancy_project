# Default number of days for which vacancies are considered recent.
DEFAULT_DAYS = 7

# User-Agent string used to identify the client as a web browser.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36"
)

CLEANUP_DAYS = 90

# AI helper limits. One counter per user per day: analysis and follow-ups both count.
AI_DAILY_LIMIT = 25
AI_MAX_FOLLOWUPS = 3
AI_MAX_TOKENS = 800