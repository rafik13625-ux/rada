import soundfile as sf
import torch
import torchaudio
from TTS.api import TTS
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

tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
tts.tts_to_file(
    text="Привет! Это проверка моего голоса.",
    speaker_wav="data/voice_reference.wav",
    language="ru",
    file_path="xtts_test.wav",
)
print("DONE")
