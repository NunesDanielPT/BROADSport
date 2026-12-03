"""Modo LIVE (ténis/padel): só o que se usa durante o jogo.

    ┌ ◀ Preparação   NUNO BORGES vs CARLOS ALCARAZ · Final       [Terminar jogo] ┐
    │ preview + marcador + botões de ponto      │ grafismo TAKE/CLEAR, produção, │
    │                                           │ templates, tracking            │
    └───────────────────────────────────────────┴────────────────────────────────┘

Cada coluna de botões de ponto pertence a UM jogador e regista o que ESSE
jogador fez: "Ponto/Ás/Winner" dão-lhe o ponto; "Dupla falta/Erro/Fora/Rede"
dão o ponto ao adversário. Assim as estatísticas ficam certas sem pensar.

Cada ponto é gravado logo na base de dados (e o que está no ar nas definições):
se o PC ou o software forem abaixo, ao voltar a abrir está tudo pronto para continuar.
"""

from __future__ import annotations

import logging
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QMenu, QCheckBox, QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QLineEdit, QMessageBox,
                               QScrollArea, QSpinBox, QSplitter, QVBoxLayout, QWidget)

from broadsport.overlays.templates import list_templates
from broadsport.overlays.templates.override import ButtonOverride, apply_overrides
from broadsport.tracking.court import Calibration
from broadsport.tracking.tracker import NetSportTracker
from broadsport.ui.custom_graphics import CustomGraphicsPanel
from broadsport.ui.production_panel import ProductionPanel
from broadsport.ui.widgets import OverlayButton, PreviewWidget, button, label

from ..data.database import TennisDatabase
from ..engine.scoring import A, B, PointKind, TennisMatch
from ..engine.stats import STAT_SETS
from ..graphics.overlays import ALL_OVERLAYS
from ..graphics.buttons import BUTTON_IDS, assign, button_context
from ..graphics.presenter import TennisPresenter, template_context

log = logging.getLogger(__name__)

MESSAGES = ["", "Interrupção por chuva", "Tempo médico", "Desafio (Hawk-Eye)", "Aquecimento", "Pausa de casa de banho",
            "Mudança de campo", "Retoma em breve"]


class LiveView(QWidget):
    back = Signal(bool)          # True = jogo terminado; False = só ir à preparação (jogo fica em pausa)
    on_air_changed = Signal(list)

    def __init__(self, engine, db: TennisDatabase, sport_id: str, presets: dict):
        super().__init__()
        self.engine, self.db, self.sport_id, self.presets = engine, db, sport_id, presets
        self.mgr = engine.overlays
        for cls in ALL_OVERLAYS:
            self.mgr.add(cls())
        self.pres = TennisPresenter(self.mgr)
        self.match = TennisMatch(next(iter(presets.values())))
        self.uid: str | None = None
        self.setup: dict = {}
        self.ops: list[dict] = []          # TAKE/CLEAR de grafismo (aparecem nos LOGS)
        self._prev_on: set = set()
        self.pending_fault = False

        self.cal = Calibration.load(sport_id)
        tcfg = engine.settings.tracking
        self.tracker = NetSportTracker(self.cal, lambda: self.match.player_on_near_side, tcfg.model_file,
                                       tcfg.use_gpu, tcfg.every_n_frames, tcfg.confidence, tcfg.gpu_device)
        engine.frame_listeners.append(self.tracker.on_frame)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        bar.addWidget(button("◀ Preparação", lambda: self._leave(False),
                             tooltip="Preparar outros jogos. Este fica em pausa e pode voltar a ele."))
        self.title = label("", "H2")
        bar.addWidget(self.title, 1)
        bar.addWidget(button("Terminar jogo e voltar à preparação", lambda: self._leave(True), "Danger"))
        lay.addLayout(bar)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._build_center())
        split.addWidget(self._scroll(self._build_graphics_panel()))
        split.setSizes([1150, 450])
        lay.addWidget(split, 1)

        self.overrides: dict[str, str] = {}
        for b in self.ov_buttons:
            b.base_text = b.text()
            if b.overlay_id in BUTTON_IDS:
                b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda _pos, btn=b: self._button_menu(btn))
        self.apply_overrides()

        self._shortcuts()
        self.mgr.listeners.append(self._overlays_changed)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)

    @staticmethod
    def _scroll(w: QWidget) -> QScrollArea:
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(w)
        sa.setMinimumWidth(360)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return sa

    # =====================================================================
    # Carregar um jogo preparado
    # =====================================================================
    def load(self, uid: str, on_air: list[str] | None = None) -> bool:
        row = self.db.get_match(uid)
        if not row:
            return False
        self.uid, self.setup = uid, row.get("setup") or {}
        s = self.setup
        data = row.get("data") or {}
        if data.get("records") or data.get("format"):
            self.match = TennisMatch.from_dict(data)
        else:
            fmt = self.presets.get(s.get("preset")) or next(iter(self.presets.values()))
            self.match = TennisMatch(fmt, s.get("first_server", A), s.get("a_near", True))
        self.pending_fault = False
        self.fault_btn.setChecked(False)
        self.pres.players = [self.db.get_player(row["player_a_id"]) if row.get("player_a_id") else {},
                             self.db.get_player(row["player_b_id"]) if row.get("player_b_id") else {}]
        pa, pb = self.pres.players
        self.pres.h2h = self.db.head_to_head(pa["id"], pb["id"]) if pa.get("id") and pb.get("id") else None
        self.pres.seeds = list(s.get("seeds") or ["", ""])
        self.pres.event = {k: s.get(k, "") for k in ("tournament", "round", "court")}
        self.pres.event["logo"] = self.db.tournament_logo(s.get("tournament", ""))
        if s.get("multiview"):          # multiview escolhido para este jogo
            self.engine.settings.multiview.items = list(s["multiview"])
        if s.get("graphics_preset"):
            from ..graphics.buttons import load_preset

            if load_preset(self.engine.settings, self.sport_id, s["graphics_preset"]):
                self.apply_overrides()
        tracking = dict(row.get("tracking") or {})
        self.pres.started_at = tracking.pop("started_at", None)
        self.ops = list(tracking.pop("ops", []) or [])
        self._prev_on = set()
        self.tracker.reset()
        self.tracker.load_dict(tracking)

        # nomes de produção deste jogo -> grafismos do árbitro e comentadores
        pr = self.engine.settings.production
        if s.get("referee") or s.get("referee_role"):
            pr.referee, pr.referee_role = s.get("referee", ""), s.get("referee_role", "") or pr.referee_role
        c = [x for x in (s.get("commentators") or []) if x]
        if c:
            pr.commentator1, pr.commentator2 = (c + [""])[:2]
        self.production.sync_from_settings()

        self.custom._fill_sides()
        names = self.pres.names()
        extra = " · ".join(x for x in (s.get("tournament"), s.get("round"), s.get("court")) if x)
        self.title.setText(f"LIVE   {names[0]}  vs  {names[1]}" + (f"   ·   {extra}" if extra else ""))
        if row["status"] != "finished":
            self.db.set_status(uid, "live")
        self._refresh()
        for oid in on_air or []:          # depois de um crash: voltar a pôr no ar o que estava
            if self.mgr.get(oid) is not None and not self.mgr.get(oid).is_on:
                self.mgr.take(oid)
        self._refresh_overlay_buttons()
        return True

    def _leave(self, finish: bool):
        if finish:
            if not self.match.finished and QMessageBox.question(
                    self, "Terminar jogo", "O jogo ainda não acabou no marcador.\n"
                    "Dar o jogo como terminado (desistência / interrupção) e voltar à preparação?") \
                    != QMessageBox.StandardButton.Yes:
                return
            self._save(finished=True)
            self.mgr.clear_all()
        else:
            self._save()
        self.back.emit(finish)

    # =====================================================================
    # Ecrã
    # =====================================================================
    def _build_center(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.preview = PreviewWidget(self.engine)
        self.preview.decorate = self._decorate_preview
        lay.addWidget(self.preview, 3)

        score = QHBoxLayout()
        self.score_lbl = [label("", "Score"), label("", "Score")]
        col = QVBoxLayout()
        col.addWidget(self.score_lbl[0])
        col.addWidget(self.score_lbl[1])
        score.addLayout(col, 1)
        self.status_lbl = label("", "Status")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        score.addWidget(self.status_lbl)
        lay.addLayout(score)

        grid = QGridLayout()
        self.point_btn = []
        for side in (A, B):
            c = side * 2
            big = button("PONTO", lambda _=False, s=side: self._point(s), "Big")
            big.setMinimumHeight(64)
            self.point_btn.append(big)
            grid.addWidget(big, 0, c, 1, 2)
            actions = [("Ás", PointKind.ACE, True), ("Winner", PointKind.WINNER, True),
                       ("Dupla falta", PointKind.DOUBLE_FAULT, False), ("Erro não forçado", PointKind.UNFORCED_ERROR, False),
                       ("Erro forçado", PointKind.FORCED_ERROR, False), ("Bola fora", PointKind.OUT, False),
                       ("Rede", PointKind.NET, False)]
            for i, (txt, kind, wins) in enumerate(actions):
                b = button(txt, lambda _=False, s=side, k=kind, wn=wins: self._action(s, k, wn))
                grid.addWidget(b, 1 + i // 2, c + i % 2)
        lay.addLayout(grid)

        row = QHBoxLayout()
        self.fault_btn = button("Falta no 1.º serviço (F)", self._toggle_fault)
        self.fault_btn.setCheckable(True)
        row.addWidget(self.fault_btn)
        self.net_a = QCheckBox("A subiu à rede")
        self.net_b = QCheckBox("B subiu à rede")
        row.addWidget(self.net_a)
        row.addWidget(self.net_b)
        row.addStretch()
        row.addWidget(button("Trocar servidor", self._swap_server, tooltip="Só antes do primeiro ponto"))
        row.addWidget(button("↶ Desfazer (Ctrl+Z)", self._undo))
        logs = button("LOGS", self._logs, tooltip="Tudo o que se fez neste jogo: apagar e repor pontos e faltas")
        logs.setMaximumWidth(80)
        row.addWidget(logs)
        row.addWidget(button("✎ Corrigir marcador…", self._correct,
                             tooltip="Tirar/dar pontos ou jogos a cada jogador, apagar ou trocar um ponto do histórico"))
        lay.addLayout(row)
        return w

    def _build_graphics_panel(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        g = QGroupBox("Grafismo (clique = TAKE / CLEAR)")
        gl = QVBoxLayout(g)
        self.ov_buttons: list[OverlayButton] = []

        def add(text, oid, before=None):
            b = OverlayButton(text, oid, self.mgr, before)
            self.ov_buttons.append(b)
            gl.addWidget(b)
            return b

        add("Marcador (S)", "scorebug")
        add("Torneio / ronda", "tournament_bug")
        add("Apresentação jogador A", "player_intro", lambda: self._intro(A))
        self.intro_b_btn = OverlayButton("Apresentação jogador B", "player_intro", self.mgr, lambda: self._intro(B))
        self.ov_buttons.append(self.intro_b_btn)
        gl.addWidget(self.intro_b_btn)
        # ficha do jogador: qual jogador (A/B) e de que lado do ecrã
        row_card = QHBoxLayout()
        self.card_player = QComboBox()
        self.card_player.addItems(["Jogador A", "Jogador B"])
        self.card_pos = QComboBox()
        self.card_pos.addItem("à esquerda", "left")
        self.card_pos.addItem("à direita", "right")
        for c in (self.card_player, self.card_pos):
            c.currentIndexChanged.connect(self._card_changed)
            row_card.addWidget(c)
        cb_ = OverlayButton("Ficha do jogador", "player_card", self.mgr, self._push_card)
        self.ov_buttons.append(cb_)
        row_card.addWidget(cb_, 1)
        gl.addLayout(row_card)
        add("Player vs Player", "pvp", self._matchup)
        add("Apresentação do encontro (comparação)", "matchup", self._matchup)
        srow = QHBoxLayout()
        self.stat_set = QComboBox()
        self.stat_set.addItems(list(STAT_SETS))
        self.stat_set.setCurrentText("Resumo do encontro")
        self.stat_set.currentTextChanged.connect(lambda *_: self.pres.push_stats(self.match, self.stat_set.currentText()))
        srow.addWidget(self.stat_set, 1)
        sb = OverlayButton("Estatísticas", "stats", self.mgr,
                           lambda: self.pres.push_stats(self.match, self.stat_set.currentText()))
        self.ov_buttons.append(sb)
        srow.addWidget(sb, 1)
        gl.addLayout(srow)
        add("Mapa de calor / distância", "heatmap", self._push_movement)
        add("Resultado (set / final)", "result")
        self.auto_hl = QCheckBox("Break/Set/Match point automático")
        self.auto_hl.setChecked(True)
        self.auto_hl.toggled.connect(lambda v: setattr(self.pres, "auto_highlight", v))
        gl.addWidget(self.auto_hl)
        lay.addWidget(g)

        g = QGroupBox("Mensagem")
        gl = QVBoxLayout(g)
        self.msg = QComboBox()
        self.msg.setEditable(True)
        self.msg.addItems(MESSAGES)
        self.msg_sub = QLineEdit()
        self.msg_sub.setPlaceholderText("Texto pequeno (opcional)")
        gl.addWidget(self.msg)
        gl.addWidget(self.msg_sub)
        mb = OverlayButton("Mensagem", "message", self.mgr, self._push_message)
        self.ov_buttons.append(mb)
        gl.addWidget(mb)
        sp = QHBoxLayout()
        self.speed = QSpinBox()
        self.speed.setRange(0, 270)
        self.speed.setSuffix(" km/h")
        sp.addWidget(self.speed, 1)
        spb = OverlayButton("Velocidade serviço", "serve_speed", self.mgr, self._push_speed)
        self.ov_buttons.append(spb)
        sp.addWidget(spb, 1)
        gl.addLayout(sp)
        lay.addWidget(g)

        self.production = ProductionPanel(self.engine)
        self.ov_buttons += self.production.buttons
        lay.addWidget(self.production)

        self.custom = CustomGraphicsPanel(self.engine, self.sport_id,
                                          lambda: template_context(self.pres, self.match, self.custom.side),
                                          player_names=self.pres.names)
        self.ov_buttons.append(self.custom.take_btn)
        lay.addWidget(self.custom)

        g = QGroupBox("Tracking dos jogadores")
        gl = QVBoxLayout(g)
        self.track_on = QCheckBox("Ativar tracking")
        self.track_on.toggled.connect(self._toggle_tracking)
        gl.addWidget(self.track_on)
        self.track_debug = QCheckBox("Mostrar deteções no preview")
        self.track_debug.setChecked(True)
        gl.addWidget(self.track_debug)
        row = QHBoxLayout()
        self.track_pause = button("Pausar", self._toggle_pause)
        self.track_pause.setCheckable(True)
        row.addWidget(self.track_pause)
        row.addWidget(button("Zerar", self._reset_tracking))
        row.addWidget(button("Trocar lados", self._swap_sides,
                             tooltip="Os jogadores estão trocados no tracking? Corrige agora e daqui para a frente "
                                     "(as mudanças de campo continuam a trocar sozinhas)"))
        gl.addLayout(row)
        self.track_info = label("", "Muted", wrap=True)
        gl.addWidget(self.track_info)
        lay.addWidget(g)
        lay.addStretch()
        return w


    # =====================================================================
    # Pontuação
    # =====================================================================
    def _point(self, side: int):
        self._add(side, PointKind.NORMAL)

    def _action(self, side: int, kind: PointKind, wins: bool):
        """`side` é quem fez a ação. wins=True -> ganha o ponto; False -> o adversário ganha."""
        if kind == PointKind.ACE and side != self.match.server:
            self.status_lbl.setText("Só quem serve pode fazer ás")
            return
        if kind == PointKind.DOUBLE_FAULT and side != self.match.server:
            self.status_lbl.setText("Só quem serve faz dupla falta")
            return
        self._add(side if wins else 1 - side, kind)

    def _add(self, winner: int, kind: PointKind):
        if self.match.finished:
            QMessageBox.information(self, "Encontro", "O jogo já terminou. Use “Terminar e voltar à preparação”.")
            return
        if self.pres.started_at is None:
            self.pres.started_at = time.time()
        at_net = A if self.net_a.isChecked() else (B if self.net_b.isChecked() else None)
        sets_before = len([s for s in self.match.sets if s.winner is not None])
        try:
            self.match.add_point(winner, serve=2 if self.pending_fault else 1, kind=kind, at_net=at_net)
        except ValueError as exc:
            self.status_lbl.setText(str(exc))
            return
        self.pending_fault = False
        self.fault_btn.setChecked(False)
        self.net_a.setChecked(False)
        self.net_b.setChecked(False)
        self._after_change()
        if len([s for s in self.match.sets if s.winner is not None]) > sets_before:
            self.status_lbl.setText("FIM DO SET — 'Resultado' mostra o parcial")

    def _logs(self):
        from .logs_dialog import LogsDialog

        LogsDialog(lambda: self.match, self.pres.names(), self.ops, self._after_change, self).exec()

    def _correct(self):
        from .correction_dialog import CorrectionDialog

        CorrectionDialog(lambda: self.match, self.pres.names(), self._after_change, self).exec()

    def _toggle_fault(self):
        self.pending_fault = self.fault_btn.isChecked()

    def _undo(self):
        self.match.undo()
        self._after_change()

    def _swap_server(self):
        if self.match.has_points:
            QMessageBox.information(self, "Servidor", "Só é possível trocar antes do primeiro ponto.")
            return
        self.match.first_server = 1 - self.match.first_server
        self.match.replay()
        self._after_change()

    def _after_change(self):
        self._refresh()
        self._save()

    def _refresh(self):
        m = self.match
        names = self.pres.names()
        pts = m.point_labels()
        for side in (A, B):
            serve = "●" if (m.server == side and not m.finished) else "  "
            sets = "  ".join(str(s.games[side]) for s in m.sets)
            self.score_lbl[side].setText(f"{serve} {names[side]:<14}   {sets}    [{pts[side]}]")
            self.point_btn[side].setText(f"PONTO {names[side]}  ({'Q' if side == A else 'P'})")
        hl = m.highlight()
        status = {"deuce": "IGUAIS", "advantage": "VANTAGEM", "deciding_point": "PONTO DECISIVO",
                  "tiebreak": "TIE-BREAK", "match_tiebreak": "MATCH TIE-BREAK"}.get(m.game_status(), "")
        if m.finished:
            status = f"VENCEDOR: {names[m.winner]}  {m.score_line()}"
        elif hl:
            status = f"{hl[0]} {names[hl[1]]}"
        if self.pending_fault:
            status += "  · 2.º serviço"
        self.status_lbl.setText(status)
        self.pres.push_all(m)
        for oid in getattr(self, "overrides", {}):        # grafismos do utilizador nos botões
            ov = self.mgr.get(oid)
            if isinstance(ov, ButtonOverride):
                ov.refresh_context()
        if hasattr(self, "custom"):
            self.custom.update_context()
        if self.mgr.get("stats") and self.mgr.get("stats").is_on:
            self.pres.push_stats(m, self.stat_set.currentText())
        self._refresh_overlay_buttons()

    def _refresh_overlay_buttons(self):
        for b in self.ov_buttons:
            b.refresh()

    # =====================================================================
    # Grafismo do utilizador nos botões (ex.: o seu PLAYER VS PLAYER)
    # =====================================================================
    def _button_context(self, data: dict) -> dict:
        return button_context(self.pres, self.match, self.engine.settings.production, data)

    def apply_overrides(self):
        self.overrides = apply_overrides(self.mgr, self.sport_id, self.engine.settings.graphics_overrides,
                                         BUTTON_IDS, self._button_context)
        for b in self.ov_buttons:
            base = getattr(b, "base_text", b.text())
            name = self.overrides.get(b.overlay_id)
            b.setText(f"★ {base}" if name else base)
            b.setToolTip(f"Grafismo: {name}  (botão direito para trocar)" if name else
                         "Botão direito: usar um grafismo seu neste botão" if b.overlay_id in BUTTON_IDS else "")
        if self.uid:
            self._refresh()
            if self.mgr.get("player_intro"):
                self.pres.push_player_intro(0)

    def _button_menu(self, btn):
        oid, current = btn.overlay_id, self.overrides.get(btn.overlay_id, "")
        menu = QMenu(self)
        menu.addSection("Grafismo deste botão")
        a = menu.addAction("Original do BROADSport")
        a.setCheckable(True)
        a.setChecked(not current)
        a.triggered.connect(lambda: self._assign(oid, ""))
        templates = list_templates(self.sport_id)
        if templates:
            menu.addSeparator()
        for t in templates:
            a = menu.addAction(t.name)
            a.setCheckable(True)
            a.setChecked(t.name == current)
            a.triggered.connect(lambda _=False, n=t.name: self._assign(oid, n))
        menu.addSeparator()
        menu.addAction("Editor de grafismos…", self.custom.open_editor)
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _assign(self, oid: str, name: str):
        linked = assign(self.engine.settings, self.sport_id, oid, name)
        self.custom.reload()
        self.apply_overrides()
        if linked:
            self.status_lbl.setText(f"{linked} campos ligados à base de dados pelo nome das camadas")


    # =====================================================================
    # Grafismo
    # =====================================================================
    def _push_card(self):
        self.pres.push_player_card(self.card_player.currentIndex(), self.card_pos.currentData())

    def _card_changed(self, *_):
        self._push_card()            # se estiver no ar, muda logo

    def _intro(self, side: int):
        self.pres.push_player_intro(side)

    def _matchup(self):
        self.pres.push_all(self.match)

    def _push_message(self):
        self.mgr.get("message").update_data(text=self.msg.currentText(), subtext=self.msg_sub.text())

    def _push_speed(self):
        self.mgr.get("serve_speed").update_data(kmh=self.speed.value(), name=self.pres.names()[self.match.server])

    def _push_movement(self):
        self.pres.movement = self.tracker.movement_payload()
        self.pres.push_all(self.match)
        if self.mgr.get("stats").is_on:
            self.pres.push_stats(self.match, self.stat_set.currentText())

    # =====================================================================
    # Tracking
    # =====================================================================
    def _toggle_tracking(self, on: bool):
        if on and not self.cal.valid:
            QMessageBox.information(self, "Tracking", "O campo ainda não está calibrado.\n"
                                    "Vá a ◀ Preparação ▸ Tracking ▸ Calibrar campo (clicar nos 4 cantos).")
            self.track_on.setChecked(False)
            return
        if on:
            self.tracker.start()
        else:
            self.tracker.stop()

    def _swap_sides(self):
        """Correção: quem estava no lado 1 passa para o 2 (desde o início do jogo) e as contas do tracking
        já feitas trocam de jogador."""
        self.match.a_starts_near = not self.match.a_starts_near
        self.match.replay()
        tp = self.tracker.players
        tp[0], tp[1] = tp[1], tp[0]
        self._after_change()
        self._tick()

    def _toggle_pause(self):
        self.tracker.paused = self.track_pause.isChecked()

    def _reset_tracking(self):
        if QMessageBox.question(self, "Tracking", "Zerar distâncias e mapas de calor?") == QMessageBox.StandardButton.Yes:
            self.tracker.reset()

    def set_calibration(self, cal):
        """A calibração faz-se na preparação; aqui só se recebe a nova."""
        self.cal = cal
        self.tracker.cal = cal

    def _decorate_preview(self, img):
        if self.track_on.isChecked() and self.track_debug.isChecked():
            import cv2
            h, w = img.shape[:2]
            frame = self.engine.latest_input()
            if frame is not None:
                big = self.tracker.debug_draw(frame.bgra)
                overlay = cv2.resize(big, (w, h))
                return cv2.addWeighted(img, 0.35, overlay, 0.65, 0)
        return img

    def _tick(self):
        p = self.tracker.players
        info = self.tracker.status_text()
        names = self.pres.names()
        on1 = self.match.player_on_near_side
        info += f"\nLADO 1: {names[on1]}   ·   LADO 2: {names[1 - on1]}"
        if self.track_on.isChecked():
            info += f"\nA: {p[0].distance_m:.0f} m   B: {p[1].distance_m:.0f} m"
            if self.mgr.get("heatmap").is_on:
                self._push_movement()
        self.track_info.setText(info)
        if self.mgr.get("result").is_on:
            self.pres.push_all(self.match)

    def _shortcuts(self):
        for key, fn in (("Q", lambda: self._point(A)), ("P", lambda: self._point(B)),
                        ("F", lambda: (self.fault_btn.toggle(), self._toggle_fault())),
                        ("Ctrl+Z", self._undo), ("S", lambda: (self.mgr.toggle("scorebug"),
                                                              self._refresh_overlay_buttons()))):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)


    # =====================================================================
    # Gravação (a cada ponto)
    # =====================================================================
    def _save(self, finished: bool | None = None):
        if not self.uid:
            return
        finished = self.match.finished if finished is None else finished
        tracking = self.tracker.to_dict()
        tracking["started_at"] = self.pres.started_at
        tracking["ops"] = self.ops[-500:]
        pa, pb = self.pres.players
        try:
            self.db.save_match(self.uid, self.match.to_dict(), player_a_id=pa.get("id"), player_b_id=pb.get("id"),
                               tournament_id=self.db.save_tournament(self.pres.event["tournament"])
                               if self.pres.event.get("tournament") else None,
                               round_name=self.pres.event.get("round", ""), court=self.pres.event.get("court", ""),
                               tracking=tracking, score_line=self.match.score_line(), winner=self.match.winner,
                               finished=finished, status="finished" if finished else "live")
        except Exception:
            log.exception("guardar jogo")

    def _overlays_changed(self):
        self._refresh_overlay_buttons()
        # registo para os LOGS: o que entrou e saiu do ar
        now_on = {oid for oid, ov in self.mgr.overlays.items() if ov.is_on}
        prev = getattr(self, "_prev_on", set())
        if self.uid:
            for oid in sorted(now_on - prev):
                self.ops.append({"t": time.time(), "text": f"TAKE  {self._ov_name(oid)}"})
            for oid in sorted(prev - now_on):
                self.ops.append({"t": time.time(), "text": f"CLEAR  {self._ov_name(oid)}"})
        self._prev_on = now_on
        # só o que fica no ar (marcador, torneio, ...); os que saem sozinhos não interessam
        on = [oid for oid, ov in self.mgr.overlays.items() if ov.is_on and not ov.auto_clear_s]
        self.on_air_changed.emit(on)

    def _ov_name(self, oid: str) -> str:
        ov = self.mgr.get(oid)
        return getattr(ov, "name", oid) if ov else oid

    def shutdown_match(self):
        """Trocar de jogo sem o terminar: grava-o (fica em pausa) e tira o grafismo dele do ar."""
        self._save()
        self.mgr.clear_all()

    def shutdown(self):
        self._save()
        self.tracker.stop()
        if self.tracker.on_frame in self.engine.frame_listeners:
            self.engine.frame_listeners.remove(self.tracker.on_frame)
        if self._overlays_changed in self.mgr.listeners:
            self.mgr.listeners.remove(self._overlays_changed)
        self.timer.stop()
        self.preview.timer.stop()
