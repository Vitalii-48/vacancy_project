import httpx
import pytest
from asgiref.sync import async_to_sync

from ai_helper import page_text
from ai_helper.page_text import fetch_vacancy_text as fetch_async

DOU_LINK = "https://jobs.dou.ua/companies/rangein/vacancies/382155/"
WORK_LINK = "https://www.work.ua/jobs/8770264/"

DOU_PAGE = """
<html><body>
  <nav>Menu item</nav>
  <div class="l-vacancy">
    <h1>Python Developer</h1>
    <div class="b-typo vacancy-section">
      <p>We need <b>Python</b> skills. %s</p>
      <ul><li>Django</li><li>FastAPI</li></ul>
    </div>
    <div class="reply">Відгукнутися на вакансію</div>
  </div>
  <div class="similar">Схожі вакансії: Chief Technology Officer</div>
</body></html>
""" % ("Vacancy description. " * 15)


def fetch_vacancy_text(url):
    """fetch_vacancy_text is async: the tests call it through async_to_sync."""
    return async_to_sync(fetch_async)(url)


def use_page(monkeypatch, html: str):
    """The page is never loaded for real in tests."""
    async def fake_download(url):
        return html.encode()

    monkeypatch.setattr(page_text, "_download", fake_download)


def test_dou_takes_only_the_description_block(monkeypatch):
    use_page(monkeypatch, DOU_PAGE)

    text = fetch_vacancy_text(DOU_LINK)

    assert "Vacancy description." in text
    assert "Схожі вакансії" not in text
    assert "Відгукнутися" not in text
    assert "Menu item" not in text


def test_keeps_one_line_per_list_item(monkeypatch):
    use_page(monkeypatch, DOU_PAGE)

    text = fetch_vacancy_text(DOU_LINK)

    assert text.splitlines()[-2:] == ["Django", "FastAPI"]


def test_bold_and_links_stay_in_one_line(monkeypatch):
    use_page(monkeypatch, DOU_PAGE)

    assert "We need Python skills." in fetch_vacancy_text(DOU_LINK)


def test_uses_full_page_when_block_is_missing(monkeypatch):
    use_page(monkeypatch, "<html><body><p>%s</p></body></html>" % ("Whole page text. " * 20))

    assert "Whole page text." in fetch_vacancy_text(DOU_LINK)


def test_other_sites_use_full_page(monkeypatch):
    use_page(monkeypatch, DOU_PAGE)

    assert "Схожі вакансії" in fetch_vacancy_text(WORK_LINK)


def test_too_short_text_gives_none(monkeypatch):
    use_page(monkeypatch, "<html><body><p>Short.</p></body></html>")

    assert fetch_vacancy_text(DOU_LINK) is None


def test_download_error_gives_none(monkeypatch):
    async def broken(url):
        raise ValueError("address is not allowed")

    monkeypatch.setattr(page_text, "_download", broken)

    assert fetch_vacancy_text(DOU_LINK) is None

def use_transport(monkeypatch, handler):
    """Run the real _download code, but answer from `handler` instead of the network."""
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        page_text.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )


def test_does_not_follow_redirect_to_other_site(monkeypatch):
    asked = []

    def handler(request):
        asked.append(request.url.host)
        return httpx.Response(302, headers={"Location": "https://evil.example.com/"})

    use_transport(monkeypatch, handler)

    assert fetch_vacancy_text(DOU_LINK) is None
    assert asked == ["jobs.dou.ua"]


def test_follows_redirect_to_allowed_site(monkeypatch):
    def handler(request):
        if request.url.path.endswith("/old/"):
            return httpx.Response(301, headers={"Location": "https://jobs.dou.ua/new/"})
        return httpx.Response(200, content=DOU_PAGE.encode())

    use_transport(monkeypatch, handler)

    assert "Vacancy description." in fetch_vacancy_text("https://jobs.dou.ua/old/")


def test_http_error_gives_none(monkeypatch):
    use_transport(monkeypatch, lambda request: httpx.Response(403))

    assert fetch_vacancy_text(DOU_LINK) is None


def test_other_site_link_is_never_requested(monkeypatch):
    use_transport(monkeypatch, lambda request: pytest.fail("no request must be sent"))

    assert fetch_vacancy_text("https://evil.example.com/jobs/1/") is None
