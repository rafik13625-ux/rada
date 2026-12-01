r"""voice_manager.py - мини-программа для образцов голоса РАДЫ.

Запуск из корня проекта:   python voice_manager.py

- перетащи в окно один или несколько аудиофайлов (wav, mp3, flac, ogg; m4a и другие - если установлен ffmpeg);
- программа сама сделает из них образец: моно, 24 кГц, без тишины по краям, не длиннее 20 секунд;
- образцы лежат в data/voices/, выбранный копируется в data/voice_reference.wav (его использует РАДА);
- можно прослушать образец и проверить, как XTTS читает текст этим голосом.

Используйте только свой голос или записи, на которые у вас есть разрешение.
"""
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
VOICES = ROOT / "data" / "voices"
ACTIVE = ROOT / "data" / "voice_reference.wav"
ACTIVE_NOTE = VOICES / "active.txt"
TARGET_SR = 24000
MAX_SECONDS = 20
MIN_SECONDS = 6
TEST_TEXT = "Привет! Это проверка голоса. Меня зовут Рада, и я рада тебя слышать."


def safe_name(text):
    name = re.sub(r"[^\w\- ]+", "", text, flags=re.UNICODE).strip().replace(" ", "_")
    return name or "voice"


def unique_path(name):
    VOICES.mkdir(parents=True, exist_ok=True)
    path = VOICES / f"{name}.wav"
    n = 2
    while path.exists():
        path = VOICES / f"{name}_{n}.wav"
        n += 1
    return path


def read_audio(src):
    import soundfile as sf

    try:
        return sf.read(str(src), dtype="float32", always_2d=True)
    except Exception as first_error:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError(
                f"Не удалось прочитать файл ({first_error}). "
                "Для m4a/wma и т.п. установите ffmpeg или конвертируйте в wav/mp3."
            )
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "converted.wav"
            result = subprocess.run(
                [ffmpeg, "-y", "-i", str(src), "-ac", "1", "-ar", str(TARGET_SR), str(out)],
                capture_output=True, text=True,
            )
            if result.returncode != 0 or not out.exists():
                raise RuntimeError("ffmpeg не смог преобразовать файл")
            return sf.read(str(out), dtype="float32", always_2d=True)


def resample(mono, sr):
    import numpy as np

    if sr == TARGET_SR:
        return mono
    try:
        from scipy.signal import resample_poly

        g = math.gcd(TARGET_SR, int(sr))
        return resample_poly(mono, TARGET_SR // g, int(sr) // g).astype("float32")
    except Exception:
        n = int(len(mono) * TARGET_SR / sr)
        return np.interp(np.linspace(0, len(mono) - 1, n), np.arange(len(mono)), mono).astype("float32")


def prepare_voice(src, name=None):
    """Возвращает (путь, секунды, предупреждения)."""
    import numpy as np
    import soundfile as sf

    data, sr = read_audio(src)
    mono = data.mean(axis=1)
    if mono.size == 0:
        raise RuntimeError("Файл пустой")
    peak = float(np.max(np.abs(mono)))
    if peak < 1e-4:
        raise RuntimeError("В файле тишина")
    loud = np.where(np.abs(mono) > max(0.01, 0.05 * peak))[0]
    if loud.size:
        pad = int(0.1 * sr)
        mono = mono[max(0, loud[0] - pad): loud[-1] + pad]
    mono = resample(mono, sr)
    mono = mono[: TARGET_SR * MAX_SECONDS]
    mono = mono / max(float(np.max(np.abs(mono))), 1e-6) * 0.9
    seconds = len(mono) / TARGET_SR
    warnings = []
    if seconds < MIN_SECONDS:
        warnings.append(f"образец короткий ({seconds:.1f} с), лучше 6-20 с")
    if float(np.sqrt(np.mean(mono ** 2))) < 0.03:
        warnings.append("тихая или шумная запись")
    path = unique_path(safe_name(name or Path(src).stem))
    sf.write(str(path), mono, TARGET_SR)
    return path, seconds, warnings


def list_voices():
    VOICES.mkdir(parents=True, exist_ok=True)
    return sorted(VOICES.glob("*.wav"), key=lambda p: p.name.lower())


def active_name():
    try:
        return ACTIVE_NOTE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def set_active(path):
    ACTIVE.parent.mkdir(parents=True, exist_ok=True)
    tmp = ACTIVE.with_suffix(".tmp")
    shutil.copyfile(path, tmp)
    tmp.replace(ACTIVE)
    ACTIVE_NOTE.write_text(Path(path).name, encoding="utf-8")


def duration(path):
    import soundfile as sf

    return sf.info(str(path)).duration


def synth_test(path, text=TEST_TEXT):
    import soundfile as sf
    import sounddevice as sd
    from services import voice_tts

    tts = voice_tts.get_tts()
    out = ROOT / "data" / "tts_output" / "voice_test.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    tts.tts_to_file(text=text, speaker_wav=str(path), language="ru", file_path=str(out))
    audio, rate = sf.read(str(out), dtype="float32")
    sd.play(audio, rate)
    sd.wait()


# ---------------- интерфейс ----------------
from ui.qt import (QApplication, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                   QMessageBox, QPushButton, QThread, QVBoxLayout, QWidget, QFileDialog,
                   pyqtSignal)

PATH_ROLE = 32  # Qt.ItemDataRole.UserRole


class Worker(QThread):
    done = pyqtSignal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn())
        except Exception as exc:
            self.done.emit(exc)


class VoiceManager(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("РАДА - образцы голоса")
        self.resize(620, 520)
        self.setAcceptDrops(True)
        self.workers = []

        layout = QVBoxLayout(self)
        hint = QLabel("Перетащи сюда аудиофайлы (wav, mp3, flac, ogg) или нажми «Добавить».\n"
                      "Образец: 6-20 секунд чистой речи одного человека, без музыки и шума.")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.listing = QListWidget()
        self.listing.itemDoubleClicked.connect(lambda _: self.preview())
        layout.addWidget(self.listing, 1)

        row1, row2 = QHBoxLayout(), QHBoxLayout()
        for text, handler, row in (
            ("Добавить файлы…", self.pick_files, row1),
            ("Прослушать", self.preview, row1),
            ("Стоп", self.stop, row1),
            ("Сделать активным", self.activate, row2),
            ("Проверить XTTS", self.test_xtts, row2),
            ("Удалить", self.remove, row2),
        ):
            button = QPushButton(text)
            button.setMinimumHeight(34)
            button.clicked.connect(handler)
            row.addWidget(button)
        layout.addLayout(row1)
        layout.addLayout(row2)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.refresh()

    # --- перетаскивание ---
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add_files([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])

    # --- действия ---
    def refresh(self, select=None):
        self.listing.clear()
        current = active_name()
        for path in list_voices():
            try:
                length = f"{duration(path):.1f} с"
            except Exception:
                length = "?"
            star = "★ " if path.name == current else "   "
            item = QListWidgetItem(f"{star}{path.stem}   ({length})")
            item.setData(PATH_ROLE, str(path))
            self.listing.addItem(item)
            if select and path.name == select:
                self.listing.setCurrentItem(item)

    def selected(self):
        item = self.listing.currentItem()
        return Path(item.data(PATH_ROLE)) if item else None

    def pick_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Выбери аудиофайлы", "", "Аудио (*.wav *.mp3 *.flac *.ogg *.m4a *.aac *.wma *.opus);;Все файлы (*)")
        self.add_files(files)

    def add_files(self, files):
        added, notes = None, []
        for file in files:
            try:
                path, seconds, warnings = prepare_voice(file)
                added = path.name
                text = f"{path.stem}: {seconds:.1f} с"
                notes.append(text + (" - " + "; ".join(warnings) if warnings else ""))
            except Exception as exc:
                notes.append(f"{Path(file).name}: ошибка - {exc}")
        self.refresh(added)
        if notes:
            self.status.setText("\n".join(notes))

    def preview(self):
        path = self.selected()
        if not path:
            return
        try:
            import sounddevice as sd
            import soundfile as sf

            audio, rate = sf.read(str(path), dtype="float32")
            sd.stop()
            sd.play(audio, rate)
            self.status.setText(f"Играет: {path.stem}")
        except Exception as exc:
            self.status.setText(f"Не удалось воспроизвести: {exc}")

    def stop(self):
        try:
            import sounddevice as sd

            sd.stop()
        except Exception:
            pass

    def activate(self):
        path = self.selected()
        if not path:
            return
        try:
            set_active(path)
            self.refresh(path.name)
            self.status.setText(f"Активный голос: {path.stem}. РАДА возьмёт его при следующей озвучке "
                                f"(файл data/voice_reference.wav).")
        except Exception as exc:
            self.status.setText(f"Не удалось назначить: {exc}")

    def remove(self):
        path = self.selected()
        if not path:
            return
        yes = getattr(QMessageBox, "StandardButton", QMessageBox)
        if QMessageBox.question(self, "Удаление", f"Удалить образец «{path.stem}»?",
                                yes.Yes | yes.No, yes.No) != yes.Yes:
            return
        path.unlink(missing_ok=True)
        if path.name == active_name():
            ACTIVE_NOTE.unlink(missing_ok=True)
        self.refresh()
        self.status.setText(f"Удалён: {path.stem}")

    def test_xtts(self):
        path = self.selected()
        if not path:
            return
        self.status.setText("XTTS: загрузка и синтез (первый раз может занять минуты)…")
        worker = Worker(lambda: synth_test(path), self)
        self.workers.append(worker)

        def finished(result):
            self.status.setText(f"Ошибка XTTS: {result}" if isinstance(result, Exception)
                                else f"Проверка завершена: {path.stem}")
            self.workers.remove(worker)

        worker.done.connect(finished)
        worker.start()

    def closeEvent(self, event):
        self.stop()
        for worker in list(self.workers):
            worker.wait(1000)
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    try:
        from ui import styles

        app.setStyleSheet(styles.stylesheet("#7c5cff"))
    except Exception:
        pass
    window = VoiceManager()
    window.show()
    sys.exit((getattr(app, "exec", None) or app.exec_)())


if __name__ == "__main__":
    main()
