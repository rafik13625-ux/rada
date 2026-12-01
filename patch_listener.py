import shutil, pathlib

path = "voice/listener.py"
raw = pathlib.Path(path).read_bytes().decode("utf-8-sig")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
shutil.copy2(path, path + ".bak_opt")

HELPER = '''APPDATA_MODELS = Path(os.environ.get("APPDATA", ".")) / "Rada" / "models" / "whisper"


def whisper_source(name):
    snaps = ROOT / "models" / "whisper" / f"models--Systran--faster-whisper-{name}" / "snapshots"
    if snaps.is_dir():
        found = [p for p in snaps.iterdir() if p.is_dir()]
        if found:
            return str(found[0])
    return name


class VoiceListener'''

steps = [
    ("модель по умолчанию", 'model_path: str = "large-v3"', 'model_path: str = "base"'),
    ("источник модели", 'self.model_path, device="cpu"', 'whisper_source(self.model_path), device="cpu"'),
    ("папка загрузки", 'download_root=str(ROOT / "models" / "whisper")', 'download_root=str(APPDATA_MODELS)'),
    ("помощники", "class VoiceListener", HELPER),
]
for name, old, new in steps:
    n = text.count(old)
    if n:
        text = text.replace(old, new, 1)
    print(f"{name}: {'OK' if n else 'НЕ НАЙДЕНО'} ({n})")

if crlf:
    text = text.replace("\n", "\r\n")
pathlib.Path(path).write_bytes(text.encode("utf-8"))
