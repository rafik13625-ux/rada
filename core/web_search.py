"""
core/web_search.py — поиск в интернете для РАДЫ.
"""

from __future__ import annotations

import re
import urllib.parse
import webbrowser

SEARCH_VERBS = (
    "найди в интернете",
    "поищи в интернете",
    "найди",
    "поищи",
    "search",
    "find",
)


def clean_query(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def web_search(query: str) -> tuple[bool, str]:
    """Открывает Google с поисковым запросом."""
    query = clean_query(query)

    if not query:
        return False, "Что искать в интернете?"

    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)
    webbrowser.open(url)

    return True, f"Ищу в интернете: {query}"


def handle_web_search(text: str) -> tuple[bool, str] | None:
    """Возвращает результат или None, если это не поиск."""
    text = text.lower().strip()

    for verb in SEARCH_VERBS:
        if text.startswith(verb):
            return web_search(text[len(verb):].strip())

    return None