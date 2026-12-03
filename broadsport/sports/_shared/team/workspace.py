"""Ecrã de trabalho PARTILHADO dos desportos de equipa (equipas, relógio, golos, cartões, faltas).

Cada desporto passa as suas regras (TeamSportRules) e o seu id.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (QColorDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLineEdit, QListWidget,
                               QSpinBox, QSplitter, QVBoxLayout, QWidget)

from broadsport.overlays.templates import flatten
from broadsport.ui.custom_graphics import CustomGraphicsPanel
from broadsport.ui.production_panel import ProductionPanel
from broadsport.ui.widgets import OverlayButton, PreviewWidget, button, label

from .clock import TeamMatch, TeamSportRules
from .overlays import ALL_OVERLAYS

PERIOD_NAMES = {1: "1.ª PARTE", 2: "2.ª PARTE", 3: "PROLONG. 1", 4: "PROLONG. 2"}
EVENT_TEXT = {"goal": "GOLO", "own_goal": "AUTOGOLO", "penalty_goal": "GOLO (PENÁLTI)", "yellow": "AMARELO",
              "red": "VERMELHO", "foul": "Falta"}


class TeamWorkspace(QWidget):
    HELP = "Espaço — arrancar/parar relógio"

    def __init__(self, engine, sport_id: str, rules: TeamSportRules):
        super().__init__()
        self.engine, self.sport_id = engine, sport_id
        self.mgr = engine.overlays
        for cls in ALL_OVERLAYS:
            self.mgr.add(cls())
        self.match = TeamMatch(rules)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._teams_panel())
        split.addWidget(self._center())
        split.addWidget(self._graphics_panel())
        split.setSizes([340, 900, 360])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)

        sc = QShortcut(QKeySequence("Space"), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(self._toggle_clock)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(200)
        self._push()

    # -- painéis ---------------------------------------------------------------------
    def _teams_panel(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.team_name, self.team_short, self.team_color = [], [], []
        for i, title in enumerate(("Equipa da casa", "Equipa visitante")):
            g = QGroupBox(title)
            f = QFormLayout(g)
            name = QLineEdit(self.match.teams[i]["name"])
            short = QLineEdit(self.match.teams[i]["short"])
            short.setMaxLength(4)
            color = button("Cor", lambda _=False, i=i: self._pick_color(i))
            color.setStyleSheet(f"background:{self.match.teams[i]['color']};")
            for wdg in (name, short):
                wdg.textChanged.connect(self._teams_changed)
            f.addRow("Nome", name)
            f.addRow("Sigla (3)", short)
            f.addRow("Cor", color)
            self.team_name.append(name)
            self.team_short.append(short)
            self.team_color.append(color)
            lay.addWidget(g)
        lay.addStretch()
        return w

    def _center(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.preview = PreviewWidget(self.engine)
        lay.addWidget(self.preview, 3)
        top = QHBoxLayout()
        self.clock_lbl = label("00:00", "Score")
        self.period_lbl = label("", "Status")
        top.addWidget(self.clock_lbl)
        top.addWidget(self.period_lbl)
        top.addStretch()
        self.score_lbl = label("0 - 0", "Score")
        top.addWidget(self.score_lbl)
        lay.addLayout(top)
        row = QHBoxLayout()
        self.clock_btn = button("▶ Arrancar relógio (Espaço)", self._toggle_clock, "Primary")
        row.addWidget(self.clock_btn)
        row.addWidget(button("Parte seguinte", self._next_period))
        self.set_min = QSpinBox()
        self.set_min.setRange(0, 200)
        self.set_min.setSuffix(" min")
        row.addWidget(self.set_min)
        row.addWidget(button("Acertar relógio", lambda: self.match.clock.set_elapsed(
            self.set_min.value() * 60 - self.match.clock.period_offset())))
        lay.addLayout(row)

        grid = QGridLayout()
        for side in (0, 1):
            c = side * 3
            for i, (txt, kind) in enumerate([("GOLO", "goal"), ("Penálti", "penalty_goal"), ("Autogolo", "own_goal"),
                                             ("Amarelo", "yellow"), ("Vermelho", "red"), ("Falta", "foul")]):
                b = button(txt, lambda _=False, s=side, k=kind: self._event(s, k), "Big" if kind == "goal" else None)
                grid.addWidget(b, i // 3, c + i % 3)
        lay.addLayout(grid)
        pl = QHBoxLayout()
        self.player = QLineEdit()
        self.player.setPlaceholderText("Jogador (opcional, antes de clicar no evento)")
        pl.addWidget(self.player, 1)
        pl.addWidget(button("↶ Desfazer", self._undo))
        lay.addLayout(pl)
        self.events = QListWidget()
        lay.addWidget(self.events, 1)
        return w

    def _graphics_panel(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        g = QGroupBox("Grafismo")
        gl = QVBoxLayout(g)
        self.ov_buttons = []
        for text, oid in (("Marcador", "scorebug"), ("Último golo", "goal"), ("Último cartão", "card")):
            b = OverlayButton(text, oid, self.mgr)
            self.ov_buttons.append(b)
            gl.addWidget(b)
        self.msg = QLineEdit()
        self.msg.setPlaceholderText("Mensagem (ex.: Intervalo)")
        gl.addWidget(self.msg)
        mb = OverlayButton("Mensagem", "message", self.mgr,
                           lambda: self.mgr.get("message").update_data(text=self.msg.text()))
        self.ov_buttons.append(mb)
        gl.addWidget(mb)
        self.extra = QSpinBox()
        self.extra.setRange(0, 20)
        self.extra.setPrefix("Compensação +")
        self.extra.setSuffix(" min")
        self.extra.valueChanged.connect(lambda v: setattr(self.match.clock, "added_minutes", v))
        gl.addWidget(self.extra)
        lay.addWidget(g)
        self.production = ProductionPanel(self.engine)
        self.ov_buttons += self.production.buttons
        lay.addWidget(self.production)
        self.custom = CustomGraphicsPanel(self.engine, self.sport_id, self._context)
        self.ov_buttons.append(self.custom.take_btn)
        lay.addWidget(self.custom)
        lay.addStretch()
        self.mgr.listeners.append(self._refresh_buttons)
        return w

    # -- ações --------------------------------------------------------------------------
    def _pick_color(self, i: int):
        c = QColorDialog.getColor(QColor(self.match.teams[i]["color"]), self)
        if c.isValid():
            self.match.teams[i]["color"] = c.name()
            self.team_color[i].setStyleSheet(f"background:{c.name()};")
            self._push()

    def _teams_changed(self, *_):
        for i in (0, 1):
            self.match.teams[i]["name"] = self.team_name[i].text().strip()
            self.match.teams[i]["short"] = self.team_short[i].text().strip().upper()
        self._push()

    def _toggle_clock(self):
        self.match.clock.toggle()
        self.clock_btn.setText("⏸ Parar relógio (Espaço)" if self.match.clock.running else "▶ Arrancar relógio (Espaço)")

    def _next_period(self):
        self.match.clock.next_period()
        self.extra.setValue(0)
        self.clock_btn.setText("▶ Arrancar relógio (Espaço)")
        self._push()

    def _event(self, side: int, kind: str):
        ev = self.match.add_event(kind, side, self.player.text().strip())
        self.player.clear()
        team = self.match.teams[side]["name"]
        self.events.insertItem(0, f"{ev.minute}  {EVENT_TEXT.get(kind, kind)}  {team}  {ev.player}")
        if kind in ("goal", "penalty_goal", "own_goal"):
            self.mgr.get("goal").update_data(title="GOLO", player=ev.player, team=team, minute=ev.minute,
                                             color=self.match.teams[side]["color"])
            self.mgr.take("goal")
        elif kind in ("yellow", "red"):
            self.mgr.get("card").update_data(title="", player=ev.player, team=team, minute=ev.minute,
                                             color="#F5C518" if kind == "yellow" else "#D62828")
            self.mgr.take("card")
        self._push()

    def _undo(self):
        if self.match.undo():
            self.events.takeItem(0)
            self._push()

    def _push(self):
        m = self.match
        main, extra = m.clock.display()
        if not extra and m.clock.added_minutes:
            extra = f"+{m.clock.added_minutes}"
        fouls = (m.fouls(0), m.fouls(1)) if m.rules.track_fouls else None
        self.mgr.get("scorebug").update_data(
            teams=[t["short"] or t["name"][:3].upper() for t in m.teams], colors=[t["color"] for t in m.teams],
            score=m.score(), clock=main, extra=extra, period_label=PERIOD_NAMES.get(m.clock.period, ""), fouls=fouls)
        self.clock_lbl.setText(main + (f"  {extra}" if extra else ""))
        self.period_lbl.setText(PERIOD_NAMES.get(m.clock.period, ""))
        s = m.score()
        self.score_lbl.setText(f"{m.teams[0]['short']} {s[0]} - {s[1]} {m.teams[1]['short']}")

    def _context(self) -> dict:
        m = self.match
        main, extra = m.clock.display()
        s = m.score()
        last_goal = next((e for e in reversed(m.events) if e.kind in ("goal", "penalty_goal", "own_goal")), None)
        return flatten({
            "home": dict(m.teams[0]), "away": dict(m.teams[1]),
            "score": {"home": s[0], "away": s[1]},
            "clock": {"time": main, "extra": extra, "period": PERIOD_NAMES.get(m.clock.period, "")},
            "fouls": {"home": m.fouls(0), "away": m.fouls(1)},
            "last_goal": {"player": last_goal.player, "minute": last_goal.minute,
                          "team": m.teams[last_goal.team]["name"]} if last_goal else {},
        })

    def _tick(self):
        self._push()
        if hasattr(self, "custom"):
            self.custom.update_context()

    def _refresh_buttons(self):
        for b in self.ov_buttons:
            b.refresh()

    def shutdown(self):
        self.timer.stop()
        self.preview.timer.stop()
        if self._refresh_buttons in self.mgr.listeners:
            self.mgr.listeners.remove(self._refresh_buttons)
