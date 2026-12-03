"""Modo PREPARAÇÃO (ténis/padel): preparar os jogos antes de irem para o ar.

    ┌ Jogos do dia ───────┐ ┌ Jogo | Base de dados | Grafismos | Testes ───────────┐
    │ ● AO VIVO  A vs B   │ │  jogadores, torneio, formato, árbitro, comentadores  │
    │ 1. C vs D  14:30    │ │                                                      │
    │ 2. E vs F           │ │                                                      │
    │ [+ Novo] [Duplicar] │ │                                   [▶ IR PARA LIVE]   │
    └─────────────────────┘ └──────────────────────────────────────────────────────┘

Cada alteração grava logo na base de dados (não há botão "Guardar"). A aba Testes
(barras + mil ciclos) só existe aqui: durante o LIVE não se manda sinal de teste por engano.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox, QScrollArea,
                               QSplitter, QTabWidget, QVBoxLayout, QWidget)

from broadsport.overlays.base import OverlayManager
from broadsport.ui.tests_page import TestsPage
from broadsport.ui.widgets import button, label

from ..data.database import TennisDatabase, player_short
from ..engine.scoring import TennisMatch
from ..graphics.presenter import TennisPresenter, template_context
from .database_tab import DatabaseTab
from .match_setup import MatchSetupForm

STATUS_TXT = {"live": "● AO VIVO", "prepared": "", "finished": "✓ terminado"}


class PrepView(QWidget):
    go_live = Signal(str)        # uid do jogo a pôr no ar

    def __init__(self, engine, db: TennisDatabase, sport_id: str, presets: dict, default_preset: str):
        super().__init__()
        self.engine, self.db, self.sport_id = engine, db, sport_id
        self.presets, self.default_preset = presets, default_preset
        self.uid: str | None = None
        self.on_air_uid: str | None = None     # jogo que está no LIVE (em pausa enquanto se prepara outro)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._build_list())
        self.tabs = QTabWidget()
        self.form = MatchSetupForm(db, presets, default_preset)
        self.form.changed.connect(self._schedule_save)
        jogo = QWidget()
        jl = QVBoxLayout(jogo)
        jl.setContentsMargins(0, 0, 0, 0)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(self.form)
        jl.addWidget(sa, 1)
        bar = QHBoxLayout()
        self.title = label("", "H2")
        bar.addWidget(self.title, 1)
        self.live_btn = button("▶  IR PARA LIVE", self._go_live, "Big")
        self.live_btn.setMinimumHeight(56)
        bar.addWidget(self.live_btn)
        jl.addLayout(bar)
        self.tabs.addTab(jogo, "Jogo")
        self.db_tab = DatabaseTab(db, sport_id)
        self.tabs.addTab(self.db_tab, "Base de dados")
        self.tabs.addTab(self._build_graphics_tab(), "Grafismos")
        self.tests = TestsPage(engine)
        self.tabs.addTab(self.tests, "Testes")
        self.tabs.currentChanged.connect(self._tab_changed)
        split.addWidget(self.tabs)
        split.setSizes([360, 1240])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self._save)
        self.refresh_list()

    # =====================================================================
    # Lista de jogos
    # =====================================================================
    def _build_list(self) -> QWidget:
        w = QWidget()
        w.setMinimumWidth(320)
        lay = QVBoxLayout(w)
        lay.addWidget(label("Jogos preparados", "H2"))
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._selected)
        self.list.itemDoubleClicked.connect(lambda *_: self._go_live())
        lay.addWidget(self.list, 1)
        self.show_done = QCheckBox("Mostrar terminados")
        self.show_done.toggled.connect(lambda *_: self.refresh_list(self.uid))
        lay.addWidget(self.show_done)
        row = QHBoxLayout()
        row.addWidget(button("+ Novo jogo", self._new, "Primary"))
        row.addWidget(button("Duplicar", self._duplicate, tooltip="Copia torneio, formato, árbitro... para o próximo"))
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(button("▲", lambda: self._move(-1), tooltip="Subir na ordem"))
        row.addWidget(button("▼", lambda: self._move(1), tooltip="Descer na ordem"))
        row.addWidget(button("Apagar", self._delete, "Danger"))
        lay.addLayout(row)
        return w

    def refresh_list(self, select: str | None = None):
        select = select or self.uid
        self.list.blockSignals(True)
        self.list.clear()
        n = 0
        for p in self.db.plans(include_finished=self.show_done.isChecked()):
            n += 1 if p["status"] == "prepared" else 0
            item = QListWidgetItem(self._item_text(p, n))
            item.setData(Qt.ItemDataRole.UserRole, p["uid"])
            if p["status"] == "live":
                item.setForeground(Qt.GlobalColor.red)
            elif p["status"] == "finished":
                item.setForeground(Qt.GlobalColor.gray)
            self.list.addItem(item)
        self.list.blockSignals(False)
        row = next((i for i in range(self.list.count())
                    if self.list.item(i).data(Qt.ItemDataRole.UserRole) == select), 0 if self.list.count() else -1)
        if row >= 0:
            self.list.setCurrentRow(row)
        else:
            self.uid = None
            self._show_empty()

    @staticmethod
    def _item_text(p: dict, n: int) -> str:
        a = p.get("short_a") or p.get("player_a") or "Jogador A"
        b = p.get("short_b") or p.get("player_b") or "Jogador B"
        s = p.get("setup") or {}
        head = STATUS_TXT.get(p["status"]) or f"{n}."
        extra = " · ".join(x for x in (s.get("scheduled"), s.get("round"), s.get("court")) if x)
        score = f"\n   {p['score_line']}" if p.get("score_line") else ""
        return f"{head}  {a}  vs  {b}" + (f"\n   {extra}" if extra else "") + score

    def _selected(self, item, _prev=None):
        self._flush()
        if item is None:
            return
        self.uid = item.data(Qt.ItemDataRole.UserRole)
        m = self.db.get_match(self.uid)
        if not m:
            return
        pa = self.db.get_player(m["player_a_id"]) if m.get("player_a_id") else None
        pb = self.db.get_player(m["player_b_id"]) if m.get("player_b_id") else None
        self.form.reload_tournaments()
        self.form.load(m.get("setup") or {}, pa, pb)
        self.form.setEnabled(m["status"] != "finished" and not (m["status"] == "live" and m.get("data", {}).get("records")))
        self._update_title(m)

    def _update_title(self, m: dict):
        st = m["status"]
        names = [player_short(p) or d for p, d in zip(self.form_players(), ("Jogador A", "Jogador B"))]
        self.title.setText(f"{names[0]}  vs  {names[1]}" + ("   (a decorrer)" if st == "live" else ""))
        self.live_btn.setEnabled(st != "finished")
        self.live_btn.setText("▶  VOLTAR AO LIVE" if st == "live" else "▶  IR PARA LIVE")

    def form_players(self) -> list[dict]:
        return [self.form.pick[0].player, self.form.pick[1].player]

    def _show_empty(self):
        self.form.load({}, None, None)
        self.form.setEnabled(False)
        self.title.setText("Crie um jogo com “+ Novo jogo”")
        self.live_btn.setEnabled(False)

    def _new(self):
        self._flush()
        base = {}
        if self.uid and (src := self.db.get_match(self.uid)):
            # o que normalmente se mantém de jogo para jogo
            keep = ("tournament", "court", "preset", "referee", "referee_role", "commentators")
            base = {k: v for k, v in (src.get("setup") or {}).items() if k in keep}
        self.uid = self.db.create_plan(base)
        self.refresh_list(self.uid)
        self.tabs.setCurrentIndex(0)
        self.form.pick[0].edit.setFocus()

    def _duplicate(self):
        if not self.uid:
            return
        self._flush()
        self.refresh_list(self.db.duplicate_plan(self.uid))

    def _move(self, delta: int):
        if self.uid:
            self.db.move_plan(self.uid, delta)
            self.refresh_list(self.uid)

    def _delete(self):
        if not self.uid:
            return
        m = self.db.get_match(self.uid)
        if m and m["status"] == "live" or self.uid == self.on_air_uid:
            QMessageBox.information(self, "Apagar", "Este jogo está a decorrer. Termine-o primeiro no LIVE.")
            return
        if QMessageBox.question(self, "Apagar", "Apagar este jogo da lista?") != QMessageBox.StandardButton.Yes:
            return
        self._save_timer.stop()
        self.db.delete_match(self.uid)
        self.uid = None
        self.refresh_list()

    # =====================================================================
    # Gravação automática
    # =====================================================================
    def _schedule_save(self):
        self._save_timer.start()
        if self.uid and (m := self.db.get_match(self.uid)):
            self._update_title(m)

    def _flush(self):
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save()

    def _save(self):
        if not self.uid:
            return
        a, b = self.form.player_ids()
        self.db.update_plan(self.uid, self.form.setup(), a, b)
        current = self.list.currentItem()
        p = next((x for x in self.db.plans(True) if x["uid"] == self.uid), None)
        if current and p:
            n = sum(1 for i in range(self.list.currentRow() + 1)
                    if not self.list.item(i).text().startswith(("●", "✓")))
            current.setText(self._item_text(p, n))

    # =====================================================================
    # Grafismos e testes
    # =====================================================================
    def _build_graphics_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label(
            "Os grafismos personalizados (templates, PSD, GTZIP do vMix) desenham-se e animam-se no editor. "
            "O editor abre com os dados do jogo selecionado na lista, para ver já os nomes, bandeiras e fotos "
            "certos.\n\nO marcador, apresentações, estatísticas, etc. usam os dados preparados na aba “Jogo”.",
            "Muted", wrap=True))
        lay.addWidget(button("Abrir editor de grafismos…", self.open_editor, "Primary"))
        lay.addStretch()
        return w

    def preview_context(self, side: int = 0) -> dict:
        """Contexto dos campos {player.*}, {score.*}... com os dados do jogo selecionado (sem ir para o ar)."""
        pres = TennisPresenter(OverlayManager(self.engine.overlays.theme))
        pres.players = self.form_players()
        s = self.form.setup()
        pres.seeds = s["seeds"]
        pres.event = {k: s[k] for k in ("tournament", "round", "court")}
        fmt = self.presets.get(s["preset"]) or next(iter(self.presets.values()))
        return template_context(pres, TennisMatch(fmt, s["first_server"], s["a_near"]), side)

    def open_editor(self):
        from broadsport.ui.template_editor import TemplateEditor

        TemplateEditor(self, sport=self.sport_id, theme_name=self.engine.settings.theme,
                       context=self.preview_context()).exec()

    def _tab_changed(self, i: int):
        if self.tabs.widget(i) is self.db_tab:
            self.db_tab.fill_matches()

    # =====================================================================
    # Ir para o LIVE
    # =====================================================================
    def _go_live(self):
        if not self.uid:
            return
        self._flush()
        a, b = self.form.player_ids()
        if (not a or not b) and QMessageBox.question(
                self, "Ir para LIVE", "Falta escolher um dos jogadores. Ir para o LIVE mesmo assim?") \
                != QMessageBox.StandardButton.Yes:
            return
        if self.engine.test_signal is not None:
            if QMessageBox.question(self, "Ir para LIVE", "O sinal de teste (barras / mil ciclos) está no ar.\n"
                                    "Desligar e ir para o LIVE?") != QMessageBox.StandardButton.Yes:
                return
            self.engine.stop_test()
        self.tests.shutdown()
        self.go_live.emit(self.uid)

    def showEvent(self, ev):
        self.refresh_list(self.uid)
        super().showEvent(ev)

    def shutdown(self):
        self._flush()
        self.tests.shutdown()
