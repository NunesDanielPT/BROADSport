"""Preparação de UM jogo de futebol: equipas, onzes e esquemas, competição, árbitros, comentadores,
patrocinadores, relógio e estilo de grafismo. Grava sozinho (setup do jogo na base de dados).

    form.load(setup, home_id, away_id)  /  form.setup()  /  form.team_ids()
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QFormLayout, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QSpinBox, QVBoxLayout,
                               QWidget)

from broadsport.ui.widgets import button, label

from ..data.database import FootballDatabase, lineup_entry
from ..engine.rules import PRESETS
from ..graphics.formations import FORMATIONS, auto_xi

ROUNDS = ["", "Jornada 1", "Fase de liga", "Oitavos de final", "Quartos de final", "Meias-finais", "Final",
          "Particular"]


class LineupEditor(QGroupBox):
    """Onze e suplentes de uma equipa: arrastar entre listas ou usar os botões."""

    changed = Signal()

    def __init__(self, title: str, db: FootballDatabase):
        super().__init__(title)
        self.db = db
        self.team_id = None
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.team = QComboBox()
        self.team.currentIndexChanged.connect(self._team_changed)
        top.addWidget(self.team, 2)
        self.formation = QComboBox()
        self.formation.setEditable(True)
        self.formation.addItems(FORMATIONS)
        self.formation.currentTextChanged.connect(lambda *_: self.changed.emit())
        top.addWidget(label("Esquema"))
        top.addWidget(self.formation, 1)
        lay.addLayout(top)
        self.coach = QLineEdit()
        self.coach.setPlaceholderText("Treinador (vazio = o da ficha da equipa)")
        self.coach.textChanged.connect(lambda *_: self.changed.emit())
        lay.addWidget(self.coach)
        grid = QGridLayout()
        self.xi, self.bench, self.squad = QListWidget(), QListWidget(), QListWidget()
        for lw in (self.xi, self.bench, self.squad):
            lw.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            lw.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
            lw.setDefaultDropAction(Qt.DropAction.MoveAction)
            lw.model().rowsInserted.connect(lambda *_: self._emit_later())
            lw.model().rowsRemoved.connect(lambda *_: self._emit_later())
        self.xi_title = label("Onze inicial (0/11)", "H2")
        grid.addWidget(self.xi_title, 0, 0)
        grid.addWidget(label("Suplentes", "H2"), 0, 1)
        grid.addWidget(label("Resto do plantel", "H2"), 0, 2)
        grid.addWidget(self.xi, 1, 0)
        grid.addWidget(self.bench, 1, 1)
        grid.addWidget(self.squad, 1, 2)
        lay.addLayout(grid, 1)
        row = QHBoxLayout()
        row.addWidget(button("Onze automático", self._auto, tooltip="GR + linhas do esquema, pelas posições"))
        row.addWidget(button("▲", lambda: self._move(-1)))
        row.addWidget(button("▼", lambda: self._move(1)))
        row.addWidget(button("→ Onze", lambda: self._send(self.xi)))
        row.addWidget(button("→ Suplentes", lambda: self._send(self.bench)))
        row.addWidget(button("→ Plantel", lambda: self._send(self.squad)))
        row.addStretch()
        lay.addLayout(row)
        lay.addWidget(label("No onze, a ordem conta para o esquema: GR, defesas (da direita para a esquerda), "
                            "médios e avançados. Arraste entre listas ou use os botões.", "Muted", wrap=True))
        self._loading = False
        self._squad_cache: dict[int, dict] = {}
        self.bench_size = 12           # muda com as regras do jogo (Liga Portugal: 9)

    def _emit_later(self):
        if not self._loading:
            self.xi_title.setText(f"Onze inicial ({self.xi.count()}/11)")
            self.changed.emit()

    def reload_teams(self, keep=None):
        keep = keep if keep is not None else self.team.currentData()
        self.team.blockSignals(True)
        self.team.clear()
        self.team.addItem("— escolha a equipa —", None)
        for t in self.db.teams():
            it_label = f"{t['short_name'] or ''}  {t['name']}"
            self.team.addItem(it_label, t["id"])
            if t.get("logo"):
                self.team.setItemIcon(self.team.count() - 1, QPixmap(t["logo"]))
        self.team.setCurrentIndex(max(0, self.team.findData(keep)))
        self.team.blockSignals(False)
        self.team_id = self.team.currentData()

    def _team_changed(self, *_):
        self.team_id = self.team.currentData()
        self.load_lineup({})
        if self.team_id:
            self._auto()
        self.changed.emit()

    def _item(self, p: dict) -> QListWidgetItem:
        it = QListWidgetItem(f"{p.get('number') or '':>3}  {p.get('short_name') or p.get('last_name')}  "
                             f"[{p.get('position')}]" + ("  (C)" if p.get("captain") else ""))
        it.setData(Qt.ItemDataRole.UserRole, p["id"])
        return it

    def load_lineup(self, lu: dict):
        self._loading = True
        squad = self.db.players(self.team_id, active_only=True) if self.team_id else []
        self._squad_cache = {p["id"]: p for p in squad}
        for lw in (self.xi, self.bench, self.squad):
            lw.clear()
        xi_ids = [e.get("id") for e in lu.get("starting", [])]
        bench_ids = [e.get("id") for e in lu.get("bench", [])]
        for pid in xi_ids:
            if pid in self._squad_cache:
                self.xi.addItem(self._item(self._squad_cache[pid]))
        for pid in bench_ids:
            if pid in self._squad_cache:
                self.bench.addItem(self._item(self._squad_cache[pid]))
        for p in squad:
            if p["id"] not in xi_ids and p["id"] not in bench_ids:
                self.squad.addItem(self._item(p))
        self.formation.setCurrentText(lu.get("formation") or "4-3-3")
        self.coach.setText(lu.get("coach", ""))
        self._loading = False
        self.xi_title.setText(f"Onze inicial ({self.xi.count()}/11)")

    def lineup(self, bench_size: int = 12) -> dict:
        def ids(lw):
            return [lw.item(i).data(Qt.ItemDataRole.UserRole) for i in range(lw.count())]
        sq = self._squad_cache
        return {"formation": self.formation.currentText().strip() or "4-3-3",
                "starting": [lineup_entry(sq[i]) for i in ids(self.xi) if i in sq][:11],
                "bench": [lineup_entry(sq[i]) for i in ids(self.bench) if i in sq][:bench_size],
                "coach": self.coach.text().strip()}

    def _auto(self):
        if not self.team_id:
            return
        squad = self.db.players(self.team_id, active_only=True)
        xi, rest = auto_xi(squad, self.formation.currentText())
        self.load_lineup({"formation": self.formation.currentText(), "coach": self.coach.text(),
                          "starting": [{"id": p["id"]} for p in xi],
                          "bench": [{"id": p["id"]} for p in rest[:self.bench_size]]})
        self.changed.emit()

    def _move(self, d: int):
        lw = next((w for w in (self.xi, self.bench, self.squad) if w.hasFocus() or w.selectedItems()), self.xi)
        r = lw.currentRow()
        if r < 0 or not 0 <= r + d < lw.count():
            return
        self._loading = True
        it = lw.takeItem(r)
        lw.insertItem(r + d, it)
        lw.setCurrentRow(r + d)
        self._loading = False
        self.changed.emit()

    def _send(self, target: QListWidget):
        self._loading = True
        for lw in (self.xi, self.bench, self.squad):
            if lw is target:
                continue
            for it in lw.selectedItems():
                target.addItem(lw.takeItem(lw.row(it)))
        self._loading = False
        self.xi_title.setText(f"Onze inicial ({self.xi.count()}/11)")
        self.changed.emit()


class FootballMatchForm(QWidget):
    changed = Signal()

    def __init__(self, db: FootballDatabase):
        super().__init__()
        self.db = db
        self._loading = False
        self.sponsors: list[str] = []
        self.multiview_items: list[str] = []
        lay = QVBoxLayout(self)

        g = QGroupBox("Jogo")
        f = QFormLayout(g)
        self.competition = QComboBox()
        self.competition.setEditable(True)
        self.competition.currentTextChanged.connect(lambda *_: (self._show_comp_logo(), self._emit()))
        crow = QHBoxLayout()
        crow.addWidget(self.competition, 1)
        self.comp_logo = QLabel()
        self.comp_logo.setFixedSize(70, 40)
        self.comp_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        crow.addWidget(self.comp_logo)
        crow.addWidget(button("Logótipo da competição…", self._pick_comp_logo))
        f.addRow("Competição", _wrap(crow))
        self.round = QComboBox()
        self.round.setEditable(True)
        self.round.addItems(ROUNDS)
        self.round.currentTextChanged.connect(self._emit)
        f.addRow("Jornada / fase", self.round)
        self.stadium, self.date = QLineEdit(), QLineEdit()
        self.date.setPlaceholderText("ex.: 03/12/2026 20:15")
        for w in (self.stadium, self.date):
            w.textChanged.connect(self._emit)
        f.addRow("Estádio", self.stadium)
        f.addRow("Data / hora", self.date)
        self.rules = QComboBox()
        for k, r in PRESETS.items():
            self.rules.addItem(r.name, k)
        self.rules.currentIndexChanged.connect(self._rules_changed)
        f.addRow("Regras", self.rules)
        lay.addWidget(g)

        teams = QHBoxLayout()
        self.lineups = [LineupEditor("Equipa da casa", db), LineupEditor("Equipa visitante", db)]
        for le in self.lineups:
            le.changed.connect(self._lineup_changed)
            le.setMinimumHeight(430)
            teams.addWidget(le)
        lay.addLayout(teams)

        g = QGroupBox("Equipa de arbitragem e comentadores")
        f = QGridLayout(g)
        self.off = {}
        for i, (key, title) in enumerate((("referee", "Árbitro"), ("assistant1", "Assistente 1"),
                                          ("assistant2", "Assistente 2"), ("fourth", "4.º árbitro"),
                                          ("var", "VAR"), ("avar", "AVAR"), ("commentator1", "Comentador 1"),
                                          ("commentator2", "Comentador 2"))):
            w = QLineEdit()
            w.textChanged.connect(self._emit)
            self.off[key] = w
            f.addWidget(label(title), i // 2, (i % 2) * 2)
            f.addWidget(w, i // 2, (i % 2) * 2 + 1)
        lay.addWidget(g)

        g = QGroupBox("Grafismo, patrocinadores e relógio")
        f = QFormLayout(g)
        self.style = QComboBox()
        self.style.addItem("Detalhado — logótipos, fotos, cores e mais informação", "detalhado")
        self.style.addItem("Simples — só o número e o nome", "simples")
        self.style.currentIndexChanged.connect(self._emit)
        f.addRow("Estilo dos grafismos", self.style)
        srow = QHBoxLayout()
        self.sp_info = label("", "Muted")
        srow.addWidget(button("Escolher logótipos…", self._pick_sponsors))
        srow.addWidget(button("Limpar", self._clear_sponsors))
        self.sp_secs = QSpinBox()
        self.sp_secs.setRange(2, 60)
        self.sp_secs.setSuffix(" s cada")
        self.sp_secs.setValue(6)
        self.sp_secs.valueChanged.connect(self._emit)
        srow.addWidget(self.sp_secs)
        srow.addWidget(self.sp_info, 1)
        f.addRow("Patrocinadores", _wrap(srow))
        crow = QHBoxLayout()
        self.clock_src = QComboBox()
        self.clock_src.addItem("Manual (operador)", "manual")
        self.clock_src.addItem("Sistema externo — UDP", "udp")
        self.clock_src.addItem("Sistema externo — TCP", "tcp")
        self.clock_src.currentIndexChanged.connect(self._emit)
        self.clock_port = QSpinBox()
        self.clock_port.setRange(1, 65535)
        self.clock_port.setValue(5005)
        self.clock_port.setPrefix("porta ")
        self.clock_port.valueChanged.connect(self._emit)
        crow.addWidget(self.clock_src, 1)
        crow.addWidget(self.clock_port)
        f.addRow("Relógio", _wrap(crow))
        f.addRow(label("Sistema externo: o placar/cronometragem envia linhas \"MM:SS\" (ou JSON) para esta porta. "
                       "Ver Ajuda ▸ Tutorial ▸ Futebol.", "Muted", wrap=True))
        mrow = QHBoxLayout()
        self.mv_info = label("", "Muted")
        mrow.addWidget(button("Multiview deste jogo…", self._choose_multiview))
        mrow.addWidget(self.mv_info, 1)
        f.addRow("Multiview", _wrap(mrow))
        lay.addWidget(g)
        lay.addStretch()
        self.reload_lists()

    # -- listas -----------------------------------------------------------------------------
    def reload_lists(self):
        cur = self.competition.currentText()
        self.competition.blockSignals(True)
        self.competition.clear()
        self.competition.addItems([""] + [c["name"] for c in self.db.competitions()])
        self.competition.setCurrentText(cur)
        self.competition.blockSignals(False)
        for le in self.lineups:
            le.reload_teams()

    # -- carregar / gravar -------------------------------------------------------------------------
    def load(self, setup: dict, home_id, away_id):
        self._loading = True
        try:
            self.reload_lists()
            self.competition.setCurrentText(setup.get("competition", ""))
            self.round.setCurrentText(setup.get("round", ""))
            self.stadium.setText(setup.get("stadium", ""))
            self.date.setText(setup.get("date", ""))
            self.rules.setCurrentIndex(max(0, self.rules.findData(setup.get("rules", "liga"))))
            self._rules_changed()
            for le, tid, lu in zip(self.lineups, (home_id, away_id), setup.get("lineups") or [{}, {}]):
                le.reload_teams(tid)
                le.team_id = tid
                le.load_lineup(lu or {})
            for k, w in self.off.items():
                w.setText(setup.get(k, ""))
            self.style.setCurrentIndex(max(0, self.style.findData(setup.get("style", "detalhado"))))
            self.sponsors = list(setup.get("sponsors") or [])
            self.sp_secs.setValue(int(setup.get("sponsor_seconds", 6)))
            self.clock_src.setCurrentIndex(max(0, self.clock_src.findData(setup.get("clock_source", "manual"))))
            self.clock_port.setValue(int(setup.get("clock_port", 5005)))
            self.multiview_items = list(setup.get("multiview") or [])
            self._show_comp_logo()
            self._texts()
        finally:
            self._loading = False

    def setup(self) -> dict:
        bench = PRESETS.get(self.rules.currentData(), PRESETS["liga"]).bench_size
        return {"competition": self.competition.currentText().strip(), "round": self.round.currentText().strip(),
                "stadium": self.stadium.text().strip(), "date": self.date.text().strip(),
                "rules": self.rules.currentData(), "lineups": [le.lineup(bench) for le in self.lineups],
                **{k: w.text().strip() for k, w in self.off.items()}, "style": self.style.currentData(),
                "sponsors": list(self.sponsors), "sponsor_seconds": self.sp_secs.value(),
                "clock_source": self.clock_src.currentData(), "clock_port": self.clock_port.value(),
                "multiview": list(self.multiview_items)}

    def _rules_changed(self, *_):
        bench = PRESETS.get(self.rules.currentData(), PRESETS["liga"]).bench_size
        for le in getattr(self, "lineups", []):
            le.bench_size = bench
        self._emit()

    def team_ids(self):
        return self.lineups[0].team_id, self.lineups[1].team_id

    def _emit(self, *_):
        if not self._loading:
            self.changed.emit()

    def _lineup_changed(self):
        if not self._loading:
            le = self.lineups[0]
            if le.team_id and not self.stadium.text().strip():
                t = self.db.get_team(le.team_id) or {}
                if t.get("stadium"):
                    self.stadium.setText(t["stadium"])
            self.changed.emit()

    # -- imagens ------------------------------------------------------------------------------
    def _show_comp_logo(self):
        path = self.db.competition_logo(self.competition.currentText().strip())
        pix = QPixmap(path) if path else QPixmap()
        self.comp_logo.setPixmap(pix.scaled(self.comp_logo.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation) if not pix.isNull() else QPixmap())

    def _pick_comp_logo(self):
        name = self.competition.currentText().strip()
        if not name:     # antes não fazia nada sem nome: agora pede-o
            from PySide6.QtWidgets import QInputDialog
            name, ok = QInputDialog.getText(self, "Logótipo da competição",
                                            "Nome da competição (ex.: Liga Portugal, Taça de Portugal):")
            name = name.strip()
            if not ok or not name:
                return
            self.competition.setCurrentText(name)
        path, _ = QFileDialog.getOpenFileName(self, "Logótipo da competição", "", "Imagens (*.png *.jpg *.jpeg *.svg *.webp *.bmp)")
        if path:
            self.db.save_competition(name, self.db.store_image(path, "logos", f"competicao-{name}"))
            self._show_comp_logo()
            self._emit()

    def _pick_sponsors(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Logótipos dos patrocinadores", "",
                                                "Imagens (*.png *.jpg *.jpeg *.svg *.webp *.bmp)")
        for pth in paths:
            self.sponsors.append(self.db.store_image(pth, "patrocinadores", f"sp-{len(self.sponsors)}-{pth[-12:]}"))
        self._texts()
        self._emit()

    def _clear_sponsors(self):
        self.sponsors = []
        self._texts()
        self._emit()

    def _choose_multiview(self):
        from broadsport.ui.multiview_choose import MultiviewChooser

        engine = getattr(self, "engine", None)
        if engine is None:
            return
        dlg = MultiviewChooser(engine, self.multiview_items or engine.settings.multiview.items, self,
                               "Multiview deste jogo")
        if dlg.exec():
            self.multiview_items = dlg.chosen()
            self._texts()
            self._emit()

    def _texts(self):
        self.sp_info.setText(f"{len(self.sponsors)} logótipos" if self.sponsors else "nenhum")
        n = len(self.multiview_items)
        self.mv_info.setText(f"{n} quadros escolhidos" if n else "o mesmo de sempre (Saídas ▸ multiview)")


def _wrap(layout) -> QWidget:
    w = QWidget()
    layout.setContentsMargins(0, 0, 0, 0)
    w.setLayout(layout)
    return w
