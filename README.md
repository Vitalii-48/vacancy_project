# vacancy_project

A Django website that collects junior Python vacancies from several job sites.
Users filter them, track their applications and ask an AI helper how well a vacancy fits.

**Live site:** https://vacancy-project.onrender.com/
(free plan: the first request after a pause can take about a minute)

## Screenshots

**Guest: one source**
![Guest view](docs/guest.png)

**Registered user: all sources and statuses**
![Vacancy list](docs/vacancies.png)

**AI analysis**
![AI analysis](docs/analyze.png)

## Features

- **Guest:** pick one source, view its vacancies, update Jooble or DOU.ua.
- **Registered user:** all sources, filters by source, status and period, private statuses
  ("applied" / "not relevant").
- **AI helper:** compares a vacancy with your resume text, up to 3 follow-up questions,
  25 requests per day.
- **Telegram bot:** the same vacancies and statuses in Telegram.

| Source | How it is updated |
|---|---|
| Jooble, DOU.ua | from the site, the bot or `run_web` |
| Work.ua, Robota.ua | only locally with `run_all` (needs a real browser) |

## Stack

Python 3.13, Django 6, PostgreSQL (Supabase), aiogram, Groq (OpenAI-compatible API),
Selenium / Playwright, pytest, Ruff, GitHub Actions, Render.

## Architecture

| App | Job |
|---|---|
| `jobs` | vacancies, parsers, filters |
| `accounts` | registration, login, saved profile |
| `ai_helper` | AI analysis, daily limit |
| `telegram_bot` | bot, webhook, account linking |

Views only handle requests, `queries` read data, `services` change data.
AI calls and page loading are async.

**Security:** login checks on private pages, short error messages for users, contacts are removed
from the saved resume text, protected webhook, HTTPS in production.

## Run locally

```bash
pip install -r requirements-dev.txt   # site, local parsers and test tools
cp .env.example .env                  # fill in your values, set DEBUG=True
python manage.py migrate
python manage.py runserver
```

Optional commands:

```bash
python manage.py run_web    # Jooble, DOU.ua
python manage.py run_all    # all four sources
python manage.py check_ai   # test the AI settings
python manage.py run_bot    # local bot (only if no webhook is set)
```

Parser commands write to the database from `.env`: check which one it is.

## Tests

```bash
ruff check .
python -m pytest
```

Tests need no internet, browser or real database. CI runs them on every push to `main`.

## Deploy (Render)

- **Build:** `pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic --noinput`
- **Start:** `uvicorn vacancy_project.asgi:application --host 0.0.0.0 --port $PORT`
- **Variables:** see `.env.example`, with `DEBUG=False`.
- **Telegram:** run once `python manage.py set_webhook https://vacancy-project.onrender.com`

## Known limits

- No limit on login and registration attempts yet.
- Parsing runs in a background thread: a restart can interrupt it, and a run longer
  than 5 minutes can get a wrong status.
- Robota.ua often blocks the parser.

## AI assistance

I built this project as a learning project with the help of AI assistants (ChatGPT, Claude).
They helped with code, tests, explanations and review.