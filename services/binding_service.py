"""User-defined Rada bindings: exact phrase matching and atomic storage."""
from pathlib import Path
import json
import os
import re
import sys
import threading
import webbrowser
from urllib.parse import urlparse


def normalize(text):
    return " ".join(re.sub(r"[^\w\s-]", " ", text.casefold().replace("ё", "е")).split())


class BindingService:
    def __init__(self, app_index):
        self.apps = app_index
        root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent
        self.path = root / "data" / "bindings.json"
        self.lock = threading.RLock()
        self.items = []
        self.load_error = ""
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding="utf-8-sig"))
                rows = data["bindings"]
                if not isinstance(rows, list):
                    raise ValueError("bindings должен быть списком")
                checked = []
                for row in rows:
                    value = self.validate(row)
                    if any(normalize(x["phrase"]) == normalize(value["phrase"]) for x in checked):
                        raise ValueError("Повторяющаяся фраза в bindings.json")
                    checked.append(value)
                self.items = checked
        except Exception as exc:
            self.load_error = f"Не удалось прочитать {self.path}: {exc}. Исходный файл не изменён."

    def validate(self, row):
        phrase = str(row.get("phrase", "")).strip()
        kind = row.get("type")
        target = str(row.get("target", "")).strip()
        if not normalize(phrase) or not target:
            raise ValueError("Заполни фразу и цель команды")
        if kind not in ("app", "url", "file", "folder"):
            raise ValueError("Неизвестный тип действия")
        if kind == "url":
            parsed = urlparse(target)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError("Ссылка должна начинаться с http:// или https://")
        return {"phrase": phrase, "type": kind, "target": target}

    def list_bindings(self):
        with self.lock:
            return [dict(row) for row in self.items]

    def _save(self, items):
        if self.load_error:
            raise ValueError(self.load_error)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"bindings": items}, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
        self.items = items

    def upsert(self, row, index=None):
        row = self.validate(row)
        with self.lock:
            items = self.list_bindings()
            if index is not None and not 0 <= index < len(items):
                raise ValueError("Команда больше не существует")
            for i, existing in enumerate(items):
                if i != index and normalize(existing["phrase"]) == normalize(row["phrase"]):
                    raise ValueError("Такая фраза уже существует")
            if index is None:
                items.append(row)
            else:
                items[index] = row
            self._save(items)

    def remove(self, index):
        with self.lock:
            items = self.list_bindings()
            del items[index]
            self._save(items)

    def _split_parameter(self, text, phrase):
        phrase_norm = normalize(phrase)
        text_norm = normalize(text)

        if text_norm == phrase_norm:
            return ""

        if text_norm.startswith(phrase_norm + " "):
            return text[len(phrase):].strip()

        return None

    def _normalize_url(self, target):
        target = target.strip()
        if not target:
            return ""

        if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", target):
            target = "https://" + target

        return target

    def _friendly_url_name(self, url):
        try:
            host = urlparse(url).netloc.removeprefix("www.")
            name = host.split(".")[0]
            return name.capitalize() if name else url
        except Exception:
            return url

    def handle(self, text):
        raw_text = text.strip()

        raw_text = re.sub(
            r"^\s*рада\s*[,.!?]*\s*",
            "",
            raw_text,
            flags=re.IGNORECASE,
        ).strip()

        for row in self.list_bindings():
            parameter = self._split_parameter(raw_text, row["phrase"])

            if parameter is None:
                continue

            if parameter:
                return self.run_binding(row, parameter)

            return self.run_binding(row)

        raw_lower = raw_text.casefold()

        site_match = re.match(r"^(?:открой|запусти)\s+сайт\s+(.+)$", raw_lower)
        if site_match:
            target = site_match.group(1).strip()

            target = target.replace(" точка ", ".").replace(" точка", ".")
            target = target.replace(" слэш ", "/").replace(" слеш ", "/")

            site_aliases = {
                "гугл": "google.com",
                "гугл ком": "google.com",
                "google": "google.com",
                "google com": "google.com",
                "ютуб": "youtube.com",
                "ютуб ком": "youtube.com",
                "youtube": "youtube.com",
                "youtube com": "youtube.com",
                "яндекс": "yandex.ru",
                "яндекс ком": "yandex.ru",
                "вк": "vk.com",
                "вконтакте": "vk.com",
                "телеграм": "telegram.org",
                "telegram": "telegram.org",
            }

            target = site_aliases.get(target, target)
            url = self._normalize_url(target)

            if url:
                webbrowser.open(url)
                return True, f"Открываю {self._friendly_url_name(url)}"

        folder_match = re.match(r"^(?:открой|запусти)\s+папку\s+(.+)$", raw_lower)
        if folder_match:
            target = folder_match.group(1).strip()

            known_folders = {
                "загрузки": "Downloads",
                "документы": "Documents",
                "рабочий стол": "Desktop",
                "изображения": "Pictures",
                "музыка": "Music",
                "видео": "Videos",
            }

            if target in known_folders:
                path = Path.home() / known_folders[target]
            else:
                path = Path(os.path.expandvars(target)).expanduser()
                if not path.is_absolute():
                    path = self.path.parent.parent / path

            if not path.is_dir():
                return False, f"Папка не найдена: {path}"

            os.startfile(str(path))
            return True, f"Открываю папку {path.name}"

        file_match = re.match(r"^(?:открой|запусти)\s+файл\s+(.+)$", raw_lower)
        if file_match:
            target = file_match.group(1).strip()
            path = Path(os.path.expandvars(target)).expanduser()
            if not path.is_absolute():
                path = self.path.parent.parent / path
            if not path.is_file():
                return False, f"Файл не найден: {path}"
            os.startfile(str(path))
            return True, f"Открываю {path.name}"

        return None

    def run_binding(self, row):
        try:
            row = self.validate(row)
            target, kind = row["target"], row["type"]
            if kind == "url":
                if not webbrowser.open(target):
                    return False, "Не удалось открыть браузер"
            else:
                path = Path(os.path.expandvars(target)).expanduser()
                if not path.is_absolute():
                    path = self.path.parent.parent / path
                if kind == "folder":
                    if not path.is_dir():
                        raise ValueError(f"Папка не найдена: {path}")
                    os.startfile(str(path))
                elif kind == "file":
                    if not path.is_file():
                        raise ValueError(f"Файл не найден: {path}")
                    os.startfile(str(path))
                elif path.is_file():
                    if path.suffix.lower() not in (".exe", ".lnk"):
                        raise ValueError("Для приложения выбери .exe или .lnk")
                    os.startfile(str(path))
                else:
                    # Only an exact indexed application name; no shell execution.
                    matches = [app for app in self.apps.apps if app.name.casefold() == target.casefold()]
                    if len(matches) != 1:
                        raise ValueError("Выбери файл .exe/.lnk или точное уникальное имя из вкладки «Приложения»")
                    self.apps.launch(matches[0])
            return True, f"Выполняю: {row['phrase']}"
        except Exception as exc:
            return False, f"Ошибка пользовательской команды: {exc}"
