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

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QRadioButton, QVBoxLayout, QWidget)

from broadsport.ui.widgets import button, label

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
        # logótipo do evento (fica guardado no torneio: todos os jogos do OPEN BELÉM usam o mesmo)
        row = QHBoxLayout()
        self.logo_view = QLabel()
        self.logo_view.setFixedSize(150, 60)
        self.logo_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_view.setStyleSheet("border: 1px dashed #3A4556; border-radius: 4px;")
        row.addWidget(self.logo_view)
        row.addWidget(button("Escolher logótipo…", self._pick_logo,
                             tooltip="PNG com transparência fica melhor. Aparece no P vs P, no torneio/ronda "
                                     "e nos seus grafismos (camada LOGO)."))
        row.addWidget(button("✕", self._clear_logo, tooltip="Tirar o logótipo"))
        row.addStretch()
        f.addRow("Logótipo do evento", _wrap(row))
        self.tournament.currentTextChanged.connect(lambda *_: self._show_logo())
        f.addRow("Ronda", self.round)
        f.addRow("Campo", self.court)
        f.addRow("Hora / ordem", self.scheduled)
        self.gfx_preset = QComboBox()
        self.gfx_preset.setToolTip("Ao ir para o LIVE, os botões passam a usar os grafismos deste preset")
        self.gfx_preset.currentIndexChanged.connect(self._emit)
        f.addRow("Preset de grafismo", self.gfx_preset)
        self.multiview_items: list[str] = []
        self.mv_btn = button("Multiview deste jogo…", self._choose_multiview,
                             tooltip="O que aparece no multiview quando este jogo estiver no Live")
        self.mv_info = label("", "Muted")
        mrow = QHBoxLayout()
        mrow.addWidget(self.mv_btn)
        mrow.addWidget(self.mv_info, 1)
        f.addRow("Multiview", _wrap(mrow))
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
                            (self.near_a, self.near_b, "No LADO 1 no início (tracking)")):
            row = QHBoxLayout()
            row.addWidget(a)
            row.addWidget(b)
            a.setChecked(True)
            a.toggled.connect(self._emit)
            f.addRow(title, _wrap(row))
        g.layout().addRow(label("LADO 1 / LADO 2 vêm da calibração (Preparação ▸ Tracking). Nas mudanças de "
                                "campo o programa troca sozinho.", "Muted", wrap=True))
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
        self._show_logo()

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
            self._show_logo()
            self.round.setCurrentText(setup.get("round", ""))
            self.court.setText(setup.get("court", ""))
            self.scheduled.setText(setup.get("scheduled", ""))
            self.multiview_items = list(setup.get("multiview") or [])
            self._mv_text()
            gp = setup.get("graphics_preset", "")
            if gp and self.gfx_preset.findData(gp) < 0:
                self.gfx_preset.addItem(f"⚠ {gp}", gp)
            self.gfx_preset.setCurrentIndex(max(0, self.gfx_preset.findData(gp)))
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

    # -- logótipo ----------------------------------------------------------------------
    def _show_logo(self):
        path = self.db.tournament_logo(self.tournament.currentText().strip())
        pix = QPixmap(path) if path else QPixmap()
        if pix.isNull():
            self.logo_view.setPixmap(QPixmap())
            self.logo_view.setText("sem logótipo")
        else:
            self.logo_view.setPixmap(pix.scaled(self.logo_view.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation))

    def _pick_logo(self):
        name = self.tournament.currentText().strip()
        if not name:
            self.logo_view.setText("escreva o torneio")
            return
        path, _ = QFileDialog.getOpenFileName(self, f"Logótipo — {name}", "",
                                              "Imagens (*.png *.jpg *.jpeg *.svg *.webp *.bmp)")
        if path:
            self.db.set_tournament_logo(name, path)
            self._show_logo()
            self._emit()

    def _clear_logo(self):
        name = self.tournament.currentText().strip()
        if name:
            self.db.set_tournament_logo(name, "")
            self._show_logo()
            self._emit()

    def setup(self) -> dict:
        return {
            "seeds": [s.text().strip() for s in self.seed],
            "tournament": self.tournament.currentText().strip(),
            "round": self.round.currentText().strip(),
            "court": self.court.text().strip(),
            "scheduled": self.scheduled.text().strip(),
            "graphics_preset": self.gfx_preset.currentData() or "",
            "multiview": list(self.multiview_items),
            "preset": self.preset.currentData(),
            "first_server": 0 if self.first_a.isChecked() else 1,
            "a_near": self.near_a.isChecked(),
            "referee": self.referee.text().strip(),
            "referee_role": self.referee_role.text().strip(),
            "commentators": [self.c1.text().strip(), self.c2.text().strip()],
        }

    def _mv_text(self):
        n = len(self.multiview_items)
        self.mv_info.setText(f"{n} quadros escolhidos" if n else "o mesmo de sempre (Saídas ▸ multiview)")

    def _choose_multiview(self):
        from broadsport.ui.multiview_choose import MultiviewChooser

        engine = getattr(self, "engine", None)
        if engine is None:
            return
        dlg = MultiviewChooser(engine, self.multiview_items or engine.settings.multiview.items, self,
                               "Multiview deste jogo")
        if dlg.exec():
            self.multiview_items = dlg.chosen()
            self._mv_text()
            self._emit()

    def set_graphics_presets(self, names: list[str]):
        cur = self.gfx_preset.currentData() or ""
        self.gfx_preset.blockSignals(True)
        self.gfx_preset.clear()
        self.gfx_preset.addItem("(o que estiver escolhido no separador Grafismos)", "")
        for n in names:
            self.gfx_preset.addItem(n, n)
        self.gfx_preset.setCurrentIndex(max(0, self.gfx_preset.findData(cur)))
        self.gfx_preset.blockSignals(False)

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
