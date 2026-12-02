# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from importlib.util import find_spec

from PyInstaller.utils.hooks import (
    collect_all,
    copy_metadata,
)

ROOT = Path(SPECPATH)

datas = []
binaries = []

hiddenimports = [
    "sounddevice",
    "apps",
    "core",
    "ui",
    "voice",
]

# Настройки, бинды и ресурсы приложения.
for folder in ("assets",):
    path = ROOT / folder

    if path.is_dir():
        datas.append((str(path), folder))

# Данные: без личных файлов пользователя.
SKIP_DATA = {
    "chat_history.json", "chat_history.tmp",
    "memory.json", "memory.tmp", "voice_reference.wav",
}
import os as _os
BUNDLE_XTTS = _os.environ.get("RADA_BUNDLE_XTTS") == "1"
if BUNDLE_XTTS:
    SKIP_DATA = SKIP_DATA - {"voice_reference.wav"}
data_dir = ROOT / "data"

if data_dir.is_dir():
    for item in data_dir.rglob("*"):
        if (
            item.is_file()
            and item.name not in SKIP_DATA
            and "tts_output" not in item.parts
        ):
            datas.append(
                (
                    str(item),
                    str(Path("data") / item.relative_to(data_dir).parent),
                )
            )

# Модели: только Qwen и Whisper base.
models_dir = ROOT / "models"
qwen_file = models_dir / "qwen2.5-1.5b-instruct-q4_k_m.gguf"

import os

# Qwen по умолчанию не пакуем: модель берётся из %LOCALAPPDATA%/Rada/models.
# Полная сборка: $env:RADA_BUNDLE_QWEN = "1"
if qwen_file.is_file() and os.environ.get("RADA_BUNDLE_QWEN") == "1":
    datas.append((str(qwen_file), "models"))

whisper_base = (
    models_dir / "whisper" / "models--Systran--faster-whisper-base"
)

if whisper_base.is_dir():
    datas.append(
        (
            str(whisper_base),
            "models/whisper/models--Systran--faster-whisper-base",
        )
    )

config = ROOT / "config.json"

if config.is_file():
    datas.append((str(config), "."))

# Whisper и локальный ИИ: подмодули, данные и библиотеки.
packages = (
    "faster_whisper",
    "ctranslate2",
    "onnxruntime",
    "av",
    "tokenizers",
    "huggingface_hub",
    "llama_cpp",
)

for package in packages:
    package_datas, package_binaries, package_imports = collect_all(
        package
    )

    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_imports

# Метаданные установленных пакетов.
distributions = (
    "faster-whisper",
    "ctranslate2",
    "onnxruntime",
    "av",
    "tokenizers",
    "huggingface-hub",
    "llama-cpp-python",
)

for distribution in distributions:
    datas += copy_metadata(distribution)

# Явно сохраняем структуру llama_cpp/lib.
llama_spec = find_spec("llama_cpp")

if llama_spec is None or not llama_spec.origin:
    raise RuntimeError(
        "В текущем окружении не найден llama-cpp-python."
    )

llama_lib = Path(llama_spec.origin).parent / "lib"

if not llama_lib.is_dir():
    raise RuntimeError(
        f"Не найдена папка библиотек llama_cpp: {llama_lib}"
    )

for library in llama_lib.rglob("*"):
    if not library.is_file():
        continue

    destination = (
        Path("llama_cpp")
        / "lib"
        / library.relative_to(llama_lib).parent
    ).as_posix()

    if library.suffix.lower() == ".dll":
        binaries.append((str(library), destination))
    else:
        datas.append((str(library), destination))

# Выбираем один Qt-бэкенд в порядке из ui/qt.py.
qt_packages = ("PyQt6", "PyQt5", "PySide6")

selected_qt = next(
    (
        package
        for package in qt_packages
        if find_spec(package) is not None
    ),
    None,
)

if selected_qt is None:
    raise RuntimeError(
        "Не найден PyQt6, PyQt5 или PySide6."
    )

excludes = [
    package
    for package in qt_packages
    if package != selected_qt
]

# Используется Whisper, старый движок не включаем.
excludes.append("vosk")

# Тяжёлые пакеты расширенной озвучки (XTTS) не входят в сборку.
excludes += [
    "torch", "torchaudio", "TTS", "transformers", "librosa", "numba",
    "llvmlite", "sklearn", "matplotlib", "scipy", "tkinter",
]

if BUNDLE_XTTS:
    for _n in ("torch", "torchaudio", "TTS", "transformers", "librosa",
               "numba", "llvmlite", "sklearn", "matplotlib", "scipy"):
        while _n in excludes:
            excludes.remove(_n)

def has_module(name):
    try:
        return find_spec(name) is not None
    except Exception:
        return False


for name in (
    "pyttsx3", "pyttsx3.drivers", "pyttsx3.drivers.sapi5",
    "comtypes", "comtypes.client", "win32com.client",
    "pythoncom", "pywintypes",
):
    if has_module(name):
        hiddenimports.append(name)

if BUNDLE_XTTS:
    from PyInstaller.utils.hooks import collect_all
    for _pkg in ("TTS", "trainer", "coqpit", "librosa", "transformers",
                 "tokenizers", "torchcodec", "inflect", "num2words",
                 "ko_speech_tools", "jieba", "pypinyin", "hangul_romanize"):
        if has_module(_pkg):
            _d, _b, _h = collect_all(_pkg)
            datas += _d
            binaries += _b
            hiddenimports += _h

# Убираем полностью совпадающие записи.
datas = list(dict.fromkeys(datas))
binaries = list(dict.fromkeys(binaries))
hiddenimports = sorted(set(hiddenimports))

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Rada",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,

    # Пока оставляем консоль для проверки ошибок.
    console=True,

    disable_windowed_traceback=False,

    # Библиотеки и данные рядом с Rada.exe.
    contents_directory=".",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Rada",
)
