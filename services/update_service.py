import json
import socket
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

TIMEOUT = 8


def _version_file():
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "version.json")
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "version.json")
    candidates.append(Path(__file__).resolve().parent.parent / "version.json")
    for path in candidates:
        if path.exists():
            return path
    return candidates[0]


def _read_json_file(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def parse_version(version):
    text = str(version).strip().lstrip("vV")
    parts = text.split(".")
    if not text or not all(part.isdigit() for part in parts):
        raise ValueError(f"Некорректная версия: {version!r}")
    numbers = [int(part) for part in parts]
    while len(numbers) < 3:
        numbers.append(0)
    return tuple(numbers)


def get_current_version():
    try:
        data = _read_json_file(_version_file())
        parse_version(data.get("version", ""))
        return str(data["version"]).strip()
    except Exception:
        return "0.0.0"


def _result(status, current, latest, message, download_url="", has_update=False):
    return {
        "status": status,
        "has_update": has_update,
        "current_version": current,
        "latest_version": latest,
        "download_url": download_url,
        "message": message,
    }


def _fetch_json(url):
    request = Request(
        url,
        headers={
            "User-Agent": "Rada-Updater",
            "Cache-Control": "no-cache",
        },
    )
    with urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8-sig"))


def check_updates():
    current = get_current_version()

    try:
        local = _read_json_file(_version_file())
    except FileNotFoundError:
        return _result("error", current, current, "Не найден файл version.json рядом с программой.")
    except json.JSONDecodeError:
        return _result("error", current, current, "Файл version.json повреждён.")
    except Exception as error:
        return _result("error", current, current, f"Не удалось прочитать version.json: {error}")

    url = str(local.get("update_url", "")).strip()
    if not url:
        return _result("error", current, current, "Не задан адрес проверки обновлений.")

    try:
        current_tuple = parse_version(local.get("version", ""))
    except ValueError:
        return _result("error", current, current, "В version.json указана неправильная версия.")

    try:
        remote = _fetch_json(url)
    except HTTPError as error:
        if error.code == 404:
            message = "Файл update.json не найден на GitHub. Проверь, что репозиторий публичный."
        else:
            message = f"GitHub недоступен (код {error.code}). Попробуй позже."
        return _result("error", current, current, message)
    except (socket.timeout, TimeoutError):
        return _result("error", current, current, "GitHub не ответил вовремя. Попробуй позже.")
    except URLError as error:
        reason = getattr(error, "reason", None)
        if isinstance(reason, socket.timeout):
            message = "GitHub не ответил вовремя. Попробуй позже."
        elif isinstance(reason, socket.gaierror):
            message = "Нет подключения к интернету."
        else:
            message = "GitHub недоступен. Проверь интернет и попробуй позже."
        return _result("error", current, current, message)
    except json.JSONDecodeError:
        return _result("error", current, current, "Файл update.json повреждён.")
    except Exception as error:
        return _result("error", current, current, f"Не удалось проверить обновления: {error}")

    if not isinstance(remote, dict):
        return _result("error", current, current, "Файл update.json повреждён.")

    latest = str(remote.get("version", "")).strip()
    try:
        latest_tuple = parse_version(latest)
    except ValueError:
        return _result("error", current, current, "В update.json указана неправильная версия.")

    notes = str(remote.get("notes", "")).strip()
    download_url = str(remote.get("download_url", "")).strip()

    if latest_tuple > current_tuple:
        message = f"Доступна новая версия РАДЫ: {latest}"
        if notes:
            message += f"\n\n{notes}"
        return _result("update", current, latest, message, download_url, True)

    if latest_tuple == current_tuple:
        return _result("latest", current, latest, "У вас последняя версия РАДЫ.", download_url)

    return _result(
        "newer",
        current,
        latest,
        "Установленная версия новее доступной.",
        download_url,
    )