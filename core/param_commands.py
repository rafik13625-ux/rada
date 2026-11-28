"""core/param_commands.py - команды с параметрами: таймер, напоминание, папка, сайт, поиск, запуск."""

from __future__ import annotations

import os
import re
import threading
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

MAX_SECONDS = 24 * 3600

WORD_NUMBERS = {
    "ноль": 0, "один": 1, "одну": 1, "одна": 1, "два": 2, "две": 2,
    "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8,
    "девять": 9, "десять": 10, "одиннадцать": 11, "двенадцать": 12,
    "тринадцать": 13, "четырнадцать": 14, "пятнадцать": 15,
    "шестнадцать": 16, "семнадцать": 17, "восемнадцать": 18,
    "девятнадцать": 19, "двадцать": 20, "тридцать": 30, "сорок": 40,
    "пятьдесят": 50, "шестьдесят": 60,
}

FOLDER_ALIASES = {
    "загрузки": "Downloads", "загрузок": "Downloads", "скачанные": "Downloads",
    "документы": "Documents", "документов": "Documents",
    "рабочий стол": "Desktop", "рабочего стола": "Desktop",
    "музыка": "Music", "музыку": "Music",
    "изображения": "Pictures", "картинки": "Pictures",
    "фото": "Pictures", "фотографии": "Pictures",
    "видео": "Videos",
}

SEARCH_URLS = {
    "yandex": "https://yandex.ru/search/?text=",
    "google": "https://www.google.com/search?q=",
}


def unit_seconds(token: str) -> int:
    if token.startswith("сек"):
        return 1
    if token.startswith("мин"):
        return 60
    if token.startswith("час"):
        return 3600
    return 0


def parse_duration(tokens: list[str]) -> tuple[int, list[str]]:
    total = 0
    acc = None
    used = 0
    i = 0

    while i < len(tokens):
        token = tokens[i]

        if token == "полчаса":
            total += 1800
            acc = None
            i += 1
            used = i
            continue

        if token.isdigit():
            acc = (acc or 0) + int(token)
            i += 1
            continue

        if token in WORD_NUMBERS:
            acc = (acc or 0) + WORD_NUMBERS[token]
            i += 1
            continue

        multiplier = unit_seconds(token)

        if multiplier:
            if acc is None:
                if multiplier != 3600:
                    break
                acc = 1
            total += acc * multiplier
            acc = None
            i += 1
            used = i
            continue

        if token == "и" and used == i:
            i += 1
            continue

        break

    return total, tokens[used:]


def plural(number: int, forms: tuple[str, str, str]) -> str:
    n = abs(number) % 100
    d = n % 10
    if 10 < n < 20:
        return forms[2]
    if d == 1:
        return forms[0]
    if 2 <= d <= 4:
        return forms[1]
    return forms[2]


def format_duration(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    parts = []
    if hours:
        parts.append(f"{hours} {plural(hours, ('час', 'часа', 'часов'))}")
    if minutes:
        parts.append(f"{minutes} {plural(minutes, ('минуту', 'минуты', 'минут'))}")
    if secs:
        parts.append(f"{secs} {plural(secs, ('секунду', 'секунды', 'секунд'))}")
    return " ".join(parts)


class ParamCommands:
    def __init__(self, assistant, sites: dict):
        self.assistant = assistant
        self.sites = sites
        self._timers: list[dict] = []
        self._lock = threading.Lock()
        self._counter = 0

    def handle(self, text: str):
        text = text.lower().strip().rstrip(".!?")

        handlers = (
            self._cancel,
            self._timer,
            self._remind,
            self._folder,
            self._site,
            self._search,
            self._run,
        )

        for handler in handlers:
            try:
                result = handler(text)
            except Exception as error:
                return False, f"Не получилось выполнить команду: {error}"

            if result is not None:
                return result

        return None

    def _schedule(self, seconds: int, message: str):
        with self._lock:
            self._counter += 1
            timer_id = self._counter

        timer = threading.Timer(seconds, self._fire, args=(timer_id, message))
        timer.daemon = True

        with self._lock:
            self._timers.append({"id": timer_id, "timer": timer})

        timer.start()

    def _fire(self, timer_id: int, message: str):
        with self._lock:
            self._timers = [t for t in self._timers if t["id"] != timer_id]

        print(f"[таймер] {message}")

        try:
            self.assistant.speaker.say(message)
        except Exception:
            pass

        try:
            self.assistant.journal.log("таймер", "command", message)
        except Exception:
            pass

    def _cancel(self, text: str):
        if text not in (
            "отмени таймер", "отмени таймеры", "отмени все таймеры",
            "отмени напоминания", "отмени все напоминания",
        ):
            return None

        with self._lock:
            items = list(self._timers)
            self._timers = []

        for item in items:
            item["timer"].cancel()

        if not items:
            return True, "Активных таймеров нет"

        return True, f"Отменила: {len(items)}"

    def _timer(self, text: str):
        match = re.match(
            r"^(?:поставь|поставить|запусти|включи|засеки)?\s*таймер(?:\s+на)?\s+(.+)$",
            text,
        )
        if not match:
            return None

        seconds, _ = parse_duration(match.group(1).split())

        if seconds <= 0:
            return False, "Скажи, на сколько поставить таймер, например: таймер на 5 минут"

        if seconds > MAX_SECONDS:
            return False, "Таймер не может быть длиннее 24 часов"

        self._schedule(seconds, "Таймер сработал")
        return True, f"Таймер на {format_duration(seconds)} запущен"

    def _remind(self, text: str):
        match = re.match(r"^напомни(?:ть)?(?:\s+мне)?\s+(.+)$", text)
        if not match:
            return None

        tokens = match.group(1).split()

        if not tokens or tokens[0] != "через":
            return False, "Скажи, через сколько напомнить, например: напомни через 10 минут позвонить маме"

        seconds, rest = parse_duration(tokens[1:])

        if seconds <= 0:
            return False, "Не поняла время. Скажи, например: напомни через 10 минут позвонить маме"

        if seconds > MAX_SECONDS:
            return False, "Напоминание не может быть дальше, чем через 24 часа"

        note = re.sub(r"^(?:и\s+|что\s+|о том,? что\s+)", "", " ".join(rest)).strip()
        message = f"Напоминание: {note}" if note else "Напоминание"

        self._schedule(seconds, message)
        return True, f"Напомню через {format_duration(seconds)}"

    def _find_folder(self, name: str):
        home = Path.home()
        bases = [home, home / "OneDrive"]

        if name in ("домашняя", "домашнюю", "пользователя"):
            return home

        folder = FOLDER_ALIASES.get(name)

        if folder:
            for base in bases:
                path = base / folder
                if path.exists():
                    return path

        search_roots = [home]
        for known in set(FOLDER_ALIASES.values()):
            for base in bases:
                path = base / known
                if path.exists():
                    search_roots.append(path)

        partial = None

        for root in search_roots:
            try:
                for child in root.iterdir():
                    if not child.is_dir():
                        continue
                    child_name = child.name.lower()
                    if child_name == name:
                        return child
                    if partial is None and name in child_name:
                        partial = child
            except (PermissionError, OSError):
                continue

        return partial

    def _folder(self, text: str):
        match = re.match(r"^(?:открой|открыть|покажи)\s+папку\s+(.+)$", text)
        if not match:
            return None

        name = match.group(1).strip()
        path = self._find_folder(name)

        if path is None:
            return False, f"Не нашла папку {name}"

        os.startfile(str(path))
        return True, f"Открываю папку {path.name}"

    def _site(self, text: str):
        match = re.match(
            r"^(?:открой|открыть|зайди|перейди)(?:\s+(?:на|в))?\s+сайт\s+(.+)$",
            text,
        )
        if not match:
            return None

        name = match.group(1).strip().replace(" точка ", ".")

        if name in self.sites:
            url = self.sites[name]
        elif re.fullmatch(r"[a-zа-я0-9][a-zа-я0-9.-]*\.[a-zа-я]{2,}(?:/\S*)?", name):
            url = "https://" + name
        else:
            url = self._search_url(name, text)

        webbrowser.open(url)
        return True, f"Открываю {name}"

    def _search_url(self, query: str, text: str) -> str:
        engine = str(self.assistant.settings.get("search_engine", "yandex")).lower()

        if "в гугле" in text:
            engine = "google"
        elif "в яндексе" in text:
            engine = "yandex"

        base = SEARCH_URLS.get(engine, SEARCH_URLS["yandex"])
        return base + quote_plus(query)

    def _search(self, text: str):
        match = re.match(
            r"^(?:найди|найти|поищи|загугли|погугли)(?:\s+в\s+(?:интернете|гугле|яндексе))?\s+(.+)$",
            text,
        )
        if not match:
            return None

        query = match.group(1).strip()
        webbrowser.open(self._search_url(query, text))
        return True, f"Ищу: {query}"

    def _run(self, text: str):
        match = re.match(r"^(?:запусти|запустить)\s+(.+)$", text)
        if not match:
            return None

        name = match.group(1).strip()
        apps = self.assistant.apps
        matches = apps.find(name, limit=1)

        if not matches:
            return None

        app, score = matches[0]

        if score < 0.5:
            return None

        apps.launch(app)

        app_name = getattr(app, "name", None)
        if app_name is None and isinstance(app, dict):
            app_name = app.get("name")

        return True, f"Запускаю {app_name or name}"