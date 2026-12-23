from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from jobs.exceptions import ParserError
from jobs.parsers import robota


def make_card(title="Junior Python Developer", href="/company1/vacancy1",
              days_ago=1, text="Віддалена робота"):
    """A fake vacancy card: only the methods that the parser uses."""
    published = datetime.now() - timedelta(days=days_ago)
    values = {
        robota.TITLE_SELECTOR: title,
        robota.COMPANY_SELECTOR: "Co",
        robota.DATE_SELECTOR: published.strftime("%d.%m.%Y"),
    }

    def locator(selector):
        found = MagicMock()
        found.count.return_value = 1
        found.first.inner_text.return_value = values[selector]
        return found

    card = MagicMock()
    card.locator.side_effect = locator
    card.get_attribute.return_value = href
    card.inner_text.return_value = text
    return card


@pytest.fixture
def browser(monkeypatch):
    """Replace Playwright, so no real browser starts. Return the fake pages."""
    playwright = MagicMock()
    stealth = MagicMock()
    stealth.return_value.use_sync.return_value.__enter__.return_value = playwright
    monkeypatch.setattr(robota, "Stealth", stealth)
    monkeypatch.setattr(robota, "sync_playwright", MagicMock())

    context = playwright.chromium.launch.return_value.new_context.return_value
    list_page, job_page = MagicMock(), MagicMock()
    context.new_page.side_effect = [list_page, job_page]
    job_page.inner_text.return_value = "We need Python and Django."
    return list_page, job_page


def test_returns_a_good_vacancy(browser):
    list_page, _ = browser
    list_page.locator.return_value.all.return_value = [make_card()]

    result = robota.fetch_robota()

    assert result[0]["title"] == "Junior Python Developer"
    assert result[0]["link"] == "https://robota.ua/company1/vacancy1"
    assert result[0]["company"] == "Co"


@pytest.mark.parametrize("changes", [
    {"title": "Senior Python Developer"},
    {"days_ago": 100},
    {"text": "Робота в офісі"},
    {"href": None},
])
def test_skips_an_unsuitable_card(browser, changes):
    list_page, _ = browser
    list_page.locator.return_value.all.return_value = [make_card(**changes)]

    assert robota.fetch_robota() == []


def test_skips_a_vacancy_without_python(browser):
    list_page, job_page = browser
    list_page.locator.return_value.all.return_value = [make_card(title="Junior Developer")]
    job_page.inner_text.return_value = "Only Java here."

    assert robota.fetch_robota() == []


def test_blocked_page_raises_parser_error(browser):
    list_page, _ = browser
    list_page.wait_for_selector.side_effect = TimeoutError

    with pytest.raises(ParserError, match="Cloudflare"):
        robota.fetch_robota()