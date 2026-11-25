"""Add a Whisper model selector to the current Rada source project."""
from pathlib import Path
from datetime import datetime
import ast
import shutil

UI_BLOCK = '        layout.addWidget(self._muted("Модель распознавания Whisper"))\n        self.f_whisper_model = QComboBox()\n        for model_id in ("large-v3", "large-v3-turbo", "medium", "small", "base"):\n            self.f_whisper_model.addItem("Whisper " + model_id, model_id)\n        selected = self.f_whisper_model.findData(self.s.get("whisper_model", "large-v3"))\n        self.f_whisper_model.setCurrentIndex(max(0, selected))\n        layout.addWidget(self.f_whisper_model)\n        model_hint = self._muted(\n            "Перед сменой выключи микрофон. Выбери модель, нажми «Сохранить», "\n            "затем включи микрофон. Первая загрузка новой модели требует интернета."\n        )\n        model_hint.setWordWrap(True)\n        layout.addWidget(model_hint)\n\n'
LOAD_BLOCK = '            self.partial.emit("Loading Whisper " + self.model_path)\n            print(f"[voice] Loading {self.model_path} on CPU (INT8)", flush=True)\n            with _MODEL_LOCK:\n                if _MODEL is None or _MODEL_KEY != self.model_path:\n                    _MODEL = None\n                    _MODEL_KEY = None\n                    import gc\n                    gc.collect()\n                    _MODEL = WhisperModel(\n                        self.model_path, device="cpu", compute_type="int8",\n                        cpu_threads=max(1, min(8, os.cpu_count() or 4)),\n                        download_root=str(ROOT / "models" / "whisper"),\n                    )\n                    _MODEL_KEY = self.model_path\n'

def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected source block: " + old[:110])
    return text.replace(old, new, 1)

def main():
    root = Path(__file__).resolve().parent
    ui = root / "ui" / "main_window.py"
    voice = root / "voice" / "listener.py"
    if not ui.is_file() or not voice.is_file():
        raise SystemExit("Save this script beside main.py in E:\rada_update.")
    u = ui.read_text(encoding="utf-8-sig")
    v = voice.read_text(encoding="utf-8-sig")
    ast.parse(u)
    ast.parse(v)
    if "self.f_whisper_model = QComboBox()" in u:
        raise SystemExit("Selector already installed. No files changed.")
    start = '        layout.addWidget(self._muted("Папка модели Vosk"))'
    end = '        layout.addWidget(self._muted("Микрофон"))'
    if u.count(start) != 1 or u.count(end) != 1:
        raise ValueError("Unexpected settings layout. No files changed.")
    a, b = u.index(start), u.index(end)
    if b <= a:
        raise ValueError("Unexpected field order. No files changed.")
    u = u[:a] + UI_BLOCK + u[b:]
    u = once(u, 'VoiceListener(self.s["vosk_model"], self)',
             'VoiceListener(self.s.get("whisper_model", "large-v3"), self)')
    u = once(u, '"vosk_model": self.f_model.text().strip(),',
             '"whisper_model": self.f_whisper_model.currentData(),')
    v = once(v, "_MODEL = None\n", "_MODEL = None\n_MODEL_KEY = None\n")
    v = once(v, "        global _MODEL\n", "        global _MODEL, _MODEL_KEY\n")
    v = once(v, '        self.model_path = "large-v3"',
             '        self.model_path = model_path if model_path in ("large-v3", "large-v3-turbo", "medium", "small", "base") else "large-v3"')
    start = '            self.partial.emit("Loading Whisper large-v3; see console")'
    end = '            if self._stop_event.is_set():'
    if v.count(start) != 1 or v.count(end) != 1:
        raise ValueError("Unexpected model loading block. No files changed.")
    a, b = v.index(start), v.index(end)
    if b <= a:
        raise ValueError("Unexpected model loading order.")
    v = v[:a] + LOAD_BLOCK + v[b:]
    ast.parse(u)
    ast.parse(v)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    for path in (ui, voice):
        shutil.copy2(path, path.with_name(path.name + "." + stamp + ".bak"))
    voice.write_text(v, encoding="utf-8")
    ui.write_text(u, encoding="utf-8")
    print("Done: Whisper selector installed. Default remains large-v3.")
    print("Stop microphone before switching. Save settings, then start microphone.")
    print("Run: python main.py")

if __name__ == "__main__":
    try:
        main()
    except (ValueError, SyntaxError) as exc:
        raise SystemExit(str(exc) + "\nPatch not applied; send current source files.")
