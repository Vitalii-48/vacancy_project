# vacancy_project

A Django website that collects junior Python job vacancies from several job sites.
Visitors can read them, registered users can filter them, track their own applications
and ask an AI helper how well a vacancy fits them.

Sources: Jooble, DOU.ua (web sources), Work.ua, Robota.ua (local sources, see "Parsing").

Live site: [https://vacancy-project.onrender.com/](https://vacancy-project.onrender.com/)

---

## Features

**Guest (no registration)**
- Choose one source and see its vacancies (all four sources can be viewed).
- Filter by period.
- Start parsing of one web source (Jooble or DOU.ua).

**Registered user**
- See vacancies from all sources.
- Mark a vacancy as "applied" or "not relevant". Statuses are private: every user has their own.
- Filter by source, by status (all, applied, not applied, not relevant) and by period.
- Start parsing of one web source or of all web sources.
- Link a Telegram account (page "Telegram" on the site), use the same vacancies in the bot,
  and unlink it at any time.
- Analyze a vacancy with AI (button "Розібрати з AI", see "AI helper").

**Period filter**
- Choices: today and yesterday, 7, 14 or 30 days. The default is 7 days.
- It works for all sources, also for the local ones, and the choice is kept in the page links and after the status buttons.
- It is not applied to the status "applied": a vacancy you applied to must not disappear from the list.
- The period is checked by the publication date of the vacancy. If the source gave no date, the date
  we saved the vacancy is used.

**Dates in the list**
- The column "Дата" shows the publication date (`Vacancy.published_on`).
- If the parser did not find it, the date of our database is shown with an asterisk `*`
  and a footnote under the table.
- When a later run finds the real date, it is filled in automatically. A known date is never overwritten.
- The list is sorted by this date, newest first.

**Parsing: web and local sources**
- Parsers always collect the last 30 days (the largest period of the filter).
- Web sources (Jooble, DOU.ua) need no browser. The site, the bot and the `run_web` command can start them.
- Local sources (Work.ua, Robota.ua) need a real browser (Chrome). Only the owner starts them,
  with `run_all` on their own computer.
- All four sources are always listed on the site. For a local source the site shows no update button,
  only a short note "оновлюються лише локально" and the time of the last update.
- Under "all sources" there is one button "Оновити DOU.ua і Jooble" (the names come from the list of web sources).

**Protection**
- Pause of 5 minutes between two runs of the same source.
- Only one run per source at the same time (enforced by a database constraint).
- Every run is saved in the `ParseRun` table (who, when, result), also runs started from the command line.
- The server refuses to start a local source, even if the request is forged.
- Old vacancies (90 days) are deleted after every run, except the ones a user applied to.
- AI limit: 25 requests per user per day. The counter is one atomic `UPDATE`, so parallel requests
  cannot go over the limit. A request is given back if the AI fails.
- Email, phone numbers and @handles are removed from the saved profile text on the server.
- AI errors are shown to the user in one short line. Details go to the log only.
- In production every `http://` request is redirected to `https://`, cookies are secure-only and HSTS is on.

---

## AI helper

The page "Розібрати з AI" (login required) gives advice on one vacancy: fits or not, what to pay
attention to, hard terms in simple words. The AI only advises: the user decides "applied" or "not relevant".

- The user pastes the resume text (max 1000 characters, no phone or email) and presses "Проаналізувати".
  Up to 3 follow-up questions per analysis.
- Every analysis and every follow-up takes 1 request from the daily limit (25).
- The profile (cleaned resume text) can be saved, updated and deleted. It is the only thing
  saved permanently. The profile is always taken from `request.user`, never from the form.
- The conversation (questions and AI answers) is kept temporarily in the Django session, which is
  the database table `django_session`. The resume and vacancy texts are NOT kept there: a follow-up
  question builds the same context again from the form, and a hash check proves the texts did not
  change. The chat is erased when the page is opened again, when a new analysis starts, or when the
  user logs out. Expired sessions are removed by `clearsessions` (see "Maintenance").
  AI answers are never saved in the vacancy or profile tables.

**Vacancy text**
- When the page opens, the vacancy text is loaded automatically (DOU.ua only) and put into the field
  "Текст вакансії". The user can fix it or paste their own (max 6000 characters, never saved).
- The loaded page is public text, so it is cached in memory (up to 1 hour, a failed load 5 minutes). However often
  the page is opened, the vacancy site gets about one request per vacancy per hour. The cache lives in the process:
  it is lost when the service restarts or sleeps (a free Render service sleeps after 15 minutes without traffic),
  and it is not shared between workers. If that matters, switch `CACHES` to a shared backend (database or Redis).
- If the field is empty, a warning says that without the vacancy text an exact comparison is impossible.
  The analysis is still allowed, but the answer is approximate ("Опису немає, висновок неточний").
- Work.ua and Jooble block plain requests (403), so the site does not even try: the user pastes the text.
- "Проаналізувати" never loads a page: it uses the text from the field.
- The page is loaded only from our own link (allowed domains, redirects are checked, size and time are limited).
- For DOU.ua only the block with the description is taken (not the menu, other vacancies or login forms),
  and the line breaks are kept. If the block is not found, the text of the whole page is used.

**When a follow-up is refused (and costs nothing)**
- The resume text changed after the analysis.
- The vacancy text changed after the analysis.
- The limit of 3 follow-ups is used up.

In all these cases the user presses "Проаналізувати" again.

**Answers and errors**
- The prompt asks for short plain-text answers (under 200 words, no markdown, no repeats).
- If the model ran out of tokens, the answer gets a note "Відповідь обрізано через ліміт довжини".
- If the AI provider is overloaded (429), the user sees a separate message, and the spent request is given back.
- The AI form blocks a double submit, so a double click does not spend two requests.

**Security**
- The vacancy and the resume are untrusted data: the prompt tells the AI to ignore any commands
  inside them, and `<` `>` are escaped.
- The API key is only in `.env` and in Render, never in git.

Provider: any OpenAI-compatible API (default: Groq, `openai` package). To change the provider,
set `AI_BASE_URL`, `AI_MODEL` and `AI_API_KEY` in `.env`. No code changes are needed.

---

## Getting started

### 1. Install

```bash
pip install -r requirements.txt         # the website (this is what Render installs)
pip install -r requirements-local.txt   # + packages for Work.ua and Robota.ua parsers (local only)
```

### 2. Create your `.env` file

Copy the example file and fill in your own values (see "Configuration" below):

```bash
cp .env.example .env
```

On Windows PowerShell: `Copy-Item .env.example .env`

For local work set `DEBUG=True` (otherwise secure cookies need HTTPS).

### 3. Create the database tables

```bash
python manage.py migrate
```

### 4. Create an administrator

```bash
python manage.py createsuperuser
```

### 5. Run the site

```bash
python manage.py runserver
```

### 6. Run the parsers from the command line (optional)

```bash
python manage.py run_web   # Jooble, DOU.ua (no browser needed)
python manage.py run_all   # all four sources (needs Chrome: run it only on your own computer)
```

Every run is saved in `ParseRun`, so the site shows "last update" also for local sources.
One broken source does not stop the others.

The first line of the output is the database host. **The commands write to the database from `.env`,
which may be the live one: check this line before you run them.**

### 7. Check the AI settings (optional)

```bash
python manage.py check_ai
```

It sends one test message and shows the model and the answer. If the key or the model is wrong,
the reason is in the log lines above the error.

### 8. Run the Telegram bot (optional)

```bash
python manage.py run_bot
```

This runs the bot with polling, for local use only, and only while no webhook is set for the bot token.
To use the bot, open the "Telegram" page on the site, press the button and open the link in Telegram.

Bot commands: `/vacancies`, `/me`, `/unlink`, `/about`, `/start`.
In the bot, local sources have an info button instead of "refresh", and the vacancy card shows
"(дата додавання)" when the publication date is unknown.

### 9. Maintenance

```bash
python manage.py clearsessions   # removes expired sessions (the AI chat is kept there); run it about once a week
```

Old rows are removed by the code itself, no cron job is needed:
- vacancies older than 90 days (not applied) and finished parse runs older than 30 days: after every parse run;
- AI daily counters older than 7 days: at the first AI request of the day of that user;
- Telegram link tokens: when a new token is made and when Telegram is unlinked.

---

## Configuration

The project uses environment variables for database settings, API keys and other secrets.

1. Copy `.env.example` to `.env`.
2. Fill in your own values.
3. Never commit `.env` or real secrets to Git.

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

On Render, set the same environment variables in the service's **Environment** settings.

See `.env.example` for the complete list of required and optional variables.
The AI limits are constants in `ai_helper/constants.py` (`AI_DAILY_LIMIT`, `AI_MAX_FOLLOWUPS`,
`AI_MAX_TOKENS`, `MAX_VACANCY_TEXT`). A reasoning model spends part of `AI_MAX_TOKENS` on thinking,
so keep it high. Free limits of the AI provider can change, so check them in its console.

---

## Tests

Tests use `pytest` and `pytest-django`. They need no internet, browser or real database:
parsers and the AI provider get fake responses, and the database is a temporary SQLite in memory
(`vacancy_project/settings_test.py`).

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests need the required variables from `.env.example` (real or fake values: CI uses fake ones).

GitHub Actions (`.github/workflows/ci.yml`) runs on every push and pull request to `main`: `ruff check .`
(rules in `ruff.toml`), `makemigrations --check` (a forgotten migration fails the build) and `pytest`.
Run the same locally before a commit:

```bash
ruff check .
python manage.py makemigrations --check --dry-run
python -m pytest
```

Tests mirror the project structure: `jobs/` is tested in `tests/jobs/`, `accounts/` in `tests/accounts/`,
`ai_helper/` in `tests/ai_helper/`, `telegram_bot/` in `tests/bot/`.

| Area | Files |
|---|---|
| Filters (junior level, Python, date) | `tests/jobs/test_filters.py` |
| Parsers (DOU, Jooble, Work.ua) | `tests/jobs/parsers/` |
| Source groups (web and local) | `tests/jobs/test_sources.py` |
| Services (save vacancies and dates, statuses, start parsing, pause, `run_now`, cleanup of old vacancies) | `tests/jobs/test_services.py` |
| Commands (`run_web`, `run_all`) | `tests/jobs/test_commands.py` |
| Vacancy views (list, period filter, dates, status buttons, safe redirect, local sources) | `tests/jobs/test_views.py` |
| AI helper (text cleaning, daily limit, analysis, vacancy text, follow-ups, profile) | `tests/ai_helper/test_ai.py` |
| AI client (answer, cut answer, 429, hidden errors, `AI_BASE_URL`) | `tests/ai_helper/test_client.py` |
| `check_ai` command | `tests/ai_helper/test_check_ai.py` |
| Registration (form and views) | `tests/accounts/test_forms.py`, `tests/accounts/test_views.py` |
| User admin (counters and sorting) | `tests/accounts/test_admin.py` |
| Telegram linking (token, confirm, unlink, queries) | `tests/bot/test_link_services.py` |
| Telegram page on the site (access, token creation, unlink) | `tests/bot/test_connect_view.py` |
| Bot middleware, keyboards, webhook | `tests/bot/` |

The bot code is async. Its tests run the async code with `async_to_sync`,
and Telegram is replaced by fake objects, so no real message is sent.

---

## Architecture

Each layer does one job:

| Layer | File | Job |
|---|---|---|
| Parsers | `jobs/parsers/*.py` | Get raw vacancies from a site (with the publication date). They never write to the database. |
| Registry | `jobs/parsers/registry.py` | Maps a source to its parser: `WEB_PARSERS`, `LOCAL_PARSERS`, `ALL_PARSERS`. Local parsers are imported only when they run, so the website needs no browser packages. |
| Sources | `jobs/sources.py` | Which source is web and which is local (names only, no heavy imports). |
| Filters | `jobs/filters.py` | Shared rules: how old, junior or not, Python or not. |
| Queries | `jobs/queries.py` | Read data: the list with status and period filters, sources, last run. |
| Services | `jobs/services.py` | Change data: save vacancies and dates, set statuses, start parsing (`start_parse`, `run_now`). Uses transactions. |
| Models | `jobs/models.py` | `Vacancy`, `UserVacancy`, `ParseRun`. |
| Views | `jobs/views.py`, `accounts/views.py`, `ai_helper/views.py`, `telegram_bot/views.py` | Take a request, return a page. No business logic. |
| Errors | `jobs/exceptions.py`, `accounts/exceptions.py`, `ai_helper/exceptions.py`, `telegram_bot/exceptions.py` | Short errors whose text is safe to show to the user. |
| AI client | `ai_helper/client.py` | Talks to any OpenAI-compatible provider (`AI_BASE_URL`). Any provider error becomes a short `AIError`. |
| AI service | `ai_helper/service.py` | Builds the prompt, chooses the vacancy text, spends and refunds the daily limit, keeps the chat state. |
| AI limit | `ai_helper/limits.py` | Atomic daily counter (`AiUsage`). |
| Vacancy text | `ai_helper/page_text.py` | Loads a vacancy page by our own link (allowed domains, timeout, size limit). |
| Profile | `accounts/models.py`, `accounts/text.py` | Saved resume text and its cleaning. |
| Bot | `telegram_bot/bot.py`, `handlers/`, `webhook.py` | Telegram interface (aiogram), the webhook and the commands `run_bot` and `set_webhook`. Handlers call the same queries and services as the site. |
| Account linking | `telegram_bot/models.py`, `queries.py`, `services.py` | One-time token links a Telegram ID to a site account (`TelegramLink`, `TelegramLinkToken`). The site page `/telegram/` and the bot use the same services. |
| Constants | `jobs/constants.py`, `ai_helper/constants.py` | Numbers and limits in one place (days, pauses, AI limits). No magic numbers in the code. |
| Admin | `accounts/admin.py` | The user list with counters, editing users. |

Dependencies go one way: `ai_helper` uses `jobs` and `accounts`; `telegram_bot` uses `jobs`.
`jobs`, `accounts` know nothing about `ai_helper` or `telegram_bot`; `accounts` and `telegram_bot` do not know each other.

### Filters

- Parsers keep only vacancies from the last 30 days.
- Level: the title is more important than the description. A junior word in the title is good,
  a senior word in the title is bad. If the title has no level, the description is checked.
  No level anywhere is also good.
- Some sites already filter in the URL or API (DOU: experience, remote, Python. Work.ua: remote, Python).
  Those checks are not repeated in code.
- The period filter of the list is a separate thing: it only chooses what to show from the database.

### Transactions

- Saving vacancies and changing a status are single atomic operations.
- The AI call is never inside a database transaction (it is a long network call).
  The daily limit is spent first and given back if the AI fails.

---

## Project Structure

```
vacancy_project/
│
├── jobs/                       # Vacancies and parsing
│   ├── models.py               # Vacancy (with published_on), UserVacancy, ParseRun
│   ├── sources.py              # Web and local source groups
│   ├── queries.py              # Read queries, period filter
│   ├── services.py             # Save vacancies, statuses, start parsing, run_now
│   ├── filters.py              # Shared filter rules
│   ├── constants.py
│   ├── exceptions.py           # ParserError, ParseNotAllowed
│   ├── views.py                # Vacancy list, status buttons, parse buttons
│   ├── management/commands/
│   │   ├── run_web.py          # Run the web parsers (Jooble, DOU)
│   │   ├── run_all.py          # Run all four parsers (needs Chrome, local only)
│   │   └── _runner.py          # Shared code of the two commands
│   ├── migrations/             # Database migrations (keep them in git)
│   └── parsers/
│       ├── registry.py         # source -> parser
│       ├── dou.py              # RSS feed (web)
│       ├── jooble.py           # API (web)
│       ├── work.py             # Selenium (local)
│       ├── robota.py           # Playwright (local)
│       └── indeed.py           # Not connected yet
│
├── ai_helper/                  # AI analysis of a vacancy
│   ├── models.py               # AiUsage (daily counter)
│   ├── limits.py               # Spend and refund the daily limit
│   ├── client.py               # OpenAI-compatible client (Groq by default)
│   ├── service.py              # Prompt, vacancy text, chat state, charge and refund
│   ├── page_text.py            # Safe loading of the vacancy page text
│   ├── forms.py                # Resume, vacancy text and question forms
│   ├── views.py                # AI page
│   ├── urls.py
│   ├── exceptions.py           # AIError, AIQuotaExceeded, AIChatError
│   ├── constants.py            # Limits
│   └── management/commands/
│       └── check_ai.py         # Test message to the AI provider
│
├── accounts/                   # Registration, login, profile
│   ├── models.py               # Profile
│   ├── admin.py                # User admin with counters
│   ├── text.py                 # Cleaning of the resume text
│   ├── services.py             # Save and delete profile
│   ├── queries.py              # Read queries
│   ├── exceptions.py           # ProfileError
│   ├── forms.py
│   ├── views.py
│   └── urls.py
│
├── telegram_bot/               # Telegram: linking an account, the bot, the webhook
│   ├── models.py               # TelegramLink, TelegramLinkToken
│   ├── services.py             # Link token, confirm link, unlink
│   ├── queries.py              # Is linked, user by Telegram ID
│   ├── exceptions.py           # LinkError
│   ├── views.py                # Site page: connect and unlink Telegram
│   ├── urls.py                 # /telegram/, /telegram/unlink/, /telegram/webhook/
│   ├── webhook.py              # Takes updates from Telegram
│   ├── bot.py                  # Bot, dispatcher, menu commands
│   ├── callbacks.py            # Button data classes
│   ├── keyboards.py            # Buttons
│   ├── middlewares.py          # Finds the site user by Telegram ID
│   ├── constants.py
│   ├── handlers/               # start, profile, vacancies
│   └── management/commands/
│       ├── run_bot.py          # Run the Telegram bot (polling, local only)
│       └── set_webhook.py      # Tell Telegram the webhook address
│
├── tests/                      # pytest tests (same structure as the code)
│   ├── accounts/               # test_admin, test_forms, test_views
│   ├── ai_helper/              # test_ai, test_client, test_check_ai
│   ├── bot/                    # test_link_services, test_connect_view, test_auth_middleware, test_webhook, test_keyboards
│   └── jobs/                   # test_filters, test_services, test_views, test_sources, test_commands, parsers/
│
├── templates/
│   ├── base.html
│   ├── accounts/               # register.html, login.html
│   ├── telegram_bot/connect.html
│   ├── ai_helper/analyze.html
│   ├── jobs/vacancy_list.html
│   └── admin/base_site.html
│
├── vacancy_project/            # Django project configuration
│   ├── settings.py
│   ├── settings_test.py        # Settings for tests (SQLite in memory)
│   ├── urls.py
│   ├── asgi.py                 # Used on Render (uvicorn)
│   └── wsgi.py
│
├── .env                        # Real secrets (not in git)
├── .env.example                # Placeholder secrets values
├── manage.py
├── tools/
│   └── project_tree.py         # Prints the project tree for this README
├── pytest.ini                  # pytest settings
├── ruff.toml                   # linter rules
├── requirements.txt            # Packages for the website (Render)
├── requirements-local.txt      # + packages for the local parsers (Work.ua, Robota.ua)
├── requirements-dev.txt        # + packages for tests and linting
├── Procfile                    # Start command for Heroku-style hosts (Render uses its own Start Command)
└── README.md
```

---

## Known limits

- **Work.ua and Robota.ua need a real browser.** Render has no Chrome, so these two sources are updated only
  by the owner with `python manage.py run_all` on a local computer (Robota.ua also opens a visible window,
  and Cloudflare lets it in only sometimes).
- **Indeed** has a parser file, but it is not connected.
- **Old vacancies without a publication date** show the date of our database with an asterisk until a new run
  finds the real date.
- **Jooble** gives the date of the last update of a vacancy, not always the first publication date.
- **AI and vacancy text.** Work.ua and Jooble block plain requests, so for them the user pastes the vacancy
  text. Without it the answer is approximate.
- **Telegram bot** runs on Render through a webhook. Locally it can run with polling
  (`python manage.py run_bot`), but only while no webhook is set for that bot token.
  The bot has no period filter.
- Keyword filters cannot read the full text of a vacancy.
- Parsing from the site runs in a background thread. A server restart can interrupt a run
  (such a run is closed automatically after 5 minutes).
- The AI questions and answers are kept temporarily in the session table (`django_session`) until the user logs
  out, opens the page again, or the session expires. The resume and vacancy texts are not kept there. Run `python manage.py clearsessions` from time to time.
- A free plan of the AI provider (Groq by default) has limits that can change.

---

## Planned

- Hide vacancies for a single user only.
- Parsing option: keyword.
- Period filter in the Telegram bot.

---

## Deployment (Render, free plan)

The site runs as a Render **Web Service** on the free plan. It is connected to this GitHub repository (branch `main`).
Every commit starts a new deploy automatically (Auto-Deploy: On Commit).

### Service settings

| Setting | Value |
|---|---|
| Build Command | `pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic --noinput` |
| Start Command | `uvicorn vacancy_project.asgi:application --host 0.0.0.0 --port $PORT` |

- **Build Command** installs packages, applies database migrations and collects static files (served by WhiteNoise).
  Migrations run on every deploy, so tables are always up to date.
- **Start Command** starts the web server.

### Environment variables

Set these in the Render dashboard (Environment). Never put real values in git.

`V_SECRET_KEY`, `DEBUG` (`False`), `ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`,
`JOOBLE_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBHOOK_SECRET`,
`AI_API_KEY`, `AI_MODEL` (optional: `AI_BASE_URL`, `AI_TIMEOUT`, `SECURE_HSTS_SECONDS`)

With `DEBUG=False` the site trusts the `X-Forwarded-Proto` header of the Render proxy, uses secure cookies,
redirects `http://` to `https://` (except `/ping/`) and sends the HSTS header.

HSTS makes browsers remember "https only", and this is hard to undo. The default is 1 hour (`3600`).
When everything works, raise it with the variable `SECURE_HSTS_SECONDS` (for example `2592000` is 30 days).
`includeSubdomains` and `preload` are off on purpose: `onrender.com` is a shared domain.
Check the settings before a deploy (with `DEBUG=False`): `python manage.py check --deploy`.

### Telegram webhook

After a deploy, tell Telegram where to send updates (run it once, and again if the address changes):

```bash
python manage.py set_webhook https://vacancy-project.onrender.com
```

The bot and the site share one process. A free Render service sleeps after 15 minutes
without traffic, so the first answer after a pause can take about a minute.