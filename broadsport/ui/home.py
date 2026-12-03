"""Menu inicial: um cartão por desporto registado (broadsport/sports/*)."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from broadsport.core.sports import all_sports

from .widgets import Card, button, label


class HomePage(QWidget):
    sport_chosen = Signal(str)
    open_settings = Signal()
    open_tests = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("Page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 30, 40, 30)
        top = QHBoxLayout()
        title = QVBoxLayout()
        title.addWidget(label("BROADSport", "H1"))
        title.addWidget(label("Escolha o desporto para começar", "Muted"))
        top.addLayout(title)
        top.addStretch()
        top.addWidget(button("Testes de sinal (barras + 1 kHz)", self.open_tests.emit))
        top.addWidget(button("⚙  Hardware e definições", self.open_settings.emit))
        lay.addLayout(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("Page")
        grid = QGridLayout(inner)
        grid.setSpacing(18)
        cols = 4
        for i, sport in enumerate(all_sports()):
            inf = sport.info
            card = Card(inf.icon, inf.name, inf.description, inf.color, inf.ready)
            card.clicked.connect(lambda sid=inf.id: self.sport_chosen.emit(sid))
            grid.addWidget(card, i // cols, i % cols)
        grid.setRowStretch(grid.rowCount(), 1)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
