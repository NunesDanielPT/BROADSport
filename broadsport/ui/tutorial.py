"""Tutorial de primeira utilização.

Por agora está vazio (estrutura pronta). Para acrescentar passos, edite a lista
STEPS: cada passo tem título, texto e (opcional) caminho de uma imagem.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from .widgets import button, label

# (título, texto, imagem opcional em assets/tutorial/...)
STEPS: list[tuple[str, str, str | None]] = [
    # ("Bem-vindo ao BROADSport", "Neste tutorial vai aprender a ...", None),
]


class TutorialPage(QWidget):
    finished = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("Page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(60, 40, 60, 40)
        lay.addWidget(label("Como usar o BROADSport", "H1"))
        self.stack = QStackedWidget()
        if not STEPS:
            empty = QWidget()
            el = QVBoxLayout(empty)
            el.addStretch()
            msg = label("O tutorial ainda está a ser preparado.\nPode continuar para configurar o software.",
                        "Muted", wrap=True)
            msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
            el.addWidget(msg)
            el.addStretch()
            self.stack.addWidget(empty)
        for title, body, img in STEPS:
            page = QWidget()
            pl = QVBoxLayout(page)
            pl.addWidget(label(title, "H2"))
            if img:
                pic = label("")
                pic.setPixmap(QPixmap(img).scaledToWidth(900, Qt.TransformationMode.SmoothTransformation))
                pl.addWidget(pic)
            pl.addWidget(label(body, wrap=True))
            pl.addStretch()
            self.stack.addWidget(page)
        lay.addWidget(self.stack, 1)
        nav = QHBoxLayout()
        self.back = button("◀ Anterior", lambda: self._go(-1))
        self.next = button("Seguinte ▶", lambda: self._go(1), "Primary")
        skip = button("Saltar tutorial", self.finished.emit)
        nav.addWidget(skip)
        nav.addStretch()
        nav.addWidget(self.back)
        nav.addWidget(self.next)
        lay.addLayout(nav)
        self._update()

    def _go(self, delta: int):
        i = self.stack.currentIndex() + delta
        if i >= self.stack.count():
            self.finished.emit()
            return
        self.stack.setCurrentIndex(max(0, i))
        self._update()

    def _update(self):
        last = self.stack.currentIndex() == self.stack.count() - 1
        self.next.setText("Começar ▶" if last else "Seguinte ▶")
        self.back.setEnabled(self.stack.currentIndex() > 0)
