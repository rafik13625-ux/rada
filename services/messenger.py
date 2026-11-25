"""
services/messenger.py — отправка сообщений в мессенджеры.

Команда:
  «напиши геко тест в телеграм»
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import pyautogui
import pyperclip



@dataclass
class MessengerConfig:
    name: str
    app_names: tuple[str, ...]
    search_keys: tuple[str, ...]
    send_key: str = "enter"


MESSENGERS = {
    "телеграм": MessengerConfig(
        name="Telegram",
        app_names=("Telegram", "Телеграм"),
        search_keys=("ctrl", "k"),
    ),
    "макс": MessengerConfig(
        name="MAX",
        app_names=("MAX", "Макс"),
        search_keys=("ctrl", "k"),
    ),
    "вотсап": MessengerConfig(
        name="WhatsApp",
        app_names=("WhatsApp", "Вотсап", "Ватсап"),
        search_keys=("ctrl", "k"),
    ),
    "вайбер": MessengerConfig(
        name="Viber",
        app_names=("Viber", "Вайбер"),
        search_keys=("ctrl", "f"),
    ),
    "дискорд": MessengerConfig(
        name="Discord",
        app_names=("Discord", "Дискорд"),
        search_keys=("ctrl", "k"),
    ),
}

ALIASES = {
    "телеграмме": "телеграм",
    "телеге": "телеграм",
    "тг": "телеграм",
    "максиме": "макс",
    "максе": "макс",
    "вотсапе": "вотсап",
    "ватсапе": "вотсап",
    "вотсапп": "вотсап",
    "вайбере": "вайбер",
    "дискорде": "дискорд",
}


class MessengerError(Exception):
    pass


def normalize_messenger_name(text: str) -> str:
    text = text.lower().strip()
    return ALIASES.get(text, text)


def find_messenger(text: str) -> tuple[MessengerConfig, int] | None:
    """Ищет название мессенджера в тексте и возвращает его с позицией."""
    lowered = text.lower()

    for raw_name, config in MESSENGERS.items():
        position = lowered.find(raw_name)

        if position >= 0:
            return config, position

    return None


def _activate_telegram() -> int:
    """Находит окно Telegram по процессу и активирует его."""
    import win32gui
    import win32process
    import win32con
    import psutil

    telegram_hwnd = None

    def enum_handler(hwnd, _):
        nonlocal telegram_hwnd

        if not win32gui.IsWindowVisible(hwnd):
            return

        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process_name = psutil.Process(pid).name().lower()

            if "telegram" in process_name:
                telegram_hwnd = hwnd
        except Exception:
            pass

    win32gui.EnumWindows(enum_handler, None)

    if telegram_hwnd is None:
        raise MessengerError("Окно Telegram не найдено. Открой Telegram.")

    try:
        win32gui.ShowWindow(telegram_hwnd, win32con.SW_RESTORE)
    except Exception:
        pass

    try:
        win32gui.SetForegroundWindow(telegram_hwnd)
    except Exception:
        pass

    time.sleep(1.5)
    return telegram_hwnd


def send_message(
    contact: str,
    message: str,
    messenger: MessengerConfig,
    app_launcher=None,
) -> str:
    if not contact:
        raise MessengerError("Не поняла, кому написать.")

    if not message:
        raise MessengerError("Не поняла, что написать.")

    if app_launcher:
        launched = False

        for app_name in messenger.app_names:
            try:
                app_launcher(app_name)
                launched = True
                break
            except Exception:
                continue

        if not launched:
            raise MessengerError(
                f"Не нашла мессенджер {messenger.name}. "
                "Открой его вручную и попробуй ещё раз."
            )

        time.sleep(6)

    if messenger.name != "Telegram":
        raise MessengerError(
            f"Автоотправка пока настроена только для Telegram, "
            f"а не для {messenger.name}."
        )

    telegram_hwnd = _activate_telegram()

    import win32gui

    left, top, right, bottom = win32gui.GetWindowRect(telegram_hwnd)
    input_x = (left + right) // 2
    input_y = bottom - 80

    pyautogui.click(input_x, input_y)
    time.sleep(0.5)

    pyperclip.copy(message)
    time.sleep(0.3)

    pyautogui.hotkey("ctrl", "v")
    time.sleep(1.0)

    pyautogui.press("enter")
    time.sleep(0.5)

    return f"Отправила в Telegram: «{message}»"