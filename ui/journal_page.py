"""Journal page: history, notes, reminders and a full countdown timer."""
from ui.qt import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QListWidget, QPushButton, QTimer, QMessageBox, QSpinBox,
    QSystemTrayIcon, QIcon, QPropertyAnimation, QEasingCurve, Qt,
    QGraphicsDropShadowEffect, QColor)
from ui.qt import QApplication
from pathlib import Path


def show_reminder(parent, text):
    """Показывает красивое всплывающее напоминание РАДЫ."""
    popup = QWidget(parent)
    popup.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
    popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    popup.setFixedSize(430, 200)

    card = QWidget(popup)
    card.setGeometry(10, 10, 410, 180)
    card.setObjectName("RadaReminderCard")
    card.setStyleSheet("""
        #RadaReminderCard {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #202a44, stop:1 #101828);
            border: 1px solid rgba(120, 170, 255, 90);
            border-radius: 18px;
        }
        QLabel { color: #eaf2ff; }
    """)

    icon = QLabel("⏰", card)
    icon.setGeometry(24, 24, 42, 42)
    icon.setStyleSheet("font-size: 30px;")

    title = QLabel("Напоминание РАДЫ", card)
    title.setGeometry(78, 24, 300, 30)
    title.setStyleSheet("font-size: 19px; font-weight: 700;")

    message = QLabel(text, card)
    message.setGeometry(24, 70, 362, 66)
    message.setWordWrap(True)
    message.setStyleSheet("font-size: 15px;")

    close_button = QPushButton("Понятно", card)
    close_button.setGeometry(260, 132, 126, 32)
    close_button.setStyleSheet("""
        QPushButton {
            background: #3d7dff; color: white; border: none;
            border-radius: 10px; font-size: 14px; font-weight: 600;
        }
        QPushButton:hover { background: #5a90ff; }
    """)
    close_button.clicked.connect(popup.close)

    shadow = QGraphicsDropShadowEffect(popup)
    shadow.setBlurRadius(32)
    shadow.setColor(QColor(0, 0, 0, 160))
    shadow.setOffset(0, 8)
    card.setGraphicsEffect(shadow)

    screen = QApplication.primaryScreen().availableGeometry()
    popup.move(screen.right() - popup.width() - 28, screen.bottom() - popup.height() - 28)
    popup.setWindowOpacity(0.0)
    popup.show()
    print("[уведомление] Карточка показана:", text)
    popup.raise_()
    popup.activateWindow()

    appear = QPropertyAnimation(popup, b"windowOpacity")
    appear.setDuration(280)
    appear.setStartValue(0.0)
    appear.setEndValue(1.0)
    appear.setEasingCurve(QEasingCurve.Type.OutCubic)
    appear.start()

    QTimer.singleShot(12000, popup.close)
    return popup


class JournalPage(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.remaining = 0
        self.timer_text = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        title = QLabel("Журнал")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        timer_box = QLabel("Таймер напоминания")
        timer_box.setStyleSheet("font-size: 17px; font-weight: 700;")
        layout.addWidget(timer_box)
        row = QHBoxLayout()
        self.hours = QSpinBox(); self.hours.setRange(0, 23); self.hours.setSuffix(" ч")
        self.minutes = QSpinBox(); self.minutes.setRange(0, 59); self.minutes.setSuffix(" мин")
        self.seconds = QSpinBox(); self.seconds.setRange(0, 59); self.seconds.setSuffix(" сек")
        for widget in (self.hours, self.minutes, self.seconds):
            row.addWidget(widget)
        layout.addLayout(row)
        self.timer_message = QLineEdit()
        self.timer_message.setPlaceholderText("Что напомнить, например: лечь спать")
        layout.addWidget(self.timer_message)
        self.countdown = QLabel("Таймер не запущен")
        self.countdown.setStyleSheet("font-size: 26px; font-weight: 800; color: #7fb0ff;")
        layout.addWidget(self.countdown)
        start = QPushButton("Запустить таймер")
        start.clicked.connect(self.start_timer)
        layout.addWidget(start)

        notes_title = QLabel("Заметки и напоминания")
        notes_title.setStyleSheet("font-size: 17px; font-weight: 700;")
        layout.addWidget(notes_title)
        self.notes = QListWidget()
        self.reminders = QListWidget()
        layout.addWidget(self.notes, 1)
        layout.addWidget(self.reminders, 1)
        row = QHBoxLayout()
        self.note = QLineEdit()
        self.note.setPlaceholderText("Новая заметка")
        row.addWidget(self.note, 1)
        add = QPushButton("Добавить заметку")
        add.clicked.connect(self.add_note)
        row.addWidget(add)
        layout.addLayout(row)
        row = QHBoxLayout()
        for title, fn in (("Удалить заметку", self.delete_note), ("Удалить напоминание", self.delete_reminder), ("Обновить", self.refresh)):
            button = QPushButton(title)
            button.clicked.connect(fn)
            row.addWidget(button)
        layout.addLayout(row)

        self.history = QListWidget()
        layout.addWidget(self.history, 1)
        clear = QPushButton("Очистить историю")
        clear.clicked.connect(self.clear_history)
        layout.addWidget(clear)

        self.tick = QTimer(self)
        self.tick.timeout.connect(self.update_timer)
        self.check = QTimer(self)
        self.check.timeout.connect(self.check_reminders)
        self.check.start(15000)
        self.make_tray()
        self.refresh()

    def make_tray(self):
        self.tray = QSystemTrayIcon(self)
        icon_path = Path(__file__).resolve().parents[1] / "ico" / "rada.ico"
        if icon_path.is_file():
            self.tray.setIcon(QIcon(str(icon_path)))
        self.tray.setToolTip("РАДА — напоминания")
        self.tray.show()

    def start_timer(self):
        total = self.hours.value() * 3600 + self.minutes.value() * 60 + self.seconds.value()
        text = self.timer_message.text().strip()
        if total <= 0:
            self.status.setText("Установи время: хотя бы 1 секунду")
            return
        if not text:
            self.status.setText("Напиши, что напомнить")
            return
        self.remaining = total
        print("[таймер] Запущен:", total, "-", text)
        self.timer_text = text
        self.tick.start(1000)
        self.status.setText("Таймер запущен")
        self.update_timer()

    def update_timer(self):
        if self.remaining <= 0:
            self.tick.stop()
            self.countdown.setText("Время вышло")
            print("[таймер] Время вышло:", self.timer_text)
            self.notify(self.timer_text)
            return
        hours, rest = divmod(self.remaining, 3600)
        minutes, seconds = divmod(rest, 60)
        self.countdown.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
        self.remaining -= 1

    def notify(self, text):
        self.status.setText("Уведомление показано: " + text)
        show_reminder(self, text)
        if self.tray.isVisible():
            self.tray.showMessage("РАДА — напоминание", text, QSystemTrayIcon.MessageIcon.Information, 10000)

    def refresh(self):
        data = self.service.rows()
        self.notes.clear()
        for item in data["notes"]:
            self.notes.addItem(item["time"] + " | " + item["text"])
        self.reminders.clear()
        for item in data["reminders"]:
            self.reminders.addItem(item["time"] + " | " + item["text"])
        self.history.clear()
        for item in data["history"]:
            self.history.addItem(item["time"] + " | " + item["kind"] + " | " + item["phrase"] + "\n" + item["result"])
        if self.service.load_error:
            self.status.setText("Ошибка journal.json: " + self.service.load_error)

    def add_note(self):
        try:
            self.service.add_note(self.note.text())
            self.note.clear()
            self.status.setText("Заметка сохранена")
            self.refresh()
        except Exception as exc:
            self.status.setText(str(exc))

    def clear_history(self):
        try:
            self.service.clear_history()
            self.status.setText("История очищена")
            self.refresh()
        except Exception as exc:
            self.status.setText(str(exc))

    def delete_note(self):
        index = self.notes.currentRow()
        if index < 0:
            self.status.setText("Выбери заметку")
            return
        try:
            self.service.delete_note(index)
            self.refresh()
        except Exception as exc:
            self.status.setText(str(exc))

    def delete_reminder(self):
        index = self.reminders.currentRow()
        if index < 0:
            self.status.setText("Выбери напоминание")
            return
        try:
            self.service.delete_reminder(index)
            self.refresh()
        except Exception as exc:
            self.status.setText(str(exc))

    def check_reminders(self):
        due = self.service.due_reminders()
        for item in due:
            self.notify(item["text"])
        if due:
            self.refresh()








