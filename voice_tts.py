import os
import threading
from pathlib import Path

os.environ.setdefault("COQUI_TOS_AGREED", "1")

VOICE_FILE = Path(__file__).resolve().parent.parent / "data" / "voice_reference.wav"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "tts_output"

_tts = None
_latents = None
_latents_mtime = None
_lock = threading.Lock()


def _patch_audio_loading():
    import soundfile as sf
    import torch
    import torchaudio
    from TTS.tts.models import xtts

    def load_audio(audiopath, sampling_rate):
        data, sr = sf.read(str(audiopath), dtype="float32", always_2d=True)
        audio = torch.from_numpy(data.T.copy())
        if audio.size(0) > 1:
            audio = audio.mean(0, keepdim=True)
        if sr != sampling_rate:
            audio = torchaudio.functional.resample(audio, sr, sampling_rate)
        return audio.clamp_(-1, 1)

    xtts.load_audio = load_audio


def get_tts():
    global _tts

    with _lock:
        if _tts is None:
            from TTS.api import TTS
            import torch

            _patch_audio_loading()
            device = "cuda" if torch.cuda.is_available() else "cpu"
            _tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)

    return _tts


def _get_latents(model):
    global _latents, _latents_mtime

    mtime = VOICE_FILE.stat().st_mtime
    with _lock:
        if _latents is None or _latents_mtime != mtime:
            _latents = model.get_conditioning_latents(audio_path=[str(VOICE_FILE)])
            _latents_mtime = mtime
        return _latents


def warmup():
    """Загружает модель и считает образец заранее, в фоне."""

    def work():
        try:
            tts = get_tts()
            if VOICE_FILE.exists():
                _get_latents(tts.synthesizer.tts_model)
        except Exception as exc:
            print(f"[voice] прогрев не удался: {exc}")

    threading.Thread(target=work, daemon=True).start()


def speak_with_voice(text: str):
    import soundfile as sf

    if not VOICE_FILE.exists():
        raise FileNotFoundError("Не найден data/voice_reference.wav")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = OUTPUT_DIR / "rada_answer.wav"

    model = get_tts().synthesizer.tts_model
    gpt_cond_latent, speaker_embedding = _get_latents(model)
    result = model.inference(text, "ru", gpt_cond_latent, speaker_embedding)
    sf.write(str(output), result["wav"], 24000)

    return output
