import json
from pathlib import Path
from urllib.request import urlopen

VERSION_FILE = Path(__file__).resolve().parent.parent / "version.json"


def get_current_version():
    try:
        data = json.loads(VERSION_FILE.read_text(encoding="utf-8-sig"))
        return str(data.get("version", "0.0.0"))
    except Exception:
        return "0.0.0"


def version_tuple(version):
    try:
        return tuple(int(part) for part in str(version).split("."))
    except Exception:
        return (0, 0, 0)


def check_updates():
    current = get_current_version()

    try:
        data = json.loads(VERSION_FILE.read_text(encoding="utf-8-sig"))
        url = str(data.get("update_url", "")).strip()

        if not url:
            return {
                "has_update": False,
                "current_version": current,
                "latest_version": current,
                "message": "Не задан адрес проверки обновлений.",
            }

        with urlopen(url, timeout=5) as response:
            remote = json.loads(response.read().decode("utf-8-sig"))

        latest = str(remote.get("version", current))
        notes = str(remote.get("notes", ""))

        if version_tuple(latest) > version_tuple(current):
            message = f"Доступна новая версия РАДЫ: {latest}."
            if notes:
                message += f"\n\n{notes}"
            return {
                "has_update": True,
                "current_version": current,
                "latest_version": latest,
                "message": message,
            }

        return {
            "has_update": False,
            "current_version": current,
            "latest_version": latest,
            "message": "У вас последняя версия РАДЫ.",
        }

    except Exception as error:
        return {
            "has_update": False,
            "current_version": current,
            "latest_version": current,
            "message": f"Не удалось проверить обновления.\n\n{error}",
        }

