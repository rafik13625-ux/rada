"""main.py — запуск РАДЫ."""

import sys
import traceback
from pathlib import Path

from core.assistant import Assistant
from core.hotkeys import HotkeyService
from ui.main_window import MainWindow
from ui.overlay import Overlay
from ui.qt import QApplication


def log_crash(exc_type, exc_value, exc_tb):
    text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    print(text)

    try:
        log_file = Path(sys.executable).parent / "rada_error.log"
        log_file.write_text(text, encoding="utf-8")
    except Exception:
        pass


def main():
    sys.excepthook = log_crash

    app = QApplication(sys.argv)
    app.setApplicationName("РАДА")

    assistant = Assistant()
    from services import voice_tts
    voice_tts.warmup()
    overlay = Overlay()

    window = MainWindow(assistant)
    window.show()

    def show_overlay(text: str):
        overlay.show_text(text)

    def toggle_microphone():
        result = assistant.toggle_microphone()
        show_overlay(result)

    def open_settings():
        show_overlay("Открываю настройки")

        if hasattr(window, "open_settings"):
            window.open_settings()

    def restart_recognition():
        show_overlay("Перезапускаю распознавание")

        if hasattr(window, "restart_recognition"):
            window.restart_recognition()

    def run_command(text: str):
        result = assistant.execute(text)
        show_overlay(f"РАДА: {result[1]}")

    handlers = {
        "микрофон": toggle_microphone,
        "настройки": open_settings,
        "перезапусти распознавание": restart_recognition,
        "открой пуск": lambda: run_command("открой пуск"),
        "следующее окно": lambda: run_command("следующее окно"),
        "предыдущее окно": lambda: run_command("предыдущее окно"),
        "спокойной ночи": lambda: run_command("спокойной ночи"),
    }

    hotkeys = HotkeyService(assistant.settings, handlers)
    hotkeys.start()

    try:
        sys.exit(app.exec())
    finally:
        hotkeys.stop()


if __name__ == "__main__":
    main()