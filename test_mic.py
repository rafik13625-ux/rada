"""Быстрый тест микрофона и Vosk."""

import array
import json
import queue
from core.ai_service import ask_ollama
import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

MODEL_PATH = r"E:\rada_update\vosk-model-small-ru-0.22"

SetLogLevel(-1)

print("Загружаю модель...")
model = Model(MODEL_PATH)
rec = KaldiRecognizer(model, 16000)
print("Модель готова.")

devices = sd.query_devices()
microphone = None

print("\nДоступные микрофоны:")

for i, device in enumerate(devices):
    if device.get("max_input_channels", 0) > 0:
        print(f"{i}: {device['name']}")

        name = str(device["name"]).lower()

        if microphone is None and ("микрофон" in name or "microphone" in name):
            microphone = i

if microphone is None:
    for i, device in enumerate(devices):
        if device.get("max_input_channels", 0) > 0:
            microphone = i
            break

print(f"\nВыбран микрофон: {microphone}")
print("Говори. Для выхода нажми Ctrl+C.\n")

audio = queue.Queue()


def callback(indata, frames, time_info, status):
    data = bytes(indata)
    audio.put(data)

    samples = array.array("h", data)

    if samples:
        peak = max(abs(min(samples)), abs(max(samples)))
        print(f"Уровень: {min(peak / 12000, 1.0):.2f}")


try:
    with sd.RawInputStream(
        samplerate=16000,
        blocksize=4000,
        dtype="int16",
        channels=1,
        device=microphone,
        callback=callback,
    ):
        while True:
            data = audio.get()

            if rec.AcceptWaveform(data):
                text = json.loads(rec.Result()).get("text", "").strip()

                if text:
                    print("РАСПОЗНАНО:", text)

except KeyboardInterrupt:
    print("\nТест завершён.")