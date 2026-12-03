"""Live ▸ "Produção" do futebol: árbitro, comentadores, identificação e drone.

Ao contrário do ténis (árbitro de cadeira, nomes nas definições gerais), aqui tudo vem do JOGO
que está no LIVE: o árbitro e os comentadores escritos na preparação (Jogo ▸ Equipa de
arbitragem / Comentadores) e a 2.ª linha da identificação com a competição e a jornada.
O que se mudar aqui fica gravado nesse jogo. Só o nome do veículo (OBVAN) é comum a todos.
"""

from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QGridLayout, QGroupBox, QLineEdit, QVBoxLayout

from broadsport.core.settings import save_settings
from broadsport.overlays.production import ALL_PRODUCTION_OVERLAYS
from broadsport.ui.widgets import OverlayButton, label


class FootballProductionPanel(QGroupBox):
    def __init__(self, engine, save_setup):
        super().__init__("Produção (árbitro, comentadores, identificação)")
        self.engine = engine
        self.mgr = engine.overlays
        self.save_setup = save_setup          # grava o setup do jogo (live_view)
        self.setup: dict = {}
        for cls in ALL_PRODUCTION_OVERLAYS:
            if self.mgr.get(cls.id) is None:
                self.mgr.add(cls())
        lay = QVBoxLayout(self)
        lay.addWidget(label("Vem da preparação deste jogo; o que mudar aqui fica gravado no jogo. A equipa de "
                            "arbitragem completa está no botão \"Equipa de arbitragem\".", "Muted", wrap=True))
        form = QFormLayout()
        self.referee, self.c1, self.c2 = QLineEdit(), QLineEdit(), QLineEdit()
        self.obvan, self.line2 = QLineEdit(engine.settings.production.obvan), QLineEdit()
        self.obvan.setPlaceholderText("ex.: OBVAN 3 (igual em todos os jogos)")
        self.line2.setPlaceholderText("competição · jornada · estádio")
        self.drone = QLineEdit("IMAGEM DE DRONE")
        for text_, w in (("Árbitro", self.referee), ("Comentador 1", self.c1), ("Comentador 2", self.c2),
                         ("Veículo (OBVAN)", self.obvan), ("Linha 2", self.line2), ("Texto drone", self.drone)):
            form.addRow(text_, w)
            w.editingFinished.connect(self._changed)
        lay.addLayout(form)
        grid = QGridLayout()
        self.buttons = []
        for i, (text_, oid) in enumerate((("Árbitro", "referee"), ("Comentadores", "commentators"),
                                          ("Identificação", "ident"), ("Drone", "drone"))):
            b = OverlayButton(text_, oid, self.mgr, self._push)
            self.buttons.append(b)
            grid.addWidget(b, i // 2, i % 2)
        lay.addLayout(grid)

    def load(self, setup: dict) -> None:
        self.setup = setup
        s = setup
        default_line2 = " · ".join(x for x in (s.get("competition"), s.get("round"), s.get("stadium")) if x)
        for w, v in ((self.referee, s.get("referee", "")), (self.c1, s.get("commentator1", "")),
                     (self.c2, s.get("commentator2", "")), (self.line2, s.get("ident_line") or default_line2),
                     (self.obvan, self.engine.settings.production.obvan)):
            w.setText(v or "")
        self._push()

    def _changed(self):
        s = self.setup
        s["referee"], s["commentator1"], s["commentator2"] = (self.referee.text().strip(), self.c1.text().strip(),
                                                              self.c2.text().strip())
        s["ident_line"] = self.line2.text().strip()
        pr = self.engine.settings.production
        if pr.obvan != self.obvan.text().strip():
            pr.obvan = self.obvan.text().strip()
            try:
                save_settings(self.engine.settings)
            except OSError:
                pass
        self.save_setup(s)
        self._push()

    def _push(self):
        self.mgr.get("referee").update_data(name=self.referee.text().strip(), role="Árbitro")
        self.mgr.get("commentators").update_data(names=[self.c1.text().strip(), self.c2.text().strip()])
        self.mgr.get("ident").update_data(obvan=self.obvan.text().strip(), line2=self.line2.text().strip(), line3="")
        self.mgr.get("drone").update_data(text=self.drone.text())

    def refresh(self):
        for b in self.buttons:
            b.refresh()
