"""Sequential, explicitly configured Rada scenarios."""
import json
import threading
from services.binding_service import normalize

class ScenarioService:
    def __init__(self, bindings):
        self.bindings = bindings
        self.path = bindings.path.with_name("scenarios.json")
        self.lock = threading.RLock()
        self.run_lock = threading.Lock()
        self.cancel = threading.Event()
        self.items = []
        self.load_error = ""
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding="utf-8-sig"))
                if not isinstance(data.get("scenarios"), list):
                    raise ValueError("Неверный формат scenarios.json")
                self.items = [self.validate(x) for x in data["scenarios"]]
                names = [normalize(x["phrase"]) for x in self.items]
                if len(names) != len(set(names)):
                    raise ValueError("Повторяющиеся фразы")
        except Exception as exc:
            self.items = []
            self.load_error = str(exc)

    def validate_step(self, step):
        if step.get("type") == "pause":
            seconds = float(step.get("target", ""))
            if not 0 <= seconds <= 60:
                raise ValueError("Пауза: от 0 до 60 секунд")
            return {"type": "pause", "target": str(seconds)}
        checked = self.bindings.validate({"phrase": "шаг", **step})
        return {"type": checked["type"], "target": checked["target"]}

    def validate(self, value):
        phrase = str(value.get("phrase", "")).strip()
        steps = value.get("steps", [])
        if not normalize(phrase) or not isinstance(steps, list) or not 1 <= len(steps) <= 30:
            raise ValueError("Нужны фраза и от 1 до 30 шагов")
        return {"phrase": phrase, "steps": [self.validate_step(s) for s in steps]}

    def rows(self):
        with self.lock:
            return json.loads(json.dumps(self.items))

    def save(self, value, index=None):
        value = self.validate(value)
        with self.lock:
            rows = self.rows()
            if any(i != index and normalize(r["phrase"]) == normalize(value["phrase"]) for i, r in enumerate(rows)):
                raise ValueError("Такая фраза сценария уже существует")
            if any(normalize(r["phrase"]) == normalize(value["phrase"]) for r in self.bindings.list_bindings()):
                raise ValueError("Эта фраза уже занята обычной командой")
            if index is None:
                rows.append(value)
            else:
                rows[index] = value
            self._write(rows)

    def delete(self, index):
        with self.lock:
            rows = self.rows()
            del rows[index]
            self._write(rows)

    def _write(self, rows):
        if self.load_error:
            raise ValueError("Ошибка чтения scenarios.json: " + self.load_error)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".json.tmp")
        temp.write_text(json.dumps({"scenarios": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.path)
        self.items = rows

    def stop(self):
        self.cancel.set()

    def handle(self, text):
        if normalize(text) in ("останови сценарий", "остановить сценарий"):
            self.stop()
            return True, "Запрошена остановка сценария"
        for row in self.rows():
            if normalize(text) == normalize(row["phrase"]):
                return self.execute(row)
        return None

    def execute(self, row, progress=None):
        if not self.run_lock.acquire(blocking=False):
            return False, "Другой сценарий уже выполняется"
        try:
            row = self.validate(row)
            self.cancel.clear()
            for i, step in enumerate(row["steps"], 1):
                if self.cancel.is_set():
                    return False, "Сценарий остановлен; выполненные действия не отменены"
                if progress:
                    progress(f"Шаг {i}/{len(row['steps'])}: {step['type']} — {step['target']}")
                if step["type"] == "pause":
                    self.cancel.wait(float(step["target"]))
                else:
                    ok, message = self.bindings.run_binding({"phrase": row["phrase"], **step})
                    if not ok:
                        return False, f"Ошибка шага {i}: {message}"
            if self.cancel.is_set():
                return False, "Сценарий остановлен; выполненные действия не отменены"
            return True, f"Сценарий «{row['phrase']}» завершён"
        except Exception as exc:
            return False, f"Ошибка сценария: {exc}"
        finally:
            self.run_lock.release()
