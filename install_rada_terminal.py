"""Add an embedded PowerShell terminal after the scenarios tab."""
from pathlib import Path
from datetime import datetime
import ast, shutil

TERMINAL = '"""Embedded PowerShell terminal for Rada."""\nfrom ui.qt import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit,\n    QPlainTextEdit, QProcess, QCoreApplication, Qt)\n\nclass TerminalPage(QWidget):\n    def __init__(self, parent=None):\n        super().__init__(parent)\n        self.process = None\n        layout = QVBoxLayout(self)\n        layout.setContentsMargins(28, 22, 28, 22)\n        self.output = QPlainTextEdit()\n        self.output.setReadOnly(True)\n        self.output.setPlaceholderText("Терминал PowerShell. Команды выполняются на этом компьютере.")\n        layout.addWidget(self.output, 1)\n        row = QHBoxLayout()\n        self.command = QLineEdit()\n        self.command.setPlaceholderText("Введите команду PowerShell и нажмите Enter")\n        self.command.returnPressed.connect(self.run)\n        row.addWidget(self.command, 1)\n        stop = QPushButton("Стоп")\n        stop.clicked.connect(self.stop)\n        row.addWidget(stop)\n        clear = QPushButton("Очистить")\n        clear.clicked.connect(self.output.clear)\n        row.addWidget(clear)\n        layout.addLayout(row)\n        self.start()\n\n    def start(self):\n        if self.process is not None:\n            return\n        process = QProcess(self)\n        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)\n        process.readyReadStandardOutput.connect(self.read)\n        process.finished.connect(self.finished)\n        process.errorOccurred.connect(self.error)\n        process.start("powershell.exe", ["-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass"])\n        if not process.waitForStarted(3000):\n            self.append("Не удалось запустить PowerShell.")\n            process.deleteLater()\n            return\n        self.process = process\n        self.append("PowerShell запущен.")\n\n    def run(self):\n        command = self.command.text().strip()\n        if not command:\n            return\n        self.command.clear()\n        if self.process is None:\n            self.append("Терминал не запущен.")\n            return\n        self.append("PS> " + command)\n        self.process.write((command + "\\n").encode("utf-8"))\n\n    def read(self):\n        if self.process is None:\n            return\n        data = bytes(self.process.readAllStandardOutput())\n        self.append(data.decode("utf-8", errors="replace").rstrip())\n\n    def append(self, text):\n        if text:\n            self.output.appendPlainText(text)\n\n    def stop(self):\n        if self.process is None:\n            self.append("Терминал уже остановлен.")\n            return\n        process, self.process = self.process, None\n        process.terminate()\n        if not process.waitForFinished(2000):\n            process.kill()\n        process.deleteLater()\n        self.append("Терминал остановлен.")\n\n    def finished(self):\n        if self.process is not None:\n            self.process = None\n        self.append("PowerShell завершён.")\n\n    def error(self, error):\n        self.append("Ошибка терминала: " + str(error))\n\n    def close(self):\n        self.stop()\n'

def once(text, old, new, name):
    if text.count(old) != 1:
        raise ValueError("Unexpected source in %s: %r" % (name, old[:120]))
    return text.replace(old, new, 1)

def install(root):
    root = root.resolve()
    window_path = root / "ui/main_window.py"
    page_path = root / "ui/terminal_page.py"
    if not window_path.is_file():
        raise SystemExit("Missing file: " + str(window_path))
    if page_path.exists() or "TerminalPage" in window_path.read_text(encoding="utf-8-sig"):
        raise SystemExit("Terminal already installed. No changes made.")
    text = window_path.read_text(encoding="utf-8-sig")
    anchor = None
    for candidate in (
        "self.pages.addWidget(self.scenarios_page",
        "self.pages.addWidget(CommandsPage",
    ):
        position = text.find(candidate)
        if position >= 0:
            end = text.find("\n", position)
            if end < 0:
                raise ValueError("Cannot find end of page line")
            anchor = text[position:end + 1]
            break
    if anchor is None:
        raise SystemExit("Cannot find a safe place to add the terminal page.")
    addition = anchor + "        self.terminal_page = TerminalPage(self)\n        self.pages.addWidget(self.terminal_page)\n"
    text = once(text, anchor, addition, "main_window.py")
    old_labels = None
    for candidate in ('"Чат", "Приложения", "Настройки", "Команды", "Сценарии")', '"Чат", "Приложения", "Настройки", "Команды")'):
        if text.count(candidate) == 1:
            old_labels = candidate
            break
    if old_labels is None:
        raise SystemExit("Cannot find the tab labels.")
    new_labels = old_labels[:-1] + ', "Терминал")'
    text = once(text, old_labels, new_labels, "tab labels")
    marker = "from ui.scenarios_page import ScenariosPage"
    if marker not in text:
        marker = "from ui.commands_page import CommandsPage"
    if marker not in text:
        raise SystemExit("Cannot find an import anchor.")
    text = once(text, marker, marker + "\nfrom ui.terminal_page import TerminalPage", "imports")
    ast.parse(text)
    backup = root / "backups" / ("terminal_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    destination = backup / window_path.relative_to(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(window_path, destination)
    try:
        page_path.write_text(TERMINAL, encoding="utf-8")
        window_path.write_text(text, encoding="utf-8")
    except Exception:
        shutil.copy2(destination, window_path)
        if page_path.exists():
            page_path.unlink()
        raise
    print("Done: terminal installed.")
    print("Backup:", backup)
    print("Build EXE:")
    print("  pyinstaller --clean --noconfirm Rada.spec")
    print("Build installer:")
    print('  & "$env:LOCALAPPDATA\\Programs\\Inno Setup 6\\ISCC.exe" .\\installer\\rada.iss')

if __name__ == "__main__":
    try:
        install(Path(__file__).resolve().parent)
    except SystemExit:
        raise
    except Exception as exc:
        raise SystemExit("Installation stopped: " + str(exc))
