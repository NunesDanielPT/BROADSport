"""Futebol — modo PREPARAÇÃO: lista de jogos + separadores Jogo · Equipas · Grafismos · Testes.

Igual ao ténis na forma de trabalhar: cada alteração grava logo; os jogos terminados ficam na lista
(com relatório PDF, reiniciar, jogar outro igual, apagar); Testes só aqui.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QListWidget,
                               QListWidgetItem, QMessageBox, QScrollArea, QSplitter, QTabWidget, QVBoxLayout, QWidget)

from broadsport.core.settings import save_settings
from broadsport.ui.tests_page import TestsPage
from broadsport.ui.widgets import button, label

from ..data.database import FootballDatabase
from .match_setup import FootballMatchForm
from .teams_tab import TeamsTab

# botões do Live cujo grafismo pode ser trocado por um do utilizador
BUTTONS = [("scorebug", "Marcador"), ("match_intro", "Apresentação do jogo"), ("lineup", "Onze / esquema"),
           ("player", "Jogador"), ("coach", "Treinador"), ("card", "Cartão"), ("foul", "Falta"),
           ("substitution", "Substituição"), ("goal", "Golo"), ("officials", "Equipa de arbitragem"),
           ("sponsors", "Patrocinadores"), ("stoppage", "Compensação"), ("replay", "Replay"), ("var", "VAR"),
           ("result", "Resultado"), ("stats", "Estatísticas"), ("shootout", "Penáltis"), ("message", "Mensagem")]


class FootballPrepView(QWidget):
    go_live = Signal(str)
    overrides_changed = Signal()

    def __init__(self, engine, db: FootballDatabase, sport_id: str):
        super().__init__()
        self.engine, self.db, self.sport_id = engine, db, sport_id
        self.uid: str | None = None
        self.on_air_uid: str | None = None
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._build_list())
        self.tabs = QTabWidget()
        self.form = FootballMatchForm(db)
        self.form.engine = engine
        self.form.changed.connect(self._schedule_save)
        jogo = QWidget()
        jl = QVBoxLayout(jogo)
        jl.setContentsMargins(0, 0, 0, 0)
        jl.addWidget(self._build_done_box())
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
        self.teams = TeamsTab(db)
        self.teams.changed.connect(self._teams_changed)
        self.tabs.addTab(self.teams, "Equipas")
        self.tabs.addTab(self._build_graphics_tab(), "Grafismos")
        self.tests = TestsPage(engine)
        self.tabs.addTab(self.tests, "Testes")
        self.tabs.currentChanged.connect(self._tab_changed)
        split.addWidget(self.tabs)
        split.setSizes([330, 1270])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(500)
        self._save_timer.timeout.connect(self._save)
        self.refresh_list()

    # -- lista ------------------------------------------------------------------------------
    def _build_list(self) -> QWidget:
        w = QWidget()
        w.setMinimumWidth(300)
        lay = QVBoxLayout(w)
        lay.addWidget(label("Jogos", "H2"))
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._selected)
        self.list.itemDoubleClicked.connect(lambda *_: self._go_live())
        lay.addWidget(self.list, 1)
        self.show_done = QCheckBox("Mostrar terminados")
        self.show_done.setChecked(True)
        self.show_done.toggled.connect(lambda *_: self.refresh_list(self.uid))
        lay.addWidget(self.show_done)
        row = QHBoxLayout()
        row.addWidget(button("+ Novo jogo", self._new, "Primary"))
        row.addWidget(button("Duplicar", self._duplicate))
        lay.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(button("▲", lambda: self._move(-1)))
        row.addWidget(button("▼", lambda: self._move(1)))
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
            head = {"live": "● AO VIVO", "finished": "✓"}.get(p["status"], f"{n}.")
            s = p.get("setup") or {}
            extra = " · ".join(x for x in (s.get("date"), s.get("competition"), s.get("round")) if x)
            txt = f"{head}  {p.get('home_short') or p.get('home') or 'Casa'}  vs  " \
                  f"{p.get('away_short') or p.get('away') or 'Fora'}" + (f"   {p['score_line']}" if p.get("score_line")
                                                                          else "") + (f"\n   {extra}" if extra else "")
            it = QListWidgetItem(txt)
            it.setData(Qt.ItemDataRole.UserRole, p["uid"])
            if p["status"] == "live":
                it.setForeground(Qt.GlobalColor.red)
            elif p["status"] == "finished":
                it.setForeground(Qt.GlobalColor.gray)
            self.list.addItem(it)
        self.list.blockSignals(False)
        row = next((i for i in range(self.list.count())
                    if self.list.item(i).data(Qt.ItemDataRole.UserRole) == select), 0 if self.list.count() else -1)
        if row >= 0:
            self.list.setCurrentRow(row)
            self._selected(self.list.currentItem())
        else:
            self.uid = None
            self.form.setEnabled(False)
            self.done_box.setVisible(False)
            self.title.setText("Crie um jogo com “+ Novo jogo” (e as equipas no separador Equipas)")
            self.live_btn.setEnabled(False)

    def _selected(self, item, _prev=None):
        self._flush()
        if item is None:
            return
        self.uid = item.data(Qt.ItemDataRole.UserRole)
        m = self.db.get_match(self.uid)
        if not m:
            return
        self.form.load(m.get("setup") or {}, m.get("home_id"), m.get("away_id"))
        live_started = m["status"] == "live" and (m.get("data") or {}).get("events")
        self.form.setEnabled(m["status"] != "finished" and not live_started)
        self._update_title(m)

    def _update_title(self, m: dict):
        h = self.db.get_team(m.get("home_id")) if m.get("home_id") else None
        a = self.db.get_team(m.get("away_id")) if m.get("away_id") else None
        st = m["status"]
        self.title.setText(f"{(h or {}).get('name', 'Casa')}  vs  {(a or {}).get('name', 'Fora')}"
                           + ("   (a decorrer)" if st == "live" else ""))
        self.live_btn.setEnabled(st != "finished")
        self.live_btn.setText("▶  VOLTAR AO LIVE" if st == "live" else "▶  IR PARA LIVE")
        self.done_box.setVisible(st == "finished")
        if st == "finished":
            self.done_info.setText(f"✓ Este jogo terminou:  {m.get('score_line') or ''}")

    def _new(self):
        self._flush()
        base = {}
        if self.uid and (src := self.db.get_match(self.uid)):
            keep = ("competition", "rules", "style", "sponsors", "sponsor_seconds", "clock_source", "clock_port",
                    "commentator1", "commentator2")
            base = {k: v for k, v in (src.get("setup") or {}).items() if k in keep}
        self.uid = self.db.create_plan(base)
        self.refresh_list(self.uid)
        self.tabs.setCurrentIndex(0)

    def _duplicate(self):
        if self.uid:
            self._flush()
            self.refresh_list(self.db.duplicate_plan(self.uid))

    def _move(self, d: int):
        if self.uid:
            self.db.move_plan(self.uid, d)
            self.refresh_list(self.uid)

    def _delete(self):
        if not self.uid:
            return
        if self.uid == self.on_air_uid:
            QMessageBox.information(self, "Apagar", "Este jogo está aberto no Live. Termine-o primeiro.")
            return
        if QMessageBox.question(self, "Apagar", "Apagar este jogo?") != QMessageBox.StandardButton.Yes:
            return
        self._save_timer.stop()
        self.db.delete_match(self.uid)
        self.uid = None
        self.refresh_list()

    # -- gravação --------------------------------------------------------------------------------
    def _schedule_save(self):
        self._save_timer.start()

    def _flush(self):
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save()

    def _save(self):
        if not self.uid:
            return
        h, a = self.form.team_ids()
        self.db.update_plan(self.uid, self.form.setup(), h, a)
        m = self.db.get_match(self.uid)
        if m:
            self._update_title(m)
            cur = self.list.currentItem()
            if cur:
                hs = (self.db.get_team(h) or {}).get("short_name") if h else "Casa"
                as_ = (self.db.get_team(a) or {}).get("short_name") if a else "Fora"
                head = cur.text().split("  ")[0]
                cur.setText(f"{head}  {hs}  vs  {as_}")

    def _teams_changed(self):
        self.form.reload_lists()

    # -- terminado ----------------------------------------------------------------------------------
    def _build_done_box(self) -> QWidget:
        g = QGroupBox("Jogo terminado")
        lay = QVBoxLayout(g)
        self.done_info = label("", "H2")
        lay.addWidget(self.done_info)
        row = QHBoxLayout()
        row.addWidget(button("Exportar relatório PDF…", self._export_pdf, "Primary"))
        row.addWidget(button("Reiniciar o jogo", self._restart))
        row.addWidget(button("Jogar outro igual", self._duplicate))
        row.addWidget(button("Apagar o jogo", self._delete, "Danger"))
        row.addStretch()
        lay.addLayout(row)
        g.setVisible(False)
        self.done_box = g
        return g

    def _export_pdf(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtWidgets import QFileDialog

        from broadsport.core.paths import exports_dir

        from ..report import export_pdf

        if not self.uid:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exportar relatório",
                                              str(exports_dir() / f"relatorio-futebol-{self.uid[:6]}.pdf"), "PDF (*.pdf)")
        if path:
            try:
                export_pdf(self.db, self.uid, path)
            except Exception as exc:
                QMessageBox.warning(self, "Relatório", f"Não foi possível criar o PDF:\n{exc}")
                return
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _restart(self):
        if not self.uid or self.uid == self.on_air_uid:
            return
        if QMessageBox.question(self, "Reiniciar o jogo", "Apagar golos, cartões, relógio e estatísticas deste jogo "
                                "e voltar a preparado? (Equipas, onzes e árbitros ficam.)") \
                != QMessageBox.StandardButton.Yes:
            return
        self.db.reset_match(self.uid)
        self.refresh_list(self.uid)

    # -- grafismos ---------------------------------------------------------------------------------------
    def _build_graphics_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("O estilo (Detalhado / Simples) escolhe-se em cada jogo, no separador Jogo. Aqui pode "
                            "trocar o grafismo de qualquer botão por um seu (GTZIP, PSD ou feito no editor). Campos "
                            "disponíveis: {home.name}, {away.logo}, {score.home}, {clock}, {minute}, {player.name}, "
                            "{player.number}, {team.logo}, {event.competition}, {stats.cantos.home}…", "Muted",
                            wrap=True))
        g = QGroupBox("Que grafismo sai em cada botão")
        grid = QGridLayout(g)
        self.override_combo: dict[str, QComboBox] = {}
        for i, (oid, title) in enumerate(BUTTONS):
            grid.addWidget(label(title), i, 0)
            cb = QComboBox()
            cb.currentIndexChanged.connect(lambda _i, o=oid: self._override_changed(o))
            self.override_combo[oid] = cb
            grid.addWidget(cb, i, 1)
        grid.setColumnStretch(1, 1)
        lay.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button("Abrir o OVERLAYCREATOR…", self.open_editor, "Primary"))
        row.addStretch()
        lay.addLayout(row)
        lay.addStretch()
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(w)
        self._fill_overrides()
        return sa

    def _fill_overrides(self):
        from broadsport.overlays.templates import list_templates

        names = [t.name for t in list_templates(self.sport_id)]
        cur = self.engine.settings.graphics_overrides
        for oid, cb in self.override_combo.items():
            chosen = cur.get(f"{self.sport_id}:{oid}", "")
            cb.blockSignals(True)
            cb.clear()
            cb.addItem("Original do BROADSport", "")
            for n in names:
                cb.addItem(f"★ {n}", n)
            cb.setCurrentIndex(max(0, cb.findData(chosen)))
            cb.blockSignals(False)

    def _override_changed(self, oid: str):
        name = self.override_combo[oid].currentData() or ""
        key = f"{self.sport_id}:{oid}"
        if name:
            self.engine.settings.graphics_overrides[key] = name
        else:
            self.engine.settings.graphics_overrides.pop(key, None)
        try:
            save_settings(self.engine.settings)
        except OSError:
            pass
        self.overrides_changed.emit()

    def open_editor(self, select: str | None = None):
        from broadsport.ui.template_editor import open_overlay_creator

        def done():
            self._fill_overrides()          # pode ter criado / importado grafismos novos
            self.overrides_changed.emit()

        open_overlay_creator(self, sport=self.sport_id, theme_name=self.engine.settings.theme, select=select,
                             on_close=done)

    def _tab_changed(self, i: int):
        if self.tabs.tabText(i) == "Grafismos":
            self._fill_overrides()
        elif self.tabs.tabText(i) == "Jogo":
            self.form.reload_lists()

    # -- live -----------------------------------------------------------------------------------------------
    def _go_live(self):
        if not self.uid:
            return
        self._flush()
        h, a = self.form.team_ids()
        if (not h or not a) and QMessageBox.question(self, "Ir para LIVE", "Falta escolher uma das equipas. "
                                                     "Ir para o LIVE mesmo assim?") != QMessageBox.StandardButton.Yes:
            return
        if self.engine.test_signal is not None:
            if QMessageBox.question(self, "Ir para LIVE", "O sinal de teste está no ar. Desligar e ir para o LIVE?") \
                    != QMessageBox.StandardButton.Yes:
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
