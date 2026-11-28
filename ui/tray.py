from __future__ import annotations

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon


def make_rada_icon() -> QIcon:
    size = 256
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    center = size / 2
    radius = size * 0.36

    glow = QColor("#7c5cff")
    glow.setAlpha(70)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(
        int(center - radius * 1.25),
        int(center - radius * 1.25),
        int(radius * 2.5),
        int(radius * 2.5),
    )

    painter.setBrush(QColor("#7c5cff"))
    painter.drawEllipse(
        int(center - radius),
        int(center - radius),
        int(radius * 2),
        int(radius * 2),
    )

    painter.setBrush(QColor("#ffffff"))
    painter.drawEllipse(
        int(center - radius * 0.38),
        int(center - radius * 0.38),
        int(radius * 0.76),
        int(radius * 0.76),
    )

    painter.end()
    return QIcon(pixmap)


class TrayService(QObject):
    microphone_toggled = pyqtSignal()
    updates_requested = pyqtSignal()
    exit_requested = pyqtSignal()

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray = QSystemTrayIcon(make_rada_icon(), self)
        self.tray.setToolTip("РАДА — голосовой ассистент")

        menu = QMenu()

        open_action = QAction("Открыть РАДУ", menu)
        open_action.triggered.connect(self.show_window)
        menu.addAction(open_action)

        microphone_action = QAction("Включить / выключить микрофон", menu)
        microphone_action.triggered.connect(self.microphone_toggled.emit)
        menu.addAction(microphone_action)

        update_action = QAction("Проверить обновления", menu)
        update_action.triggered.connect(self.updates_requested.emit)
        menu.addAction(update_action)

        menu.addSeparator()

        exit_action = QAction("Выход", menu)
        exit_action.triggered.connect(self.exit_requested.emit)
        menu.addAction(exit_action)

        self.menu = menu
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.on_activated)

        if self.tray_available:
            self.tray.show()
        else:
            self.window.sidebar_status.setText(
                "Трей недоступен: РАДА будет закрываться обычным способом."
            )

    def on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window()

    def show_window(self):
        window = self.window

        if window.isMinimized():
            window.showNormal()
        else:
            window.show()

        window.raise_()
        window.activateWindow()

    def hide_to_tray(self):
        if self.tray_available:
            self.window.hide()
            self.tray.showMessage(
                "РАДА",
                "Приложение свернуто в трей.",
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
        else:
            self.window.showMinimized()

    def show_message(self, title, text):
        if self.tray_available:
            self.tray.showMessage(
                title,
                text,
                QSystemTrayIcon.MessageIcon.Information,
                3000,
            )

    def close(self):
        self.tray.hide()
