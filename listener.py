"""Распознавание Whisper large-v3 на CPU. Совместимо с интерфейсом РАДЫ."""
from __future__ import annotations

import json
import queue
import sys
import threading
from collections import deque
from pathlib import Path

from ui.qt import QThread, pyqtSignal

_MODEL = None
_MODEL_LOCK = threading.Lock()


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / relative


class VoiceListener(QThread):
    partial = pyqtSignal(str)
    phrase = pyqtSignal(str)
    level = pyqtSignal(float)
    error = pyqtSignal(str)

    def __init__(self, model_path: str = "large-v3", parent=None):
        super().__init__(parent)
        self.model_path = "large-v3"  # Старый путь Vosk намеренно не используется.
        self._stop_event = threading.Event()
        self._busy = threading.Event()

    def stop(self):
        self._stop_event.set()
        self.requestInterruption()

    def run(self):
        global _MODEL
        try:
            import numpy as np
            import sounddevice as sd
            from faster_whisper import WhisperModel

            root = Path(__file__).resolve().parent.parent
            cache = Path.home() / ".cache" / "rada-whisper"
            cache.mkdir(parents=True, exist_ok=True)
            self.partial.emit("Загрузка Whisper large-v3; первый запуск требует интернета")
            with _MODEL_LOCK:
                if self._stop_event.is_set():
                    return
                if _MODEL is None:
                    _MODEL = WhisperModel(
                        "large-v3", device="cpu", compute_type="int8",
                        cpu_threads=4, num_workers=1, download_root=str(cache),
                    )
                model = _MODEL
            if self._stop_event.is_set():
                return

            config = {}
            settings = root / "data" / "settings.json"
            if settings.is_file():
                config = json.loads(settings.read_text(encoding="utf-8-sig"))
            device = config.get("microphone_device")
            device = int(device) if device not in (None, "") else None

            rate = 16000
            frame_size = 1600
            audio = queue.Queue(maxsize=30)
            threshold = float(config.get("whisper_rms_threshold", 0.012))
            if not 0 < threshold < 1:
                threshold = 0.012

            def callback(indata, frames, time_info, status):
                if self._stop_event.is_set() or self._busy.is_set():
                    return
                try:
                    audio.put_nowait(bytes(indata))
                except queue.Full:
                    pass

            pre_roll = deque(maxlen=3)
            chunks = []
            active = False
            quiet_frames = 0
            voiced_frames = 0
            self.partial.emit("Whisper готов. Говори команду и сделай паузу")

            with sd.RawInputStream(
                samplerate=rate, blocksize=frame_size, dtype="int16",
                channels=1, device=device, callback=callback,
            ):
                while not self._stop_event.is_set():
                    try:
                        raw = audio.get(timeout=0.2)
                    except queue.Empty:
                        continue
                    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                    rms = float(np.sqrt(np.mean(samples * samples)))
                    self.level.emit(min(rms * 12, 1.0))
                    voiced = rms >= threshold

                    if not active:
                        pre_roll.append(raw)
                        if not voiced:
                            continue
                        chunks = list(pre_roll)
                        pre_roll.clear()
                        active = True
                        voiced_frames = 1
                        quiet_frames = 0
                        self.partial.emit("Слушаю")
                        continue

                    chunks.append(raw)
                    voiced_frames += int(voiced)
                    quiet_frames = 0 if voiced else quiet_frames + 1
                    if quiet_frames < 9 and len(chunks) < 150:
                        continue

                    self._busy.set()
                    try:
                        if voiced_frames >= 3 and not self._stop_event.is_set():
                            self.partial.emit("Распознаю фразу — дождись результата")
                            self.level.emit(0.0)
                            waveform = np.frombuffer(b"".join(chunks), dtype=np.int16)
                            waveform = waveform.astype(np.float32) / 32768.0
                            segments, _ = model.transcribe(
                                waveform, language="ru", beam_size=1,
                                temperature=0.0, condition_on_previous_text=False,
                                vad_filter=True,
                                vad_parameters={"min_silence_duration_ms": 500},
                            )
                            texts = []
                            for segment in segments:
                                if self._stop_event.is_set():
                                    break
                                texts.append(segment.text.strip())
                            text = " ".join(texts).strip()
                            if text and not self._stop_event.is_set():
                                self.phrase.emit(text.lower())
                    finally:
                        chunks = []
                        pre_roll.clear()
                        active = False
                        quiet_frames = voiced_frames = 0
                        while True:
                            try:
                                audio.get_nowait()
                            except queue.Empty:
                                break
                        self._busy.clear()
        except Exception as exc:
            if not self._stop_event.is_set():
                self.error.emit(f"Whisper / микрофон: {type(exc).__name__}: {exc}")
        finally:
            self.level.emit(0.0)
