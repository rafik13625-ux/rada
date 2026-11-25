"""Embedded PowerShell terminal for Rada."""
from ui.qt import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, QTextEdit, QProcess, Qt

class TerminalPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Терминал PowerShell. Команды выполняются на этом компьютере.")
        layout.addWidget(self.output, 1)
        row = QHBoxLayout()
        self.command = QLineEdit()
        self.command.setPlaceholderText("Введите команду PowerShell и нажмите Enter")
        self.command.returnPressed.connect(self.run)
        row.addWidget(self.command, 1)
        stop = QPushButton("Стоп")
        stop.clicked.connect(self.stop)
        row.addWidget(stop)
        clear = QPushButton("Очистить")
        clear.clicked.connect(self.output.clear)
        row.addWidget(clear)
        layout.addLayout(row)
        self.start()

    def start(self):
        if self.process is not None:
            return
        process = QProcess(self)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.readyReadStandardOutput.connect(self.read)
        process.finished.connect(self.finished)
        process.errorOccurred.connect(self.error)
        process.start("powershell.exe", ["-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass"])
        if not process.waitForStarted(3000):
            self.append("Не удалось запустить PowerShell.")
            process.deleteLater()
            return
        self.process = process
        self.append("PowerShell запущен.")

    def run(self):
        command = self.command.text().strip()
        if not command:
            return
        self.command.clear()
        if self.process is None:
            self.append("Терминал не запущен.")
            return
        self.append("PS> " + command)
        self.process.write((command + "\n").encode("utf-8"))

    def read(self):
        if self.process is None:
            return
        data = bytes(self.process.readAllStandardOutput())
        self.append(data.decode("utf-8", errors="replace").rstrip())

    def append(self, text):
        if text:
            self.output.append(text)

    def stop(self):
        if self.process is None:
            self.append("Терминал уже остановлен.")
            return
        process, self.process = self.process, None
        process.terminate()
        if not process.waitForFinished(2000):
            process.kill()
        process.deleteLater()
        self.append("Терминал остановлен.")

    def finished(self):
        if self.process is not None:
            self.process = None
        self.append("PowerShell завершён.")

    def error(self, error):
        self.append("Ошибка терминала: " + str(error))

    def close(self):
        self.stop()


