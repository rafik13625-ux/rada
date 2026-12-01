"""services/memory_service.py - история чата и память РАДЫ."""

from __future__ import annotations

import datetime as dt
import json
import re
import threading
import time
from pathlib import Path

MAX_HISTORY = 300
MAX_FACTS = 200


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    for attempt in range(6):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.1 * (attempt + 1))


class ChatHistory:
    def __init__(self, root: Path):
        self.file = root / "data" / "chat_history.json"
        self._lock = threading.Lock()
        data = _read_json(self.file, [])
        self.items: list[dict] = data if isinstance(data, list) else []

    def load(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return list(self.items[-limit:])

    def add(self, who: str, text: str) -> None:
        text = str(text).strip()
        if not text:
            return
        with self._lock:
            self.items.append(
                {
                    "time": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "who": who,
                    "text": text,
                }
            )
            self.items = self.items[-MAX_HISTORY:]
            try:
                _write_json(self.file, self.items)
            except Exception as error:
                print(f"[history] не удалось сохранить: {error}")

    def clear(self) -> None:
        with self._lock:
            self.items = []
            try:
                _write_json(self.file, self.items)
            except Exception as error:
                print(f"[history] не удалось очистить: {error}")


class MemoryService:
    def __init__(self, root: Path):
        self.file = root / "data" / "memory.json"
        data = _read_json(self.file, [])
        self.facts: list[dict] = data if isinstance(data, list) else []
        self._pending_forget_all = False

    def _save(self) -> None:
        _write_json(self.file, self.facts)

    def all_facts(self) -> list[str]:
        return [item["text"] for item in self.facts]

    def handle(self, text: str):
        text = text.lower().strip().rstrip(".!?")

        if self._pending_forget_all:
            self._pending_forget_all = False
            if text in ("да забудь всё", "да, забудь всё", "да забудь все", "да, забудь все", "подтверждаю"):
                self.facts = []
                self._save()
                return True, "Хорошо, я всё забыла"
            if text.startswith("нет") or text in ("отмена", "отмени"):
                return True, "Хорошо, ничего не удаляю"

        match = re.match(r"^запомни(?:\s*,)?(?:\s+что)?\s+(.+)$", text)
        if match:
            fact = match.group(1).strip()
            if len(self.facts) >= MAX_FACTS:
                return False, "Память заполнена. Скажи «забудь про …», чтобы освободить место"
            self.facts.append(
                {"time": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "text": fact}
            )
            self._save()
            return True, f"Запомнила: {fact}"

        if text in ("что ты помнишь", "что ты запомнила", "что ты знаешь обо мне", "покажи память"):
            if not self.facts:
                return True, "Пока я ничего не запомнила"
            lines = [f"{i}. {item['text']}" for i, item in enumerate(self.facts[-10:], 1)]
            return True, "Вот что я помню:\n" + "\n".join(lines)

        if text in ("забудь всё", "забудь все", "очисти память"):
            if not self.facts:
                return True, "Память и так пустая"
            self._pending_forget_all = True
            return True, "Точно удалить всё? Скажи: «да, забудь всё»"

        match = re.match(r"^забудь(?:\s+про)?\s+(.+)$", text)
        if match:
            query = match.group(1).strip()
            before = len(self.facts)
            self.facts = [item for item in self.facts if query not in item["text"].lower()]
            removed = before - len(self.facts)
            if removed == 0:
                return False, f"Не нашла в памяти: {query}"
            self._save()
            return True, f"Забыла записей: {removed}"

        return None