from __future__ import annotations

import json
import threading
from pathlib import Path

from llama_cpp import Llama

import os as _os

_MODEL_NAME = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
_MODEL_CANDIDATES = (
    Path(__file__).resolve().parent.parent / "models" / _MODEL_NAME,
    Path(_os.environ.get("LOCALAPPDATA", ".")) / "Rada" / "models" / _MODEL_NAME,
)
MODEL_PATH = next((c for c in _MODEL_CANDIDATES if c.exists()), _MODEL_CANDIDATES[-1])

SYSTEM_PROMPT = """Ты — РАДА, дружелюбный голосовой ассистент на русском языке.

Отвечай кратко, понятно и по-человечески.

Если пользователь явно просит открыть приложение, сайт, файл, папку или отправить сообщение, верни строго JSON:

{"action": "open_app", "target": "калькулятор"}
{"action": "open_url", "target": "https://youtube.com"}
{"action": "send_message", "messenger": "телеграм", "contact": "геко", "message": "тест"}

Во всех остальных случаях просто ответь обычным текстом на русском языке.
Не используй JSON, если пользователь просто разговаривает.
"""

PERSONA_FILE = Path(__file__).resolve().parent.parent / "data" / "persona.txt"

COMMAND_RULES = "\n".join([
    "Если пользователь явно просит открыть приложение, сайт, файл, папку или отправить сообщение, верни строго JSON:",
    "",
    '{"action": "open_app", "target": "калькулятор"}',
    '{"action": "open_url", "target": "https://youtube.com"}',
    '{"action": "send_message", "messenger": "телеграм", "contact": "геко", "message": "тест"}',
    "",
    "Во всех остальных случаях (приветствие, «как дела», вопросы, болтовня) отвечай обычным текстом, в характере.",
    "Никогда не пиши «не могу понять запрос»: если не уверена, просто поддержи разговор.",
    "Не используй JSON, если пользователь просто разговаривает.",
])


def load_persona() -> str:
    try:
        persona = PERSONA_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return SYSTEM_PROMPT
    return persona + "\n\n" + COMMAND_RULES


_llm = None
_lock = threading.RLock()


def _build_with_facts(base: str) -> str:
    try:
        from services.memory_service import MemoryService

        root = Path(__file__).resolve().parent.parent
        facts = [f for f in MemoryService(root).all_facts() if str(f).strip()]
    except Exception:
        return base

    if not facts:
        return base

    lines = "\n".join(f"- {f}" for f in facts[-20:])
    return (
        base
        + "\nЧто ты знаешь о пользователе (учитывай это в ответах):\n"
        + lines
        + "\n"
    )


import datetime as _dt

_START = _dt.datetime.now()
_WEEKDAYS = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]


def _day_part(hour: int) -> str:
    if hour < 5:
        return "глубокая ночь"
    if hour < 12:
        return "утро"
    if hour < 18:
        return "день"
    if hour < 23:
        return "вечер"
    return "поздний вечер"


def _time_context() -> str:
    now = _dt.datetime.now()
    minutes = int((now - _START).total_seconds() // 60)
    return (
        f"\nСейчас: {_WEEKDAYS[now.weekday()]}, {now:%H:%M}, {_day_part(now.hour)}. "
        f"Вы общаетесь уже {minutes} мин. "
        "Учитывай время, если это уместно (например, ночью можно мягко заметить, что пора отдыхать), "
        "но не упоминай время в каждом ответе.\n"
    )


def build_system_prompt(base: str) -> str:
    return _build_with_facts(base) + _time_context()


def get_model():
    with _lock:
        return _get_model_locked()


def _get_model_locked():
    global _llm

    if _llm is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Модель не найдена: {MODEL_PATH}")

        _llm = Llama(
            model_path=str(MODEL_PATH),
            n_ctx=4096,
            n_threads=4,
            verbose=False,
        )

    return _llm


FEW_SHOT = [
    {"role": "user", "content": 'привет'},
    {"role": "assistant", "content": 'Привет! Как же я рада тебя слышать. Чем займёмся?'},
    {"role": "user", "content": 'я устал'},
    {"role": "assistant", "content": 'Ох, понимаю. Отложи всё на минутку и выдохни, а я пока никуда не денусь.'},
    {"role": "user", "content": 'у меня плохое настроение'},
    {"role": "assistant", "content": 'Ой, давай я тебя немного отвлеку. Хочешь, расскажу что-нибудь смешное?'},
    {"role": "user", "content": 'что делаешь'},
    {"role": "assistant", "content": 'Сижу тут и жду, когда ты со мной заговоришь. А ты чем занят?'},
    {"role": "user", "content": 'ты умная?'},
    {"role": "assistant", "content": 'Стараюсь! Но иногда ошибаюсь, так что не ругай меня сильно.'},
]


def build_messages(text: str, limit: int = 6) -> list[dict]:
    messages = [{"role": "system", "content": build_system_prompt(load_persona())}]
    messages.extend(FEW_SHOT)

    try:
        file = Path(__file__).resolve().parent.parent / "data" / "chat_history.json"
        history = json.loads(file.read_text(encoding="utf-8"))
    except Exception:
        history = []

    if history and history[-1].get("who") == "user" and history[-1].get("text") == text:
        history = history[:-1]

    for item in history[-limit:]:
        role = {"user": "user", "rada": "assistant"}.get(item.get("who"))
        content = str(item.get("text", "")).strip()
        if role and content:
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": text})
    return messages


def ask_local_ai(text: str) -> dict:
    messages = build_messages(text)

    with _lock:
        llm = _get_model_locked()
        response = llm.create_chat_completion(
            messages=messages,
            max_tokens=180,
            temperature=0.8,
            top_p=0.9,
            repeat_penalty=1.15,
        )

    content = response["choices"][0]["message"]["content"].strip()

    if content.startswith("{") and content.endswith("}"):
        try:
            command = json.loads(content)

            if isinstance(command, dict) and command.get("action"):
                return command
        except json.JSONDecodeError:
            pass

    return {
        "action": "chat",
        "text": content,
    }

