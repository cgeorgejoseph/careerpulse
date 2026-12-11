"""Small helpers for turning HTML into text."""
import re
from bs4 import BeautifulSoup

_WS = re.compile(r"\s+")


def clean(s: str) -> str:
    return _WS.sub(" ", s or "").strip()


def soup_of(html: str) -> BeautifulSoup:
    return BeautifulSoup(html or "", "html.parser")


def visible_text(html: str) -> str:
    soup = soup_of(html)
    for tag in soup(["script", "style", "noscript", "template", "svg"]):
        tag.decompose()
    return soup.get_text("\n")


def word_count(html: str) -> int:
    return len(visible_text(html).split())


def lines_of(html_or_text: str, is_html: bool = True) -> list[str]:
    text = visible_text(html_or_text) if is_html else html_or_text
    return [clean(l) for l in text.splitlines() if clean(l)]
