"""Futebol — modo LIVE: relógio, eventos por equipa/jogador e os grafismos.

    ┌ ◀ Preparação  LIVE  AEX 1-0 UDM · Liga · Jornada 12      [LOGS] [Terminar jogo] ┐
    │ preview          │ relógio ▶ ⏸ fim da parte · compensação · posse            │ grafismos │
    │                  │ CASA: jogadores em campo + golo/cartão/falta/sub…         │ TAKE/CLEAR│
    │                  │ FORA: idem                                                │           │
    └──────────────────┴───────────────────────────────────────────────────────────┴───────────┘

Escolha o jogador na lista e carregue no lance. Golo/cartão/substituição preparam logo o grafismo
(e põem-no no ar se "Pôr no ar automaticamente" estiver ligado). Tudo grava a cada lance.
"""

from __future__ import annotations

import logging
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QGridLayout, QGroupBox,
                               QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QScrollArea,
                               QSpinBox, QSplitter, QVBoxLayout, QWidget)

from broadsport.overlays.production import ALL_PRODUCTION_OVERLAYS
from broadsport.overlays.templates.override import ButtonOverride, apply_overrides
from broadsport.ui.custom_graphics import CustomGraphicsPanel
from broadsport.ui.widgets import OverlayButton, PreviewWidget, button, label

from ..data.database import FootballDatabase
from .production_box import FootballProductionPanel
from ..engine.external import ExternalClockListener
from ..engine.match import AWAY, HOME, KINDS, FootballMatch, pdesc
from ..engine.rules import PRESETS
from ..graphics.overlays import ALL_OVERLAYS
from ..graphics.presenter import FootballPresenter, football_context, team_info
from .prep_view import BUTTONS

log = logging.getLogger(__name__)

NEEDS_PLAYER = {"goal", "penalty_goal", "own_goal", "penalty_miss", "yellow", "red"}
VAR_CHECKS = ["Possível golo", "Possível penálti", "Possível cartão vermelho", "Possível fora de jogo",
              "Golo — verificação", "Penálti — verificação", "Identidade do jogador"]
VAR_DECISIONS = ["", "Golo válido", "Golo anulado", "Penálti", "Sem penálti", "Cartão vermelho",
                 "Decisão mantém-se", "Fora de jogo"]


class _Bridge(QObject):
    clock = Signal(dict)


class SubDialog(QDialog):
    def __init__(self, m: FootballMatch, side: int, names: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Substituição — {names[side]}")
        self.resize(560, 460)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.out, self.inn = QListWidget(), QListWidget()
        for lw, players, title in ((self.out, m.on_pitch(side), "Sai (em campo)"),
                                   (self.inn, m.bench_available(side), "Entra (suplentes)")):
            col = QVBoxLayout()
            col.addWidget(label(title, "H2"))
            for p in players:
                it = QListWidgetItem(pdesc(p))
                it.setData(Qt.ItemDataRole.UserRole, p)
                lw.addItem(it)
            col.addWidget(lw)
            row.addLayout(col)
        lay.addLayout(row)
        lay.addWidget(label(f"Substituições: {m.subs_used(side)} de {m.max_subs()} · paragens usadas: "
                            f"{m.sub_windows_used(side)}", "Muted"))
        b = QHBoxLayout()
        b.addStretch()
        b.addWidget(button("Cancelar", self.reject))
        b.addWidget(button("Substituir", self.accept, "Primary"))
        lay.addLayout(b)

    def chosen(self):
        o, i = self.out.currentItem(), self.inn.currentItem()
        return (o.data(Qt.ItemDataRole.UserRole) if o else None, i.data(Qt.ItemDataRole.UserRole) if i else None)


class TeamPanel(QGroupBox):
    """Coluna de uma equipa: jogadores em campo + botões de lance."""

    def __init__(self, live: "FootballLiveView", side: int):
        super().__init__("Casa" if side == HOME else "Fora")
        self.live, self.side = live, side
        lay = QVBoxLayout(self)
        self.players = QListWidget()
        self.players.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.players.setMinimumHeight(250)
        lay.addWidget(self.players, 1)
        grid = QGridLayout()
        acts = [("⚽ Golo", "goal"), ("Golo (g.p.)", "penalty_goal"), ("Autogolo", "own_goal"),
                ("Penálti falhado", "penalty_miss"), ("🟨 Amarelo", "yellow"), ("🟥 Vermelho", "red"),
                ("Falta", "foul"), ("Canto", "corner"), ("Fora de jogo", "offside"), ("Remate", "shot"),
                ("Remate enquadrado", "shot_on"), ("Defesa do GR", "save")]
        for i, (txt, kind) in enumerate(acts):
            b = button(txt, lambda _=False, k=kind: self.live.mark(self.side, k))
            grid.addWidget(b, i // 3, i % 3)
        lay.addLayout(grid)
        row = QHBoxLayout()
        row.addWidget(button("⇄ Substituição…", lambda: self.live.substitution(self.side), "Primary"))
        lay.addLayout(row)
        row = QHBoxLayout()
        self.player_btn = OverlayButton("Jogador no ar", "player", live.mgr, lambda: live.push_player(self.side))
        self.coach_btn = OverlayButton("Treinador", "coach", live.mgr, lambda: live.pres.push_coach(live.match,
                                                                                                    self.side))
        self.lineup_btn = OverlayButton("Onze / esquema", "lineup", live.mgr,
                                        lambda: live.pres.push_lineup(live.match, self.side))
        for b in (self.player_btn, self.coach_btn, self.lineup_btn):
            row.addWidget(b)
            live.ov_buttons.append(b)
        lay.addLayout(row)

    def selected(self) -> dict | None:
        it = self.players.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def refresh(self, m: FootballMatch, team: dict):
        self.setTitle(f"{'CASA' if self.side == HOME else 'FORA'} — {team.get('name', '')}")
        keep = (self.selected() or {}).get("id")
        self.players.blockSignals(True)
        self.players.clear()
        for p in m.on_pitch(self.side):
            y = m.yellows(self.side, p)
            marks = " 🟨" * y + (" (C)" if p.get("captain") else "")
            goals = sum(1 for e in m.active() if e.kind in ("goal", "penalty_goal") and e.team == self.side
                        and (e.player or {}).get("id") == p.get("id"))
            marks += " ⚽" * goals
            it = QListWidgetItem(f"{p.get('number', ''):>3}  {p.get('short') or p.get('name')}{marks}")
            it.setData(Qt.ItemDataRole.UserRole, p)
            self.players.addItem(it)
            if p.get("id") == keep:
                self.players.setCurrentItem(it)
        self.players.blockSignals(False)


class FootballLiveView(QWidget):
    back = Signal(bool)
    on_air_changed = Signal(list)

    def __init__(self, engine, db: FootballDatabase, sport_id: str):
        super().__init__()
        self.engine, self.db, self.sport_id = engine, db, sport_id
        self.mgr = engine.overlays
        for cls in ALL_OVERLAYS:
            self.mgr.add(cls())
        for cls in ALL_PRODUCTION_OVERLAYS:
            if self.mgr.get(cls.id) is None:
                self.mgr.add(cls())
        self.pres = FootballPresenter(self.mgr)
        self.match = FootballMatch()
        self.uid: str | None = None
        self.setup: dict = {}
        self.ops: list[dict] = []
        self._prev_on: set = set()
        self.ov_buttons: list[OverlayButton] = []
        self.overrides: dict[str, str] = {}
        self.ext: ExternalClockListener | None = None
        self._bridge = _Bridge()
        self._bridge.clock.connect(self._external_update)
        self._last_save = 0.0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        bar.addWidget(button("◀ Preparação", lambda: self._leave(False)))
        self.title = label("", "H2")
        bar.addWidget(self.title, 1)
        logs = button("LOGS", self._logs, tooltip="Tudo o que se marcou: apagar e repor")
        logs.setMaximumWidth(80)
        bar.addWidget(logs)
        bar.addWidget(button("Terminar jogo e voltar à preparação", lambda: self._leave(True), "Danger"))
        lay.addLayout(bar)
        split = QSplitter(Qt.Orientation.Horizontal)
        center = self._scroll(self._build_center())     # ecrãs mais pequenos: nada fica cortado em baixo
        center.setMinimumWidth(700)
        split.addWidget(center)
        split.addWidget(self._scroll(self._build_graphics()))
        split.setSizes([1200, 420])
        lay.addWidget(split, 1)
        for b in self.ov_buttons:
            b.base_text = b.text()
        self._shortcuts()
        self.mgr.listeners.append(self._overlays_changed)
        self.apply_overrides()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(250)

    @staticmethod
    def _scroll(w):
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(w)
        sa.setMinimumWidth(380)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return sa

    # =====================================================================
    # Ecrã
    # =====================================================================
    def _build_center(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        top = QHBoxLayout()
        self.preview = PreviewWidget(self.engine)
        self.preview.setMinimumWidth(480)
        top.addWidget(self.preview, 3)
        ck = QVBoxLayout()
        self.score_lbl = label("", "Score")
        ck.addWidget(self.score_lbl)
        self.clock_lbl = label("00:00", "Score")
        ck.addWidget(self.clock_lbl)
        self.phase_lbl = label("", "Status")
        ck.addWidget(self.phase_lbl)
        row = QHBoxLayout()
        self.start_btn = button("▶ Iniciar (Ctrl+Espaço)", self._toggle_clock, "Primary")
        row.addWidget(self.start_btn)
        row.addWidget(button("Fim da parte", self._end_period))
        row.addWidget(button("Próxima parte ▶", self._next_period))
        ck.addLayout(row)
        row = QHBoxLayout()
        self.set_time = QLineEdit()
        self.set_time.setPlaceholderText("acertar: 23:15")
        self.set_time.setMaximumWidth(120)
        self.set_time.returnPressed.connect(self._apply_time)
        row.addWidget(self.set_time)
        row.addWidget(button("Acertar", self._apply_time))
        self.stoppage = QSpinBox()
        self.stoppage.setRange(0, 20)
        self.stoppage.setPrefix("+")
        self.stoppage.setSuffix(" min")
        self.stoppage.valueChanged.connect(self._stoppage_changed)
        row.addWidget(self.stoppage)
        sb = OverlayButton("Placa", "stoppage", self.mgr, self._push_stoppage)
        self.ov_buttons.append(sb)
        row.addWidget(sb)
        ck.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(label("Posse:"))
        self.poss = [button("Casa", lambda: self._possession(HOME)), button("Fora", lambda: self._possession(AWAY)),
                     button("Parada", lambda: self._possession(-1))]
        for b in self.poss:
            b.setCheckable(True)
            row.addWidget(b)
        ck.addLayout(row)
        self.ext_lbl = label("", "Muted")
        ck.addWidget(self.ext_lbl)
        ck.addStretch()
        top.addLayout(ck, 2)
        lay.addLayout(top, 3)
        teams = QHBoxLayout()
        self.panels = [TeamPanel(self, HOME), TeamPanel(self, AWAY)]
        for p in self.panels:
            teams.addWidget(p)
        lay.addLayout(teams, 4)
        so = QGroupBox("Penáltis (desempate)")
        sl = QHBoxLayout(so)
        for side, name in ((HOME, "Casa"), (AWAY, "Fora")):
            sl.addWidget(button(f"{name}: golo", lambda _=False, s=side: self.mark(s, "shootout_goal")))
            sl.addWidget(button(f"{name}: falhou", lambda _=False, s=side: self.mark(s, "shootout_miss")))
        self.so_lbl = label("", "Muted")
        sl.addWidget(self.so_lbl, 1)
        lay.addWidget(so)
        return w

    def _build_graphics(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        g = QGroupBox("Grafismo (clique = TAKE / CLEAR)")
        gl = QVBoxLayout(g)
        self.auto_take = QCheckBox("Pôr no ar automaticamente: golo, cartão, substituição")
        self.auto_take.setChecked(True)
        gl.addWidget(self.auto_take)

        def add(text, oid, before=None):
            b = OverlayButton(text, oid, self.mgr, before)
            self.ov_buttons.append(b)
            gl.addWidget(b)
            return b

        add("Marcador (S)", "scorebug")
        add("Apresentação do jogo", "match_intro")
        # onze no campo (esquema, números e nomes) — também há o botão em cada equipa, à esquerda
        self.lineup_home_btn = add("Onze / esquema — Casa", "lineup", lambda: self.pres.push_lineup(self.match, HOME))
        self.lineup_away_btn = add("Onze / esquema — Fora", "lineup", lambda: self.pres.push_lineup(self.match, AWAY))
        add("Golo (último)", "goal")
        add("Cartão (último)", "card")
        add("Falta (última)", "foul")
        add("Substituição (última)", "substitution")
        add("Resultado (intervalo / final)", "result", self._refresh)
        add("Estatísticas", "stats", self._refresh)
        add("Equipa de arbitragem", "officials", self._refresh)
        add("Patrocinadores", "sponsors", self._refresh)
        add("Replay (R)", "replay")
        add("Penáltis (desempate)", "shootout", self._refresh)
        lay.addWidget(g)

        g = QGroupBox("VAR")
        gl = QVBoxLayout(g)
        self.var_check = QComboBox()
        self.var_check.setEditable(True)
        self.var_check.addItems(VAR_CHECKS)
        self.var_dec = QComboBox()
        self.var_dec.setEditable(True)
        self.var_dec.addItems(VAR_DECISIONS)
        self.var_dec.currentTextChanged.connect(lambda *_: self._push_var())
        gl.addWidget(self.var_check)
        gl.addWidget(self.var_dec)
        vb = OverlayButton("VAR", "var", self.mgr, self._push_var)
        self.ov_buttons.append(vb)
        gl.addWidget(vb)
        lay.addWidget(g)

        g = QGroupBox("Mensagem")
        gl = QVBoxLayout(g)
        self.msg = QComboBox()
        self.msg.setEditable(True)
        self.msg.addItems(["", "Intervalo", "Jogo interrompido", "Minuto de silêncio", "Hidratação",
                           "Assistência médica", "Retoma em breve"])
        gl.addWidget(self.msg)
        mb = OverlayButton("Mensagem", "message", self.mgr,
                           lambda: self.mgr.get("message").update_data(text=self.msg.currentText()))
        self.ov_buttons.append(mb)
        gl.addWidget(mb)
        lay.addWidget(g)

        self.production = FootballProductionPanel(self.engine, self._save_setup)
        self.ov_buttons += self.production.buttons
        lay.addWidget(self.production)
        self.custom = CustomGraphicsPanel(self.engine, self.sport_id, lambda: self._ctx({}))
        self.ov_buttons.append(self.custom.take_btn)
        lay.addWidget(self.custom)
        lay.addStretch()
        return w

    # =====================================================================
    # Carregar
    # =====================================================================
    def load(self, uid: str, on_air: list[str] | None = None) -> bool:
        row = self.db.get_match(uid)
        if not row:
            return False
        self.uid, self.setup = uid, row.get("setup") or {}
        s = self.setup
        data = row.get("data") or {}
        if data.get("rules"):
            self.match = FootballMatch.from_dict(data)
        else:
            self.match = FootballMatch(PRESETS.get(s.get("rules", "liga"), PRESETS["liga"]))
        teams = [self.db.get_team(row.get("home_id")) if row.get("home_id") else None,
                 self.db.get_team(row.get("away_id")) if row.get("away_id") else None]
        self.pres.teams = [team_info(teams[0], "Casa"), team_info(teams[1], "Fora")]
        self.match.teams = [dict(t) for t in self.pres.teams]
        lus = s.get("lineups") or [{}, {}]
        if not data.get("rules"):
            for i in (0, 1):
                if lus[i]:
                    self.match.lineups[i] = dict(lus[i])
        self.pres.setup = s
        self.pres.style = s.get("style", "detalhado")
        self.pres.competition_logo = self.db.competition_logo(s.get("competition", ""))
        self.ops = list(data.get("ops") or [])
        self._prev_on = set()
        self.production.load(s)
        if s.get("multiview"):
            self.engine.settings.multiview.items = list(s["multiview"])
        self._start_external(s)
        names = [t["short"] for t in self.pres.teams]
        extra = " · ".join(x for x in (s.get("competition"), s.get("round")) if x)
        self.title.setText(f"LIVE   {self.pres.teams[0]['name']}  vs  {self.pres.teams[1]['name']}"
                           + (f"   ·   {extra}" if extra else ""))
        for b, nm in ((self.lineup_home_btn, names[0]), (self.lineup_away_btn, names[1])):
            b.base_text = f"Onze / esquema — {nm}"
            b.setText(f"★ {b.base_text}" if getattr(self, "overrides", {}).get("lineup") else b.base_text)
        self.panels[0].setTitle(names[0])
        if row["status"] != "finished":
            self.db.set_status(uid, "live")
        self.stoppage.blockSignals(True)
        self.stoppage.setValue(self.match.clock.stoppage)
        self.stoppage.blockSignals(False)
        self.apply_overrides()
        self._refresh()
        for oid in on_air or []:
            if self.mgr.get(oid) is not None and not self.mgr.get(oid).is_on:
                self.mgr.take(oid)
        return True

    def _start_external(self, s: dict):
        if self.ext:
            self.ext.stop()
            self.ext = None
        src = s.get("clock_source", "manual")
        if src in ("udp", "tcp"):
            self.ext = ExternalClockListener(self._bridge.clock.emit, int(s.get("clock_port", 5005)), src)
            self.ext.start()

    def _external_update(self, upd: dict):
        c = self.match.clock
        if upd.get("period"):
            p = int(upd["period"])
            while c.period < p:
                c.next_period()
        if c.period == 0:
            c.period = 1
        c.set_match_time(upd["seconds"])
        if upd.get("running") is True and not c.running:
            c.start()
        elif upd.get("running") is False and c.running:
            c.stop()

    # =====================================================================
    # Lances
    # =====================================================================
    def mark(self, side: int, kind: str):
        m = self.match
        player = self.panels[side].selected()
        if kind in NEEDS_PLAYER and not player:
            self.phase_lbl.setText(f"Escolha primeiro o jogador ({'casa' if side == HOME else 'fora'}) na lista")
            return
        if kind == "own_goal":
            pass                      # autogolo: o jogador é da equipa que marcou na própria baliza
        try:
            ev = m.add(kind, side, player if kind not in ("corner",) else None)
        except ValueError as exc:
            QMessageBox.information(self, KINDS.get(kind, kind), str(exc))
            return
        if kind in ("shootout_goal", "shootout_miss") and m.clock.period < 5:
            while m.clock.period < 5:
                m.clock.next_period()
        self.pres.push_event(m, ev)
        auto = {"goal": "goal", "penalty_goal": "goal", "own_goal": "goal", "yellow": "card",
                "second_yellow": "card", "red": "card"}.get(ev.kind)
        if auto and self.auto_take.isChecked():
            self.mgr.take(auto)
        self._after_change()

    def substitution(self, side: int):
        names = [t["name"] for t in self.pres.teams]
        dlg = SubDialog(self.match, side, names, self)
        if not dlg.exec():
            return
        out, inn = dlg.chosen()
        try:
            ev = self.match.add("sub", side, out, inn)
        except ValueError as exc:
            QMessageBox.information(self, "Substituição", str(exc))
            return
        self.pres.push_event(self.match, ev)
        if self.auto_take.isChecked():
            self.mgr.take("substitution")
        self._after_change()

    def push_player(self, side: int):
        p = self.panels[side].selected()
        if not p:
            self.phase_lbl.setText("Escolha o jogador na lista")
            return
        full = self.db.get_player(p.get("id")) if p.get("id") else None
        self.pres.push_player(self.match, side, p, full)

    # -- relógio --------------------------------------------------------------------------
    def _toggle_clock(self):
        self.match.clock.toggle()
        self._after_change()

    def _end_period(self):
        self.match.clock.end_period()
        self._after_change()

    def _next_period(self):
        c, r = self.match.clock, self.match.rules
        if c.period < r.periods:
            c.next_period()
        elif r.extra_time and c.period < r.periods + r.extra_periods:
            c.next_period()                       # prolongamento
        elif r.penalties and c.period < 5:
            while c.period < 5:
                c.next_period()                   # desempate por penáltis
        else:
            QMessageBox.information(self, "Relógio", "Não há mais partes neste formato de jogo.")
            return
        self.stoppage.setValue(0)
        self._after_change()

    def _apply_time(self):
        txt = self.set_time.text().strip()
        try:
            mm, ss = txt.split(":")
            secs = int(mm) * 60 + int(ss)
        except ValueError:
            self.phase_lbl.setText("Tempo no formato MM:SS (ex.: 47:30)")
            return
        if self.match.clock.period == 0:
            self.match.clock.period = 1
        self.match.clock.set_match_time(secs)
        self.set_time.clear()
        self._after_change()

    def _stoppage_changed(self, v: int):
        self.match.clock.stoppage = v
        self._push_stoppage()
        self._save()

    def _push_stoppage(self):
        self.mgr.get("stoppage").update_data(minutes=self.stoppage.value())

    def _possession(self, team: int):
        self.match.set_possession(team)
        for i, b in enumerate(self.poss):
            b.setChecked(i == (team if team in (0, 1) else 2))

    def _push_var(self):
        self.mgr.get("var").update_data(check=self.var_check.currentText(), decision=self.var_dec.currentText())

    # =====================================================================
    # Atualizar / gravar
    # =====================================================================
    def _after_change(self):
        self._refresh()
        self._save()

    def _refresh(self):
        m = self.match
        sc = m.score()
        t = self.pres.teams
        self.score_lbl.setText(f"{t[0]['short']}  {sc[0]} - {sc[1]}  {t[1]['short']}")
        for side in (HOME, AWAY):
            self.panels[side].refresh(m, t[side])
        self.pres.push_all(m)
        for oid in self.overrides:
            ov = self.mgr.get(oid)
            if isinstance(ov, ButtonOverride):
                ov.refresh_context()
        self.custom.update_context()
        so = m.shootout()
        if so[0] or so[1]:
            win = m.shootout_winner()
            nxt = t[m.shootout_next()]["short"]
            self.so_lbl.setText(f"{sum(so[0])}-{sum(so[1])}" + (f"   ·   vence {t[win]['name']}" if win is not None
                                                               else f"   ·   a seguir: {nxt}"))
        self._tick_clock()
        for b in self.ov_buttons:
            b.refresh()

    def _tick_clock(self):
        c = self.match.clock
        clock, extra = c.display()
        self.clock_lbl.setText(f"{clock} {extra}")
        self.phase_lbl.setText(c.phase() + (f"   ·   compensação +{c.stoppage}" if c.stoppage else ""))
        self.start_btn.setText("⏸ Parar (Ctrl+Espaço)" if c.running else "▶ Iniciar (Ctrl+Espaço)")
        if self.ext:
            self.ext_lbl.setText("Relógio externo: " + ("● a receber" if self.ext.alive else
                                                        (f"⚠ {self.ext.error}" if self.ext.error else
                                                         f"à espera (porta {self.ext.port})")))
        else:
            self.ext_lbl.setText("Relógio manual")

    def _tick(self):
        self._tick_clock()
        sb = self.mgr.get("scorebug")
        if sb:
            clock, extra = self.match.clock.display()
            if sb.data.get("clock") != clock or sb.data.get("extra") != extra:
                self.pres.push_all(self.match)
        if time.time() - self._last_save > 5:
            self._save()

    def _save_setup(self, setup: dict):
        """O painel Produção mudou o árbitro/comentadores/identificação: gravar no jogo."""
        if not self.uid:
            return
        row = self.db.get_match(self.uid) or {}
        self.db.update_plan(self.uid, setup, row.get("home_id"), row.get("away_id"))
        self.pres.setup = setup
        self.pres.push_all(self.match)

    def _save(self, finished: bool | None = None):
        if not self.uid:
            return
        self._last_save = time.time()
        m = self.match
        sc = m.score()
        so = m.shootout()
        line = f"{sc[0]}-{sc[1]}" + (f" ({sum(so[0])}-{sum(so[1])} g.p.)" if so[0] or so[1] else "")
        winner = None
        if sc[0] != sc[1]:
            winner = HOME if sc[0] > sc[1] else AWAY
        elif m.shootout_winner() is not None:
            winner = m.shootout_winner()
        data = m.to_dict()
        data["ops"] = self.ops[-500:]
        try:
            self.db.save_match(self.uid, data, line, winner, "finished" if finished else "live")
        except Exception:
            log.exception("guardar jogo")

    def _leave(self, finish: bool):
        if finish:
            if QMessageBox.question(self, "Terminar jogo", "Dar este jogo como terminado e voltar à preparação?") \
                    != QMessageBox.StandardButton.Yes:
                return
            self.match.clock.stop()
            self._save(finished=True)
            self.mgr.clear_all()
        else:
            self._save()
        self.back.emit(finish)

    def shutdown_match(self):
        self._save()
        self.mgr.clear_all()

    # -- LOGS ----------------------------------------------------------------------------------------
    def _logs(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("LOGS — lances do jogo")
        dlg.resize(760, 620)
        lay = QVBoxLayout(dlg)
        lw = QListWidget()
        lay.addWidget(lw, 1)
        names = [t["short"] for t in self.pres.teams]

        def fill():
            keep = lw.currentRow()
            lw.clear()
            for i in range(len(self.match.events) - 1, -1, -1):
                e = self.match.events[i]
                who = pdesc(e.player) + (f" ⇄ {pdesc(e.player2)}" if e.player2 else "")
                txt = f"{e.minute:>6}  {names[e.team]}  {KINDS.get(e.kind, e.kind)}  {who}"
                it = QListWidgetItem(("✗ " if e.deleted else "") + txt + ("   (apagado)" if e.deleted else ""))
                it.setData(Qt.ItemDataRole.UserRole, i)
                if e.deleted:
                    f = it.font()
                    f.setStrikeOut(True)
                    it.setFont(f)
                lw.addItem(it)
            for op in reversed(self.ops[-200:]):
                lw.addItem(QListWidgetItem(f"{time.strftime('%H:%M:%S', time.localtime(op['t']))}  {op['text']}"))
            lw.setCurrentRow(max(0, min(keep, lw.count() - 1)))

        def toggle():
            it = lw.currentItem()
            if not it or it.data(Qt.ItemDataRole.UserRole) is None:
                return
            i = it.data(Qt.ItemDataRole.UserRole)
            e = self.match.events[i]
            (self.match.restore if e.deleted else self.match.delete)(i)
            self._after_change()
            fill()

        lw.itemDoubleClicked.connect(lambda *_: toggle())
        row = QHBoxLayout()
        row.addWidget(button("Apagar / Repor", toggle, "Danger"))
        row.addWidget(label("Duplo clique também apaga / repõe. O resultado e as estatísticas acertam-se sozinhos.",
                            "Muted"))
        row.addStretch()
        row.addWidget(button("Fechar", dlg.accept, "Primary"))
        lay.addLayout(row)
        fill()
        dlg.exec()

    # -- grafismos do utilizador nos botões -------------------------------------------------------------
    def _ctx(self, data: dict) -> dict:
        ctx = football_context(self.pres, self.match, data)
        if self.engine.settings.production.obvan:
            ctx["producao.obvan"] = self.engine.settings.production.obvan
        return ctx

    def apply_overrides(self):
        self.overrides = apply_overrides(self.mgr, self.sport_id, self.engine.settings.graphics_overrides,
                                         [oid for oid, _ in BUTTONS], self._ctx)
        for b in self.ov_buttons:
            base = getattr(b, "base_text", b.text())
            b.setText(f"★ {base}" if self.overrides.get(b.overlay_id) else base)

    def _overlays_changed(self):
        for b in self.ov_buttons:
            b.refresh()
        now_on = {oid for oid, ov in self.mgr.overlays.items() if ov.is_on}
        if self.uid:
            for oid in sorted(now_on - self._prev_on):
                self.ops.append({"t": time.time(), "text": f"TAKE  {getattr(self.mgr.get(oid), 'name', oid)}"})
            for oid in sorted(self._prev_on - now_on):
                ov = self.mgr.get(oid)
                self.ops.append({"t": time.time(), "text": f"CLEAR  {getattr(ov, 'name', oid)}"})
        self._prev_on = now_on
        self.on_air_changed.emit([oid for oid, ov in self.mgr.overlays.items() if ov.is_on and not ov.auto_clear_s])

    def _shortcuts(self):
        for key, fn in (("Ctrl+Space", self._toggle_clock),
                        ("S", lambda: self.mgr.toggle("scorebug")),
                        ("R", lambda: self.mgr.toggle("replay")),
                        ("Ctrl+Z", self._undo)):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)

    def _undo(self):
        if self.match.undo():
            self._after_change()

    def shutdown(self):
        self._save()
        if self.ext:
            self.ext.stop()
        if self._overlays_changed in self.mgr.listeners:
            self.mgr.listeners.remove(self._overlays_changed)
        self.timer.stop()
        self.preview.timer.stop()

