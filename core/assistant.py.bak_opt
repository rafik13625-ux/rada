"""
core/assistant.py — «мозг» РАДЫ: получает фразу, решает что делать, возвращает ответ.
Порядок: 1) сообщения  2) запуск приложения  3) простые команды  4) Ollama.
"""

from __future__ import annotations

import datetime as dt
import json
import queue
import threading
import webbrowser
from pathlib import Path

import psutil

from services.binding_service import BindingService
from services.scenario_service import ScenarioService
from services.journal_service import JournalService
from apps.app_finder import AppIndex
from core.ai_service import ask_ollama
from core.system_commands import handle_system_command
from services.messenger import MESSENGERS, find_messenger, send_message
from core.param_commands import ParamCommands
from services.memory_service import ChatHistory, MemoryService

SETTINGS_FILE = Path(__file__).resolve().parent.parent / "data" / "settings.json"

DEFAULT_SETTINGS = {
    "wake_word": "рада",
    "require_wake_word": True,
    "vosk_model": "vosk-model-small-ru-0.22",
    "microphone_device": None,
    "microphone_enabled": True,
    "tts_enabled": True,
    "ollama_enabled": True,
    "ollama_model": "llama3.2:3b",
    "ollama_url": "http://localhost:11434/api/chat",
    "theme_accent": "#7c5cff",
    "search_engine": "yandex",
    "hotkeys": {
        "микрофон": "ctrl+alt+m",
        "настройки": "ctrl+alt+o",
        "перезапусти распознавание": "ctrl+alt+r",
        "открой пуск": "ctrl+alt+p",
        "следующее окно": "ctrl+alt+right",
        "предыдущее окно": "ctrl+alt+left",
        "спокойной ночи": "ctrl+alt+s"
    }
}

SITES = {
    "ютуб": "https://youtube.com",
    "youtube": "https://youtube.com",
    "гугл": "https://google.com",
    "вк": "https://vk.com",
    "гитхаб": "https://github.com",
    "твич сайт": "https://twitch.tv",
}

SEND_WORDS = ("напиши", "отправь", "написать", "отправить")

APP_ALIASES = {
    "оперу": "opera",
    "оперы": "opera",
    "оперой": "opera",
    "опера": "opera",
    "хром": "chrome",
    "хрома": "chrome",
    "хромом": "chrome",
    "гугл хром": "chrome",
    "мозилу": "firefox",
    "файрфокс": "firefox",
    "телеграм": "telegram",
    "дискорд": "discord",
    "калькулятор": "calculator",
}


def load_settings() -> dict:
    settings = dict(DEFAULT_SETTINGS)

    if SETTINGS_FILE.exists():
        try:
            settings.update(
                json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            )
        except Exception:
            pass

    return settings


def save_settings(settings: dict) -> None:
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


class Speaker:
    """Озвучка голосом из voice_reference.wav, с fallback на pyttsx3."""

    def __init__(self):
        self.queue = queue.Queue()
        threading.Thread(target=self._loop, daemon=True).start()

    def say(self, text: str):
        self.queue.put(text)

    def _loop(self):
        while True:
            text = self.queue.get()

            try:
                if _XTTS.get("missing"):
                    raise LookupError("XTTS отключён")
                from services.voice_tts import speak_with_voice
                import sounddevice as sd
                import soundfile as sf

                wav_path = speak_with_voice(text)
                audio, rate = sf.read(wav_path, dtype="float32")
                sd.play(audio, rate)
                sd.wait()
                continue
            except LookupError:
                pass
            except ImportError as e:
                _XTTS["missing"] = True
                _log(f"XTTS не установлен, дальше только pyttsx3: {e}")
            except Exception as e:
                _log(f"XTTS ошибка, включаю pyttsx3: {e}")
                print(f"[voice] XTTS недоступен, включаю pyttsx3: {e}")

            try:
                import pyttsx3

                engine = pyttsx3.init()

                for voice in engine.getProperty("voices"):
                    info = (voice.id + voice.name).lower()

                    if "ru" in info or "irina" in voice.name.lower():
                        engine.setProperty("voice", voice.id)
                        break

                engine.say(text)
                engine.runAndWait()
            except Exception as e:
                print(f"[tts] ошибка: {e}")


_XTTS = {}


def _log(msg):
    try:
        import os, time
        folder = os.path.join(os.environ.get("APPDATA", "."), "Rada")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "rada.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


class Assistant:
    def __init__(self, settings: dict | None = None):
        self.settings = settings or load_settings()

        self.microphone_enabled = bool(
            self.settings.get("microphone_enabled", True)
        )

        self.apps = AppIndex()
        self.bindings = BindingService(self.apps)
        self.scenarios = ScenarioService(self.bindings)
        self.journal = JournalService(Path(__file__).resolve().parents[1])
        self.speaker = Speaker()
        self.param_commands = ParamCommands(self, SITES)
        self.memory = MemoryService(Path(__file__).resolve().parents[1])
        self.chat_history = ChatHistory(Path(__file__).resolve().parents[1])

    def toggle_microphone(self) -> str:
        self.microphone_enabled = not self.microphone_enabled
        self.settings["microphone_enabled"] = self.microphone_enabled
        save_settings(self.settings)

        if self.microphone_enabled:
            self.speaker.say("Микрофон включён")
            return "Микрофон включён"

        self.speaker.say("Микрофон выключен")
        return "Микрофон выключен"

    def is_microphone_enabled(self) -> bool:
        return self.microphone_enabled

    def strip_wake_word(self, text: str) -> str | None:
        text = text.lower().strip()
        wake_word = self.settings["wake_word"].lower()

        if text.startswith(wake_word):
            return text[len(wake_word):].lstrip(" ,.")

        if self.settings["require_wake_word"]:
            return None

        return text

    def _find_process(self, query: str):
        query = query.lower().strip()
        target = APP_ALIASES.get(query, query)

        for process in psutil.process_iter(["pid", "name"]):
            name = (process.info.get("name") or "").lower().replace(".exe", "")

            if not name:
                continue

            if target == name or target in name:
                return process

        return None

    def _close_app_by_query(self, text: str) -> tuple[bool, str] | None:
        words = text.split()

        if len(words) < 2:
            return None

        if words[0] not in ("закрой", "закрыть", "закройте"):
            return None

        app_name = " ".join(words[1:]).strip()

        if not app_name:
            return None

        process = self._find_process(app_name)

        if process is None:
            return False, f"Не нашла процесс {app_name}"

        try:
            for child in process.children(recursive=True):
                child.terminate()

            process.terminate()
            return True, f"Закрываю {app_name}"
        except Exception as e:
            return False, f"Не смогла закрыть {app_name}: {e}"

    def execute(self, text: str) -> tuple[bool, str]:
        text = text.lower().strip()

        if not text:
            return False, "Я ничего не услышала"

        scenario_result = self.scenarios.handle(text)
        if scenario_result is not None:
            self.journal.log(text, "scenario", scenario_result[1])
            return scenario_result

        journal_result = self.journal.handle_voice(text)
        if journal_result is not None:
            self.journal.log(text, "journal", journal_result[1])
            return journal_result

        binding_result = self.bindings.handle(text)
        if binding_result is not None:
            self.journal.log(text, "command" if binding_result[0] else "error", binding_result[1])
        if binding_result is not None:
            return binding_result

        param_result = self.param_commands.handle(text)

        if param_result is not None:
            self.journal.log(text, "command" if param_result[0] else "error", param_result[1])
            return param_result

        memory_result = self.memory.handle(text)

        if memory_result is not None:
            self.journal.log(text, "command" if memory_result[0] else "error", memory_result[1])
            return memory_result

        message_result = self._handle_message(text)

        if message_result is not None:
            return message_result

        system_result = handle_system_command(text)

        if system_result is not None:
            return system_result

        close_result = self._close_app_by_query(text)

        if close_result is not None:
            return close_result

        for word, url in SITES.items():
            if word in text and any(
                verb in text for verb in ("открой", "зайди", "включи")
            ):
                webbrowser.open(url)
                return True, f"Открываю {word}"

        app_result = self.apps.handle_command(text)

        if app_result is not None:
            return app_result

        if "время" in text or "который час" in text:
            now = dt.datetime.now().strftime("%H:%M")
            return True, f"Сейчас {now}"

        if "дата" in text or "какое сегодня" in text:
            today = dt.datetime.now().strftime("%d.%m.%Y")
            return True, f"Сегодня {today}"

        if text in ("привет", "здравствуй", "хай"):
            return True, "Привет! Чем помочь?"

        if "обнови приложения" in text or "пересканируй" in text:
            count = self.apps.rescan()
            return True, f"Готово, нашла {count} приложений"

        if self.settings.get("ollama_enabled"):
            return self._ask_ollama(text)

        return False, "Не поняла команду. Скажи, например: «открой ютуб»"

    def _handle_message(self, text: str) -> tuple[bool, str] | None:
        import re

        pattern = re.compile(
            r"^(?:напиши|отправь|написать|отправить)\s+"
            r"(?P<contact>.+?)\s+"
            r"(?P<message>.+?)\s+"
            r"в\s+(?:телеграм|телеграмме|тг|макс|максе|вотсап|ватсап|вайбер|дискорд)$"
        )

        match = pattern.match(text)

        if not match:
            return None

        contact = match.group("contact").strip()
        message = match.group("message").strip()

        messenger_match = find_messenger(text)

        if messenger_match is None:
            return None

        messenger, _ = messenger_match

        try:
            result = send_message(
                contact=contact,
                message=message,
                messenger=messenger,
                app_launcher=self._launch_messenger,
            )
            return True, result
        except Exception as e:
            return False, f"Не получилось отправить сообщение: {e}"

    def _launch_messenger(self, name: str):
        import os
        import subprocess
        from pathlib import Path

        matches = self.apps.find(name, limit=1)

        if matches:
            app, score = matches[0]

            if score >= 0.5:
                self.apps.launch(app)
                return

        local_appdata = os.environ.get("LOCALAPPDATA", "")
        program_files = os.environ.get("ProgramFiles", "")

        possible_paths = [
            Path(local_appdata) / "Telegram Desktop" / "Telegram.exe",
            Path(program_files) / "Telegram Desktop" / "Telegram.exe",
        ]

        for path in possible_paths:
            if path.exists():
                os.startfile(path)
                return

        if name.lower() in ("telegram", "телеграм"):
            telegram_app_id = "TelegramMessengerLLP.TelegramDesktop_t4vj0pshhgkwm!Telegram.TelegramDesktop.Store"

            try:
                subprocess.Popen(
                    [
                        "explorer.exe",
                        f"shell:AppsFolder\\{telegram_app_id}",
                    ],
                    shell=False,
                )
                return
            except Exception as e:
                print(f"[messenger] Не удалось открыть Telegram: {e}")

        raise RuntimeError(
            f"Не нашла {name}. Открой его один раз вручную, "
            "затем в РАДЕ нажми «Пересканировать»."
        )

    def _ask_ollama(self, prompt: str) -> tuple[bool, str]:
        try:
            command = ask_ollama(prompt)
        except Exception as e:
            return False, f"Ollama не отвечает: {e}"

        action = command.get("action")

        if action in ("chat", "unknown"):
            answer = command.get("text", "").strip()

            if answer:
                return True, answer

            return False, "ИИ не смог ответить."

        if action == "send_message":
            return self._handle_ai_message(command)

        if action == "open_app":
            return self._handle_ai_open_app(command)

        if action == "open_url":
            url = command.get("target", "")

            if url:
                webbrowser.open(url)
                return True, f"Открываю {url}"

            return False, "ИИ не указал ссылку для открытия."

        return False, "ИИ вернул неизвестную команду."

    def _handle_ai_message(self, command: dict) -> tuple[bool, str]:
        contact = command.get("contact", "").strip()
        message = command.get("message", "").strip()
        messenger = command.get("messenger", "").strip()

        if not contact or not message or not messenger:
            return False, "ИИ не указал контакт, сообщение или мессенджер."

        try:
            result = send_message(
                contact=contact,
                message=message,
                messenger=messenger,
                app_launcher=self._launch_messenger,
            )
            return True, result
        except Exception as e:
            return False, f"Не получилось отправить сообщение: {e}"

    def _handle_ai_open_app(self, command: dict) -> tuple[bool, str]:
        target = command.get("target", "").strip()

        if not target:
            return False, "ИИ не указал приложение."

        matches = self.apps.find(target, limit=1)

        if not matches:
            return False, f"Не нашла приложение: {target}"

        app, score = matches[0]

        if score < 0.5:
            return False, f"Не нашла подходящее приложение: {target}"

        self.apps.launch(app)
        return True, f"Открываю {app.get('name', target)}"
