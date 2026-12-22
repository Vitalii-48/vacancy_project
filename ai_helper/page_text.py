import asyncio
import logging
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from jobs.constants import USER_AGENT

logger = logging.getLogger(__name__)

# We load only links of our own sources. The link comes from our database,
# never from the user, and every redirect is checked too (no SSRF).
ALLOWED_DOMAINS = ("jooble.org", "work.ua", "dou.ua", "robota.ua")
TIMEOUT = httpx.Timeout(10.0, connect=5.0)  # per network step, seconds
TOTAL_TIMEOUT = 20  # the whole download, so a slowly dripping server cannot hold us
MAX_BYTES = 1_000_000
MAX_REDIRECTS = 3
MIN_CHARS = 200  # shorter text is treated as "no description"
MAX_CHARS = 6000  # keeps the AI prompt small
# Block with the description, per site. If the block is not found (the site changed
# its layout), the text of the whole page is used.
DESCRIPTION_SELECTORS = {
    "dou.ua": "div.b-typo.vacancy-section",
}

# Tags that start a new line in the text. Inline tags (<b>, <a>) do not break a sentence.
BLOCK_TAGS = ["p", "li", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "ul", "ol"]


def _selector_for(url: str) -> str | None:
    host = (urlparse(url).hostname or "").lower()
    for domain, selector in DESCRIPTION_SELECTORS.items():
        if host == domain or host.endswith("." + domain):
            return selector
    return None


def _node_text(node) -> str:
    """Text of a node: one line per block (paragraph, list item), no empty lines."""
    for tag in node.find_all(BLOCK_TAGS):
        tag.insert_before("\n")
        tag.append("\n")
    lines = (" ".join(line.split()) for line in node.get_text().splitlines())
    return "\n".join(line for line in lines if line)


async def fetch_vacancy_text(url: str) -> str | None:
    """Plain text of the vacancy page, or None if it cannot be loaded."""
    try:
        async with asyncio.timeout(TOTAL_TIMEOUT):
            html = await _download(url)
    except (httpx.HTTPError, ValueError, TimeoutError) as e:
        logger.warning("Vacancy page not loaded: %s", type(e).__name__)
        return None

    # Parsing a big page is CPU work: do it in a thread, the event loop stays free.
    return await asyncio.to_thread(_extract_text, html, url)


def _extract_text(html: bytes, url: str) -> str | None:
    """Clean text of the description, or None if there is too little of it."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "header", "footer", "form"]):
        tag.decompose()

    # Take only the block with the description when we know it for this site.
    selector = _selector_for(url)
    node = soup.select_one(selector) if selector else None
    if selector and node is None:
        logger.warning("Description block not found, using the whole page")

    text = _node_text(node or soup)
    if len(text) < MIN_CHARS:
        logger.warning("Vacancy page has no usable text")
        return None
    return text[:MAX_CHARS]


def _is_allowed(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(
        host == domain or host.endswith("." + domain) for domain in ALLOWED_DOMAINS
    )


async def _download(url: str) -> bytes:
    """Download a page. Follow redirects by hand and check every address."""
    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, follow_redirects=False
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            if not _is_allowed(url):
                raise ValueError("address is not allowed")
            async with client.stream("GET", url) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers.get("Location", ""))
                    continue
                response.raise_for_status()
                chunks, size = [], 0
                async for chunk in response.aiter_bytes(65536):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        break  # a huge page: keep what we have
                    chunks.append(chunk)
                return b"".join(chunks)
    raise ValueError("too many redirects")
