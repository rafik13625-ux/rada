import json
import os
import requests

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "config.json")

def load_ai_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config = json.load(f)
    return config.get("ai", {})

def ask_ai(question: str) -> str:
    ai = load_ai_config()
    api_key = ai.get("api_key")
    base_url = ai.get("base_url", "https://api.openai.com/v1")
    model = ai.get("model", "gpt-4o-mini")

    if not api_key:
        return "ИИ не настроен. Добавь api_key в config.json."

    response = requests.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "Ты РАДА — краткий голосовой помощник на русском языке."
                },
                {
                    "role": "user",
                    "content": question,
                },
            ],
            "max_tokens": 300,
            "temperature": 0.7,
        },
        timeout=30,
    )

    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"].strip()