from ai_helper import page_text
from ai_helper.page_text import fetch_vacancy_text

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


def use_page(monkeypatch, html: str):
    """The page is never loaded for real in tests."""
    monkeypatch.setattr(page_text, "_download", lambda url: html.encode())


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


def test_inline_tags_do_not_break_a_sentence(monkeypatch):
    use_page(monkeypatch, DOU_PAGE)

    assert "We need Python skills." in fetch_vacancy_text(DOU_LINK)


def test_uses_the_whole_page_when_the_block_is_missing(monkeypatch):
    use_page(monkeypatch, "<html><body><p>%s</p></body></html>" % ("Whole page text. " * 20))

    assert "Whole page text." in fetch_vacancy_text(DOU_LINK)


def test_other_sites_use_the_whole_page(monkeypatch):
    use_page(monkeypatch, DOU_PAGE)

    # No selector is known for Work.ua, so the similar vacancies are included.
    assert "Схожі вакансії" in fetch_vacancy_text(WORK_LINK)


def test_too_short_text_is_none(monkeypatch):
    use_page(monkeypatch, "<html><body><p>Short.</p></body></html>")

    assert fetch_vacancy_text(DOU_LINK) is None


def test_download_error_is_none(monkeypatch):
    def broken(url):
        raise ValueError("address is not allowed")

    monkeypatch.setattr(page_text, "_download", broken)

    assert fetch_vacancy_text(DOU_LINK) is None