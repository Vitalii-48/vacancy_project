from datetime import datetime

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.support.ui import WebDriverWait

from jobs.constants import DEFAULT_DAYS, USER_AGENT
from jobs.exceptions import ParserError
from jobs.filters import is_junior_level, is_recent

URL = "https://www.work.ua/jobs-remote-python/"

VACANCY_CARD_SELECTOR = "div.job-link"
TITLE_SELECTOR = "h2 a"
TIME_SELECTOR = "time"
SNIPPET_SELECTOR = "p.ellipsis"
COMPANY_SELECTOR = "span.mr-xs span.strong-600"


def _get_page_html() -> str:
    """Open the page in a browser and return its HTML."""
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument(f"user-agent={USER_AGENT}")

    try:
        driver = webdriver.Chrome(options=options)
        try:
            driver.get(URL)
            WebDriverWait(driver, 10).until(
                lambda d: d.find_elements("css selector", VACANCY_CARD_SELECTOR)
            )
            return driver.page_source
        finally:
            driver.quit()
    except WebDriverException as e:
        raise ParserError(
            "Work.ua: не вдалося отримати сторінку (браузер або верстка)"
        ) from e


def fetch_work(days: int = DEFAULT_DAYS) -> list[dict]:
    """Return a list of good vacancies from Work.ua."""
    soup = BeautifulSoup(_get_page_html(), "html.parser")

    cards = soup.select(VACANCY_CARD_SELECTOR)
    if not cards:
        raise ParserError("Work.ua: картки не знайдено (змінилась верстка?)")

    results = []

    for card in cards:
        title_tag = card.select_one(TITLE_SELECTOR)
        time_tag = card.select_one(TIME_SELECTOR)
        snippet_tag = card.select_one(SNIPPET_SELECTOR)
        company_tag = card.select_one(COMPANY_SELECTOR)

        if not title_tag or not time_tag:
            continue

        title = title_tag.get_text(strip=True)
        link = "https://www.work.ua" + str(title_tag["href"])
        snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""
        company = company_tag.get_text(strip=True) if company_tag else "Невідомо"

        try:
            published = datetime.strptime(
                str(time_tag["datetime"]), "%Y-%m-%d %H:%M:%S"
            )
        except (ValueError, TypeError):
            continue

        if not is_recent(published, days):
            continue
        if not is_junior_level(title, snippet):
            continue

        results.append(
            {
                "title": title,
                "link": link,
                "company": company,
                "location": "Дистанційно",
                "published_on": published.date(),
            }
        )

    return results


if __name__ == "__main__":
    print("Пошук вакансій на Work.ua...")
    works = fetch_work()

    if not works:
        print("Нічого не знайдено за вашими критеріями.")
    else:
        for i, work in enumerate(works, 1):
            print(f"\n[{i}] {work['title']}")
            print(f"Компанія: {work['company']}")
            print(f"Посилання: {work['link']}")
