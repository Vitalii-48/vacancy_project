import logging
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from jobs.constants import USER_AGENT

logger = logging.getLogger(__name__)

# We load only links of our own sources. The link comes from our database,
# never from the user, and every redirect is checked too (no SSRF).
ALLOWED_DOMAINS = ("jooble.org", "work.ua", "dou.ua", "robota.ua")
TIMEOUT = (5, 10)  # (connect, read) seconds
MAX_BYTES = 1_000_000
MAX_REDIRECTS = 3
MIN_CHARS = 200  # shorter text is treated as "no description"
MAX_CHARS = 6000  # keeps the AI prompt small


def _is_allowed(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(
        host == domain or host.endswith("." + domain) for domain in ALLOWED_DOMAINS
    )


def _download(url: str) -> bytes:
    """Download a page. Follow redirects by hand and check every address."""
    for _ in range(MAX_REDIRECTS + 1):
        if not _is_allowed(url):
            raise ValueError("address is not allowed")
        with requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT,
            stream=True,
            allow_redirects=False,
        ) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers.get("Location", ""))
                continue
            response.raise_for_status()
            chunks, size = [], 0
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > MAX_BYTES:
                    break  # a huge page: keep what we have
                chunks.append(chunk)
            return b"".join(chunks)
    raise ValueError("too many redirects")


def fetch_vacancy_text(url: str) -> str | None:
    """Plain text of the vacancy page, or None if it cannot be loaded."""
    try:
        html = _download(url)
    except (requests.RequestException, ValueError) as e:
        logger.warning("Vacancy page not loaded: %s", type(e).__name__)
        return None

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "header", "footer", "form"]):
        tag.decompose()
    text = " ".join(soup.get_text(" ", strip=True).split())
    return text[:MAX_CHARS] if len(text) >= MIN_CHARS else None