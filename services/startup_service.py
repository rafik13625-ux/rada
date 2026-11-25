from __future__ import annotations

import os
import sys
from pathlib import Path

STARTUP_FOLDER = Path(
    os.environ.get("APPDATA", "")
) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"

SHORTCUT_PATH = STARTUP_FOLDER / "Rada.lnk"


def _get_target_and_args() -> tuple[str, str]:
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable).resolve()), ""

    project_root = Path(__file__).resolve().parent.parent
    python = Path(sys.executable).resolve()
    main_script = project_root / "main.py"

    return str(python), f'"{main_script}"'


def is_autostart_enabled() -> bool:
    return SHORTCUT_PATH.exists()


def enable_autostart() -> bool:
    try:
        STARTUP_FOLDER.mkdir(parents=True, exist_ok=True)

        if SHORTCUT_PATH.exists():
            return True

        import pythoncom
        from win32com.client import Dispatch

        target, arguments = _get_target_and_args()

        pythoncom.CoInitialize()
        shell = Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(str(SHORTCUT_PATH))
        shortcut.Targetpath = target
        shortcut.Arguments = arguments
        shortcut.WorkingDirectory = str(Path(__file__).resolve().parent.parent)
        shortcut.Description = "РАДА — голосовой ассистент"
        shortcut.save()

        return SHORTCUT_PATH.exists()

    except Exception as error:
        print(f"Не удалось создать ярлык автозапуска: {error}")
        return False


def disable_autostart() -> bool:
    try:
        if SHORTCUT_PATH.exists():
            SHORTCUT_PATH.unlink()
        return True

    except Exception as error:
        print(f"Не удалось удалить ярлык автозапуска: {error}")
        return False
