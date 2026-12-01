"""Whisper large-v3 microphone listener. CPU INT8."""
from __future__ import annotations
import json
import os
import queue
import re
import threading
from collections import deque
from pathlib import Path
from ui.qt import QThread, pyqtSignal

_MODEL = None
_MODEL_KEY = None
_MODEL_LOCK = threading.Lock()
ROOT = Path(__file__).resolve().parent.parent

APPDATA_MODELS = Path(os.environ.get("APPDATA", ".")) / "Rada" / "models" / "whisper"


def whisper_source(name):
    snaps = ROOT / "models" / "whisper" / f"models--Systran--faster-whisper-{name}" / "snapshots"
    if snaps.is_dir():
        found = [p for p in snaps.iterdir() if p.is_dir()]
        if found:
            return str(found[0])
    return name


class VoiceListener(QThread):
    partial = pyqtSignal(str)
    phrase = pyqtSignal(str)
    level = pyqtSignal(float)
    error = pyqtSignal(str)

    def __init__(self, model_path: str = "base", parent=None):
        super().__init__(parent)
        self.model_path = model_path if model_path in ("large-v3", "large-v3-turbo", "medium", "small", "base") else "large-v3"
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        global _MODEL, _MODEL_KEY
        try:
            import numpy as np
            import sounddevice as sd
            from faster_whisper import WhisperModel
            self.partial.emit("Loading Whisper " + self.model_path)
            print(f"[voice] Loading {self.model_path} on CPU (INT8)", flush=True)
            with _MODEL_LOCK:
                if _MODEL is None or _MODEL_KEY != self.model_path:
                    _MODEL = None
                    _MODEL_KEY = None
                    import gc
                    gc.collect()
                    _MODEL = WhisperModel(
                        whisper_source(self.model_path), device="cpu", compute_type="int8",
                        cpu_threads=max(1, min(8, os.cpu_count() or 4)),
                        download_root=str(APPDATA_MODELS),
                    )
                    _MODEL_KEY = self.model_path
            if self._stop_event.is_set():
                return
            settings = {}
            settings_path = ROOT / "data" / "settings.json"
            if settings_path.exists():
                settings = json.loads(settings_path.read_text(encoding="utf-8-sig"))
            device = settings.get("microphone_device")
            device = int(device) if device not in (None, "") else None
            if device is not None and device < 0:
                device = None
            if device is None:
                default_input = sd.default.device[0]
                if default_input is None or default_input < 0:
                    inputs = [
                        i for i, d in enumerate(sd.query_devices())
                        if d.get("max_input_channels", 0) > 0
                    ]
                    if not inputs:
                        raise RuntimeError(
                            "Микрофон не найден: проверьте звук и разрешения Windows"
                        )
                    device = inputs[0]
            threshold = float(settings.get("whisper_rms_threshold", 0.012))
            audio = queue.Queue(maxsize=30)
            busy = threading.Event()

            def callback(indata, frames, time_info, status):
                if busy.is_set() or self._stop_event.is_set():
                    return
                try:
                    audio.put_nowait(indata[:, 0].copy())
                except queue.Full:
                    pass

            pre = deque(maxlen=3)
            chunks = []
            silence = 0
            voiced = 0
            self.partial.emit("Whisper ready")
            print("[voice] Ready. Speak, then pause for one second.", flush=True)
            with sd.InputStream(samplerate=16000, blocksize=1600,
                                channels=1, dtype="float32", device=device,
                                callback=callback):
                while not self._stop_event.is_set():
                    try:
                        block = audio.get(timeout=0.2)
                    except queue.Empty:
                        continue
                    rms = float(np.sqrt(np.mean(block * block)))
                    self.level.emit(min(1.0, rms * 12))
                    speaking = rms >= threshold
                    if not chunks:
                        pre.append(block)
                        if not speaking:
                            continue
                        chunks = list(pre)
                        pre.clear()
                        voiced = 1
                        silence = 0
                        self.partial.emit("Recording")
                    else:
                        chunks.append(block)
                        voiced += int(speaking)
                        silence = 0 if speaking else silence + 1
                    if silence < 5 and len(chunks) < 150:
                        continue
                    samples = np.concatenate(chunks)
                    enough = voiced >= 3
                    chunks, silence, voiced = [], 0, 0
                    if not enough:
                        continue
                    busy.set()
                    try:
                        self.partial.emit("Transcribing")
                        # RADA_VOICE_LATENCY_V1
                        import time as _rada_time
                        _rada_started = _rada_time.perf_counter()
                        segments, _ = _MODEL.transcribe(
                            samples, language="ru", beam_size=1,
                            condition_on_previous_text=False, vad_filter=True,
                            vad_parameters={"min_silence_duration_ms": 500},
                            temperature=0.0,
                        )
                        text = " ".join(s.text.strip() for s in segments).strip()
                        print(f"[voice] Recognition: {_rada_time.perf_counter() - _rada_started:.2f} s", flush=True)
                        text = re.sub(r"[^\w\s-]", " ", text.lower())
                        text = " ".join(text.split())
                        if text and not self._stop_event.is_set():
                            print("[voice]", text, flush=True)
                            self.phrase.emit(text)
                    finally:
                        while True:
                            try:
                                audio.get_nowait()
                            except queue.Empty:
                                break
                        pre.clear()
                        busy.clear()
                        self.partial.emit("")
        except Exception as exc:
            if not self._stop_event.is_set():
                self.error.emit(f"Whisper: {exc}")
        finally:
            self.level.emit(0.0)
