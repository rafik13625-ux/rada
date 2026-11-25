from __future__ import annotations

import psutil
import pygetwindow as gw


def normalize(text: str) -> str:
    return " ".join(text.lower().split())


def find_app(query: str):
    query = normalize(query)

    # 1. Ищем по имени процесса: opera -> opera.exe
    for process in psutil.process_iter(["pid", "name"]):
        name = process.info.get("name") or ""

        if not name:
            continue

        clean_name = name.lower().replace(".exe", "")

        if query == clean_name or query in clean_name:
            return {
                "pid": process.info["pid"],
                "process": name,
                "title": None,
            }

    # 2. Ищем по заголовку окна
    for window in gw.getAllWindows():
        title = window.title or ""

        if query in normalize(title):
            return {
                "pid": None,
                "process": None,
                "title": title,
                "window": window,
            }

    return None


def close_app(query: str) -> str:
    app = find_app(query)

    if not app:
        return f"Не нашла приложение {query}"

    if app.get("pid"):
        process = psutil.Process(app["pid"])

        for child in process.children(recursive=True):
            child.terminate()

        process.terminate()
        return f"Закрываю {query}"

    window = app.get("window")

    if window:
        window.close()
        return f"Закрываю окно {app['title']}"

    return f"Не смогла закрыть {query}"