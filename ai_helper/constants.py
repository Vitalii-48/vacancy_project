AI_DAILY_LIMIT = 25
AI_MAX_FOLLOWUPS = 3
AI_MAX_TOKENS = 3000

MAX_VACANCY_TEXT = 6000

# The loaded vacancy page is a public text, not user data: it is cached in memory,
# so repeated opens of the page (by anyone) do not hit the vacancy site again.
VACANCY_TEXT_CACHE_TTL = 60 * 60
VACANCY_TEXT_FAILED_TTL = 5 * 60

AI_USAGE_KEEP_DAYS = 7
