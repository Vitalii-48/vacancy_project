# vacancy_project

A Django website that collects junior Python job vacancies from several job sites. 
Visitors can read them, registered users can filter them and track their own applications.

Sources: Jooble, Work.ua, DOU.ua. Robota.ua is disabled (see "Known limits").

---

##  Features

**Guest (no registration)**
- Choose one source and see its vacancies.
- Start parsing of that one source. Only Jooble and DOU.ua can be updated.

**Registered user**
- See vacancies from all sources.
- Mark a vacancy as "applied" or "not relevant". Statuses are private: every user has their own.
- Filter by source and by status (all, applied, not applied, not relevant).
- Only Jooble and DOU.ua are updated via the website and the bot; 
  Work.ua and Robota.ua are marked as "лише локально".
- Link a Telegram account (page "Telegram" on the site), 
  use the same vacancies in the bot, and unlink it at any time.

**Protection**
- Pause of 10 minutes between two runs of the same source.
- Only one run per source at the same time (enforced by a database constraint).
- Every run is saved in the `ParseRun` table (who, when, result).
- The admin button "Запустити парсери" is only for superusers.

---

##  Getting Started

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

### 6. Run the scrapers from the command line (optional)

```bash
python manage.py run_web  # Jooble, DOU.ua (no browser needed)
python manage.py run_all  # all four sources (needs Chrome: only on your own computer)
``` 

One broken source does not stop the others. Errors are written to the log.
The result of each run is saved to ParseRun, so the site displays "Last Updated" even for local sources

### 7. Run the Telegram bot (optional)

```bash
python manage.py run_bot
```

This runs the bot with polling, for local use only. To use the bot,
open the "Telegram" page on the site, press the button and open the link in Telegram.

---

##  Configuration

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

# AI helper (Groq). Pick a small free model in the Groq console.
AI_API_KEY=your_groq_api_key
AI_MODEL=model_name_from_groq_console
AI_TIMEOUT=30
```

---

##  Tests

Tests use `pytest` and `pytest-django`. They need no internet, browser or real database:
parsers get fake responses, and the database is a temporary SQLite in memory
(`vacancy_project/settings_test.py`).

```bash
pip install -r requirements-dev.txt
python -m pytest
```

A `.env` file must exist (see `.env.example`), because the test settings reuse the normal settings.

| Area | Files |
|---|---|
| Filters (junior level, Python, date) | `tests/jobs/test_filters.py` |
| Parsers (DOU, Jooble, Work.ua) | `tests/jobs/parsers/` |
| Services (save vacancies, statuses, start parsing, pause, guest rules) | `tests/jobs/test_services.py` |
| Vacancy views (list, status buttons, safe redirect) | `tests/jobs/test_views.py` |
| AI helper (text cleaning, daily limit, analysis, follow-ups, profile) | `tests/jobs/test_ai.py` |
| Registration (form and views) | `tests/accounts/test_forms.py`, `tests/accounts/test_views.py` |
| Telegram linking (token, confirm, unlink, queries) | `tests/accounts/test_telegram_link.py` |
| Telegram page on the site (access, token creation, unlink) | `tests/accounts/test_telegram_connect_view.py` |
| Bot middleware, keyboards, webhook | `tests/bot/` |

The bot code is async. Its tests run the async code with `async_to_sync`,
and Telegram is replaced by fake objects, so no real message is sent.
The AI provider and the vacancy page loader are replaced by fakes in tests: no network, no real key.

---

##  Architecture

Each layer does one job:

| Layer | File | Job |
|---|---|---|
| Parsers | `jobs/parsers/*.py` | Get raw vacancies from a site. They never write to the database. |
| Registry | `jobs/parsers/registry.py` | One place that maps a source to its parser. |
| Filters | `jobs/filters.py` | Shared rules: how old, junior or not, Python or not. |
| Queries | `jobs/queries.py` | Read data from the database. |
| Services | `jobs/services.py` | Change data: save vacancies, set statuses, start parsing. Uses transactions. |
| Models | `jobs/models.py` | `Vacancy`, `UserVacancy`, `ParseRun`. |
| Views | `jobs/views.py`, `accounts/views.py` | Take a request, return a page. They contain no business logic. |
| Errors | `jobs/exceptions.py` | `ParserError`: a site could not be read. `ParseNotAllowed`: parsing cannot start now. |
| Bot | `telegram_bot/` | Telegram interface (aiogram). Handlers call the same queries and services as the site. |
| Account linking | `accounts/services.py` | One-time token links a Telegram ID to a site account.|
| AI client | `jobs/ai.py` | Talks to Groq. Any provider error becomes a short `AIError`. |
| AI service | `jobs/ai_service.py` | Builds the prompt, spends and refunds the daily limit, keeps the chat state. |
| AI limit | `jobs/ai_limits.py` | Atomic daily counter (`AiUsage`). |
| Vacancy text | `jobs/vacancy_text.py` | Loads the vacancy page by our own link (timeout, size limit, allowed domains). |
| AI page | `jobs/views_ai.py` | One page, several actions. Login required, the profile is always taken from `request.user`. |
| Profile | `accounts/models.py`, `accounts/text.py` | Saved resume text and its cleaning. |


### Filters

- A vacancy must be at most 7 days old.
- Level: the title is more important than the description. A junior word in the title is good, 
  a senior word in the title is bad. If the title has no level, the description is checked. 
  No level anywhere is also good.
- Some sites already filter in the URL or API (DOU: experience, remote, Python. Work.ua: remote, Python). 
  Those checks are not repeated in code.


### AI helper

- The first analysis and every follow-up take 1 request from the daily limit.
  If the profile text changed after the analysis, a follow-up is refused (and costs nothing):
  press "Проаналізувати" again.
- The conversation lives in the Django session and is erased when the page is opened again
  or a new analysis starts. AI answers are never saved in our tables.
  Run `python manage.py clearsessions` from time to time to remove old sessions.
- The vacancy and the resume are treated as untrusted data: the prompt tells the AI to ignore
  any commands inside them, and `<` `>` are escaped.
- If the vacancy page cannot be loaded, the AI works with the title and company only,
  and the user sees a warning that the conclusion is approximate.
- To change the AI provider, edit only `jobs/ai.py`.

---

##  Project Structure

```
vacancy_project/
│
├── jobs/                       # Vacancies
│   ├── admin.py                # Admin: vacancies, parse runs
│   ├── ai.py                   # Groq client
│   ├── ai_service.py           # Prompt, chat state, limit charge and refund
│   ├── ai_limits.py            # Daily limit (AiUsage)
│   ├── constants.py            # Constants
│   ├── models.py               # Vacancy, UserVacancy, ParseRun, AiUsage
│   ├── queries.py              # Read queries
│   ├── services.py             # Save vacancies, statuses, start parsing
│   ├── source.py               # Source groups
│   ├── vacancy_text.py         # Safe loading of the vacancy page text
│   ├── filters.py              # Shared filter rules
│   ├── forms.py                # Resume and question forms
│   ├── exceptions.py           # ParserError, ParseNotAllowed
│   ├── views.py                # Vacancy list, status buttons, parse buttons
│   ├── views_ai.py             # AI page
│   ├── management/commands/
│   │   ├── _runner.py          
│   │   ├── run_all.py          # Run all parsers
│   │   ├── run_bot.py          # Run the Telegram bot (polling, local only)
│   │   ├── set_webhook.py      # Tell Telegram the webhook address
│   │   └── run_web.py       # Run the Robota.ua parser
│   ├── migrations/             # Database migrations (keep them in git)
│   └── parsers/
│       ├── registry.py         # source -> parser
│       ├── dou.py              # RSS feed
│       ├── jooble.py           # API
│       ├── work.py             # Selenium
│       ├── robota.py           # Playwright (disabled)
│       └── indeed.py           # Not connected yet
│
├── accounts/                   # Registration, login, Telegram linking
│   ├── models.py               # TelegramLink, TelegramLinkToken
│   ├── services.py             # Create and confirm the link token
│   ├── text.py                 # Cleaning of the resume text
│   ├── queries.py              # Read queries
│   ├── exceptions.py           # LinkError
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
│   └── handlers/               # start, profile, vacancies
│
├── tests/                      # pytest tests
│   ├── accounts/               # Registration, Telegram linking and page
│   ├── bot/                    # Bot middleware, webhook
│   ├── jobs/parsers/           # DOU, Jooble, Work.ua
│   ├── test_commands.py
│   ├── test_filters.py
│   ├── test_services.py
│   ├── test_sources.py
│   └── test_views.py
│
├── templates/
│   ├── accounts/               # register.html, login.html, telegram.html
│   ├── base.html
│   ├── jobs/vacancy_list.html, ai_analyze.html
│   ├── accounts/               # register.html, login.html
│   └── admin/jobs/vacancy/change_list.html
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
├── requirements-dev.txt        # Packages for tests
├── Procfile                    # Start command for Heroku-style hosts (Render uses its own Start Command)
└── README.md
```

---

## Known limits

- **Work.ua** and **Robota.ua** require a full-fledged browser, so they do not work on Render. 
  The owner updates them by running the `run_all` command from their own computer.
- **Telegram bot** runs on Render through a webhook. Locally it can run with polling
  (`python manage.py run_bot`), but only while no webhook is set for that bot token.
- Keyword filters cannot read the full text of a vacancy.
- Parsing runs in a background thread. A server restart can interrupt a run
  (such a run is closed automatically after 15 minutes).
- **AI helper** depends on a free Groq plan: limits and available models can change.
  The daily limit is the constant `AI_DAILY_LIMIT` in `jobs/constants.py`.
- Some Jooble links lead to an employer site. Such pages are not loaded (not an allowed domain),
  so the AI works without the full description.


---

## ️ Planned

- Parsing options: how many last days, keyword.
- Users in the admin panel with editing.

---

##  Deployment (Render, free plan)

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
`JOOBLE_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBHOOK_SECRET`, `AI_API_KEY`, `AI_MODEL`

### Telegram webhook

After a deploy, tell Telegram where to send updates (run it once, and again if the address changes):

```bash
python manage.py set_webhook https://vacancy-project.onrender.com
```

The bot and the site share one process. A free Render service sleeps after 15 minutes
without traffic, so the first answer after a pause can take about a minute.


**Registered user**
- See vacancies from all sources.
- Mark a vacancy as "applied" or "not relevant". Statuses are private: every user has their own.
- Filter by source and by status (all, applied, not applied, not relevant).
- Start parsing of one source or of all sources.
- Link a Telegram account (page "Telegram" on the site), 
  use the same vacancies in the bot, and unlink it at any time.
- Analyze a vacancy with AI: the "Розібрати з AI" button opens a page where you paste your
  resume text (no phone or email) and get advice: fits or not, what to pay attention to,
  hard terms explained simply. Up to 3 follow-up questions per analysis.
  The AI only advises: you decide "applied" or "not relevant".
- Optionally save your profile (cleaned resume text, max 1000 characters) and delete it at any time.
 

**Protection**
- AI limit: 25 requests per user per day (analysis and every follow-up count). A request is
  given back if the AI fails. The counter is atomic (one `UPDATE`), so parallel requests cannot go over the limit.
- Email, phone numbers and @handles are removed from the profile text on the server.
- The AI gets the vacancy text only from our own links (allowed domains, redirects are checked).
- AI errors are shown to the user in one short line; details go to the log only.

Live site: [https://vacancy-project.onrender.com/](https://vacancy-project.onrender.com/)