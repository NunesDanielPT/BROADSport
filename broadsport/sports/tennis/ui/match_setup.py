"""Formulário de preparação de UM jogo (ténis/padel).

Tudo o que se configura antes de ir para o ar: jogadores, cabeças de série, torneio,
ronda, campo, hora, formato, quem serve, quem começa perto da câmara, árbitro e
comentadores. Guarda-se na base de dados (coluna `setup` do jogo), por isso pode
preparar-se o dia inteiro de manhã.

    form.load(setup, player_a, player_b)   -> mostra um jogo
    form.setup()                           -> dict para gravar
    form.player_ids()                      -> (id A, id B)
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLineEdit, QRadioButton, QVBoxLayout, QWidget

from broadsport.ui.widgets import label

from ..data.database import TennisDatabase
from .player_picker import PlayerPicker

ROUNDS = ["", "1.ª ronda", "2.ª ronda", "3.ª ronda", "Oitavos de final", "Quartos de final", "Meias-finais", "Final",
          "Qualifying"]


class MatchSetupForm(QWidget):
    changed = Signal()   # qualquer alteração (a vista de preparação grava sozinha)

    def __init__(self, db: TennisDatabase, presets: dict, default_preset: str):
        super().__init__()
        self.db, self.presets, self.default_preset = db, presets, default_preset
        self._loading = False
        lay = QVBoxLayout(self)

        g = QGroupBox("Jogadores")
        gl = QVBoxLayout(g)
        self.pick = [PlayerPicker(db, "Jogador A", self._emit), PlayerPicker(db, "Jogador B", self._emit)]
        for i, p in enumerate(self.pick):
            gl.addWidget(label("Jogador A (azul)" if i == 0 else "Jogador B (laranja)"))
            gl.addWidget(p)
        seeds = QHBoxLayout()
        self.seed = [QLineEdit(), QLineEdit()]
        for i, s in enumerate(self.seed):
            s.setPlaceholderText("Cabeça de série A" if i == 0 else "Cabeça de série B")
            s.textChanged.connect(self._emit)
            seeds.addWidget(s)
        gl.addLayout(seeds)
        lay.addWidget(g)

        g = QGroupBox("Torneio")
        f = QFormLayout(g)
        self.tournament = QComboBox()
        self.tournament.setEditable(True)
        self.round = QComboBox()
        self.round.setEditable(True)
        self.round.addItems(ROUNDS)
        self.court = QLineEdit()
        self.scheduled = QLineEdit()
        self.scheduled.setPlaceholderText("ex.: 14:30 / 2.º jogo")
        for w in (self.tournament, self.round):
            w.currentTextChanged.connect(self._emit)
        for w in (self.court, self.scheduled):
            w.textChanged.connect(self._emit)
        f.addRow("Torneio", self.tournament)
        f.addRow("Ronda", self.round)
        f.addRow("Campo", self.court)
        f.addRow("Hora / ordem", self.scheduled)
        lay.addWidget(g)

        g = QGroupBox("Formato e início")
        f = QFormLayout(g)
        self.preset = QComboBox()
        for k, fmt in presets.items():
            self.preset.addItem(fmt.name, k)
        self.preset.currentIndexChanged.connect(self._emit)
        f.addRow("Formato", self.preset)
        self.first_a, self.first_b = QRadioButton("A"), QRadioButton("B")
        self.near_a, self.near_b = QRadioButton("A"), QRadioButton("B")
        for a, b, title in ((self.first_a, self.first_b, "Primeiro a servir"),
                            (self.near_a, self.near_b, "Perto da câmara no início")):
            row = QHBoxLayout()
            row.addWidget(a)
            row.addWidget(b)
            a.setChecked(True)
            a.toggled.connect(self._emit)
            f.addRow(title, _wrap(row))
        lay.addWidget(g)

        g = QGroupBox("Produção deste jogo")
        f = QFormLayout(g)
        self.referee, self.referee_role = QLineEdit(), QLineEdit()
        self.referee_role.setPlaceholderText("Árbitro de cadeira")
        self.c1, self.c2 = QLineEdit(), QLineEdit()
        for title, w in (("Árbitro", self.referee), ("Função", self.referee_role), ("Comentador 1", self.c1),
                         ("Comentador 2", self.c2)):
            w.textChanged.connect(self._emit)
            f.addRow(title, w)
        lay.addWidget(g)
        lay.addStretch()
        self.reload_tournaments()

    def reload_tournaments(self):
        current = self.tournament.currentText()
        self.tournament.blockSignals(True)
        self.tournament.clear()
        self.tournament.addItems([""] + [t["name"] for t in self.db.tournaments()])
        self.tournament.setCurrentText(current)
        self.tournament.blockSignals(False)

    # -- ler / escrever ----------------------------------------------------------------
    def load(self, setup: dict, player_a: dict | None, player_b: dict | None) -> None:
        self._loading = True
        try:
            self.pick[0].set_player(player_a)
            self.pick[1].set_player(player_b)
            seeds = setup.get("seeds") or ["", ""]
            for w, v in zip(self.seed, seeds):
                w.setText(v)
            self.tournament.setCurrentText(setup.get("tournament", ""))
            self.round.setCurrentText(setup.get("round", ""))
            self.court.setText(setup.get("court", ""))
            self.scheduled.setText(setup.get("scheduled", ""))
            i = self.preset.findData(setup.get("preset") or self.default_preset)
            self.preset.setCurrentIndex(max(0, i))
            (self.first_a if setup.get("first_server", 0) == 0 else self.first_b).setChecked(True)
            (self.near_a if setup.get("a_near", True) else self.near_b).setChecked(True)
            self.referee.setText(setup.get("referee", ""))
            self.referee_role.setText(setup.get("referee_role", ""))
            c = (setup.get("commentators") or []) + ["", ""]
            self.c1.setText(c[0])
            self.c2.setText(c[1])
        finally:
            self._loading = False

    def setup(self) -> dict:
        return {
            "seeds": [s.text().strip() for s in self.seed],
            "tournament": self.tournament.currentText().strip(),
            "round": self.round.currentText().strip(),
            "court": self.court.text().strip(),
            "scheduled": self.scheduled.text().strip(),
            "preset": self.preset.currentData(),
            "first_server": 0 if self.first_a.isChecked() else 1,
            "a_near": self.near_a.isChecked(),
            "referee": self.referee.text().strip(),
            "referee_role": self.referee_role.text().strip(),
            "commentators": [self.c1.text().strip(), self.c2.text().strip()],
        }

    def player_ids(self) -> tuple[int | None, int | None]:
        return self.pick[0].player.get("id"), self.pick[1].player.get("id")

    def _emit(self, *_):
        if not self._loading:
            self.changed.emit()


def _wrap(layout) -> QWidget:
    w = QWidget()
    layout.setContentsMargins(0, 0, 0, 0)
    w.setLayout(layout)
    return w
