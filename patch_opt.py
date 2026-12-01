import re, shutil, pathlib

def read(p):
    raw = pathlib.Path(p).read_bytes().decode("utf-8-sig")
    return raw.replace("\r\n", "\n"), "\r\n" in raw

def write(p, text, crlf):
    if crlf:
        text = text.replace("\n", "\r\n")
    pathlib.Path(p).write_bytes(text.encode("utf-8"))

def patch(path, steps):
    text, crlf = read(path)
    shutil.copy2(path, path + ".bak_opt")
    for name, old, new, regex in steps:
        if regex:
            text, n = re.subn(old, new, text)
        else:
            n = text.count(old)
            if n == 1:
                text = text.replace(old, new)
            elif n > 1:
                text = text.replace(old, new, 1)
        print(f"{path}: {name}: {'OK' if n else 'НЕ НАЙДЕНО'} ({n})")
    write(path, text, crlf)

HELPER = '''_XTTS = {}


def _log(msg):
    try:
        import os, time
        folder = os.path.join(os.environ.get("APPDATA", "."), "Rada")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "rada.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\\n")
    except Exception:
        pass


class Assistant:'''

OLD_TRY = '''            try:
                from services.voice_tts import speak_with_voice
                import sounddevice as sd
                import soundfile as sf

                wav_path = speak_with_voice(text)
                audio, rate = sf.read(wav_path, dtype="float32")
                sd.play(audio, rate)
                sd.wait()
                continue
            except Exception as e:
                print(f"[voice] XTTS недоступен, включаю pyttsx3: {e}")
'''

NEW_TRY = '''            try:
                if _XTTS.get("missing"):
                    raise LookupError("XTTS отключён")
                from services.voice_tts import speak_with_voice
                import sounddevice as sd
                import soundfile as sf

                wav_path = speak_with_voice(text)
                audio, rate = sf.read(wav_path, dtype="float32")
                sd.play(audio, rate)
                sd.wait()
                continue
            except LookupError:
                pass
            except ImportError as e:
                _XTTS["missing"] = True
                _log(f"XTTS не установлен, дальше только pyttsx3: {e}")
            except Exception as e:
                _log(f"XTTS ошибка, включаю pyttsx3: {e}")
                print(f"[voice] XTTS недоступен, включаю pyttsx3: {e}")
'''

patch("core/assistant.py", [
    ("блок озвучки", OLD_TRY, NEW_TRY, False),
    ("вспомогательные функции", "class Assistant:", HELPER, False),
])

LISTENER_HELPER = '''APPDATA_MODELS = Path(os.environ.get("APPDATA", ".")) / "Rada" / "models" / "whisper"


def whisper_source(name):
    snaps = ROOT / "models" / "whisper" / f"models--Systran--faster-whisper-{name}" / "snapshots"
    if snaps.is_dir():
        found = [p for p in snaps.iterdir() if p.is_dir()]
        if found:
            return str(found[0])
    return name


class VoiceListener'''

patch("voice/listener.py", [
    ("модель по умолчанию", 'model_path: str = "large-v3"', 'model_path: str = "base"', False),
    ("источник модели", 'self.model_path, device="cpu"', 'whisper_source(self.model_path), device="cpu"', False),
    ("папка загрузки", 'download_root=str(ROOT / "models" / "whisper")', 'download_root=str(APPDATA_MODELS)', False),
    ("помощники", "class VoiceListener", LISTENER_HELPER, False),
])

for f in ("core/assistant.py", "ui/main_window.py", "voice/listener.py"):
    if pathlib.Path(f).exists():
        patch(f, [("whisper_model по умолчанию",
                   r'(["\']whisper_model["\']\s*,\s*)["\']large-v3["\']', r'\1"base"', True)])
