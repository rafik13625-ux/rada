"""Editor of user-defined Rada commands."""
from ui.qt import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QListWidget, QPushButton, QFileDialog, QMessageBox,
)


class CommandsPage(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.edit_index = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(10)
        title = QLabel("Команды")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        hint = QLabel("Фраза без слова активации. Совпадение точное; регистр и знаки препинания не учитываются. Сохранённая команда имеет приоритет над встроенной.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.commands = QListWidget()
        self.commands.currentRowChanged.connect(self.select)
        layout.addWidget(self.commands, 1)
        layout.addWidget(QLabel("Фраза, например: открой мой проект"))
        self.phrase = QLineEdit()
        layout.addWidget(self.phrase)
        self.kind = QComboBox()
        for label, value in (("Приложение", "app"), ("Сайт", "url"), ("Файл", "file"), ("Папка", "folder")):
            self.kind.addItem(label, value)
        layout.addWidget(self.kind)
        target_row = QHBoxLayout()
        self.target = QLineEdit()
        self.target.setPlaceholderText("Путь, ссылка https://… или точное имя приложения")
        target_row.addWidget(self.target, 1)
        browse = QPushButton("Выбрать…")
        browse.clicked.connect(self.browse)
        target_row.addWidget(browse)
        layout.addLayout(target_row)
        buttons = QHBoxLayout()
        for text, handler in (("Новая", self.new), ("Сохранить", self.save), ("Удалить", self.remove), ("Проверить", self.test)):
            button = QPushButton(text)
            button.clicked.connect(handler)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        for control in self.findChildren(QLineEdit) + self.findChildren(QPushButton) + self.findChildren(QComboBox):
            control.setMinimumHeight(36)
        self.refresh()
        if service.load_error:
            self.status.setText(service.load_error)

    def refresh(self, selected=-1):
        self.commands.blockSignals(True)
        self.commands.clear()
        for row in self.service.list_bindings():
            self.commands.addItem(f"{row['phrase']}  →  [{row['type']}] {row['target']}")
        self.commands.setCurrentRow(selected)
        self.commands.blockSignals(False)

    def new(self):
        self.edit_index = None
        self.commands.setCurrentRow(-1)
        self.phrase.clear()
        self.target.clear()
        self.status.setText("Новая команда. Заполни поля и нажми «Сохранить».")

    def select(self, index):
        rows = self.service.list_bindings()
        if not 0 <= index < len(rows):
            self.edit_index = None
            return
        self.edit_index = index
        row = rows[index]
        self.phrase.setText(row["phrase"])
        self.kind.setCurrentIndex(self.kind.findData(row["type"]))
        self.target.setText(row["target"])

    def row(self):
        return {"phrase": self.phrase.text().strip(), "type": self.kind.currentData(), "target": self.target.text().strip()}

    def browse(self):
        kind = self.kind.currentData()
        if kind == "url":
            self.status.setText("Введи ссылку с https:// в поле цели.")
            return
        if kind == "folder":
            path = QFileDialog.getExistingDirectory(self, "Выбрать папку")
        else:
            file_filter = "Приложения (*.exe *.lnk)" if kind == "app" else "Все файлы (*)"
            path, _ = QFileDialog.getOpenFileName(self, "Выбрать файл", "", file_filter)
        if path:
            self.target.setText(path)

    def save(self):
        try:
            index = self.edit_index
            self.service.upsert(self.row(), index)
            if index is None:
                index = len(self.service.list_bindings()) - 1
            self.edit_index = index
            self.refresh(index)
            self.status.setText("Сохранено. Для новой команды нажми «Новая».")
        except Exception as exc:
            QMessageBox.warning(self, "Команды", str(exc))

    def confirmed(self, title, text):
        buttons = getattr(QMessageBox, "StandardButton", QMessageBox)
        return QMessageBox.question(self, title, text, buttons.Yes | buttons.No, buttons.No) == buttons.Yes

    def remove(self):
        if self.edit_index is None:
            return
        if not self.confirmed("Удаление команды", "Удалить выбранную сохранённую команду?"):
            return
        try:
            self.service.remove(self.edit_index)
            self.refresh()
            self.new()
        except Exception as exc:
            QMessageBox.warning(self, "Команды", str(exc))

    def test(self):
        try:
            row = self.service.validate(self.row())
            if not self.confirmed("Выполнить действие?", f"Тип: {row['type']}\nЦель: {row['target']}\n\nДействие действительно будет выполнено. Продолжить?"):
                return
            ok, message = self.service.run_binding(row)
            self.status.setText(message)
        except Exception as exc:
            QMessageBox.warning(self, "Команды", str(exc))
