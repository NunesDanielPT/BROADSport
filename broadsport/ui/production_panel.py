"""Painel "Produção": árbitro, comentadores, identificação do veículo e drone (TAKE/CLEAR).

Comum a todos os desportos. Os nomes ficam guardados nas definições (settings.production),
por isso no dia seguinte já estão preenchidos. O nome do OBVAN é o mesmo da aba Testes.
"""

from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QGroupBox, QGridLayout, QLineEdit, QVBoxLayout

from broadsport.core.settings import save_settings
from broadsport.overlays.production import ALL_PRODUCTION_OVERLAYS

from .widgets import OverlayButton


class ProductionPanel(QGroupBox):
    def __init__(self, engine):
        super().__init__("Produção (árbitro, comentadores, identificação)")
        self.engine = engine
        self.mgr = engine.overlays
        for cls in ALL_PRODUCTION_OVERLAYS:
            if self.mgr.get(cls.id) is None:
                self.mgr.add(cls())
        pr = engine.settings.production
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.referee = QLineEdit(pr.referee)
        self.referee_role = QLineEdit(pr.referee_role)
        self.c1, self.c2 = QLineEdit(pr.commentator1), QLineEdit(pr.commentator2)
        self.obvan = QLineEdit(pr.obvan)
        self.obvan.setPlaceholderText("ex.: OBVAN 3 / CARRO DE EXTERIORES")
        self.line2 = QLineEdit(pr.ident_line)
        self.line2.setPlaceholderText("evento / local")
        self.drone = QLineEdit("IMAGEM DE DRONE")
        for label_, w in (("Árbitro", self.referee), ("Função", self.referee_role), ("Comentador 1", self.c1),
                          ("Comentador 2", self.c2), ("Veículo (OBVAN)", self.obvan), ("Linha 2", self.line2),
                          ("Texto drone", self.drone)):
            form.addRow(label_, w)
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
        self._push()

    def _changed(self):
        pr = self.engine.settings.production
        pr.referee, pr.referee_role = self.referee.text().strip(), self.referee_role.text().strip()
        pr.commentator1, pr.commentator2 = self.c1.text().strip(), self.c2.text().strip()
        pr.obvan, pr.ident_line = self.obvan.text().strip(), self.line2.text().strip()
        try:
            save_settings(self.engine.settings)
        except OSError:
            pass
        self._push()

    def _push(self):
        pr = self.engine.settings.production
        self.mgr.get("referee").update_data(name=pr.referee, role=pr.referee_role)
        self.mgr.get("commentators").update_data(names=[pr.commentator1, pr.commentator2])
        self.mgr.get("ident").update_data(obvan=pr.obvan, line2=pr.ident_line, line3=pr.ident_line3)
        self.mgr.get("drone").update_data(text=self.drone.text())

    def sync_from_settings(self):
        """Volta a ler os nomes das definições (ex.: o jogo que foi para o LIVE trouxe outro árbitro)."""
        pr = self.engine.settings.production
        for w, value in ((self.referee, pr.referee), (self.referee_role, pr.referee_role), (self.c1, pr.commentator1),
                         (self.c2, pr.commentator2), (self.obvan, pr.obvan), (self.line2, pr.ident_line)):
            if w.text() != value:
                w.setText(value)
        self._push()

    def showEvent(self, ev):
        self.sync_from_settings()
        super().showEvent(ev)

    def refresh(self):
        for b in self.buttons:
            b.refresh()
