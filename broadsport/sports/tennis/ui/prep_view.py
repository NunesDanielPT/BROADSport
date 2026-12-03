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
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox, QScrollArea,
                               QSplitter, QTabWidget, QVBoxLayout, QWidget)

from broadsport.overlays.base import OverlayManager
from broadsport.ui.tests_page import TestsPage
from broadsport.ui.widgets import button, label

from ..data.database import TennisDatabase, player_short
from ..engine.scoring import TennisMatch
from ..graphics import buttons as gbtn
from ..graphics.buttons import BUTTONS, assign
from ..graphics.starters import create_editable
from ..graphics.presenter import TennisPresenter, template_context
from .database_tab import DatabaseTab
from .match_setup import MatchSetupForm

STATUS_TXT = {"live": "● AO VIVO", "prepared": "", "finished": "✓ terminado"}


class PrepView(QWidget):
    go_live = Signal(str)        # uid do jogo a pôr no ar
    overrides_changed = Signal()  # mudou o grafismo de algum botão
    calibrated = Signal(object)   # nova calibração do campo (tracking)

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
        self.form.engine = engine           # para a escolha do multiview deste jogo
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
        self.db_tab = DatabaseTab(db, sport_id)
        self.tabs.addTab(self.db_tab, "Base de dados")
        self.tabs.addTab(self._build_graphics_tab(), "Grafismos")
        self.tabs.addTab(self._build_tracking_tab(), "Tracking")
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
        self.show_done.setChecked(True)          # os jogos terminados ficam na lista (no fim)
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
        self._show_done_box(m)

    def _update_title(self, m: dict):
        st = m["status"]
        names = [player_short(p) or d for p, d in zip(self.form_players(), ("Jogador A", "Jogador B"))]
        self.title.setText(f"{names[0]}  vs  {names[1]}" + ("   (a decorrer)" if st == "live" else ""))
        self.live_btn.setEnabled(st != "finished")
        self.live_btn.setText("▶  VOLTAR AO LIVE" if st == "live" else "▶  IR PARA LIVE")

    def form_players(self) -> list[dict]:
        return [self.form.pick[0].player, self.form.pick[1].player]

    # -- jogo terminado ----------------------------------------------------------------------
    def _build_done_box(self) -> QWidget:
        g = QGroupBox("Jogo terminado")
        g.setObjectName("DoneBox")
        lay = QVBoxLayout(g)
        self.done_info = label("", "H2")
        lay.addWidget(self.done_info)
        row = QHBoxLayout()
        row.addWidget(button("Exportar relatório PDF…", self._export_pdf, "Primary",
                             tooltip="Resultado, estatísticas, tracking e todos os pontos do jogo"))
        row.addWidget(button("Reiniciar o jogo", self._restart_match,
                             tooltip="Apaga os pontos e volta a preparado (jogadores, torneio… ficam)"))
        row.addWidget(button("Jogar outro igual", self._duplicate,
                             tooltip="Cria um jogo novo com a mesma preparação (este fica como está)"))
        row.addWidget(button("Apagar o jogo", self._delete, "Danger"))
        row.addStretch()
        lay.addLayout(row)
        g.setVisible(False)
        self.done_box = g
        return g

    def _show_done_box(self, m: dict | None):
        done = bool(m) and m["status"] == "finished"
        self.done_box.setVisible(done)
        if done:
            score = m.get("score_line") or "sem pontos"
            names = [player_short(p) or d for p, d in zip(self.form_players(), ("Jogador A", "Jogador B"))]
            win = f"   ·   venceu {names[m['winner']]}" if m.get("winner") in (0, 1) else ""
            self.done_info.setText(f"✓ Este jogo terminou:  {score}{win}")

    def _export_pdf(self):
        from PySide6.QtWidgets import QFileDialog

        from broadsport.core.paths import exports_dir

        from ..report import export_pdf

        if not self.uid:
            return
        m = self.db.get_match(self.uid)
        names = [player_short(p) or d for p, d in zip(self.form_players(), ("A", "B"))]
        safe = "".join(c if c.isalnum() else "-" for c in f"{names[0]}-vs-{names[1]}").strip("-")
        default = str(exports_dir() / f"relatorio-{safe}-{(m.get('played_at') or '')[:10]}.pdf")
        path, _ = QFileDialog.getSaveFileName(self, "Exportar relatório", default, "PDF (*.pdf)")
        if not path:
            return
        try:
            export_pdf(self.db, self.uid, path)
        except Exception as exc:
            QMessageBox.warning(self, "Relatório", f"Não foi possível criar o PDF:\n{exc}")
            return
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _restart_match(self):
        if self.uid and self.uid == self.on_air_uid:
            QMessageBox.information(self, "Reiniciar o jogo", "Este jogo ainda está aberto no Live.\n"
                                    "Volte ao Live e carregue em “Terminar jogo e voltar à preparação”.")
            return
        if not self.uid or QMessageBox.question(
                self, "Reiniciar o jogo", "Apagar todos os pontos, estatísticas e tracking deste jogo e voltar a "
                "pô-lo como preparado?\n(Jogadores, torneio, árbitro… ficam.)\n\nIsto não se pode desfazer — "
                "exporte o relatório PDF antes, se quiser guardar.") != QMessageBox.StandardButton.Yes:
            return
        self.db.reset_match(self.uid)
        self.refresh_list(self.uid)

    def _show_empty(self):
        self._show_done_box(None)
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

        g = QGroupBox("Presets de grafismo (ex.: um por evento)")
        gl = QHBoxLayout(g)
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(260)
        gl.addWidget(self.preset_combo, 1)
        gl.addWidget(button("Carregar", self._load_preset, "Primary",
                            tooltip="Põe nos botões os grafismos guardados neste preset"))
        gl.addWidget(button("Guardar como novo…", self._save_preset_as))
        gl.addWidget(button("Atualizar", self._update_preset, tooltip="Grava as escolhas atuais neste preset"))
        gl.addWidget(button("Apagar", self._delete_preset, "Danger"))
        lay.addWidget(g)

        g = QGroupBox("Que grafismo sai em cada botão")
        gl = QVBoxLayout(g)
        gl.addWidget(label(
            "Escolha um grafismo seu (importado de GTZIP / PSD ou feito no editor) para substituir o do "
            "BROADSport, ou carregue em “Editar” para criar uma versão editável do original (cores, letra, "
            "posições, animações). Os dados continuam a vir da base de dados pelo NOME das camadas: "
            "NOME A, NOME B, FOTO A, BANDEIRA B, PAÍS A, RANKING B, IDADE A, ALTURA, PESO, TREINADOR, "
            "CABEÇA DE SÉRIE, H2H A, LOGO (logótipo do evento), TORNEIO, RONDA, CAMPO, RESULTADO, ÁRBITRO, "
            "COMENTADOR 1, MENSAGEM, VELOCIDADE… Camadas com {campos} escritos à mão também funcionam.",
            "Muted", wrap=True))
        grid = QGridLayout()
        self.override_combo: dict[str, QComboBox] = {}
        for i, (oid, title) in enumerate(BUTTONS):
            grid.addWidget(label(title), i, 0)
            cb = QComboBox()
            cb.currentIndexChanged.connect(lambda _i, o=oid: self._override_changed(o))
            self.override_combo[oid] = cb
            grid.addWidget(cb, i, 1)
            eb = button("Editar…", lambda _=False, o=oid: self._edit_button(o),
                        tooltip="Abre o grafismo deste botão no editor (cria uma versão editável se for o original)")
            grid.addWidget(eb, i, 2)
        grid.setColumnStretch(1, 1)
        gl.addLayout(grid)
        gl.addWidget(label("Estatísticas e mapa de calor: tabelas desenhadas pelo programa — pode trocá-las por um "
                           "grafismo seu (campos stats.*), mas não há versão editável automática.", "Muted",
                           wrap=True))
        self.override_msg = label("", "Muted", wrap=True)
        gl.addWidget(self.override_msg)
        lay.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button("Abrir o OVERLAYCREATOR…", self.open_editor, "Primary"))
        row.addWidget(label("abre com os dados do jogo selecionado (nomes, fotos, bandeiras, logótipo)", "Muted"))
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
            if chosen and chosen not in names:
                cb.addItem(f"⚠ {chosen} (não encontrado)", chosen)
            cb.setCurrentIndex(max(0, cb.findData(chosen)))
            cb.blockSignals(False)
        self._fill_presets()

    def _override_changed(self, oid: str):
        name = self.override_combo[oid].currentData() or ""
        linked = assign(self.engine.settings, self.sport_id, oid, name)
        self.override_msg.setText(f"“{name}”: {linked} camadas ligadas sozinhas à base de dados." if linked else "")
        self.overrides_changed.emit()

    def _edit_button(self, oid: str):
        name = self.override_combo[oid].currentData() or ""
        if not name:
            tpl = create_editable(oid, self.sport_id)
            if tpl is None:
                QMessageBox.information(self, "Editar", "Este grafismo não tem versão editável automática.\n"
                                        "Pode fazer um seu no editor e escolhê-lo para este botão.")
                return
            name = tpl.name
            assign(self.engine.settings, self.sport_id, oid, name)
            self.overrides_changed.emit()
        self.open_editor(select=name)

    # -- presets ------------------------------------------------------------------------
    def _fill_presets(self):
        st = self.engine.settings
        active = st.active_overlay_preset.get(self.sport_id, "")
        self.preset_combo.blockSignals(True)
        self.preset_combo.clear()
        names = sorted(gbtn.presets(st, self.sport_id))
        if not names:
            self.preset_combo.addItem("(ainda sem presets)", "")
        for n in names:
            self.preset_combo.addItem(n, n)
        self.preset_combo.setCurrentIndex(max(0, self.preset_combo.findData(active)))
        self.preset_combo.blockSignals(False)
        self.form.set_graphics_presets(names)

    def _load_preset(self):
        name = self.preset_combo.currentData()
        if name and gbtn.load_preset(self.engine.settings, self.sport_id, name):
            self._fill_overrides()
            self.override_msg.setText(f"Preset “{name}” carregado.")
            self.overrides_changed.emit()

    def _save_preset_as(self):
        from PySide6.QtWidgets import QInputDialog

        name, ok = QInputDialog.getText(self, "Guardar preset", "Nome do preset (ex.: OPEN BELÉM):",
                                        text=self.form.tournament.currentText().strip())
        if ok and name.strip():
            gbtn.save_preset(self.engine.settings, self.sport_id, name.strip())
            self.engine.settings.active_overlay_preset[self.sport_id] = name.strip()
            self._fill_presets()
            self.override_msg.setText(f"Preset “{name.strip()}” guardado.")

    def _update_preset(self):
        name = self.preset_combo.currentData()
        if name:
            gbtn.save_preset(self.engine.settings, self.sport_id, name)
            self.override_msg.setText(f"Preset “{name}” atualizado com as escolhas atuais.")

    def _delete_preset(self):
        name = self.preset_combo.currentData()
        if name and QMessageBox.question(self, "Apagar preset", f"Apagar o preset “{name}”?\n"
                                         "(os grafismos em si não são apagados)") == QMessageBox.StandardButton.Yes:
            gbtn.delete_preset(self.engine.settings, self.sport_id, name)
            self._fill_presets()

    # -- tracking -----------------------------------------------------------------------
    def _build_tracking_tab(self) -> QWidget:
        from PySide6.QtWidgets import QLabel

        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Calibração do campo", "H2"))
        lay.addWidget(label(
            "Com a câmara já no plano do jogo: clique nos 4 cantos do campo e nas 2 pontas da rede, escolha a "
            "área fora do campo e confira o LADO 1 / LADO 2. Fica guardada para os jogos seguintes (só é preciso "
            "repetir se a câmara mudar). Em que lado começa cada jogador escolhe-se no separador Jogo; nas "
            "mudanças de campo troca sozinho.", "Muted", wrap=True))
        row = QHBoxLayout()
        row.addWidget(button("Calibrar campo…", self._calibrate, "Primary"))
        row.addWidget(button("Atualizar imagem", self._refresh_cal_preview))
        self.cal_status = label("", "Muted")
        row.addWidget(self.cal_status, 1)
        lay.addLayout(row)
        self.cal_sides = label("", "H2")
        lay.addWidget(self.cal_sides)
        self.cal_preview = QLabel()
        self.cal_preview.setMinimumHeight(360)
        self.cal_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.cal_preview, 1)
        self._refresh_cal_preview()
        return w

    def _refresh_cal_preview(self, *_):
        from broadsport.tracking.court import Calibration
        from broadsport.tracking.tracker import draw_calibration
        from broadsport.ui.widgets import bgra_to_qimage
        from PySide6.QtGui import QPixmap

        cal = Calibration.load(self.sport_id)
        if not cal.valid:
            self.cal_status.setText("⚠ Campo por calibrar")
        elif len(cal.net_points) != 2:
            self.cal_status.setText("⚠ Calibração antiga (sem a rede): calibre outra vez para os lados ficarem certos")
        else:
            self.cal_status.setText("✔ Campo calibrado")
        s = self.form.setup()
        names = [p.get("short_name") or p.get("last_name") or d
                 for p, d in zip(self.form_players(), ("Jogador A", "Jogador B"))]
        first = 0 if s.get("a_near", True) else 1
        self.cal_sides.setText(f"No início deste jogo:  LADO 1 = {names[first]}   ·   LADO 2 = {names[1 - first]}")
        frame = self.engine.latest_input()
        img = (frame.bgra if frame is not None else self.engine.program_frame()).copy()
        if cal.valid:
            draw_calibration(img, cal, names=(names[first], names[1 - first]))
        pix = QPixmap.fromImage(bgra_to_qimage(img))
        self.cal_preview.setPixmap(pix.scaled(960, 540, Qt.AspectRatioMode.KeepAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation))

    def _calibrate(self):
        from .calibration_dialog import CalibrationDialog

        dlg = CalibrationDialog(self.engine, self.sport_id, self)
        if dlg.exec():
            self._refresh_cal_preview()
            self.calibrated.emit(dlg.calibration)

    def preview_context(self, side: int = 0) -> dict:
        """Contexto dos campos {player.*}, {score.*}... com os dados do jogo selecionado (sem ir para o ar)."""
        pres = TennisPresenter(OverlayManager(self.engine.overlays.theme))
        pres.players = self.form_players()
        s = self.form.setup()
        pres.seeds = s["seeds"]
        pres.event = {k: s[k] for k in ("tournament", "round", "court")}
        pres.event["logo"] = self.db.tournament_logo(s["tournament"])
        fmt = self.presets.get(s["preset"]) or next(iter(self.presets.values()))
        return template_context(pres, TennisMatch(fmt, s["first_server"], s["a_near"]), side)

    def open_editor(self, select: str | None = None):
        from broadsport.ui.template_editor import open_overlay_creator

        def done():
            self._fill_overrides()          # pode ter importado / criado grafismos novos
            self.overrides_changed.emit()

        open_overlay_creator(self, sport=self.sport_id, theme_name=self.engine.settings.theme,
                             context=self.preview_context(), select=select or None, on_close=done)

    def _tab_changed(self, i: int):
        if self.tabs.widget(i) is self.db_tab:
            self.db_tab.fill_matches()
        elif self.tabs.tabText(i) == "Grafismos":
            self._fill_overrides()
        elif self.tabs.tabText(i) == "Tracking":
            self._refresh_cal_preview()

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
