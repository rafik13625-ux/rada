"""РАДА: уведомления поверх окон без перехвата фокуса."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ui.qt import (
    QApplication, QColor, QFrame, QHBoxLayout, QLabel,
    QTimer, QVBoxLayout, QWidget, Qt, pyqtSignal,
)


def enum_value(group, name):
    return getattr(getattr(Qt, group, Qt), name)


class Overlay(QWidget):
    _message = pyqtSignal(str, int)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            enum_value("WindowType", "FramelessWindowHint")
            | enum_value("WindowType", "WindowStaysOnTopHint")
            | enum_value("WindowType", "Tool")
            | enum_value("WindowType", "WindowDoesNotAcceptFocus")
            | enum_value("WindowType", "WindowTransparentForInput")
        )
        self.setAttribute(enum_value("WidgetAttribute", "WA_TranslucentBackground"))
        self.setAttribute(enum_value("WidgetAttribute", "WA_ShowWithoutActivating"))
        self.setAttribute(enum_value("WidgetAttribute", "WA_TransparentForMouseEvents"))
        self.setFocusPolicy(enum_value("FocusPolicy", "NoFocus"))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        self.card = QFrame()
        self.card.setObjectName("RadaOverlayCard")
        outer.addWidget(self.card)
        content = QVBoxLayout(self.card)
        content.setContentsMargins(20, 14, 20, 16)
        content.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(10)
        self.dot = QLabel()
        self.dot.setFixedSize(10, 10)
        self.title = QLabel("РАДА")
        self.title.setStyleSheet(
            "color: #f4f4fb; font-size: 13px; font-weight: 700; background: transparent;"
        )
        header.addWidget(self.dot)
        header.addWidget(self.title)
        header.addStretch()
        content.addLayout(header)

        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setTextFormat(enum_value("TextFormat", "PlainText"))
        self.label.setStyleSheet(
            "color: #e9e9f4; font-size: 16px; background: transparent;"
        )
        content.addWidget(self.label)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)
        self._message.connect(self._display)
        self.set_accent(self._saved_accent())

    def _saved_accent(self):
        try:
            if getattr(sys, "frozen", False):
                root = Path(sys.executable).resolve().parent
            else:
                root = Path(__file__).resolve().parent.parent
            config = json.loads((root / "data" / "settings.json").read_text(encoding="utf-8-sig"))
            return config.get("theme_accent", "#7c5cff")
        except (OSError, ValueError):
            return "#7c5cff"

    def set_accent(self, accent: str):
        color = QColor(accent)
        if not color.isValid():
            color = QColor("#7c5cff")
        self._accent = color.name()
        self.card.setStyleSheet(
            "QFrame#RadaOverlayCard {"
            "background-color: rgba(19, 20, 30, 242);"
            f"border: 1px solid {self._accent};"
            "border-radius: 18px;"
            "}"
        )
        self.dot.setStyleSheet(
            f"background-color: {self._accent}; border-radius: 5px;"
        )

    def show_text(self, text: str, timeout_ms: int = 4000):
        self._message.emit(str(text), max(0, int(timeout_ms)))

    def _display(self, text: str, timeout_ms: int):
        text = text.strip()
        if not text:
            self.timer.stop()
            self.hide()
            return
        if len(text) > 360:
            text = text[:357] + "…"
        lower = text.casefold()
        if lower.startswith(("слышу", "услышала")):
            self.title.setText("РАДА · УСЛЫШАЛА")
        elif "ошибка" in lower:
            self.title.setText("РАДА · ОШИБКА")
        else:
            self.title.setText("РАДА")
        self.label.setText(text)
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geometry = screen.availableGeometry()
        self.setFixedWidth(max(180, min(560, geometry.width() - 40)))
        self.adjustSize()
        self.move(
            geometry.x() + (geometry.width() - self.width()) // 2,
            geometry.y() + geometry.height() - self.height() - 28,
        )
        self.show()
        self.raise_()
        self.timer.stop()
        if timeout_ms:
            self.timer.start(timeout_ms)
