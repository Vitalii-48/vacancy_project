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
- Start parsing of one web source (Jooble or DOU.ua).

**Registered user**
- See vacancies from all sources.
- Mark a vacancy as "applied" or "not relevant". Statuses are private: every user has their own.
- Filter by source and by status (all, applied, not applied, not relevant).
- The "Period" filter (today and yesterday, 7, 14, 30 days) applies to the list; data collection by parsers always covers 30 days.
- Start parsing of one web source or of all web sources.
- Link a Telegram account (page "Telegram" on the site), use the same vacancies in the bot,
  and unlink it at any time.
- Analyze a vacancy with AI (button "Розібрати з AI", see "AI helper").

**Parsing: web and local sources**
- Web sources (Jooble, DOU.ua) need no browser. The site, the bot and the `run_web` command can start them.
- Local sources (Work.ua, Robota.ua) need a real browser (Chrome). Only the owner starts them,
  with `run_all` on their own computer.
- All four sources are always listed on the site. Local ones are marked "лише локально" and show
  the time of the last update instead of an update button.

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

---

## AI helper

The page "Розібрати з AI" (login required) gives advice on one vacancy: fits or not, what to pay
attention to, hard terms in simple words. The AI only advises: the user decides "applied" or "not relevant".

- The user pastes the resume text (max 1000 characters, no phone or email) and presses "Проаналізувати".
  Up to 3 follow-up questions per analysis.
- Every analysis and every follow-up takes 1 request from the daily limit (25).
- If the resume text changed after the analysis, a follow-up is refused and costs nothing.
  The user presses "Проаналізувати" again.
- The profile (cleaned resume text) can be saved, updated and deleted. It is the only thing stored.
  The profile is always taken from `request.user`, never from the form.
- The conversation lives in the Django session and is erased when the page is opened again or a new
  analysis starts. AI answers are never saved in our own tables.
- The vacancy text is loaded from our own link (allowed domains only, redirects are checked, size and time are limited).
  DOU.ua works. Work.ua and Jooble block plain requests (403), so the AI works with the title and company
  and the user sees a warning "Опису немає, висновок неточний".
- The vacancy and the resume are treated as untrusted data: the prompt tells the AI to ignore any commands
  inside them, and `<` `>` are escaped.
- Provider: Groq (`groq` package). To change the provider, edit only `ai_helper/client.py`.

---

## Getting started

### 1. Install

```bash
pip install -r requirements.txt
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

### 7. Run the Telegram bot (optional)

```bash
python manage.py run_bot
```

This runs the bot with polling, for local use only, and only while no webhook is set for the bot token.
To use the bot, open the "Telegram" page on the site, press the button and open the link in Telegram.

Bot commands: `/vacancies`, `/me`, `/unlink`, `/about`, `/start`.

---

## Configuration

PostgreSQL is used as the database. Secrets are stored in the `.env` file:

```env
V_SECRET_KEY=your_django_secret_key
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1

DB_NAME=...
DB_USER=...
DB_PASSWORD=...
DB_HOST=...
DB_PORT=...

JOOBLE_API_KEY=your_api_key_here
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_BOT_USERNAME=your_name_bot
TELEGRAM_WEBHOOK_SECRET=your_webhook

# AI helper (Groq). Pick a small free chat model in the Groq console.
AI_API_KEY=your_groq_api_key
AI_MODEL=model_name_from_groq_console
AI_TIMEOUT=30
```

The AI limits are constants in `ai_helper/constants.py` (`AI_DAILY_LIMIT`, `AI_MAX_FOLLOWUPS`, `AI_MAX_TOKENS`).
Free Groq limits can change, so check them in the Groq console.

---

## Tests

Tests use `pytest` and `pytest-django`. They need no internet, browser or real database:
parsers and the AI provider get fake responses, and the database is a temporary SQLite in memory
(`vacancy_project/settings_test.py`).

```bash
pip install -r requirements-dev.txt
python -m pytest
```

A `.env` file must exist (see `.env.example`), because the test settings reuse the normal settings.

Tests mirror the project structure: `jobs/` is tested in `tests/jobs/`, `accounts/` in `tests/accounts/`.

| Area | Files |
|---|---|
| Filters (junior level, Python, date) | `tests/jobs/test_filters.py` |
| Parsers (DOU, Jooble, Work.ua) | `tests/jobs/parsers/` |
| Source groups (web and local) | `tests/jobs/test_sources.py` |
| Services (save vacancies, statuses, start parsing, pause, `run_now`) | `tests/jobs/test_services.py` |
| Commands (`run_web`, `run_all`) | `tests/jobs/test_commands.py` |
| Vacancy views (list, status buttons, safe redirect, local sources) | `tests/jobs/test_views.py` |
| AI helper (text cleaning, daily limit, analysis, follow-ups, profile) | `tests/ai_helper/test_ai.py` |
| Registration (form and views) | `tests/accounts/test_forms.py`, `tests/accounts/test_views.py` |
| Telegram linking (token, confirm, unlink, queries) | `tests/accounts/test_telegram_link.py` |
| Telegram page on the site (access, token creation, unlink) | `tests/accounts/test_telegram_connect_view.py` |
| Bot middleware, keyboards, webhook | `tests/bot/` |

The bot code is async. Its tests run the async code with `async_to_sync`,
and Telegram is replaced by fake objects, so no real message is sent.

---

## Architecture

Each layer does one job:

| Layer | File | Job |
|---|---|---|
| Parsers | `jobs/parsers/*.py` | Get raw vacancies from a site. They never write to the database. |
| Registry | `jobs/parsers/registry.py` | Maps a source to its parser: `WEB_PARSERS`, `LOCAL_PARSERS`, `ALL_PARSERS`. |
| Sources | `jobs/sources.py` | Which source is web and which is local (names only, no heavy imports). |
| Filters | `jobs/filters.py` | Shared rules: how old, junior or not, Python or not. |
| Queries | `jobs/queries.py` | Read data from the database. |
| Services | `jobs/services.py` | Change data: save vacancies, set statuses, start parsing (`start_parse`, `run_now`). Uses transactions. |
| Models | `jobs/models.py` | `Vacancy`, `UserVacancy`, `ParseRun`. |
| Views | `jobs/views.py`, `accounts/views.py`, `ai_helper/views.py` | Take a request, return a page. No business logic. |
| Errors | `jobs/exceptions.py`, `accounts/exceptions.py`, `ai_helper/exceptions.py` | Short errors whose text is safe to show to the user. |
| AI client | `ai_helper/client.py` | Talks to Groq. Any provider error becomes a short `AIError`. |
| AI service | `ai_helper/service.py` | Builds the prompt, spends and refunds the daily limit, keeps the chat state. |
| AI limit | `ai_helper/limits.py` | Atomic daily counter (`AiUsage`). |
| Vacancy text | `ai_helper/page_text.py` | Loads a vacancy page by our own link (allowed domains, timeout, size limit). |
| Profile | `accounts/models.py`, `accounts/text.py` | Saved resume text and its cleaning. |
| Bot | `telegram_bot/` | Telegram interface (aiogram). Handlers call the same queries and services as the site. |
| Account linking | `accounts/services.py` | One-time token links a Telegram ID to a site account. |

Dependencies go one way: `ai_helper` uses `jobs` and `accounts`, they know nothing about `ai_helper`.

### Filters

- Parsers collect job postings no older than 30 days. 
  The date in the list is the publication date; if the source did not provide one, the date of addition is displayed, marked with an asterisk.- Level: the title is more important than the description. A junior word in the title is good,
  a senior word in the title is bad. If the title has no level, the description is checked.
  No level anywhere is also good.
- Some sites already filter in the URL or API (DOU: experience, remote, Python. Work.ua: remote, Python).
  Those checks are not repeated in code.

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
│   ├── models.py               # Vacancy, UserVacancy, ParseRun
│   ├── sources.py              # Web and local source groups
│   ├── queries.py              # Read queries
│   ├── services.py             # Save vacancies, statuses, start parsing, run_now
│   ├── filters.py              # Shared filter rules
│   ├── constants.py
│   ├── exceptions.py           # ParserError, ParseNotAllowed
│   ├── admin.py                # User admin with counters
│   ├── views.py                # Vacancy list, status buttons, parse buttons
│   ├── management/commands/
│   │   ├── run_web.py          # Run the web parsers (Jooble, DOU)
│   │   ├── run_all.py          # Run all four parsers (needs Chrome, local only)
│   │   ├── _runner.py          # Shared code of the two commands
│   │   ├── run_bot.py          # Run the Telegram bot (polling, local only)
│   │   └── set_webhook.py      # Tell Telegram the webhook address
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
│   ├── client.py               # Groq client
│   ├── service.py              # Prompt, chat state, charge and refund
│   ├── page_text.py            # Safe loading of the vacancy page text
│   ├── forms.py                # Resume and question forms
│   ├── views.py                # AI page
│   ├── urls.py
│   ├── exceptions.py           # AIError, AIQuotaExceeded, AIChatError
│   └── constants.py            # Limits
│
├── accounts/                   # Registration, login, Telegram linking, profile
│   ├── models.py               # TelegramLink, TelegramLinkToken, Profile
│   ├── text.py                 # Cleaning of the resume text
│   ├── services.py             # Link token, save and delete profile
│   ├── queries.py              # Read queries
│   ├── exceptions.py           # LinkError, ProfileError
│   ├── forms.py
│   ├── views.py
│   └── urls.py
│
├── telegram_bot/
│   ├── bot.py                  # Bot, dispatcher, menu commands
│   ├── views.py                # Webhook: takes updates from Telegram
│   ├── callbacks.py            # Button data classes
│   ├── keyboards.py            # Buttons
│   ├── middlewares.py          # Finds the site user by Telegram ID
│   ├── constants.py
│   └── handlers/               # start, profile, vacancies
│
├── tests/                      # pytest tests (same structure as the code)
│   ├── accounts/
│   ├── ai_helper/
│   ├── bot/
│   └── jobs/                   # test_filters, test_services, test_views, test_sources, test_commands, parsers/
│
├── templates/
│   ├── base.html
│   ├── accounts/               # register.html, login.html, telegram.html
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
├── pytest.ini                  # pytest settings
├── requirements.txt
├── requirements-dev.txt        # Packages for tests
├── Procfile                    # Start command for Heroku-style hosts (Render uses its own Start Command)
└── README.md
```

---

## Known limits

- **Work.ua and Robota.ua need a real browser.** Render has no Chrome, so these two sources are updated only
  by the owner with `python manage.py run_all` on a local computer (Robota.ua also opens a visible window,
  and Cloudflare lets it in only sometimes).
- **Indeed** has a parser file, but it is not connected.
- **AI and vacancy text.** Work.ua and Jooble block plain requests, so for them the AI works without the
  vacancy description and the answer is approximate.
- **Telegram bot** runs on Render through a webhook. Locally it can run with polling
  (`python manage.py run_bot`), but only while no webhook is set for that bot token.
- Keyword filters cannot read the full text of a vacancy.
- Parsing from the site runs in a background thread. A server restart can interrupt a run
  (such a run is closed automatically after 5 minutes).
- The AI chat is kept in the session table. Run `python manage.py clearsessions` from time to time.
- A free Groq plan has limits that can change.

---

## Planned

- Field "Текст вакансії": the user pastes the description from the vacancy page (for Work.ua and Jooble).
- Parsing options: keyword.
- Hide vacancies for a single user only.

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
`AI_API_KEY`, `AI_MODEL` (optional: `AI_TIMEOUT`)

With `DEBUG=False` the site trusts the `X-Forwarded-Proto` header of the Render proxy and uses secure cookies.

### Telegram webhook

After a deploy, tell Telegram where to send updates (run it once, and again if the address changes):

```bash
python manage.py set_webhook https://vacancy-project.onrender.com
```

The bot and the site share one process. A free Render service sleeps after 15 minutes
without traffic, so the first answer after a pause can take about a minute.