"""Add a color picker to the supplied Rada interface, preserving other code."""
from pathlib import Path
from datetime import datetime
import ast
import shutil

FIELD = '        layout.addWidget(self._muted("Цвет акцента"))\n        accent_row = QHBoxLayout()\n        accent_row.setSpacing(10)\n        self.f_accent = QLineEdit(self.s["theme_accent"])\n        self.f_accent.setPlaceholderText("#7c5cff")\n        self.accent_preview = QLabel()\n        self.accent_preview.setFixedSize(36, 36)\n        self.accent_preview.setToolTip("Выбранный цвет")\n        palette_button = QPushButton("Палитра")\n        palette_button.clicked.connect(self._pick_accent)\n        accent_row.addWidget(self.f_accent, 1)\n        accent_row.addWidget(self.accent_preview)\n        accent_row.addWidget(palette_button)\n        layout.addLayout(accent_row)\n        self.f_accent.textChanged.connect(self._preview_accent)\n        self._preview_accent(self.f_accent.text())'
METHODS = '    @staticmethod\n    def _valid_accent(text: str) -> bool:\n        return (\n            len(text) == 7\n            and text.startswith("#")\n            and all(c in "0123456789abcdefABCDEF" for c in text[1:])\n        )\n\n    def _preview_accent(self, text: str):\n        text = text.strip()\n        if not self._valid_accent(text):\n            return\n        color = QColor(text)\n        self.accent_preview.setStyleSheet(\n            f"background-color: {color.name()};"\n            "border: 1px solid #808080; border-radius: 8px;"\n        )\n        self.setStyleSheet(styles.stylesheet(color.name()))\n        if hasattr(self, "orb"):\n            self.orb.accent = QColor(color)\n            self.orb.update()\n\n    def _pick_accent(self):\n        current = QColor(self.f_accent.text().strip())\n        if not current.isValid():\n            current = QColor("#7c5cff")\n        selected = QColorDialog.getColor(current, self, "РАДА — выбор цвета")\n        if selected.isValid():\n            self.f_accent.setText(selected.name())\n\n'
VALIDATION = '        accent = self.f_accent.text().strip()\n        if not self._valid_accent(accent):\n            QMessageBox.warning(\n                self, "РАДА", "Выбери цвет в палитре или введи HEX вида #7c5cff."\n            )\n            return\n'

def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Expected exactly one matching block: " + old[:100])
    return source.replace(old, new, 1)

def main():
    root = Path(__file__).resolve().parent
    window = root / "ui" / "main_window.py"
    qt = root / "ui" / "qt.py"
    if not window.is_file() or not qt.is_file():
        raise SystemExit("Save this script beside main.py, in the project directory.")
    source = window.read_text(encoding="utf-8-sig")
    imports = qt.read_text(encoding="utf-8-sig")
    ast.parse(source)
    ast.parse(imports)
    if "def _pick_accent(" in source:
        raise SystemExit("Color picker methods already exist. No files changed.")
    source = once(source,
        '        self.f_accent = field("Цвет акцента (HEX)", self.s["theme_accent"])', FIELD)
    tree = ast.parse(source)
    qt_import = next(n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "ui.qt")
    if not any(a.name == "QColorDialog" for a in qt_import.names):
        source = once(source, "from ui.qt import (", "from ui.qt import (\n    QColorDialog,")
    source = once(source, "    def _pick_model(self):", METHODS + "    def _pick_model(self):")
    source = once(source, "    def save_settings(self):\n", "    def save_settings(self):\n" + VALIDATION)
    source = once(source,
        '"theme_accent": self.f_accent.text().strip() or "#7c5cff",',
        '"theme_accent": accent.lower(),')
    lines = imports.splitlines(keepends=True)
    additions = []
    for node in ast.walk(ast.parse(imports)):
        if isinstance(node, ast.ImportFrom) and node.module in (
            "PyQt6.QtWidgets", "PyQt5.QtWidgets", "PySide6.QtWidgets"
        ) and not any(a.name == "QColorDialog" for a in node.names):
            indent = " " * node.col_offset
            module = node.module
            additions.append((node.end_lineno, indent + "from " + module + " import QColorDialog\n"))
    for index, text in sorted(additions, reverse=True):
        lines.insert(index, text)
    imports = "".join(lines)
    ast.parse(source)
    ast.parse(imports)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    for path in (window, qt):
        shutil.copy2(path, path.with_name(path.name + "." + stamp + ".bak"))
    qt.write_text(imports, encoding="utf-8")
    window.write_text(source, encoding="utf-8")
    print("Palette installed. Backups created beside both source files.")
    print("Run python main.py from:", root)

if __name__ == "__main__":
    main()
