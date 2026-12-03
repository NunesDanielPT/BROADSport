"""Uma só QApplication para todos os testes (os de interface precisam de QApplication, não basta QGuiApplication)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication([])
except ImportError:      # sem PySide6: os testes que precisam dele saltam sozinhos
    _app = None
