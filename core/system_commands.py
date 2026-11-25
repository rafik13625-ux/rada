"""
core/system_commands.py — системные команды РАДЫ:
окна, рабочие столы, Пуск, сон и поиск в интернете.
"""

from __future__ import annotations

import os
import subprocess

from core.telegram_commands import handle_telegram
from core.web_search import handle_web_search


def _pyautogui():
    import pyautogui
    return pyautogui


def handle_windows(text: str) -> tuple[bool, str] | None:
    """Команды для окон, рабочих столов и Пуска."""

    if "следующее окно" in text or "переключи окно" in text:
        _pyautogui().hotkey("alt", "tab")
        return True, "Переключаю окно."

    if "предыдущее окно" in text:
        _pyautogui().hotkey("alt", "shift", "tab")
        return True, "Возвращаю предыдущее окно."

    if "закрой окно" in text or "закрой это окно" in text:
        _pyautogui().hotkey("alt", "f4")
        return True, "Закрываю окно."

    if "сверни все" in text or "сверни окна" in text:
        _pyautogui().hotkey("win", "d")
        return True, "Сворачиваю все окна."

    if "следующий стол" in text or "следующий рабочий стол" in text:
        _pyautogui().hotkey("ctrl", "win", "right")
        return True, "Переключаю на следующий рабочий стол."

    if "предыдущий стол" in text or "предыдущий рабочий стол" in text:
        _pyautogui().hotkey("ctrl", "win", "left")
        return True, "Переключаю на предыдущий рабочий стол."

    if "открой пуск" in text or "открой меню пуск" in text:
        _pyautogui().press("win")
        return True, "Открываю Пуск."

    return None


def handle_sleep(text: str) -> tuple[bool, str] | None:
    """Команды сна, блокировки и выключения."""

    if any(
        phrase in text
        for phrase in (
            "спокойной ночи",
            "я спать",
            "уходи в сон",
            "переведи компьютер в сон",
        )
    ):
        try:
            subprocess.run(
                [
                    "rundll32.exe",
                    "powrprof.dll,SetSuspendState 0,1,0",
                ],
                check=False,
            )
            return True, "Спокойной ночи. Перевожу компьютер в сон."
        except Exception as e:
            return False, f"Не получилось перевести компьютер в сон: {e}"

    if "заблокируй компьютер" in text or "заблокируй пк" in text:
        _pyautogui().hotkey("win", "l")
        return True, "Блокирую компьютер."

    return None


def handle_system_command(text: str) -> tuple[bool, str] | None:
    """
    Проверяет системные команды.
    Возвращает (успех, ответ) или None.
    """

    windows_result = handle_windows(text)

    if windows_result is not None:
        return windows_result

    sleep_result = handle_sleep(text)

    if sleep_result is not None:
        return sleep_result

    telegram_result = handle_telegram(text)

    if telegram_result is not None:
        return telegram_result

    return handle_web_search(text)
