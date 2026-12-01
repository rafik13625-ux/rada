import time
import numpy as np
import sounddevice as sd
import soundfile as sf

SR, SECONDS = 24000, 12
print("Читай вслух спокойно и чётко любой текст. Старт через 3 секунды...")
time.sleep(3)
print("ЗАПИСЬ...")
audio = sd.rec(int(SR * SECONDS), samplerate=SR, channels=1, dtype="float32")
sd.wait()
audio = audio[:, 0]
peak = float(np.max(np.abs(audio)))
print(f"Пик: {peak:.3f}")
if peak < 0.05:
    print("Слишком тихо: придвинься к микрофону или увеличь усиление в Windows.")
else:
    audio = audio / peak * 0.9
    sf.write("data/voice_reference.wav", audio, SR)
    print("Сохранено: data/voice_reference.wav")
