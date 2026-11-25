"""
core/telegram_commands.py — команды Telegram для РАДЫ.
"""

from __future__ import annotations

import re
import urllib.parse
import webbrowser

TELEGRAM_VERBS = (
    "напиши в телеграм",
    "напиши в telegram",
    "отправь в телеграм",
    "сообщение в телеграм",
    "напиши в тг",
    "отправь в тг",
)


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def telegram_message(raw: str) -> tuple[bool, str]:
    """
    Формат:
    'напиши в телеграм username привет'
    """
    raw = clean_text(raw)

    if not raw:
        return False, "Кому написать в Telegram?"

    parts = raw.split(" ", 1)

    if len(parts) == 1:
        return False, "Скажи, кому написать и что отправить."

    recipient, message = parts
    recipient = recipient.lstrip("@").strip()
    message = clean_text(message)

    if not recipient:
        return False, "Не поняла, кому написать."

    url = (
        "https://t.me/"
        + urllib.parse.quote(recipient)
        + "?text="
        + urllib.parse.quote(message)
    )

    webbrowser.open(url)

    return True, f"Открываю Telegram для {recipient}. Проверь сообщение перед отправкой."


def handle_telegram(text: str) -> tuple[bool, str] | None:
    """Возвращает результат или None, если это не команда Telegram."""
    text = text.lower().strip()

    for verb in TELEGRAM_VERBS:
        if text.startswith(verb):
            return telegram_message(text[len(verb):].strip())

    return None