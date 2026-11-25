"""ui/qt.py — один импорт для PyQt6 / PyQt5 / PySide6."""

try:
    from PyQt6.QtCore import (
        QEasingCurve,
        QPropertyAnimation,
        QSize,
        Qt,
        QThread,
        QTimer,
        pyqtProperty,
        pyqtSignal,
    )
    from PyQt6.QtGui import (
        QColor,
        QFont,
        QIcon,
        QKeySequence,
        QPainter,
        QPen,
        QRadialGradient,
    )
    from PyQt6.QtWidgets import (
        QApplication,
        QCheckBox,
        QColorDialog,
        QComboBox,
        QFileDialog,
        QFrame,
        QGraphicsDropShadowEffect,
        QHBoxLayout,
        QInputDialog,
        QKeySequenceEdit,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMessageBox,
        QPushButton,
        QScrollArea,
        QSizePolicy,
        QSlider,
        QStackedWidget,
        QVBoxLayout,
        QWidget,
    )

    QT_LIB = "PyQt6"

except ImportError:
    try:
        from PyQt5.QtCore import (
            QEasingCurve,
            QPropertyAnimation,
            QSize,
            Qt,
            QThread,
            QTimer,
            pyqtProperty,
            pyqtSignal,
        )
        from PyQt5.QtGui import (
            QColor,
            QFont,
            QIcon,
            QKeySequence,
            QPainter,
            QPen,
            QRadialGradient,
        )
        from PyQt5.QtWidgets import (
            QApplication,
            QCheckBox,
            QColorDialog,
            QComboBox,
            QFileDialog,
            QFrame,
            QGraphicsDropShadowEffect,
            QHBoxLayout,
            QInputDialog,
            QKeySequenceEdit,
            QLabel,
            QLineEdit,
            QListWidget,
            QListWidgetItem,
            QMessageBox,
            QPushButton,
            QScrollArea,
            QSizePolicy,
            QSlider,
            QStackedWidget,
            QVBoxLayout,
            QWidget,
        )

        QT_LIB = "PyQt5"

    except ImportError:
        from PySide6.QtCore import (
            QEasingCurve,
            QPropertyAnimation,
            QSize,
            Qt,
            QThread,
            QTimer,
        )
        from PySide6.QtCore import Property as pyqtProperty
        from PySide6.QtCore import Signal as pyqtSignal
        from PySide6.QtGui import (
            QColor,
            QFont,
            QIcon,
            QKeySequence,
            QPainter,
            QPen,
            QRadialGradient,
        )
        from PySide6.QtWidgets import (
            QApplication,
            QCheckBox,
            QColorDialog,
            QComboBox,
            QFileDialog,
            QFrame,
            QGraphicsDropShadowEffect,
            QHBoxLayout,
            QInputDialog,
            QKeySequenceEdit,
            QLabel,
            QLineEdit,
            QListWidget,
            QListWidgetItem,
            QMessageBox,
            QPushButton,
            QScrollArea,
            QSizePolicy,
            QSlider,
            QStackedWidget,
            QVBoxLayout,
            QWidget,
        )

        QT_LIB = "PySide6"

__all__ = [name for name in dir() if not name.startswith("_")]


# Compatibility export for the embedded terminal
try:
    from PyQt6.QtWidgets import QTextEdit
except ImportError:
    try:
        from PyQt5.QtWidgets import QTextEdit
    except ImportError:
        from PySide6.QtWidgets import QTextEdit

# Compatibility export for the embedded terminal
try:
    from PyQt6.QtCore import QProcess
except ImportError:
    try:
        from PyQt5.QtCore import QProcess
    except ImportError:
        from PySide6.QtCore import QProcess

# Compatibility exports for the journal timer and notifications
try:
    from PyQt6.QtWidgets import QSpinBox, QSystemTrayIcon
except ImportError:
    try:
        from PyQt5.QtWidgets import QSpinBox, QSystemTrayIcon
    except ImportError:
        from PySide6.QtWidgets import QSpinBox, QSystemTrayIcon
