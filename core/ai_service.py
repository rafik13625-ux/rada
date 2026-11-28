"""
core/ai_service.py — обычное общение и команды через локальную Ollama.
"""

from __future__ import annotations

import json
import re

import requests
from core.local_ai import ask_local_ai, build_system_prompt

from pathlib import Path

SETTINGS_FILE = Path(__file__).resolve().parent.parent / "data" / "settings.json"


def get_max_tokens() -> int:
    try:
        settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return int(settings.get("ai_max_tokens", 180))
    except Exception:
        return 180

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:3b"

SYSTEM_PROMPT = """Ты — РАДА, дружелюбный голосовой ассистент на русском языке.

Общайся с пользователем естественно, коротко и по-человечески.

Если пользователь явно просит открыть приложение, сайт, файл, папку или отправить сообщение, верни строго JSON:

{"action": "open_app", "target": "калькулятор"}
{"action": "open_url", "target": "https://youtube.com"}
{"action": "send_message", "messenger": "телеграм", "contact": "геко", "message": "тест"}

Во всех остальных случаях просто ответь обычным текстом на русском языке.
Не используй JSON, если пользователь просто разговаривает, спрашивает или просит рассказать что-либо.
"""


def ask_ollama(text: str) -> dict:
    try:
        return ask_local_ai(text)
    except Exception as e:
        print(f"[local-ai] Локальный ИИ недоступен: {e}")

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": build_system_prompt(SYSTEM_PROMPT)},
            {"role": "user", "content": text},
        ],
        "stream": False,
        "options": {
            "temperature": 0.3,
            "num_predict": get_max_tokens(),
        },
    }

    response = requests.post(OLLAMA_URL, json=payload, timeout=300)
    response.raise_for_status()

    data = response.json()
    content = data.get("message", {}).get("content", "").strip()

    if not content:
        return {"action": "chat", "text": "Я не получила ответ от ИИ."}

    # Если ИИ вернул команду JSON — используем её.
    if content.startswith("{") and content.endswith("}"):
        try:
            command = json.loads(content)

            if isinstance(command, dict) and command.get("action"):
                if command.get("action") == "chat":
                    return {
                        "action": "chat",
                        "text": command.get("text", "").strip() or content,
                    }

                return command
        except json.JSONDecodeError:
            pass

    # Если внутри ответа спрятан JSON — пробуем извлечь.
    match = re.search(r"\{.*\}", content, re.DOTALL)

    if match:
        try:
            command = json.loads(match.group(0))

            if isinstance(command, dict) and command.get("action"):
                if command.get("action") == "chat":
                    return {
                        "action": "chat",
                        "text": command.get("text", "").strip() or content,
                    }

                return command
        except json.JSONDecodeError:
            pass

    # Обычный ответ ИИ — просто показываем в чате.
    return {"action": "chat", "text": content}








