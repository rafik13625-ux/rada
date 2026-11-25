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

    def handle(self, text):
        for row in self.list_bindings():
            if normalize(row["phrase"]) == normalize(text):
                return self.run_binding(row)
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
