"""Local journal: command history, notes and reminders."""
import json
import threading
from datetime import datetime, timedelta
from pathlib import Path

class JournalService:
    def __init__(self, root):
        self.path = Path(root) / "data" / "journal.json"
        self.lock = threading.RLock()
        self.data = {"history": [], "notes": [], "reminders": []}
        self.load_error = ""
        try:
            if self.path.exists():
                loaded = json.loads(self.path.read_text(encoding="utf-8-sig"))
                if not isinstance(loaded, dict):
                    raise ValueError("journal.json должен содержать объект")
                for key in ("history", "notes", "reminders"):
                    if not isinstance(loaded.get(key), list):
                        raise ValueError("Неверный формат journal.json")
                self.data = loaded
        except Exception as exc:
            self.load_error = str(exc)

    def _save(self):
        if self.load_error:
            raise ValueError("Ошибка journal.json: " + self.load_error)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.path)

    def rows(self):
        with self.lock:
            return json.loads(json.dumps(self.data))

    def log(self, phrase, kind, result):
        with self.lock:
            self.data["history"].insert(0, {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "phrase": phrase, "kind": kind, "result": result})
            self.data["history"] = self.data["history"][:200]
            self._save()

    def clear_history(self):
        with self.lock:
            self.data["history"] = []
            self._save()

    def add_note(self, text):
        text = text.strip()
        if not text:
            raise ValueError("Пустая заметка")
        with self.lock:
            self.data["notes"].insert(0, {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "text": text})
            self.data["notes"] = self.data["notes"][:200]
            self._save()

    def delete_note(self, index):
        with self.lock:
            del self.data["notes"][index]
            self._save()

    def add_reminder(self, text, minutes):
        minutes = float(minutes)
        if not text.strip() or not 0 < minutes <= 1440:
            raise ValueError("Нужен текст и время от 0 до 1440 минут")
        with self.lock:
            self.data["reminders"].append({"time": (datetime.now() + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S"), "text": text.strip()})
            self._save()

    def delete_reminder(self, index):
        with self.lock:
            del self.data["reminders"][index]
            self._save()

    def due_reminders(self):
        now = datetime.now()
        due, keep = [], []
        with self.lock:
            for item in self.data["reminders"]:
                try:
                    moment = datetime.strptime(item["time"], "%Y-%m-%d %H:%M:%S")
                except Exception:
                    keep.append(item)
                    continue
                if moment <= now:
                    due.append(item)
                else:
                    keep.append(item)
            if due:
                self.data["reminders"] = keep
                self._save()
        return due

    def handle_voice(self, text):
        lowered = " ".join(text.lower().split())
        if lowered.startswith("запиши"):
            note = text[6:].strip(" :,.")
            self.add_note(note)
            return True, "Заметка сохранена: " + note
        if lowered.startswith("напомни через"):
            body = text[13:].strip()
            for word, minutes in (("секунд", 1/60), ("минут", 1), ("час", 60), ("часа", 60), ("часов", 60)):
                position = body.find(word)
                if position >= 0:
                    number = body[:position].strip()
                    try:
                        value = float(number.replace(",", "."))
                    except ValueError:
                        break
                    reminder = body[position + len(word):].strip(" .,")
                    if reminder.lower().startswith("что"):
                        reminder = reminder[3:].strip()
                    self.add_reminder(reminder, value * minutes)
                    return True, "Напоминание через " + number + " " + word + ": " + reminder
        return None
