import shutil, pathlib

path = "Rada.spec"
p = pathlib.Path(path)
raw = p.read_bytes().decode("utf-8-sig")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
bak = pathlib.Path(path + ".bak_opt")
if not bak.exists():
    shutil.copy2(path, bak)

DATA_BLOCK = '''# Данные: без личных файлов пользователя.
SKIP_DATA = {
    "chat_history.json", "chat_history.tmp",
    "memory.json", "memory.tmp", "voice_reference.wav",
}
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

if qwen_file.is_file():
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
'''

HIDDEN_BLOCK = '''def has_module(name):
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

# Убираем полностью совпадающие записи.'''

EXCLUDES = '''excludes.append("vosk")

# Тяжёлые пакеты расширенной озвучки (XTTS) не входят в сборку.
excludes += [
    "torch", "torchaudio", "TTS", "transformers", "librosa", "numba",
    "llvmlite", "sklearn", "matplotlib", "scipy", "tkinter",
]'''

steps = [
    ("цикл папок", 'for folder in ("data", "assets", "models"):', 'for folder in ("assets",):'),
    ("данные и модели", 'config = ROOT / "config.json"\n', DATA_BLOCK),
    ("скрытые импорты", "# Убираем полностью совпадающие записи.", HIDDEN_BLOCK),
    ("исключения", 'excludes.append("vosk")', EXCLUDES),
]
for name, old, new in steps:
    n = text.count(old)
    if n == 1:
        text = text.replace(old, new)
    print(f"{name}: {'OK' if n == 1 else 'НЕ ПРИМЕНЕНО (найдено ' + str(n) + ')'}")

if crlf:
    text = text.replace("\n", "\r\n")
p.write_bytes(text.encode("utf-8"))
