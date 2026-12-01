r"""selftest.py - проверка РАДЫ. Запуск из корня проекта (E:\rada_update):

    python selftest.py                       быстрые проверки (файлы, настройки, импорты, микрофон)
    python selftest.py --all                 + Whisper, локальный ИИ, параллельные запросы, озвучка
    python selftest.py --whisper --ai        только выбранные медленные проверки
    python selftest.py --speak               ещё и произнести тестовую фразу
    python selftest.py --build dist_small\Rada   проверить собранную папку

Результат печатается в консоль и сохраняется в selftest_report.txt.
Код выхода 1, если есть хотя бы одна проверка FAIL.
"""
import argparse
import importlib.util
import json
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
RESULTS = []
MARKS = {"PASS": "[ OK ]", "WARN": "[WARN]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}


def run(name, fn, *args):
    started = time.time()
    try:
        outcome = fn(*args)
        status, detail = outcome if outcome else ("PASS", "")
    except Exception as exc:
        status, detail = "FAIL", f"{type(exc).__name__}: {exc}"
    elapsed = time.time() - started
    if elapsed >= 0.5:
        detail = f"{detail} ({elapsed:.1f} c)".strip()
    RESULTS.append((status, name, detail))
    print(f"{MARKS[status]} {name}" + (f" - {detail}" if detail else ""), flush=True)


def has(module):
    try:
        return importlib.util.find_spec(module) is not None
    except Exception:
        return False


def mb(path):
    return sum(f.stat().st_size for f in Path(path).rglob("*") if f.is_file()) / 1048576


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


# ---------- быстрые проверки ----------

def check_python():
    ok = sys.version_info >= (3, 9)
    return ("PASS" if ok else "FAIL", sys.version.split()[0])


def check_settings():
    path = ROOT / "data" / "settings.json"
    if not path.exists():
        return "WARN", "data/settings.json не найден (создастся при запуске)"
    data = read_json(path)
    if not isinstance(data, dict):
        return "FAIL", "settings.json должен быть объектом"
    model = data.get("whisper_model", "не задана")
    if model in ("large-v3", "large-v3-turbo"):
        return "WARN", f"whisper_model={model}: тяжёлая модель, для слабых ПК лучше base/small"
    return "PASS", f"whisper_model={model}, microphone_device={data.get('microphone_device')}"


def check_bindings():
    path = ROOT / "data" / "bindings.json"
    if not path.exists():
        return "WARN", "bindings.json не найден"
    rows = read_json(path).get("bindings")
    if not isinstance(rows, list):
        return "FAIL", "поле bindings должно быть списком"
    seen = set()
    for i, row in enumerate(rows, 1):
        phrase = str(row.get("phrase", "")).strip().lower()
        if not phrase or not str(row.get("target", "")).strip():
            return "FAIL", f"команда {i}: пустая фраза или цель"
        if row.get("type") not in ("app", "url", "file", "folder"):
            return "FAIL", f"команда {i}: неизвестный тип {row.get('type')!r}"
        if row["type"] == "url" and not str(row["target"]).startswith(("http://", "https://")):
            return "FAIL", f"команда {i}: ссылка должна начинаться с http(s)://"
        if phrase in seen:
            return "FAIL", f"повтор фразы: {phrase}"
        seen.add(phrase)
    return "PASS", f"команд: {len(rows)}"


def check_scenarios():
    path = ROOT / "data" / "scenarios.json"
    if not path.exists():
        return "SKIP", "scenarios.json не найден"
    rows = read_json(path).get("scenarios")
    if not isinstance(rows, list):
        return "FAIL", "поле scenarios должно быть списком"
    return "PASS", f"сценариев: {len(rows)}"


def check_memory():
    path = ROOT / "data" / "memory.json"
    if not path.exists():
        return "SKIP", "memory.json не найден"
    data = read_json(path)
    if not isinstance(data, list):
        return "FAIL", "memory.json должен быть списком"
    return "PASS", f"фактов в памяти: {len(data)}"


def check_models():
    qwen = ROOT / "models" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
    if not qwen.exists():
        return "FAIL", f"нет файла {qwen.name}"
    size = qwen.stat().st_size / 1048576
    if size < 500:
        return "FAIL", f"{qwen.name}: подозрительно мал ({size:.0f} МБ), возможно загрузка оборвалась"
    return "PASS", f"{qwen.name}: {size:.0f} МБ"


def check_whisper_files():
    snaps = ROOT / "models" / "whisper" / "models--Systran--faster-whisper-base" / "snapshots"
    found = [p for p in snaps.iterdir() if p.is_dir()] if snaps.is_dir() else []
    if not found or not (found[0] / "model.bin").exists():
        return "WARN", "встроенная модель base не найдена (будет скачана при первом запуске)"
    return "PASS", f"base: {(found[0] / 'model.bin').stat().st_size / 1048576:.0f} МБ"


def check_required_imports():
    missing = [m for m in ("numpy", "sounddevice", "soundfile", "faster_whisper", "llama_cpp") if not has(m)]
    qt = next((q for q in ("PyQt6", "PyQt5", "PySide6") if has(q)), None)
    if qt is None:
        missing.append("PyQt6/PyQt5/PySide6")
    if missing:
        return "FAIL", "не установлено: " + ", ".join(missing)
    return "PASS", f"Qt: {qt}"


def check_optional_imports():
    parts = []
    for module, label in (("pyttsx3", "pyttsx3 (запасная озвучка)"), ("TTS", "TTS/XTTS"), ("torch", "torch")):
        parts.append(f"{label}: {'есть' if has(module) else 'нет'}")
    if not has("pyttsx3"):
        return "WARN", "; ".join(parts)
    return "PASS", "; ".join(parts)


def check_microphone():
    import numpy as np
    import sounddevice as sd

    default_input = sd.default.device[0]
    inputs = [i for i, d in enumerate(sd.query_devices()) if d.get("max_input_channels", 0) > 0]
    if not inputs:
        return "FAIL", "нет устройств ввода: проверьте микрофон и разрешения Windows"
    device = default_input if default_input is not None and default_input >= 0 else inputs[0]
    note = "" if device == default_input else " (по умолчанию -1, взят первый вход)"
    with sd.InputStream(samplerate=16000, channels=1, dtype="float32", device=device) as stream:
        data, _ = stream.read(8000)
    rms = float(np.sqrt(np.mean(data ** 2)))
    name = sd.query_devices(device)["name"]
    status = "PASS" if rms > 0 else "WARN"
    return status, f"{name}, уровень {rms:.4f}{note}"


def check_write_access():
    folder = ROOT / "data"
    folder.mkdir(exist_ok=True)
    tmp, target = folder / ".selftest.tmp", folder / ".selftest.json"
    tmp.write_text("x", encoding="utf-8")
    tmp.replace(target)
    target.unlink()
    return "PASS", "запись и замена файлов в data/ работают"


# ---------- медленные проверки ----------

def check_whisper():
    import numpy as np
    from faster_whisper import WhisperModel

    name = "base"
    try:
        name = read_json(ROOT / "data" / "settings.json").get("whisper_model", "base")
    except Exception:
        pass
    snaps = ROOT / "models" / "whisper" / f"models--Systran--faster-whisper-{name}" / "snapshots"
    found = [p for p in snaps.iterdir() if p.is_dir()] if snaps.is_dir() else []
    source = str(found[0]) if found else name
    download = Path(os.environ.get("APPDATA", ".")) / "Rada" / "models" / "whisper"
    model = WhisperModel(source, device="cpu", compute_type="int8", download_root=str(download))
    segments, _ = model.transcribe(np.zeros(32000, dtype="float32"), language="ru", beam_size=1)
    list(segments)
    return "PASS", f"модель {name} загружена, распознавание работает"


def check_ai():
    from core import local_ai

    started = time.time()
    answer = local_ai.ask_local_ai("Привет! Ответь одним коротким предложением.")
    text = str(answer.get("text") or answer)
    if not text.strip():
        return "FAIL", "пустой ответ модели"
    return "PASS", f"ответ за {time.time() - started:.1f} c: {text[:60]!r}"


def check_ai_parallel():
    from core import local_ai

    errors, results = [], []

    def worker(prompt):
        try:
            results.append(local_ai.ask_local_ai(prompt))
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=worker, args=(p,)) for p in ("Скажи 'раз'.", "Скажи 'два'.", "Скажи 'три'.")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=300)
    if errors:
        return "FAIL", "; ".join(errors)
    if len(results) != 3:
        return "FAIL", f"ответов {len(results)} из 3 (возможно зависание)"
    return "PASS", "3 одновременных запроса обработаны без падения"


def check_tts(speak):
    import pyttsx3

    engine = pyttsx3.init()
    voices = engine.getProperty("voices")
    russian = [v.name for v in voices if "ru" in (v.id + v.name).lower() or "irina" in v.name.lower()]
    if speak:
        engine.say("Проверка озвучки РАДЫ")
        engine.runAndWait()
    if not russian:
        return "WARN", f"голосов: {len(voices)}, русского нет"
    return "PASS", f"русский голос: {russian[0]}"


def check_xtts():
    ref = ROOT / "data" / "voice_reference.wav"
    if not (has("TTS") and has("torch")):
        return "SKIP", "XTTS не установлен (используется голос Windows)"
    if not ref.exists():
        return "WARN", "нет data/voice_reference.wav, XTTS не сработает"
    size = ref.stat().st_size
    if size < 10240:
        return "FAIL", f"voice_reference.wav пустой или повреждён ({size} байт): запишите образец заново"
    try:
        import soundfile as sf
        seconds = sf.info(str(ref)).duration
    except Exception as exc:
        return "FAIL", f"образец не читается: {exc}"
    if seconds < 6:
        return "WARN", f"образец {seconds:.1f} c, рекомендуется 6-30 c"
    return "PASS", f"образец голоса: {seconds:.1f} c, {size / 1024:.0f} КБ"


# ---------- проверка сборки ----------

def check_build(path):
    build = Path(path)
    if not build.is_dir():
        return "FAIL", f"папка не найдена: {build}"
    problems, notes = [], []
    if not (build / "Rada.exe").exists():
        problems.append("нет Rada.exe")
    total = mb(build)
    notes.append(f"размер {total:.0f} МБ")
    ggufs = list(build.rglob("*.gguf"))
    if len(ggufs) != 1:
        problems.append(f"gguf-файлов: {len(ggufs)} (ожидался 1)")
    heavy = [d.name for d in build.iterdir() if d.is_dir() and d.name in ("torch", "TTS", "transformers", "scipy", "librosa")]
    if heavy:
        problems.append("тяжёлые пакеты: " + ", ".join(heavy))
    private = [n for n in ("chat_history.json", "memory.json", "voice_reference.wav", ".env") if list(build.rglob(n))]
    if private:
        problems.append("личные файлы в сборке: " + ", ".join(private))
    personal = [n for n in ("journal.json", "apps_index.json", "app_aliases.json", "settings.json") if list(build.rglob(n))]
    if personal:
        notes.append("проверьте перед раздачей: " + ", ".join(personal))
    if problems:
        return "FAIL", "; ".join(problems + notes)
    if total > 2500:
        return "WARN", "; ".join(notes) + " (больше 2,5 ГБ)"
    return "PASS", "; ".join(notes)


def main():
    parser = argparse.ArgumentParser(description="Проверка РАДЫ")
    parser.add_argument("--all", action="store_true", help="все проверки, включая медленные")
    parser.add_argument("--whisper", action="store_true")
    parser.add_argument("--ai", action="store_true")
    parser.add_argument("--tts", action="store_true")
    parser.add_argument("--speak", action="store_true", help="произнести тестовую фразу")
    parser.add_argument("--no-mic", action="store_true", help="не проверять микрофон")
    parser.add_argument("--build", metavar="ПАПКА", help="проверить собранную папку")
    args = parser.parse_args()

    print(f"РАДА selftest, проект: {ROOT}\n")
    if args.build:
        run("Сборка " + args.build, check_build, args.build)
    else:
        run("Python", check_python)
        run("Настройки", check_settings)
        run("Команды (bindings.json)", check_bindings)
        run("Сценарии", check_scenarios)
        run("Память", check_memory)
        run("Модель Qwen", check_models)
        run("Whisper (файлы)", check_whisper_files)
        run("Обязательные библиотеки", check_required_imports)
        run("Необязательные библиотеки", check_optional_imports)
        run("Запись в data/", check_write_access)
        if args.no_mic:
            RESULTS.append(("SKIP", "Микрофон", "--no-mic"))
        else:
            run("Микрофон", check_microphone)
        run("XTTS (образец голоса)", check_xtts)
        if args.all or args.whisper:
            run("Whisper: загрузка и распознавание", check_whisper)
        if args.all or args.ai:
            run("Локальный ИИ: ответ", check_ai)
            print("   (параллельный тест: если процесс упадёт с GGML_ASSERT, блокировка не работает)", flush=True)
            run("Локальный ИИ: параллельные запросы", check_ai_parallel)
        if args.all or args.tts or args.speak:
            run("Озвучка Windows (pyttsx3)", check_tts, args.speak)

    counts = {k: sum(1 for r in RESULTS if r[0] == k) for k in MARKS}
    summary = "Итог: " + ", ".join(f"{k} {v}" for k, v in counts.items())
    print("\n" + summary)
    lines = [f"{MARKS[s]} {n}" + (f" - {d}" if d else "") for s, n, d in RESULTS]
    report = ROOT / "selftest_report.txt"
    report.write_text(time.strftime("%Y-%m-%d %H:%M:%S") + "\n" + "\n".join(lines) + "\n" + summary + "\n", encoding="utf-8")
    print(f"Отчёт: {report}")
    sys.exit(1 if counts["FAIL"] else 0)


if __name__ == "__main__":
    main()
