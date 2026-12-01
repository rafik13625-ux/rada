"""
ui/main_window.py — интерфейс РАДЫ.

Вкладки:
  * Чат        — анимированный «шар», переписка, ввод текстом и голосом
  * Приложения — поиск, запуск, закрытие и сворачивание программ
  * Настройки  — слово активации, модель Vosk, микрофон, озвучка, Ollama, цвет
"""

from __future__ import annotations

import math

from core.assistant import Assistant, save_settings
from core.hotkeys import HotkeyService
from ui import styles
from ui.overlay import Overlay
from ui.qt import (
    QColorDialog,
    QColor, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPainter, QPushButton,
    QRadialGradient, QScrollArea, QSizePolicy, QSlider,
    QStackedWidget, QCheckBox, Qt, QThread, QTimer,
    QVBoxLayout, QWidget, pyqtSignal, QKeySequenceEdit, QKeySequence
)
from voice.listener import VoiceListener
from services.startup_service import disable_autostart, enable_autostart, is_autostart_enabled
from services.update_service import check_updates
from ui.commands_page import CommandsPage
from ui.scenarios_page import ScenariosPage
from ui.terminal_page import TerminalPage
from ui.journal_page import JournalPage

ALIGN_LEFT = Qt.AlignmentFlag.AlignLeft
ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight
ALIGN_CENTER = Qt.AlignmentFlag.AlignCenter
ALIGN_TOP = Qt.AlignmentFlag.AlignTop
USER_ROLE = Qt.ItemDataRole.UserRole


class Task(QThread):
    done = pyqtSignal(object)

    def __init__(self, fn, *args, parent=None):
        super().__init__(parent)
        self.fn, self.args = fn, args

    def run(self):
        try:
            self.done.emit(self.fn(*self.args))
        except Exception as e:
            self.done.emit(e)


class Orb(QWidget):
    def __init__(self, accent: str, size: int = 132, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.accent = QColor(accent)
        self.mode = "idle"
        self.level = 0.0
        self._t = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def set_level(self, value: float):
        self.level = max(value, self.level * 0.6)

    def _tick(self):
        self._t += 0.016
        self.level *= 0.9
        self.update()

    def paintEvent(self, _):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        width = self.width()
        height = self.height()
        center_x = width / 2
        center_y = height / 2
        base_radius = width * 0.28

        if self.mode == "idle":
            radius = base_radius * (1 + 0.04 * math.sin(self._t * 2))
        elif self.mode == "listen":
            radius = base_radius * (
                1 + 0.08 * math.sin(self._t * 6) + 0.35 * self.level
            )
        else:
            radius = base_radius * (1 + 0.06 * math.sin(self._t * 10))

        glow = QRadialGradient(center_x, center_y, radius * 1.8)
        glow_color = QColor(self.accent)
        glow_color.setAlpha(110 if self.mode != "idle" else 60)
        glow.setColorAt(0, glow_color)

        transparent = QColor(self.accent)
        transparent.setAlpha(0)
        glow.setColorAt(1, transparent)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(
            int(center_x - radius * 1.8),
            int(center_y - radius * 1.8),
            int(radius * 3.6),
            int(radius * 3.6),
        )

        core = QRadialGradient(
            center_x - radius * 0.3,
            center_y - radius * 0.3,
            radius * 1.4,
        )
        core.setColorAt(0, QColor("#ffffff"))
        core.setColorAt(0.25, self.accent.lighter(130))
        core.setColorAt(1, self.accent.darker(160))

        painter.setBrush(core)
        painter.drawEllipse(
            int(center_x - radius),
            int(center_y - radius),
            int(radius * 2),
            int(radius * 2),
        )

        if self.mode == "think":
            painter.setBrush(QColor("#ffffff"))

            for index in range(3):
                angle = self._t * 4 + index * 2.094
                x = center_x + math.cos(angle) * radius * 1.35
                y = center_y + math.sin(angle) * radius * 1.35
                painter.drawEllipse(int(x - 3), int(y - 3), 6, 6)

        painter.end()


def make_bubble(text: str, who: str) -> QWidget:
    row = QWidget()
    row.setObjectName("Row")

    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 2, 0, 2)

    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    label.setMaximumWidth(520)

    longest_line = max(
        (
            label.fontMetrics().horizontalAdvance(line)
            for line in text.split("\n")
        ),
        default=0,
    )

    label.setMinimumWidth(min(int(longest_line * 1.15) + 44, 520))
    label.setObjectName(
        {"user": "BubbleUser", "err": "BubbleErr"}.get(who, "BubbleRada")
    )

    if who == "user":
        layout.addStretch()
        layout.addWidget(label)
    else:
        layout.addWidget(label)
        layout.addStretch()

    return row


class MainWindow(QWidget):
    def __init__(self, assistant: Assistant | None = None):
        super().__init__()
        self._really_exit = False
        from core.assistant import load_settings

        self.assistant = assistant or Assistant()

        self.s = self.assistant.settings

        if self.s is None:
            self.s = load_settings()
            self.assistant.settings = self.s

        self.overlay = Overlay()
        self.listener: VoiceListener | None = None
        self._tasks: list[Task] = []

        self.setWindowTitle("РАДА — голосовой ассистент")
        self.resize(1040, 680)
        self.setMinimumSize(860, 560)
        self.setStyleSheet(styles.stylesheet(self.s["theme_accent"]))

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_chat())
        self.pages.addWidget(self._build_apps())
        self.pages.addWidget(self._build_settings())
        self.pages.addWidget(CommandsPage(self.assistant.bindings, self))
        self.scenarios_page = ScenariosPage(self.assistant.scenarios, self)
        self.pages.addWidget(self.scenarios_page)
        self.terminal_page = TerminalPage(self)
        self.pages.addWidget(self.terminal_page)
        self.journal_page = JournalPage(self.assistant.journal, self)
        self.pages.addWidget(self.journal_page)
        root.addWidget(self.pages, 1)

        self._switch(0)
        history = getattr(self.assistant, "chat_history", None)
        if history is not None:
            for item in history.load(50):
                self.add_message(
                    item.get("text", ""), item.get("who", "rada"), save=False
                )
        self.add_message(
            "Привет! Я Рада. Скажи «Рада, открой телеграм» "
            "или напиши команду ниже.",
            "rada",
            save=False,
        )
        self._run(self.assistant.apps.load_or_scan, callback=self._on_scanned)

        self._setup_hotkeys()

        from ui.tray import TrayService

        self.tray = TrayService(self)
        self.tray.microphone_toggled.connect(self.toggle_microphone_from_tray)
        self.tray.updates_requested.connect(self.check_updates)
        self.tray.exit_requested.connect(self.exit_from_tray)

    def _setup_hotkeys(self):
        def toggle_microphone():
            result = self.assistant.toggle_microphone()
            self.overlay.show_text(result)

            if result == "Микрофон включён":
                self.mic_btn.setChecked(True)
            else:
                self.mic_btn.setChecked(False)

        def open_settings():
            self.overlay.show_text("Открываю настройки")
            self._switch(2)

        def restart_recognition():
            self.overlay.show_text("Перезапускаю распознавание")
            self.toggle_mic(False)
            self.toggle_mic(True)

        def run_command(text: str):
            self.overlay.show_text(f"РАДА: {text}")
            self.process(text)

        handlers = {
            "микрофон": toggle_microphone,
            "настройки": open_settings,
            "перезапусти распознавание": restart_recognition,
            "открой пуск": lambda: run_command("открой пуск"),
            "следующее окно": lambda: run_command("следующее окно"),
            "предыдущее окно": lambda: run_command("предыдущее окно"),
            "спокойной ночи": lambda: run_command("спокойной ночи"),
        }

        if hasattr(self, "hotkeys"):
            self.hotkeys.stop()

        self.hotkeys = HotkeyService(self.s, handlers)
        self.hotkeys.start()

    def _build_sidebar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("Sidebar")
        bar.setFixedWidth(210)

        layout = QVBoxLayout(bar)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(6)

        logo = QLabel("РАДА")
        logo.setObjectName("Logo")

        subtitle = QLabel("голосовой ассистент")
        subtitle.setObjectName("Sub")

        layout.addWidget(logo)
        layout.addWidget(subtitle)
        layout.addSpacing(22)

        self.nav_buttons = []

        for index, name in enumerate(("Чат", "Приложения", "Настройки", "Команды", "Сценарии", "Терминал", "Журнал")):
            button = QPushButton(name)
            button.setObjectName("Nav")
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, idx=index: self._switch(idx))
            layout.addWidget(button)
            self.nav_buttons.append(button)

        layout.addStretch()

        self.sidebar_status = QLabel("Сканирую приложения...")
        self.sidebar_status.setObjectName("Muted")
        self.sidebar_status.setWordWrap(True)
        layout.addWidget(self.sidebar_status)

        return bar

    def _switch(self, index: int):
        self.pages.setCurrentIndex(index)

        for position, button in enumerate(self.nav_buttons):
            button.setChecked(position == index)

    def _build_chat(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(12)

        top = QHBoxLayout()
        self.orb = Orb(self.s["theme_accent"])
        top.addWidget(self.orb)

        info = QVBoxLayout()
        info.addStretch()

        self.status = QLabel("Готова к работе")
        self.status.setObjectName("PageTitle")

        self.live = QLabel("Нажми на микрофон, чтобы говорить")
        self.live.setObjectName("Live")
        self.live.setWordWrap(True)

        info.addWidget(self.status)
        info.addWidget(self.live)
        info.addStretch()
        top.addLayout(info, 1)
        layout.addLayout(top)

        self.chat_box = QWidget()
        self.chat_box.setObjectName("Row")

        self.chat_lay = QVBoxLayout(self.chat_box)
        self.chat_lay.setContentsMargins(4, 4, 8, 4)
        self.chat_lay.setSpacing(6)
        self.chat_lay.addStretch()

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.chat_box)

        card = QFrame()
        card.setObjectName("Card")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 10, 10, 10)
        card_layout.addWidget(self.scroll)
        layout.addWidget(card, 1)

        bottom = QHBoxLayout()

        self.mic_btn = QPushButton("●")
        self.mic_btn.setObjectName("Mic")
        self.mic_btn.setCheckable(True)
        self.mic_btn.setToolTip("Включить / выключить микрофон")
        self.mic_btn.toggled.connect(self.toggle_mic)

        self.input = QLineEdit()
        self.input.setPlaceholderText(
            "Напиши команду: открой дискорд, который час..."
        )
        self.input.returnPressed.connect(self.send_text)

        send = QPushButton("Отправить")
        send.setObjectName("Primary")
        send.clicked.connect(self.send_text)

        bottom.addWidget(self.mic_btn)
        bottom.addWidget(self.input, 1)
        bottom.addWidget(send)
        layout.addLayout(bottom)

        return page

    def add_message(self, text: str, who: str, save: bool = True):
        self.chat_lay.addWidget(make_bubble(text, who))

        history = getattr(self.assistant, "chat_history", None)
        if save and history is not None:
            history.add(who, text)

        QTimer.singleShot(
            30,
            lambda: self.scroll.verticalScrollBar().setValue(
                self.scroll.verticalScrollBar().maximum()
            ),
        )

    def send_text(self):
        text = self.input.text().strip()

        if text:
            self.input.clear()
            self.process(text)

    def process(self, text: str):
        self.add_message(text, "user")
        self.orb.mode = "think"
        self.status.setText("Думаю...")
        self._run(self.assistant.execute, text, callback=self._on_answer)

    def _on_answer(self, result):
        if result is None:
            ok = False
            message = "РАДА не получила ответ от ассистента."
        else:
            ok, message = result

        self.add_message(message, "rada" if ok else "err")
        self.status.setText(
            "Слушаю" if self.mic_btn.isChecked() else "Готова к работе"
        )
        self.orb.mode = "listen" if self.mic_btn.isChecked() else "idle"

        if self.s.get("tts_enabled"):
            self.assistant.speaker.say(message)

    def toggle_mic(self, enabled: bool):
        if enabled:
            self.listener = VoiceListener(self.s.get("whisper_model", "large-v3"), self)
            self.listener.partial.connect(
                lambda text: self.live.setText(text + "...")
            )
            self.listener.phrase.connect(self._on_phrase)
            self.listener.level.connect(self.orb.set_level)
            self.listener.error.connect(self._on_voice_error)
            self.listener.start()

            self.orb.mode = "listen"
            wake_word = self.s["wake_word"]
            self.status.setText("Слушаю")

            self.live.setText(
                f"Скажи «{wake_word}, открой ...»"
                if self.s["require_wake_word"]
                else "Говори команду"
            )
        elif self.listener:
            self.listener.stop()
            self.listener.wait()
            self.listener = None

            self.orb.mode = "idle"
            self.status.setText("Готова к работе")
            self.live.setText("Микрофон выключен")

    def _on_phrase(self, text: str):
        self.live.setText(f"Услышала: {text}")
        self.overlay.show_text(f"Слышу: {text}")

        command = self.assistant.strip_wake_word(text)

        if command:
            self.process(command)

    def _on_voice_error(self, message: str):
        self.add_message(message, "err")
        self.mic_btn.setChecked(False)

    def _build_apps(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(12)

        head = QHBoxLayout()

        title = QLabel("Приложения")
        title.setObjectName("PageTitle")

        self.apps_count = QLabel("")
        self.apps_count.setObjectName("Muted")

        head.addWidget(title)
        head.addWidget(self.apps_count)
        head.addStretch()

        self.rescan_btn = QPushButton("Пересканировать")
        self.rescan_btn.clicked.connect(self.rescan)
        head.addWidget(self.rescan_btn)
        layout.addLayout(head)

        self.app_search = QLineEdit()
        self.app_search.setPlaceholderText(
            "Поиск — можно по-русски: «пайчарм», «стим»..."
        )
        self.app_search.textChanged.connect(self.fill_apps)
        layout.addWidget(self.app_search)

        body = QHBoxLayout()

        self.app_list = QListWidget()
        self.app_list.itemDoubleClicked.connect(lambda _: self.launch_selected())
        body.addWidget(self.app_list, 3)

        side = QVBoxLayout()

        run = QPushButton("Запустить")
        run.setObjectName("Primary")
        run.clicked.connect(self.launch_selected)

        add = QPushButton("Добавить свою фразу")
        add.clicked.connect(self.add_alias)

        side.addWidget(run)
        side.addWidget(add)
        side.addSpacing(10)

        aliases_title = QLabel("Свои фразы")
        aliases_title.setObjectName("Muted")
        side.addWidget(aliases_title)

        self.alias_list = QListWidget()
        side.addWidget(self.alias_list, 1)

        remove = QPushButton("Удалить фразу")
        remove.clicked.connect(self.remove_alias)
        side.addWidget(remove)

        body.addLayout(side, 2)
        layout.addLayout(body, 1)

        hint = QLabel(
            "Двойной клик — запустить. "
            "Своя фраза: например «майн» → TLauncher."
        )
        hint.setObjectName("Muted")
        layout.addWidget(hint)

        return page

    def fill_apps(self):
        query = self.app_search.text().strip()
        app_index = self.assistant.apps

        if query:
            items = [
                app
                for app, score in app_index.find(query, limit=40)
                if score >= 0.62
            ]
        else:
            items = app_index.apps

        self.app_list.clear()

        for app in items:
            item = QListWidgetItem(f"{app.name}      ·  {app.source}")
            item.setData(USER_ROLE, app.name)
            self.app_list.addItem(item)

        self.apps_count.setText(f"  {len(app_index.apps)} найдено")

        self.alias_list.clear()

        for phrase, name in app_index.aliases.items():
            item = QListWidgetItem(f"«{phrase}»  →  {name}")
            item.setData(USER_ROLE, phrase)
            self.alias_list.addItem(item)

    def _selected_app(self):
        item = self.app_list.currentItem()

        if not item:
            return None

        name = item.data(USER_ROLE)

        return next(
            (
                app
                for app in self.assistant.apps.apps
                if app.name == name
            ),
            None,
        )

    def launch_selected(self):
        app = self._selected_app()

        if not app:
            return

        try:
            self.assistant.apps.launch(app)
            self.sidebar_status.setText(f"Запущено: {app.name}")
        except Exception as e:
            QMessageBox.warning(self, "РАДА", f"Не получилось запустить: {e}")

    def add_alias(self):
        app = self._selected_app()

        if not app:
            QMessageBox.information(
                self, "РАДА", "Сначала выбери приложение в списке"
            )
            return

        phrase, ok = QInputDialog.getText(
            self,
            "Своя фраза",
            f"Как ты будешь называть «{app.name}»?",
        )

        if ok and phrase.strip():
            self.assistant.apps.add_alias(phrase, app.name)
            self.fill_apps()

    def remove_alias(self):
        item = self.alias_list.currentItem()

        if item:
            self.assistant.apps.remove_alias(item.data(USER_ROLE))
            self.fill_apps()

    def rescan(self):
        self.rescan_btn.setEnabled(False)
        self.sidebar_status.setText("Сканирую приложения...")
        self._run(self.assistant.apps.rescan, callback=self._on_scanned)

    def _on_scanned(self, result):
        self.rescan_btn.setEnabled(True)

        if isinstance(result, Exception):
            self.sidebar_status.setText(f"Ошибка сканирования: {result}")
            return

        self.sidebar_status.setText(f"Найдено приложений: {result}")
        self.fill_apps()

    def _build_settings(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(10)
        layout.setAlignment(ALIGN_TOP)

        title = QLabel("Настройки")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        def field(label: str, value):
            layout.addWidget(self._muted(label))
            edit = QLineEdit(str(value))
            layout.addWidget(edit)
            return edit

        self.f_wake = field("Слово активации", self.s["wake_word"])

        self.f_need_wake = QCheckBox(
            "Реагировать только после слова активации"
        )
        self.f_need_wake.setChecked(self.s["require_wake_word"])
        layout.addWidget(self.f_need_wake)

        layout.addWidget(self._muted("Модель распознавания Whisper"))
        self.f_whisper_model = QComboBox()
        for model_id in ("large-v3", "large-v3-turbo", "medium", "small", "base"):
            self.f_whisper_model.addItem("Whisper " + model_id, model_id)
        selected = self.f_whisper_model.findData(self.s.get("whisper_model", "large-v3"))
        self.f_whisper_model.setCurrentIndex(max(0, selected))
        layout.addWidget(self.f_whisper_model)
        model_hint = self._muted(
            "Перед сменой выключи микрофон. Выбери модель, нажми «Сохранить», "
            "затем включи микрофон. Первая загрузка новой модели требует интернета."
        )
        model_hint.setWordWrap(True)
        layout.addWidget(model_hint)

        layout.addWidget(self._muted("Микрофон"))

        self.f_microphone = QComboBox()
        self._fill_microphones()
        layout.addWidget(self.f_microphone)

        self.f_tts = QCheckBox("Озвучивать ответы голосом")
        self.f_tts.setChecked(self.s["tts_enabled"])
        layout.addWidget(self.f_tts)

        self.f_start_windows = QCheckBox("Запускать РАДУ вместе с Windows")
        self.f_start_windows.setChecked(bool(self.s.get("start_with_windows", False)))
        self.f_start_windows.toggled.connect(self.on_autostart_changed)
        layout.addWidget(self.f_start_windows)

        self.f_start_minimized = QCheckBox("Запускать свернуто в трей")
        self.f_start_minimized.setChecked(bool(self.s.get("start_minimized", False)))
        layout.addWidget(self.f_start_minimized)

        self.f_ollama = QCheckBox(
            "Отвечать через нейросеть Ollama, если команда не найдена"
        )
        self.f_ollama.setChecked(self.s["ollama_enabled"])
        layout.addWidget(self.f_ollama)

        self.f_ollama_model = field("Модель Ollama", self.s["ollama_model"])
        layout.addWidget(self._muted("Цвет акцента"))
        accent_row = QHBoxLayout()
        accent_row.setSpacing(10)
        self.f_accent = QLineEdit(self.s["theme_accent"])
        self.f_accent.setPlaceholderText("#7c5cff")
        self.accent_preview = QLabel()
        self.accent_preview.setFixedSize(36, 36)
        self.accent_preview.setToolTip("Выбранный цвет")
        palette_button = QPushButton("Палитра")
        palette_button.clicked.connect(self._pick_accent)
        accent_row.addWidget(self.f_accent, 1)
        accent_row.addWidget(self.accent_preview)
        accent_row.addWidget(palette_button)
        layout.addLayout(accent_row)
        self.f_accent.textChanged.connect(self._preview_accent)
        self._preview_accent(self.f_accent.text())

        layout.addWidget(self._muted("Длина ответа ИИ"))

        self.f_ai_tokens = QSlider(Qt.Orientation.Horizontal)
        self.f_ai_tokens.setRange(40, 800)
        self.f_ai_tokens.setSingleStep(20)
        self.f_ai_tokens.setValue(int(self.s.get("ai_max_tokens", 180)))

        self.ai_tokens_label = self._muted(
            f"Длина ответа: {self.f_ai_tokens.value()} токенов"
        )

        layout.addWidget(self.ai_tokens_label)
        layout.addWidget(self.f_ai_tokens)

        self.f_ai_tokens.valueChanged.connect(
            lambda value: self.ai_tokens_label.setText(
                f"Длина ответа: {value} токенов"
            )
        )

        layout.addSpacing(12)
        layout.addWidget(self._muted("Горячие клавиши"))

        self.hotkey_fields = {}
        self.hotkey_actions = {
            "микрофон": "Микрофон вкл/выкл",
            "настройки": "Открыть настройки",
            "перезапусти распознавание": "Перезапустить распознавание",
            "открой пуск": "Открыть Пуск",
            "следующее окно": "Следующее окно",
            "предыдущее окно": "Предыдущее окно",
            "спокойной ночи": "Спокойной ночи",
        }

        saved_hotkeys = self.s.get("hotkeys", {})

        for action, title in self.hotkey_actions.items():
            row = QHBoxLayout()

            label = QLabel(title)
            label.setObjectName("Muted")
            label.setMinimumWidth(240)

            edit = QKeySequenceEdit()
            edit.setClearButtonEnabled(True)

            current = saved_hotkeys.get(action, "")

            if current:
                edit.setKeySequence(QKeySequence(current))

            edit.keySequenceChanged.connect(self._on_hotkey_changed)

            row.addWidget(label)
            row.addWidget(edit, 1)

            layout.addLayout(row)
            self.hotkey_fields[action] = edit



        save = QPushButton("Сохранить")
        save.setObjectName("Primary")
        self.update_button = QPushButton("Проверить обновления")
        self.update_button.clicked.connect(self.check_updates)
        layout.addWidget(self.update_button)
        self.clear_history_button = QPushButton("Очистить историю чата")
        self.clear_history_button.clicked.connect(self.clear_chat_history)
        layout.addWidget(self.clear_history_button)
        layout.addSpacing(8)
        save.clicked.connect(self.save_settings)

        layout.addSpacing(8)
        layout.addWidget(save, alignment=ALIGN_LEFT)

        # RADA_SETTINGS_SCROLL_FIX
        for widget_type in (
            QLineEdit, QComboBox, QPushButton, QKeySequenceEdit
        ):
            for widget in page.findChildren(widget_type):
                widget.setMinimumHeight(36)

        for checkbox in page.findChildren(QCheckBox):
            checkbox.setMinimumHeight(28)

        self.f_ai_tokens.setMinimumHeight(28)
        layout.setSpacing(12)

        constraint_enum = getattr(
            type(layout), "SizeConstraint", type(layout)
        )
        layout.setSizeConstraint(constraint_enum.SetMinimumSize)

        settings_scroll = QScrollArea()
        settings_scroll.setWidgetResizable(True)

        shape_enum = getattr(QFrame, "Shape", QFrame)
        settings_scroll.setFrameShape(shape_enum.NoFrame)

        policy_enum = getattr(Qt, "ScrollBarPolicy", Qt)
        settings_scroll.setHorizontalScrollBarPolicy(
            policy_enum.ScrollBarAlwaysOff
        )
        settings_scroll.setWidget(page)

        return settings_scroll

    def _on_hotkey_changed(self):
        hotkeys = self.s.get("hotkeys", {})

        for action, edit in self.hotkey_fields.items():
            sequence = edit.keySequence().toString()
            hotkeys[action] = sequence

        self.s["hotkeys"] = hotkeys
        save_settings(self.s)

        self._setup_hotkeys()
        self.sidebar_status.setText("Горячие клавиши обновлены")

    def _muted(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("Muted")
        return label

    def _fill_microphones(self):
        import sounddevice as sd

        self.f_microphone.clear()
        self.f_microphone.addItem("Микрофон по умолчанию", None)

        devices = sd.query_devices()

        for index, device in enumerate(devices):
            if device.get("max_input_channels", 0) > 0:
                name = device.get("name", f"Устройство {index}")
                self.f_microphone.addItem(f"{index}: {name}", index)

        saved_device = self.s.get("microphone_device")

        if saved_device is not None:
            position = self.f_microphone.findData(saved_device)

            if position >= 0:
                self.f_microphone.setCurrentIndex(position)

    @staticmethod
    def _valid_accent(text: str) -> bool:
        return (
            len(text) == 7
            and text.startswith("#")
            and all(c in "0123456789abcdefABCDEF" for c in text[1:])
        )

    def _preview_accent(self, text: str):
        text = text.strip()
        if not self._valid_accent(text):
            return
        color = QColor(text)
        self.accent_preview.setStyleSheet(
            f"background-color: {color.name()};"
            "border: 1px solid #808080; border-radius: 8px;"
        )
        self.setStyleSheet(styles.stylesheet(color.name()))
        if hasattr(self, "orb"):
            self.orb.accent = QColor(color)
            self.orb.update()

    def _pick_accent(self):
        current = QColor(self.f_accent.text().strip())
        if not current.isValid():
            current = QColor("#7c5cff")
        selected = QColorDialog.getColor(current, self, "РАДА — выбор цвета")
        if selected.isValid():
            self.f_accent.setText(selected.name())

    def _pick_model(self):
        path = QFileDialog.getExistingDirectory(self, "Папка модели Vosk")

        if path:
            self.f_model.setText(path)

    def save_settings(self):
        accent = self.f_accent.text().strip()
        if not self._valid_accent(accent):
            QMessageBox.warning(
                self, "РАДА", "Выбери цвет в палитре или введи HEX вида #7c5cff."
            )
            return
        self.s.update(
            {
                "wake_word": self.f_wake.text().strip().lower() or "рада",
                "require_wake_word": self.f_need_wake.isChecked(),
                "whisper_model": self.f_whisper_model.currentData(),
                "microphone_device": self.f_microphone.currentData(),
                "tts_enabled": self.f_tts.isChecked(),
                "start_with_windows": self.f_start_windows.isChecked(),
                "start_minimized": self.f_start_minimized.isChecked(),
                "ollama_enabled": self.f_ollama.isChecked(),
                "ollama_model": self.f_ollama_model.text().strip() or "llama3",
                "ai_max_tokens": self.f_ai_tokens.value(),
                "theme_accent": accent.lower(),
            }
        )

        save_settings(self.s)
        self.setStyleSheet(styles.stylesheet(self.s["theme_accent"]))
        self.orb.accent = QColor(self.s["theme_accent"])
        self.sidebar_status.setText("Настройки сохранены")

    def _run(self, function, *args, callback=None):
        task = Task(function, *args, parent=self)

        if callback:
            task.done.connect(callback)

        task.finished.connect(lambda: self._tasks.remove(task))
        self._tasks.append(task)
        task.start()

    def closeEvent(self, event):
        if hasattr(self, "tray") and self.tray.tray_available and not self._really_exit:
            event.ignore()
            self.tray.hide_to_tray()
            return

        self.assistant.scenarios.stop()
        scenario_task = self.scenarios_page.task

        if scenario_task is not None:
            scenario_task.wait()

        if self.listener:
            self.listener.stop()
            self.listener.wait()

        if hasattr(self, "hotkeys"):
            self.hotkeys.stop()

        if hasattr(self, "tray"):
            self.tray.close()

        super().closeEvent(event)

    def clear_chat_history(self):
        buttons = getattr(QMessageBox, "StandardButton", QMessageBox)
        answer = QMessageBox.question(
            self, "РАДА", "Удалить всю историю чата?",
            buttons.Yes | buttons.No,
        )
        if answer != buttons.Yes:
            return

        self.assistant.chat_history.clear()

        for index in reversed(range(self.chat_lay.count())):
            widget = self.chat_lay.itemAt(index).widget()
            if widget is not None:
                self.chat_lay.takeAt(index)
                widget.deleteLater()

        self.add_message("История чата очищена.", "rada", save=False)
        self.sidebar_status.setText("История чата очищена")

    def check_updates(self):
        result = check_updates()
        if result['has_update']:
            QMessageBox.information(self, 'Обновление РАДЫ', result['message'])
        else:
            QMessageBox.information(self, 'Обновление РАДЫ', result['message'])






    def toggle_microphone_from_tray(self):
        enabled = not self.micbtn.isChecked()
        self.togglemic(enabled)

    def exit_from_tray(self):
        import os
        import threading

        self._really_exit = True
        killer = threading.Timer(3.0, lambda: os._exit(0))
        killer.daemon = True
        killer.start()
        self.close()

    def show_update_message(self, message):
        if hasattr(self, "tray"):
            self.tray.show_message("Обновление РАДЫ", message)
        else:
            QMessageBox.information(self, "Обновление РАДЫ", message)


    def on_autostart_changed(self, enabled):
        if enabled:
            result = enable_autostart()
            self.sidebar_status.setText(
                "Автозапуск включён" if result else "Не удалось включить автозапуск"
            )
        else:
            result = disable_autostart()
            self.sidebar_status.setText(
                "Автозапуск выключён" if result else "Не удалось выключить автозапуск"
            )

        self.s["start_with_windows"] = self.f_start_windows.isChecked()
        self.s["start_minimized"] = self.f_start_minimized.isChecked()
        save_settings(self.s)
