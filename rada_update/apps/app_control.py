import subprocess

APP_ALIASES = {
    "калькулятор": "CalculatorApp.exe",
    "блокнот": "notepad.exe",
    "браузер": "msedge.exe",
    "гугл": "chrome.exe",
    "хром": "chrome.exe",
    "эдж": "msedge.exe",
    "проводник": "explorer.exe",
    "диспетчер задач": "Taskmgr.exe",
    "телеграм": "Telegram.exe",
    "дискорд": "Discord.exe",
    "спотифай": "Spotify.exe",
    "ворд": "WINWORD.EXE",
    "эксель": "EXCEL.EXE",
    "пауэрпоинт": "POWERPNT.EXE",
}

def close_app(app_name: str) -> str:
    app_name = app_name.strip().lower()
    process = APP_ALIASES.get(app_name)

    if not process:
        return f"Не знаю, как закрыть {app_name}."

    result = subprocess.run(
        ["taskkill", "/IM", process, "/F"],
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )

    if result.returncode == 0:
        return f"Закрыла {app_name}."
    return f"Не смогла закрыть {app_name}. Возможно, оно не запущено."