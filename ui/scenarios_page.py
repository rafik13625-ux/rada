"""Scenario editor and background test runner."""
from ui.qt import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QListWidget, QPushButton, QFileDialog, QMessageBox, QThread, pyqtSignal)

class ScenarioTask(QThread):
    progress = pyqtSignal(str)
    result = pyqtSignal(object)
    def __init__(self, service, row, parent):
        super().__init__(parent)
        self.service, self.row = service, row
    def run(self):
        self.result.emit(self.service.execute(self.row, self.progress.emit))

class ScenariosPage(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service, self.index, self.steps = service, None, []
        self.task = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        title = QLabel("Сценарии")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        self.saved = QListWidget()
        self.saved.setMaximumHeight(120)
        self.saved.currentRowChanged.connect(self.select)
        layout.addWidget(self.saved)
        self.phrase = QLineEdit()
        self.phrase.setPlaceholderText("Фраза без «Рада», например: начинаем работать")
        layout.addWidget(self.phrase)
        self.step_list = QListWidget()
        self.step_list.currentRowChanged.connect(self.select_step)
        layout.addWidget(self.step_list, 1)
        row = QHBoxLayout()
        self.kind = QComboBox()
        for title, key in (("Приложение", "app"), ("Сайт", "url"), ("Файл", "file"), ("Папка", "folder"), ("Пауза, секунд", "pause")):
            self.kind.addItem(title, key)
        self.target = QLineEdit()
        self.target.setPlaceholderText("Путь / ссылка / точное имя приложения / секунды")
        row.addWidget(self.kind)
        row.addWidget(self.target, 1)
        browse = QPushButton("Выбрать…")
        browse.clicked.connect(self.browse)
        row.addWidget(browse)
        layout.addLayout(row)
        row = QHBoxLayout()
        for title, fn in (("Добавить шаг", self.add_step), ("Изменить шаг", self.update_step), ("Убрать", self.remove_step), ("Вверх", lambda: self.move_step(-1)), ("Вниз", lambda: self.move_step(1))):
            b = QPushButton(title); b.clicked.connect(fn); row.addWidget(b)
        layout.addLayout(row)
        row = QHBoxLayout()
        for title, fn in (("Новый", self.new), ("Сохранить", self.save), ("Удалить сценарий", self.delete), ("Проверить", self.test), ("Стоп", self.service.stop)):
            b = QPushButton(title); b.clicked.connect(fn); row.addWidget(b)
        layout.addLayout(row)
        self.status = QLabel("«Стоп» останавливает следующие шаги, но не отменяет уже выполненные.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.refresh()
        if service.load_error:
            self.status.setText("Ошибка scenarios.json: " + service.load_error)

    def refresh(self, selected=-1):
        self.saved.blockSignals(True)
        self.saved.clear()
        for row in self.service.rows():
            self.saved.addItem(row["phrase"])
        self.saved.setCurrentRow(selected)
        self.saved.blockSignals(False)

    def render_steps(self, selected=-1):
        self.step_list.blockSignals(True)
        self.step_list.clear()
        for i, s in enumerate(self.steps, 1):
            self.step_list.addItem(f"{i}. [{s['type']}] {s['target']}")
        self.step_list.setCurrentRow(selected)
        self.step_list.blockSignals(False)

    def select(self, index):
        rows = self.service.rows()
        if not 0 <= index < len(rows):
            return
        self.index = index
        self.phrase.setText(rows[index]["phrase"])
        self.steps = rows[index]["steps"]
        self.render_steps()

    def new(self):
        self.index, self.steps = None, []
        self.saved.setCurrentRow(-1)
        self.phrase.clear(); self.target.clear(); self.render_steps()

    def select_step(self, index):
        if 0 <= index < len(self.steps):
            s = self.steps[index]
            self.kind.setCurrentIndex(self.kind.findData(s["type"]))
            self.target.setText(s["target"])

    def step_value(self):
        return self.service.validate_step({"type": self.kind.currentData(), "target": self.target.text().strip()})

    def add_step(self):
        try:
            if len(self.steps) >= 30: raise ValueError("Максимум 30 шагов")
            self.steps.append(self.step_value()); self.render_steps(len(self.steps)-1)
        except Exception as exc: self.status.setText(str(exc))

    def update_step(self):
        i = self.step_list.currentRow()
        if i < 0: return
        try:
            self.steps[i] = self.step_value(); self.render_steps(i)
        except Exception as exc: self.status.setText(str(exc))

    def remove_step(self):
        i = self.step_list.currentRow()
        if i >= 0: self.steps.pop(i); self.render_steps()

    def move_step(self, direction):
        i = self.step_list.currentRow(); j = i + direction
        if 0 <= i < len(self.steps) and 0 <= j < len(self.steps):
            self.steps[i], self.steps[j] = self.steps[j], self.steps[i]
            self.render_steps(j)

    def browse(self):
        kind = self.kind.currentData()
        if kind in ("url", "pause"): return
        if kind == "folder": path = QFileDialog.getExistingDirectory(self, "Папка")
        else: path, _ = QFileDialog.getOpenFileName(self, "Файл", "", "Приложения (*.exe *.lnk)" if kind == "app" else "Все файлы (*)")
        if path: self.target.setText(path)

    def value(self):
        return {"phrase": self.phrase.text().strip(), "steps": [dict(s) for s in self.steps]}

    def save(self):
        try:
            self.service.save(self.value(), self.index)
            if self.index is None: self.index = len(self.service.rows())-1
            self.refresh(self.index); self.status.setText("Сценарий сохранён")
        except Exception as exc: self.status.setText(str(exc))

    def confirm(self, text):
        b = getattr(QMessageBox, "StandardButton", QMessageBox)
        return QMessageBox.question(self, "РАДА", text, b.Yes | b.No, b.No) == b.Yes

    def delete(self):
        if self.index is None or not self.confirm("Удалить выбранный сценарий?"): return
        try:
            self.service.delete(self.index); self.refresh(); self.new()
        except Exception as exc: self.status.setText(str(exc))

    def test(self):
        if self.task is not None:
            self.status.setText("Дождись завершения проверки"); return
        try: row = self.service.validate(self.value())
        except Exception as exc: self.status.setText(str(exc)); return
        description = "\n".join(f"{i}. {s['type']}: {s['target']}" for i, s in enumerate(row["steps"], 1))
        if not self.confirm("Выполнить реальные действия?\n\n" + description): return
        task = ScenarioTask(self.service, row, self)
        self.task = task
        task.progress.connect(self.status.setText)
        task.result.connect(lambda result: self.status.setText(result[1]))
        task.finished.connect(self.finished)
        task.start()

    def finished(self):
        task = self.task
        self.task = None
        if task: task.deleteLater()
