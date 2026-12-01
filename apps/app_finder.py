"""
apps/app_finder.py — автоматический поиск, запуск, закрытие и сворачивание
приложений для РАДЫ.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

try:
    from rapidfuzz import fuzz as _rf_fuzz
except Exception:
    _rf_fuzz = None

IS_WINDOWS = sys.platform.startswith("win")
CREATE_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
INDEX_FILE = DATA_DIR / "apps_index.json"
ALIASES_FILE = DATA_DIR / "app_aliases.json"

RESCAN_EVERY_SEC = 24 * 60 * 60

JUNK_WORDS = (
    "uninstall", "unins", "удал", "readme", "read me", "help", "справк",
    "документац", "documentation", "license", "лиценз", "release notes",
    "website", "веб-сайт", "сайт", "support", "manual", "руководство",
    "changelog", "what's new", "что нового", "repair", "восстанов",
)

STEAM_JUNK = (
    "steamworks", "redistributable", "proton", "steam linux runtime", "steamvr"
)

CLOSE_WINDOW_VERBS = (
    "закрой", "закрыть", "закройте", "close",
)

TERMINATE_VERBS = (
    "заверши", "завершить", "завершите", "убей", "убить",
    "принудительно закрой", "kill",
)

MINIMIZE_VERBS = (
    "сверни", "свернуть", "сверните", "минимизируй", "минимизировать",
    "minimize",
)

LAUNCH_VERBS = (
    "открой", "открыть", "откройте", "запусти", "запустить", "запустите",
    "включи", "включить", "стартуй", "start", "open", "run",
)

FILLER_WORDS = (
    "приложение", "программу", "программа", "игру", "игра",
    "мне", "пожалуйста", "please", "ка",
)

NUMBERS = {
    "ноль": "0", "один": "1", "одна": "1", "два": "2", "две": "2", "три": "3",
    "четыре": "4", "пять": "5", "шесть": "6", "семь": "7", "восемь": "8",
    "девять": "9", "десять": "10", "одиннадцать": "11", "двенадцать": "12",
}

RU2LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "i", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "",
    "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def normalize(text: str) -> str:
    s = text.lower().replace("ё", "е")
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)
    s = " ".join(NUMBERS.get(w, w) for w in s.split())
    s = "".join(RU2LAT.get(ch, ch) for ch in s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)

    for a, b in (
        ("ph", "f"), ("ck", "k"), ("ee", "i"), ("ea", "i"),
        ("oo", "u"), ("ou", "au"), ("w", "v"), ("x", "ks"),
        ("q", "k"), ("c", "k"), ("y", "i"), ("j", "dzh"),
        ("kh", "h"), ("ch", "h"), ("sh", "s"), ("zh", "z"),
        ("dzh", "dz"), ("ts", "s"), ("yu", "iu"), ("ya", "ia"),
    ):
        s = s.replace(a, b)

    s = re.sub(r"(.)\1+", r"\1", s)
    return " ".join(s.split())


def _ratio(a: str, b: str) -> float:
    if _rf_fuzz is not None:
        return _rf_fuzz.ratio(a, b) / 100.0
    return SequenceMatcher(None, a, b).ratio()


def similarity(query: str, target: str) -> float:
    if not query or not target:
        return 0.0

    if query == target:
        return 1.0

    best = _ratio(query, target)
    q_words = query.split()
    t_words = target.split()
    n = len(q_words)

    for i in range(len(t_words) - n + 1):
        chunk = " ".join(t_words[i:i + n])
        r = _ratio(query, chunk)

        if i == 0:
            r += 0.03

        best = max(best, r * 0.97)

    if len(query) >= 4 and target.startswith(query):
        best = max(best, 0.9)

    return min(best, 1.0)


@dataclass
class AppEntry:
    name: str
    kind: str
    target: str
    source: str = ""
    norm: str = field(default="", repr=False)

    def __post_init__(self):
        if not self.norm:
            self.norm = normalize(self.name)


def _is_junk(name: str) -> bool:
    low = name.lower()
    return any(word in low for word in JUNK_WORDS)


def scan_start_apps() -> list[AppEntry]:
    if not IS_WINDOWS:
        return []

    ps = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
    )

    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
            capture_output=True,
            timeout=120,
            creationflags=CREATE_NO_WINDOW,
        ).stdout.decode("utf-8", errors="ignore").strip()

        data = json.loads(out) if out else []
    except Exception as e:
        print(f"[apps] Get-StartApps не сработал: {e}")
        return []

    if isinstance(data, dict):
        data = [data]

    apps = []

    for item in data:
        name = (item.get("Name") or "").strip()
        app_id = item.get("AppID") or ""

        if name and app_id and not _is_junk(name):
            apps.append(AppEntry(name, "startapps", app_id, "Пуск"))

    return apps


def _shortcut_dirs() -> list[tuple[Path, str]]:
    env = os.environ.get
    dirs = []

    for var, sub, label in (
        ("APPDATA", r"Microsoft\Windows\Start Menu\Programs", "Пуск"),
        ("PROGRAMDATA", r"Microsoft\Windows\Start Menu\Programs", "Пуск"),
        ("USERPROFILE", "Desktop", "Рабочий стол"),
        ("USERPROFILE", "OneDrive\\Desktop", "Рабочий стол"),
        ("USERPROFILE", "OneDrive\\Рабочий стол", "Рабочий стол"),
        ("PUBLIC", "Desktop", "Рабочий стол"),
    ):
        if env(var):
            path = Path(env(var)) / sub

            if path.is_dir():
                dirs.append((path, label))

    return dirs


def scan_shortcuts() -> list[AppEntry]:
    apps = []

    for folder, label in _shortcut_dirs():
        try:
            for file in folder.rglob("*"):
                if file.suffix.lower() in (".lnk", ".url") and not _is_junk(file.stem):
                    apps.append(AppEntry(file.stem, "lnk", str(file), label))
        except Exception as e:
            print(f"[apps] Не удалось прочитать {folder}: {e}")

    return apps


def _steam_root() -> Path | None:
    if not IS_WINDOWS:
        return None

    try:
        import winreg

        for hive, key in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
        ):
            try:
                with winreg.OpenKey(hive, key) as reg_key:
                    for value in ("SteamPath", "InstallPath"):
                        try:
                            path = Path(winreg.QueryValueEx(reg_key, value)[0])

                            if path.is_dir():
                                return path
                        except OSError:
                            pass
            except OSError:
                pass
    except ImportError:
        pass

    path = Path(r"C:\Program Files (x86)\Steam")
    return path if path.is_dir() else None


def scan_steam() -> list[AppEntry]:
    root = _steam_root()

    if not root:
        return []

    libraries = {root / "steamapps"}
    vdf = root / "steamapps" / "libraryfolders.vdf"

    if vdf.exists():
        text = vdf.read_text(encoding="utf-8", errors="ignore")

        for raw in re.findall(r'"path"\s+"([^"]+)"', text):
            libraries.add(Path(raw.replace("\\\\", "\\")) / "steamapps")

    apps = []

    for library in libraries:
        if not library.is_dir():
            continue

        for acf in library.glob("appmanifest_*.acf"):
            text = acf.read_text(encoding="utf-8", errors="ignore")
            appid = re.search(r'"appid"\s+"(\d+)"', text)
            name = re.search(r'"name"\s+"([^"]+)"', text)

            if appid and name:
                app_name = name.group(1)

                if not any(junk in app_name.lower() for junk in STEAM_JUNK):
                    apps.append(AppEntry(app_name, "steam", appid.group(1), "Steam"))

    return apps


def scan_all() -> list[AppEntry]:
    found: dict[str, AppEntry] = {}

    for group in (scan_steam(), scan_start_apps(), scan_shortcuts()):
        for app in group:
            if app.norm and app.norm not in found:
                found[app.norm] = app

    return sorted(found.values(), key=lambda app: app.name.lower())


class AppIndex:
    def __init__(self, threshold: float = 0.72):
        self.apps: list[AppEntry] = []
        self.aliases: dict[str, str] = {}
        self.threshold = threshold
        self.scanned_at = 0.0
        self._lock = threading.Lock()

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._load_aliases()

    def load_or_scan(self, force: bool = False) -> int:
        if not force and INDEX_FILE.exists():
            try:
                data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
                self.apps = [AppEntry(**item) for item in data.get("apps", [])]
                self.scanned_at = data.get("scanned_at", 0)

                if self.apps and time.time() - self.scanned_at < RESCAN_EVERY_SEC:
                    return len(self.apps)
            except Exception as e:
                print(f"[apps] Кэш повреждён, сканирую заново: {e}")

        return self.rescan()

    def rescan(self) -> int:
        apps = scan_all()

        if self.apps and len(apps) < len(self.apps) * 0.7:
            print(f"[apps] rescan found {len(apps)} vs {len(self.apps)} cached, keeping old cache")
            return len(self.apps)


        with self._lock:
            self.apps = apps
            self.scanned_at = time.time()

        INDEX_FILE.write_text(
            json.dumps(
                {
                    "scanned_at": self.scanned_at,
                    "apps": [asdict(app) for app in apps],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        return len(apps)

    def _load_aliases(self):
        if ALIASES_FILE.exists():
            try:
                self.aliases = json.loads(ALIASES_FILE.read_text(encoding="utf-8"))
            except Exception:
                self.aliases = {}
        else:
            self.aliases = {
                "хром": "Google Chrome",
                "браузер": "Google Chrome",
                "блокнот": "Блокнот",
                "проводник": "Проводник",
            }
            self._save_aliases()

    def _save_aliases(self):
        ALIASES_FILE.write_text(
            json.dumps(self.aliases, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add_alias(self, phrase: str, app_name: str):
        self.aliases[phrase.lower().strip()] = app_name
        self._save_aliases()

    def remove_alias(self, phrase: str):
        self.aliases.pop(phrase.lower().strip(), None)
        self._save_aliases()

    def find(self, spoken: str, limit: int = 5) -> list[tuple[AppEntry, float]]:
        spoken = spoken.lower().strip()

        with self._lock:
            apps = list(self.apps)

        if spoken in self.aliases:
            wanted = normalize(self.aliases[spoken])

            for app in apps:
                if app.norm == wanted:
                    return [(app, 1.0)]

            spoken = self.aliases[spoken]

        query = normalize(spoken)
        scored = [(app, similarity(query, app.norm)) for app in apps]
        scored.sort(key=lambda item: (-round(item[1], 2), len(item[0].name)))

        return scored[:limit]

    def best_match(self, spoken: str) -> AppEntry | None:
        results = self.find(spoken, limit=1)

        if results and results[0][1] >= self.threshold:
            return results[0][0]

        return None

    @staticmethod
    def launch(app: AppEntry) -> None:
        if not IS_WINDOWS:
            raise RuntimeError("Запуск приложений работает только в Windows")

        if app.kind == "startapps":
            subprocess.Popen(
                ["explorer.exe", f"shell:AppsFolder\\{app.target}"],
                creationflags=CREATE_NO_WINDOW,
            )
        elif app.kind == "steam":
            os.startfile(f"steam://rungameid/{app.target}")
        else:
            os.startfile(app.target)

    @staticmethod
    def close_window(app: AppEntry) -> tuple[bool, str]:
        if not IS_WINDOWS:
            return False, "Закрытие окна работает только в Windows."

        ps = f"""
Add-Type '
using System;
using System.Runtime.InteropServices;
public class Win {{
    [DllImport("user32.dll")]
    public static extern IntPtr SendMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);
}}'
$name = '{app.name.replace("'", "''")}'
$targets = Get-Process | Where-Object {{
    $_.MainWindowHandle -ne 0 -and (
        $_.ProcessName -like "*$name*" -or
        $_.MainWindowTitle -like "*$name*"
    )
}}
if (-not $targets) {{
    Write-Output 'NOT_FOUND'
    exit
}}
foreach ($p in $targets) {{
    [Win]::SendMessage($p.MainWindowHandle, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero)
}}
Write-Output 'CLOSED'
"""

        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                capture_output=True,
                timeout=20,
                creationflags=CREATE_NO_WINDOW,
            )
            output = result.stdout.decode("utf-8", errors="ignore").strip()

            if "CLOSED" in output:
                return True, f"Закрываю окно {app.name}"

            return False, f"Не нашла открытое окно «{app.name}»."
        except Exception as e:
            return False, f"Не получилось закрыть окно {app.name}: {e}"

    @staticmethod
    def terminate(app: AppEntry) -> tuple[bool, str]:
        if not IS_WINDOWS:
            return False, "Завершение работает только в Windows."

        ps = f"""
$ErrorActionPreference = 'SilentlyContinue'
$name = '{app.name.replace("'", "''")}'
$targets = Get-Process | Where-Object {{
    $_.ProcessName -like "*$name*" -or $_.MainWindowTitle -like "*$name*"
}}
if (-not $targets) {{
    Write-Output 'NOT_FOUND'
    exit
}}
$targets | Stop-Process -Force
Write-Output 'TERMINATED'
"""

        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                capture_output=True,
                timeout=20,
                creationflags=CREATE_NO_WINDOW,
            )
            output = result.stdout.decode("utf-8", errors="ignore").strip()

            if "TERMINATED" in output:
                return True, f"Завершаю {app.name}"

            return False, f"Не нашла запущенное приложение «{app.name}»."
        except Exception as e:
            return False, f"Не получилось завершить {app.name}: {e}"

    @staticmethod
    def minimize(app: AppEntry) -> tuple[bool, str]:
        if not IS_WINDOWS:
            return False, "Сворачивание работает только в Windows."

        ps = f"""
Add-Type '
using System;
using System.Runtime.InteropServices;
public class Win {{
    [DllImport("user32.dll")]
    public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
}}'
$name = '{app.name.replace("'", "''")}'
$targets = Get-Process | Where-Object {{
    $_.MainWindowHandle -ne 0 -and (
        $_.ProcessName -like "*$name*" -or
        $_.MainWindowTitle -like "*$name*"
    )
}}
if (-not $targets) {{
    Write-Output 'NOT_FOUND'
    exit
}}
foreach ($p in $targets) {{
    [Win]::ShowWindow($p.MainWindowHandle, 6)
}}
Write-Output 'MINIMIZED'
"""

        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                capture_output=True,
                timeout=20,
                creationflags=CREATE_NO_WINDOW,
            )
            output = result.stdout.decode("utf-8", errors="ignore").strip()

            if "MINIMIZED" in output:
                return True, f"Сворачиваю {app.name}"

            return False, f"Не нашла открытое окно «{app.name}»."
        except Exception as e:
            return False, f"Не получилось свернуть {app.name}: {e}"

    @staticmethod
    def extract_command(text: str) -> tuple[str, str | None]:
        words = re.sub(r"[^\w\s-]", " ", text.lower()).split()

        commands = (
            (MINIMIZE_VERBS, "minimize"),
            (TERMINATE_VERBS, "terminate"),
            (CLOSE_WINDOW_VERBS, "close_window"),
            (LAUNCH_VERBS, "open"),
        )

        for verbs, action in commands:
            for verb in verbs:
                if verb in words:
                    index = words.index(verb)
                    rest = [word for word in words[index + 1:] if word not in FILLER_WORDS]
                    return action, " ".join(rest) or None

        return "", None

    def handle_command(self, text: str) -> tuple[bool, str] | None:
        action, name = self.extract_command(text)

        if not name:
            return None

        app = self.best_match(name)

        if app is None:
            options = [item[0].name for item in self.find(name, 3) if item[1] > 0.5]
            hint = f" Может, {', '.join(options)}?" if options else ""
            return False, f"Не нашла приложение «{name}».{hint}"

        try:
            if action == "minimize":
                return self.minimize(app)

            if action == "close_window":
                return self.close_window(app)

            if action == "terminate":
                return self.terminate(app)

            self.launch(app)
            return True, f"Открываю {app.name}"
        except Exception as e:
            verbs = {
                "minimize": "свернуть",
                "close_window": "закрыть окно",
                "terminate": "завершить",
                "open": "открыть",
            }
            return False, f"Не получилось {verbs[action]} {app.name}: {e}"


if __name__ == "__main__":
    index = AppIndex()
    print("Найдено приложений:", index.load_or_scan(force=True))

    while True:
        query = input("Название (Enter — выход): ").strip()

        if not query:
            break

        for app, score in index.find(query):
            print(f"  {score:.2f}  {app.name}  [{app.source}]")