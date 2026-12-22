from aiogram.types import BotCommand

# How many vacancies are shown on one page of the list.
PER_PAGE = 8

# Shown to a user who has not linked the account yet.
NOT_LINKED_TEXT = "Спочатку підключіть акаунт: сторінка «Telegram» на сайті."

# The menu list. The order here is the order in Telegram.
# The command names must match the handlers (Command("...")).
COMMANDS = [
    BotCommand(command="vacancies", description="Вакансії"),
    BotCommand(command="me", description="Мій акаунт"),
    BotCommand(command="unlink", description="Відключити акаунт"),
    BotCommand(command="about", description="Про бота"),
    BotCommand(command="start", description="Підключити акаунт"),
]

# Text of the /about command.
ABOUT_TEXT = (
    "Цей бот збирає вакансії Junior Python Developer (віддалена робота) "
    "з Jooble, DOU.ua, Work.ua та Robota.ua. Він працює разом із сайтом.\n"
    "Оновлювати з бота можна Jooble і DOU.ua, а Work.ua і Robota.ua "
    "оновлюються лише локально.\n\n"
    "Як почати:\n"
    "1. Увійдіть на сайті та відкрийте сторінку «Telegram».\n"
    "2. Натисніть «Підключити Telegram» і відкрийте посилання.\n"
    "3. У боті натисніть Start.\n\n"
    "Команди:\n"
    "/vacancies: вибір джерела, список вакансій, оновлення джерел\n"
    "/me: показати, під яким акаунтом ви увійшли\n"
    "/unlink: відключити Telegram від акаунта\n"
    "/about: ця довідка\n\n"
    "У списку натисніть на вакансію, щоб побачити картку. "
    "У картці можна відкрити вакансію, позначити «Відгукнувся» "
    "або «Нерелевантна». Статуси особисті, їх бачите тільки ви."
)

# Status filter buttons: (value, label). Values match jobs.queries.VALID_STATUSES.
STATUS_FILTERS = [
    ("all", "Усі"),
    ("applied", "Відгукнуті"),
    ("unapplied", "Не відгукнуті"),
    ("irrelevant", "Нерелевантні"),
]
STATUS_LABELS = dict(STATUS_FILTERS)
