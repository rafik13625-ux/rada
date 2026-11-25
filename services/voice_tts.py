import threading
from pathlib import Path

VOICE_FILE = Path(__file__).resolve().parent.parent / "data" / "voice_reference.wav"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "tts_output"

_tts = None
_lock = threading.Lock()


def get_tts():
    global _tts

    with _lock:
        if _tts is None:
            from TTS.api import TTS
            import torch

            device = "cuda" if torch.cuda.is_available() else "cpu"
            _tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)

    return _tts


def speak_with_voice(text: str):
    if not VOICE_FILE.exists():
        raise FileNotFoundError("Не найден data/voice_reference.wav")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = OUTPUT_DIR / "rada_answer.wav"

    tts = get_tts()
    tts.tts_to_file(
        text=text,
        speaker_wav=str(VOICE_FILE),
        language="ru",
        file_path=str(output),
    )

    return output
