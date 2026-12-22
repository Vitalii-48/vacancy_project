# AI helper limits. One counter per user per day: analysis and follow-ups both count.
AI_DAILY_LIMIT = 25
AI_MAX_FOLLOWUPS = 3
AI_MAX_TOKENS = 3000

# Max length of the vacancy text pasted by the user.
MAX_VACANCY_TEXT = 6000

# The loaded vacancy page is a public text, not user data: it is cached in memory,
# so repeated opens of the page (by anyone) do not hit the vacancy site again.
VACANCY_TEXT_CACHE_TTL = 60 * 60  # seconds: a loaded page
VACANCY_TEXT_FAILED_TTL = 5 * 60  # seconds: a failed load, so a broken site is not hammered

# Daily counters older than this are deleted (only today's counter matters).
AI_USAGE_KEEP_DAYS = 7
