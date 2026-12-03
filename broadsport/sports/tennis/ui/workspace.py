"""Ecrã de trabalho do ténis (o padel também o usa, com as regras dele).

Separadores:
  Encontro       — preparar o jogo, marcar pontos, pôr grafismos no ar, tracking
  Base de dados  — jogadores (com skills), encontros, exportar/importar

Cada coluna de botões de ponto pertence a UM jogador e regista o que ESSE
jogador fez: "Ponto/Ás/Winner" dão-lhe o ponto; "Dupla falta/Erro/Fora/Rede"
dão o ponto ao adversário. Assim as estatísticas ficam certas sem pensar.
"""

from __future__ import annotations

import json
import logging
import time
import uuid

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QFileDialog, QFormLayout, QGridLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLineEdit, QMessageBox, QRadioButton, QScrollArea,
                               QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from broadsport.core.paths import data_dir, exports_dir
from broadsport.tracking.court import Calibration
from broadsport.tracking.tracker import NetSportTracker
from broadsport.ui.custom_graphics import CustomGraphicsPanel
from broadsport.ui.widgets import OverlayButton, PreviewWidget, button, label

from ..database import TennisDatabase, player_display_name
from ..overlays import ALL_OVERLAYS
from ..presenter import TennisPresenter, template_context
from ..scoring import A, B, PRESETS, PointKind, TennisMatch
from ..stats import STAT_SETS
from .dialogs import AtpSearchDialog, CalibrationDialog, PlayerDialog


def import_from_atp(parent, db: TennisDatabase, atp_id: str | None = None, query: str = "") -> int | None:
    """Importa da ATP (browser interno) e grava na base de dados. Devolve o id local do jogador."""
    from .atp_browser import import_with_browser, webengine_available

    if not webengine_available():   # sem browser interno: janela antiga de pesquisa
        dlg = AtpSearchDialog(db, query, parent)
        return dlg.player_id if dlg.exec() else None
    data = import_with_browser(parent, atp_id, query)
    if not data:
        return None
    data.pop("_missing", None)
    if not data.get("short_name") and data.get("last_name"):
        data["short_name"] = f"{(data.get('first_name') or '')[:1]}. {data['last_name']}".upper().strip(". ")
    return db.save_player(data)

log = logging.getLogger(__name__)

MESSAGES = ["", "Interrupção por chuva", "Tempo médico", "Desafio (Hawk-Eye)", "Aquecimento", "Pausa de casa de banho",
            "Mudança de campo", "Retoma em breve"]


class PlayerPicker(QWidget):
    """Campo de nome com sugestões da base de dados + botões ATP e editar."""

    def __init__(self, db: TennisDatabase, title: str, on_change):
        super().__init__()
        self.db, self.on_change = db, on_change
        self.player: dict = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(f"{title}: escreva o nome ou cole o link da ATP e carregue Enter")
        self.completer = QCompleter([])
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer.activated.connect(self._picked)
        self.edit.setCompleter(self.completer)
        self.edit.textEdited.connect(self._suggest)
        self.edit.returnPressed.connect(self._enter)
        row.addWidget(self.edit, 1)
        row.addWidget(button("ATP", self._atp, tooltip="Procurar no site oficial da ATP"))
        row.addWidget(button("✎", self._edit, tooltip="Ver/editar ficha (cria nova se não existir)"))
        lay.addLayout(row)
        self.info = label("", "Muted")
        lay.addWidget(self.info)
        self._map: dict[str, dict] = {}

    def _suggest(self, text: str):
        if len(text) < 2:
            return
        rows = self.db.search_players(text)
        self._map = {f"{player_display_name(r)} ({r.get('country_code') or '—'})": r for r in rows}
        self.completer.model().setStringList(list(self._map))  # type: ignore[attr-defined]

    def _picked(self, text: str):
        if text in self._map:
            self.set_player(self._map[text])

    def _enter(self):
        text = self.edit.text().strip()
        from .. import atp
        if atp.looks_like_atp_link(text):
            pid = import_from_atp(self, self.db, atp_id=atp.id_from_url(text))
            if pid:
                self.set_player(self.db.get_player(pid))
            return
        rows = self.db.search_players(text, 2)
        if len(rows) == 1:
            self.set_player(rows[0])
        elif not rows:
            self._atp()

    def _atp(self):
        pid = import_from_atp(self, self.db, query=self.edit.text().strip())
        if pid:
            self.set_player(self.db.get_player(pid))

    def _edit(self):
        base = self.player or {"last_name": self.edit.text().strip()}
        dlg = PlayerDialog(self.db, base, self)
        if dlg.exec() and dlg.player_id:
            self.set_player(self.db.get_player(dlg.player_id))

    def set_player(self, p: dict | None):
        self.player = dict(p or {})
        self.edit.setText(player_display_name(self.player))
        bits = [self.player.get("country_code") or "", f"#{self.player['ranking']}" if self.player.get("ranking") else "",
                self.player.get("plays") or ""]
        self.info.setText("  ·  ".join(b for b in bits if b))
        self.on_change()


class TennisWorkspace(QWidget):
    HELP = ("Q / P — ponto jogador A / B\nF — falta no 1.º serviço\nCtrl+Z — desfazer ponto\n"
            "S — marcador (TAKE/CLEAR)")

    def __init__(self, engine, sport_id: str = "tennis", presets: dict | None = None,
                 default_preset: str = "atp_bo3"):
        super().__init__()
        self.engine, self.sport_id = engine, sport_id
        self.db = TennisDatabase(sport_id=sport_id)
        self.mgr = engine.overlays
        for cls in ALL_OVERLAYS:
            self.mgr.add(cls())
        self.pres = TennisPresenter(self.mgr)
        self.presets = presets or PRESETS
        self.match = TennisMatch(self.presets[default_preset])
        self.match_uid = uuid.uuid4().hex
        self.pending_fault = False
        self.default_preset = default_preset
        self.autosave_path = data_dir() / f"encontro-em-curso-{sport_id}.json"

        self.cal = Calibration.load(sport_id)
        tcfg = engine.settings.tracking
        self.tracker = NetSportTracker(self.cal, lambda: self.match.player_on_near_side, tcfg.model_file,
                                       tcfg.use_gpu, tcfg.every_n_frames, tcfg.confidence)
        engine.frame_listeners.append(self.tracker.on_frame)

        tabs = QTabWidget()
        tabs.addTab(self._build_match_tab(), "Encontro")
        tabs.addTab(self._build_db_tab(), "Base de dados")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(tabs)

        self._shortcuts()
        self.mgr.listeners.append(self._refresh_overlay_buttons)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self._refresh()
        self._recovery = self._read_autosave()   # ler já, antes de o novo encontro gravar por cima
        if self._recovery:
            QTimer.singleShot(300, self._offer_recovery)

    # =====================================================================
    # Separador "Encontro"
    # =====================================================================
    def _build_match_tab(self) -> QWidget:
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._scroll(self._build_setup_panel()))
        split.addWidget(self._build_center())
        split.addWidget(self._scroll(self._build_graphics_panel()))
        split.setSizes([420, 820, 380])
        return split

    @staticmethod
    def _scroll(w: QWidget) -> QScrollArea:
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(w)
        sa.setMinimumWidth(340)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return sa

    def _build_setup_panel(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        g = QGroupBox("Jogadores")
        gl = QVBoxLayout(g)
        self.pick = [PlayerPicker(self.db, "Jogador A", self._players_changed),
                     PlayerPicker(self.db, "Jogador B", self._players_changed)]
        for i, p in enumerate(self.pick):
            gl.addWidget(label("Jogador A (azul)" if i == 0 else "Jogador B (laranja)"))
            gl.addWidget(p)
        seeds = QHBoxLayout()
        self.seed = [QLineEdit(), QLineEdit()]
        for i, s in enumerate(self.seed):
            s.setPlaceholderText("Cabeça de série A" if i == 0 else "Cabeça de série B")
            s.textChanged.connect(self._players_changed)
            seeds.addWidget(s)
        gl.addLayout(seeds)
        lay.addWidget(g)

        g = QGroupBox("Torneio")
        f = QFormLayout(g)
        self.ev_tournament = QComboBox()
        self.ev_tournament.setEditable(True)
        self.ev_tournament.addItems([""] + [t["name"] for t in self.db.tournaments()])
        self.ev_round = QComboBox()
        self.ev_round.setEditable(True)
        self.ev_round.addItems(["", "1.ª ronda", "2.ª ronda", "3.ª ronda", "Oitavos de final", "Quartos de final",
                                "Meias-finais", "Final", "Qualifying"])
        self.ev_court = QLineEdit()
        for wdg in (self.ev_tournament, self.ev_round):
            wdg.currentTextChanged.connect(self._event_changed)
        self.ev_court.textChanged.connect(self._event_changed)
        f.addRow("Torneio", self.ev_tournament)
        f.addRow("Ronda", self.ev_round)
        f.addRow("Campo", self.ev_court)
        lay.addWidget(g)

        g = QGroupBox("Formato e início")
        f = QFormLayout(g)
        self.preset = QComboBox()
        for k, fmt in self.presets.items():
            self.preset.addItem(fmt.name, k)
        self.preset.setCurrentIndex(self.preset.findData(self.default_preset))
        f.addRow("Formato", self.preset)
        srv = QHBoxLayout()
        self.first_a, self.first_b = QRadioButton("A"), QRadioButton("B")
        self.first_a.setChecked(True)
        srv.addWidget(self.first_a)
        srv.addWidget(self.first_b)
        f.addRow("Primeiro a servir", srv)
        near = QHBoxLayout()
        self.near_a, self.near_b = QRadioButton("A"), QRadioButton("B")
        self.near_a.setChecked(True)
        near.addWidget(self.near_a)
        near.addWidget(self.near_b)
        f.addRow("Perto da câmara no início", near)
        f.addRow(button("Novo encontro", self._new_match, "Primary"))
        lay.addWidget(g)
        lay.addStretch()
        return w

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
        add("Apresentação do encontro", "matchup", self._matchup)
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

        self.custom = CustomGraphicsPanel(self.engine, self.sport_id,
                                          lambda: template_context(self.pres, self.match))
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
        row.addWidget(button("Calibrar campo", self._calibrate))
        self.track_pause = button("Pausar", self._toggle_pause)
        self.track_pause.setCheckable(True)
        row.addWidget(self.track_pause)
        row.addWidget(button("Zerar", self._reset_tracking))
        gl.addLayout(row)
        self.track_info = label("", "Muted", wrap=True)
        gl.addWidget(self.track_info)
        lay.addWidget(g)
        lay.addStretch()
        return w

    # =====================================================================
    # Separador "Base de dados"
    # =====================================================================
    def _build_db_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        top = QHBoxLayout()
        self.db_filter = QLineEdit()
        self.db_filter.setPlaceholderText("Filtrar jogadores…")
        self.db_filter.textChanged.connect(self._fill_players)
        top.addWidget(self.db_filter, 1)
        top.addWidget(button("+ Novo jogador", self._db_new))
        top.addWidget(button("Procurar na ATP", self._db_atp))
        top.addWidget(button("Editar", self._db_edit))
        top.addWidget(button("Apagar", self._db_delete, "Danger"))
        lay.addLayout(top)
        self.players_tbl = QTableWidget(0, 8)
        self.players_tbl.setHorizontalHeaderLabels(["Nome", "País", "Ranking", "Idade", "Altura", "Mão", "Títulos",
                                                    "ID ATP"])
        self.players_tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.players_tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.players_tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.players_tbl.setAlternatingRowColors(True)
        self.players_tbl.doubleClicked.connect(self._db_edit)
        lay.addWidget(self.players_tbl, 2)

        lay.addWidget(label("Encontros guardados", "H2"))
        self.matches_tbl = QTableWidget(0, 6)
        self.matches_tbl.setHorizontalHeaderLabels(["Data", "Torneio", "Ronda", "Jogador A", "Jogador B", "Resultado"])
        self.matches_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.matches_tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.matches_tbl, 1)

        io = QHBoxLayout()
        io.addWidget(label("Exportar / importar:", "Muted"))
        io.addWidget(button("Exportar JSON", self._export_json))
        io.addWidget(button("Exportar CSV (Excel)", self._export_csv))
        io.addWidget(button("Cópia da base (.sqlite)", self._export_sqlite))
        io.addSpacing(20)
        io.addWidget(button("Importar JSON", self._import_json))
        io.addWidget(button("Importar jogadores CSV", self._import_csv))
        io.addStretch()
        lay.addLayout(io)
        self._fill_players()
        self._fill_matches()
        return w

    def _fill_players(self, *_):
        from ..database import age_from

        text = self.db_filter.text().strip()
        rows = self.db.search_players(text, 5000) if text else self.db.all_players()
        self.players_tbl.setRowCount(len(rows))
        for r, p in enumerate(rows):
            vals = [player_display_name(p), p.get("country_code") or "", p.get("ranking") or "",
                    age_from(p.get("birth_date")) or "", p.get("height_cm") or "", p.get("plays") or "",
                    p.get("titles") or "", p.get("atp_id") or ""]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                it.setData(Qt.ItemDataRole.UserRole, p["id"])
                self.players_tbl.setItem(r, c, it)

    def _fill_matches(self):
        rows = self.db.recent_matches()
        self.matches_tbl.setRowCount(len(rows))
        for r, m in enumerate(rows):
            for c, v in enumerate([m["played_at"][:16].replace("T", " "), m.get("tournament") or "", m["round"],
                                   m.get("player_a") or "", m.get("player_b") or "", m["score_line"]]):
                self.matches_tbl.setItem(r, c, QTableWidgetItem(str(v or "")))

    def _selected_player_id(self) -> int | None:
        it = self.players_tbl.item(self.players_tbl.currentRow(), 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _db_new(self):
        if PlayerDialog(self.db, None, self).exec():
            self._fill_players()

    def _db_atp(self):
        if import_from_atp(self, self.db, query=self.db_filter.text().strip()):
            self._fill_players()

    def _db_edit(self, *_):
        pid = self._selected_player_id()
        if pid and PlayerDialog(self.db, self.db.get_player(pid), self).exec():
            self._fill_players()

    def _db_delete(self):
        pid = self._selected_player_id()
        if pid and QMessageBox.question(self, "Apagar", "Apagar este jogador da base de dados?") == \
                QMessageBox.StandardButton.Yes:
            try:
                self.db.delete_player(pid)
            except Exception as exc:
                QMessageBox.warning(self, "Apagar", f"Não foi possível apagar (tem encontros associados?)\n{exc}")
            self._fill_players()

    def _export_json(self):
        path, _ = QFileDialog.getSaveFileName(self, "Exportar base de dados",
                                              str(exports_dir() / f"{self.sport_id}-{time.strftime('%Y%m%d')}.json"),
                                              "JSON (*.json)")
        if path:
            self.db.export_json(path)
            QMessageBox.information(self, "Exportar", f"Base de dados exportada para:\n{path}")

    def _export_csv(self):
        folder = QFileDialog.getExistingDirectory(self, "Pasta para os CSV", str(exports_dir()))
        if folder:
            files = self.db.export_csv(folder)
            QMessageBox.information(self, "Exportar", "Criados:\n" + "\n".join(str(f) for f in files))

    def _export_sqlite(self):
        path, _ = QFileDialog.getSaveFileName(self, "Cópia da base de dados",
                                              str(exports_dir() / f"{self.sport_id}-{time.strftime('%Y%m%d')}.sqlite"),
                                              "SQLite (*.sqlite)")
        if path:
            self.db.backup_sqlite(path)

    def _import_json(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar base de dados", str(exports_dir()), "JSON (*.json)")
        if not path:
            return
        try:
            counts = self.db.import_json(path)
        except Exception as exc:
            QMessageBox.warning(self, "Importar", str(exc))
            return
        QMessageBox.information(self, "Importar", "\n".join(f"{k}: {v} registo(s)" for k, v in counts.items()))
        self._fill_players()
        self._fill_matches()

    def _import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar jogadores (CSV)", "", "CSV (*.csv)")
        if path:
            try:
                n = self.db.import_csv("players", path)
            except Exception as exc:
                QMessageBox.warning(self, "Importar", str(exc))
                return
            QMessageBox.information(self, "Importar", f"{n} jogador(es) importados/atualizados.")
            self._fill_players()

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
            QMessageBox.information(self, "Encontro", "O encontro já terminou. Crie um novo encontro.")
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

    def _toggle_fault(self):
        self.pending_fault = self.fault_btn.isChecked()

    def _undo(self):
        self.match.undo()
        self._after_change()

    def _swap_server(self):
        if self.match.records:
            QMessageBox.information(self, "Servidor", "Só é possível trocar antes do primeiro ponto.")
            return
        self.match.first_server = 1 - self.match.first_server
        self.match.replay()
        self._after_change()

    def _new_match(self):
        if self.match.records and not self.match.finished and QMessageBox.question(
                self, "Novo encontro", "Há um encontro a decorrer. Começar outro?") != QMessageBox.StandardButton.Yes:
            return
        self.match = TennisMatch(self.presets[self.preset.currentData()], A if self.first_a.isChecked() else B,
                                 self.near_a.isChecked())
        self.match_uid = uuid.uuid4().hex
        self.pres.started_at = None
        self.tracker.reset()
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
        self.pres.seeds = [s.text().strip() for s in self.seed]
        self.pres.push_all(m)
        if hasattr(self, "custom"):
            self.custom.update_context()
        if self.mgr.get("stats") and self.mgr.get("stats").is_on:
            self.pres.push_stats(m, self.stat_set.currentText())
        self._refresh_overlay_buttons()

    def _refresh_overlay_buttons(self):
        for b in self.ov_buttons:
            b.refresh()

    # =====================================================================
    # Grafismo
    # =====================================================================
    def _players_changed(self):
        self.pres.players = [self.pick[0].player, self.pick[1].player]
        pa, pb = self.pres.players
        self.pres.h2h = self.db.head_to_head(pa["id"], pb["id"]) if pa.get("id") and pb.get("id") else None
        self._refresh()

    def _event_changed(self, *_):
        self.pres.event = {"tournament": self.ev_tournament.currentText().strip(),
                           "round": self.ev_round.currentText().strip(), "court": self.ev_court.text().strip()}
        self._refresh()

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
            QMessageBox.information(self, "Tracking", "Primeiro calibre o campo (clique nos 4 cantos).")
            self.track_on.setChecked(False)
            self._calibrate()
            return
        if on:
            self.tracker.start()
        else:
            self.tracker.stop()

    def _toggle_pause(self):
        self.tracker.paused = self.track_pause.isChecked()

    def _reset_tracking(self):
        if QMessageBox.question(self, "Tracking", "Zerar distâncias e mapas de calor?") == QMessageBox.StandardButton.Yes:
            self.tracker.reset()

    def _calibrate(self):
        dlg = CalibrationDialog(self.engine, self.sport_id, self)
        if dlg.exec():
            self.cal = dlg.calibration
            self.tracker.cal = self.cal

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
        if self.track_on.isChecked():
            p = self.tracker.players
            self.track_info.setText(
                f"{self.tracker.detector_name or 'a carregar…'} · {self.tracker.analysis_fps:.1f} análises/s\n"
                f"A: {p[0].distance_m:.0f} m   B: {p[1].distance_m:.0f} m"
                + ("" if self.cal.valid else "\n⚠ campo por calibrar"))
            if self.mgr.get("heatmap").is_on:
                self._push_movement()
        else:
            self.track_info.setText("Desligado" if self.cal.valid else "Desligado · campo por calibrar")
        if self.mgr.get("result").is_on:
            self.pres.push_all(self.match)

    # =====================================================================
    # Atalhos, gravação e recuperação
    # =====================================================================
    def _shortcuts(self):
        for key, fn in (("Q", lambda: self._point(A)), ("P", lambda: self._point(B)),
                        ("F", lambda: (self.fault_btn.toggle(), self._toggle_fault())),
                        ("Ctrl+Z", self._undo), ("S", lambda: (self.mgr.toggle("scorebug"),
                                                              self._refresh_overlay_buttons()))):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)

    def _save(self):
        data = self.match.to_dict()
        payload = {"uid": self.match_uid, "match": data, "players": [p.get("id") for p in self.pres.players],
                   "event": self.pres.event, "started_at": self.pres.started_at, "tracking": self.tracker.to_dict()}
        try:
            self.autosave_path.write_text(json.dumps(payload), encoding="utf-8")
        except OSError:
            log.exception("autosave")
        if not self.match.records:
            return
        try:
            t_id = self.db.save_tournament(self.pres.event["tournament"]) if self.pres.event.get("tournament") else None
            pa, pb = self.pres.players
            self.db.save_match(self.match_uid, data, player_a_id=pa.get("id"), player_b_id=pb.get("id"),
                               tournament_id=t_id, round_name=self.pres.event.get("round", ""),
                               court=self.pres.event.get("court", ""), tracking=self.tracker.to_dict(),
                               score_line=self.match.score_line(), winner=self.match.winner,
                               finished=self.match.finished)
            if self.match.finished:
                self._fill_matches()
        except Exception:
            log.exception("guardar encontro")

    def _read_autosave(self):
        if not self.autosave_path.exists():
            return None
        try:
            payload = json.loads(self.autosave_path.read_text(encoding="utf-8"))
            m = TennisMatch.from_dict(payload["match"])
        except Exception:
            return None
        return (payload, m) if m.records and not m.finished else None

    def _offer_recovery(self):
        payload, m = self._recovery
        self._recovery = None
        if self.match.records:   # o operador já começou outro encontro
            return
        if QMessageBox.question(self, "Recuperar encontro",
                                f"Há um encontro por acabar ({m.score_line() or 'início'}). Continuar esse encontro?") \
                != QMessageBox.StandardButton.Yes:
            return
        self.match, self.match_uid = m, payload.get("uid", self.match_uid)
        self.pres.started_at = payload.get("started_at")
        for picker, pid in zip(self.pick, payload.get("players", [])):
            if pid:
                picker.set_player(self.db.get_player(pid))
        ev = payload.get("event") or {}
        self.ev_tournament.setCurrentText(ev.get("tournament", ""))
        self.ev_round.setCurrentText(ev.get("round", ""))
        self.ev_court.setText(ev.get("court", ""))
        self.tracker.load_dict(payload.get("tracking") or {})
        self._refresh()

    def shutdown(self):
        self._save()
        self.tracker.stop()
        if self.tracker.on_frame in self.engine.frame_listeners:
            self.engine.frame_listeners.remove(self.tracker.on_frame)
        if self._refresh_overlay_buttons in self.mgr.listeners:
            self.mgr.listeners.remove(self._refresh_overlay_buttons)
        self.timer.stop()
        self.preview.timer.stop()
