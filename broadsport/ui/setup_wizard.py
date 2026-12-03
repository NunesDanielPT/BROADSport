"""Assistente da configuração inicial (os mesmos formulários aparecem como separadores em settings_dialog.py).

Passos: Geral (língua/tema) ▸ Rede ▸ Áudio ▸ Entrada de vídeo ▸ Saídas ▸ Resumo.
Tudo é guardado em settings.json (ver broadsport/core/settings.py).
"""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLineEdit,
                               QListWidget, QListWidgetItem, QStackedWidget, QVBoxLayout, QWidget)

from broadsport.core.settings import (AppSettings, OUT_DECKLINK_EXTERNAL_KEY, OUT_FILL, OUT_KEY,
                                      OUT_KEY_ALPHA, VIDEO_DECKLINK, VIDEO_FILE, VIDEO_NDI, VIDEO_NONE,
                                      VIDEO_TEST, VideoOutputSettings)
from broadsport.overlays.theme import available_themes
from broadsport.video import devices
from broadsport.video.base import VIDEO_MODES

from .widgets import button, label, run_async

STEPS = ["Geral", "Rede", "Áudio", "Entrada de vídeo", "Saídas", "Multiview", "Resumo"]


def _combo(items: list[tuple[str, object]], current=None) -> QComboBox:
    c = QComboBox()
    for text, data in items:
        c.addItem(text, data)
    if current is not None:
        i = c.findData(current)
        if i >= 0:
            c.setCurrentIndex(i)
    return c


def _modes_combo(current: str) -> QComboBox:
    return _combo([(m.label, k) for k, m in VIDEO_MODES.items()], current)


class OutputEditor(QGroupBox):
    """Uma saída (NDI ou DeckLink). Sai SEMPRE só o grafismo: com alfa, fill+key, ou só FILL / só KEY."""

    def __init__(self, cfg: VideoOutputSettings, index: int, decklinks: list[dict], on_remove):
        super().__init__(f"Saída {index + 1}")
        self.cfg = cfg
        f = QFormLayout(self)
        self.form = f
        self.enabled = QCheckBox("Ativa")
        self.enabled.setChecked(cfg.enabled)
        f.addRow(self.enabled)
        self.kind = _combo([("NDI", VIDEO_NDI), ("Blackmagic DeckLink", VIDEO_DECKLINK)], cfg.kind)
        f.addRow("Tipo", self.kind)
        self.mode = QComboBox()
        f.addRow("Modo", self.mode)
        self.ndi_name = QLineEdit(cfg.ndi_name)
        f.addRow("Nome NDI", self.ndi_name)
        self.res = _combo([("1920x1080", (1920, 1080)), ("1280x720", (1280, 720)), ("3840x2160", (3840, 2160))],
                          (cfg.width, cfg.height))
        f.addRow("Resolução (NDI)", self.res)
        self.fps = _combo([("25", (25, 1)), ("50", (50, 1)), ("29.97", (30000, 1001)), ("30", (30, 1)),
                           ("59.94", (60000, 1001)), ("60", (60, 1))], (cfg.fps_num, cfg.fps_den))
        f.addRow("Imagens/s (NDI)", self.fps)
        self.device = _combo([(f"{d['index'] + 1}: {d['name']}" + ("" if d.get("has_output") else " (sem saída)"),
                               d["index"]) for d in decklinks] or [("Nenhuma placa encontrada", 0)],
                             cfg.decklink_device)
        f.addRow("Placa", self.device)
        self.dl_mode = _modes_combo(cfg.decklink_mode)
        f.addRow("Formato", self.dl_mode)
        f.addRow(button("Remover esta saída", on_remove))
        self.kind.currentIndexChanged.connect(self._sync)
        self._sync()

    def _sync(self):
        ndi = self.kind.currentData() == VIDEO_NDI
        cur = self.mode.currentData() or self.cfg.mode
        self.mode.clear()
        if ndi:
            opts = [("Grafismo com ALFA (fill + key no mesmo sinal NDI)", OUT_KEY_ALPHA),
                    ("Só FILL (par de outra saída em KEY)", OUT_FILL),
                    ("Só KEY (par de outra saída em FILL)", OUT_KEY)]
        else:
            opts = [("FILL + KEY pelo keyer da placa (fill na SDI 1, key na SDI 2)", OUT_DECKLINK_EXTERNAL_KEY),
                    ("Só FILL — placas/USB sem keyer (outra saída em KEY)", OUT_FILL),
                    ("Só KEY — placas/USB sem keyer (outra saída em FILL)", OUT_KEY)]
        for t, d in opts:
            self.mode.addItem(t, d)
        i = self.mode.findData(cur)
        self.mode.setCurrentIndex(max(0, i))
        for w in (self.ndi_name, self.res, self.fps):      # só mostra o que interessa a este tipo
            self.form.setRowVisible(w, ndi)
        for w in (self.device, self.dl_mode):
            self.form.setRowVisible(w, not ndi)

    def result(self) -> VideoOutputSettings:
        w, h = self.res.currentData()
        fn, fd = self.fps.currentData()
        return VideoOutputSettings(kind=self.kind.currentData(), mode=self.mode.currentData(),
                                   ndi_name=self.ndi_name.text().strip() or "BROADSport Overlay",
                                   decklink_device=self.device.currentData() or 0,
                                   decklink_mode=self.dl_mode.currentData(), width=w, height=h,
                                   fps_num=fn, fps_den=fd, enabled=self.enabled.isChecked())


class SetupWizard(QWidget):
    finished = Signal(object)   # AppSettings
    cancelled = Signal()

    def __init__(self, settings: AppSettings, first_run: bool = True):
        super().__init__()
        self.setObjectName("Page")
        self.s = copy.deepcopy(settings)
        self.first_run = first_run
        self.ndi_list: list[str] = []
        self.decklinks: list[dict] = []
        self.audio: list[dict] = []

        root = QHBoxLayout(self)
        root.setContentsMargins(30, 30, 30, 30)
        side = QVBoxLayout()
        side.addWidget(label("Configuração", "H1"))
        side.addWidget(label("Primeira utilização" if first_run else "Hardware e definições", "Muted"))
        self.steps = QListWidget()
        self.steps.setFixedWidth(230)
        for i, s in enumerate(STEPS):
            QListWidgetItem(f"{i + 1}.  {s}", self.steps)
        self.steps.currentRowChanged.connect(self._goto)
        side.addWidget(self.steps, 1)
        root.addLayout(side)

        main = QVBoxLayout()
        self.pages = QStackedWidget()
        main.addWidget(self.pages, 1)
        nav = QHBoxLayout()
        if not first_run:
            nav.addWidget(button("Cancelar", self.cancelled.emit))
        self.scan_btn = button("⟳ Procurar hardware outra vez", self.scan)
        nav.addWidget(self.scan_btn)
        nav.addStretch()
        self.back_btn = button("◀ Anterior", lambda: self._goto(self.pages.currentIndex() - 1))
        self.next_btn = button("Seguinte ▶", self._next, "Primary")
        nav.addWidget(self.back_btn)
        nav.addWidget(self.next_btn)
        main.addLayout(nav)
        root.addLayout(main, 1)

        self._build_pages()
        self.steps.setCurrentRow(0)
        self.scan()

    # -- deteção de hardware ------------------------------------------------------
    def scan(self):
        self.scan_btn.setEnabled(False)
        self.scan_btn.setText("A procurar placas e fontes NDI...")

        def work():
            ndi, ndi_err = devices.ndi_sources(1500)
            dl, dl_err = devices.decklink_devices()
            au, au_err = devices.audio_devices()
            return ndi, ndi_err, dl, dl_err, au, au_err

        run_async(work, self._scan_done, lambda e: self._scan_done(([], e, [], e, [], e)))

    def _scan_done(self, res):
        self.ndi_list, ndi_err, self.decklinks, dl_err, self.audio, au_err = res
        self.hw_msgs = {"ndi": ndi_err, "decklink": dl_err, "audio": au_err}
        self.scan_btn.setEnabled(True)
        self.scan_btn.setText("⟳ Procurar hardware outra vez")
        self._fill_audio()
        self._fill_input_sources()
        self._rebuild_outputs()

    # -- páginas --------------------------------------------------------------------
    def _page(self, title: str, help_text: str) -> tuple[QWidget, QVBoxLayout]:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label(title, "H2"))
        lay.addWidget(label(help_text, "Muted", wrap=True))
        self.pages.addWidget(w)
        return w, lay

    def _build_pages(self):
        # Geral
        _, lay = self._page("Geral", "Língua da interface e tema do grafismo.")
        f = QFormLayout()
        self.lang = _combo([("Português", "pt"), ("English", "en")], self.s.language)
        f.addRow("Língua", self.lang)
        self.theme = _combo([(n, n) for n in available_themes()] or [("default", "default")], self.s.theme)
        f.addRow("Tema do grafismo", self.theme)
        self.updates = QCheckBox("Procurar atualizações ao abrir")
        self.updates.setChecked(self.s.check_updates)
        f.addRow(self.updates)
        lay.addLayout(f)
        lay.addStretch()

        # Rede
        _, lay = self._page("Placas de rede",
                            "Escolha a placa ligada aos equipamentos (NDI, PTZ, mesas) e a placa com internet "
                            "(pesquisa ATP, atualizações). Podem estar em sub-redes diferentes.")
        f = QFormLayout()
        nics = devices.network_interfaces()
        items = [("(automático)", "")] + [(n.label(), n.name) for n in nics]
        self.net_equip = _combo(items, self.s.network.equipment_interface)
        self.net_inet = _combo(items, self.s.network.internet_interface)
        f.addRow("Equipamentos / NDI", self.net_equip)
        f.addRow("Internet", self.net_inet)
        lay.addLayout(f)
        lay.addWidget(label("Dica: no NDI pode limitar a placa usada nas 'NDI Access Manager' (NDI Tools).",
                            "Muted", wrap=True))
        lay.addStretch()

        # Áudio
        _, lay = self._page("Placa de áudio", "Usada para sons de alerta e, no futuro, áudio embebido nas saídas.")
        f = QFormLayout()
        self.audio_combo = QComboBox()
        f.addRow("Dispositivo", self.audio_combo)
        lay.addLayout(f)
        self.audio_msg = label("", "Muted", wrap=True)
        lay.addWidget(self.audio_msg)
        lay.addStretch()

        # Entrada
        _, lay = self._page("Entrada de vídeo",
                            "O sinal da câmara/realização que entra no BROADSport. É usado para o tracking dos "
                            "jogadores, para o preview e para a saída em modo programa.")
        f = QFormLayout()
        vi = self.s.video_input
        self.in_kind = _combo([("Nenhuma", VIDEO_NONE), ("Padrão de teste", VIDEO_TEST), ("NDI", VIDEO_NDI),
                               ("Blackmagic DeckLink", VIDEO_DECKLINK), ("Ficheiro de vídeo (ensaios)", VIDEO_FILE)],
                              vi.kind)
        f.addRow("Tipo", self.in_kind)
        self.in_ndi = QComboBox()
        self.in_ndi.setEditable(True)
        self.in_ndi.setCurrentText(vi.ndi_source)
        f.addRow("Fonte NDI", self.in_ndi)
        self.in_dl = QComboBox()
        f.addRow("Placa DeckLink", self.in_dl)
        self.in_dl_mode = _modes_combo(vi.decklink_mode)
        f.addRow("Formato", self.in_dl_mode)
        fileline = QHBoxLayout()
        self.in_file = QLineEdit(vi.file_path)
        fileline.addWidget(self.in_file)
        fileline.addWidget(button("Escolher...", self._pick_file))
        f.addRow("Ficheiro", fileline)
        lay.addLayout(f)
        self.in_msg = label("", "Muted", wrap=True)
        lay.addWidget(self.in_msg)
        lay.addStretch()
        self.in_kind.currentIndexChanged.connect(self._sync_input)

        # Saídas
        _, lay = self._page("Saídas",
                            "Sai SEMPRE só o grafismo, com transparência, para a mesa de realização fazer o key "
                            "(DSK). O vídeo da entrada é só para ver no preview — nunca volta para a régie.\n"
                            "• DeckLink com keyer (ex.: DeckLink Duo/Quad, 4K Extreme): 'FILL + KEY pelo keyer' — "
                            "a placa tira o fill numa SDI e o key na SDI do lado.\n"
                            "• Placas ou UltraStudio (USB/Thunderbolt) sem keyer: duas saídas — uma em 'Só FILL' "
                            "e outra em 'Só KEY' (botão 'Par FILL + KEY').\n"
                            "• NDI: alfa no próprio sinal (vMix, OBS, TriCaster leem o alfa).")
        self.out_box = QVBoxLayout()
        lay.addLayout(self.out_box)
        row = QHBoxLayout()
        row.addWidget(button("+ Acrescentar saída", self._add_output))
        row.addWidget(button("+ Par FILL + KEY (2 saídas DeckLink)", self._add_fill_key_pair))
        row.addStretch()
        lay.addLayout(row)
        lay.addStretch()
        self.out_editors: list[OutputEditor] = []
        self.out_cfgs = [copy.deepcopy(o) for o in self.s.outputs] or [VideoOutputSettings()]

        # Multiview
        _, lay = self._page("Multiview (ecrãs secundários / HDMI)",
                            "Mostra numa grelha o PGM, a entrada e TODOS os grafismos como ficam no ar, mesmo os que "
                            "não estão — para conferir antes do TAKE. Nunca usa o ecrã principal.")
        from .multiview import screen_label, secondary_screens

        mv = self.s.multiview
        self.mv_enabled = QCheckBox("Ligar o multiview")
        self.mv_enabled.setChecked(mv.enabled)
        lay.addWidget(self.mv_enabled)
        self.mv_screens = QListWidget()
        self.mv_screens.setMaximumHeight(140)
        sec = secondary_screens()
        for scr in sec:
            it = QListWidgetItem(screen_label(scr))
            it.setData(Qt.ItemDataRole.UserRole, scr.name())
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if (scr.name() in mv.screens or not mv.screens)
                             else Qt.CheckState.Unchecked)
            self.mv_screens.addItem(it)
        if not sec:
            lay.addWidget(label("Nenhum ecrã secundário ligado. Ligue um monitor/HDMI à placa gráfica e "
                                "carregue em 'Procurar hardware outra vez'.", "Muted", wrap=True))
        lay.addWidget(label("Ecrãs onde mostrar:", "Muted"))
        lay.addWidget(self.mv_screens)
        f = QFormLayout()
        self.mv_cols = QComboBox()
        for t, d in (("Automático", 0), ("2", 2), ("3", 3), ("4", 4), ("5", 5)):
            self.mv_cols.addItem(t, d)
        self.mv_cols.setCurrentIndex(max(0, self.mv_cols.findData(mv.columns)))
        f.addRow("Colunas", self.mv_cols)
        self.mv_input = QCheckBox("Mostrar a entrada limpa")
        self.mv_input.setChecked(mv.show_input)
        f.addRow(self.mv_input)
        self.mv_video = QCheckBox("Desenhar cada grafismo por cima do vídeo (senão, fundo xadrez)")
        self.mv_video.setChecked(mv.over_video)
        f.addRow(self.mv_video)
        lay.addLayout(f)
        lay.addStretch()

        # Resumo
        _, lay = self._page("Resumo", "Confirme e conclua. Pode mudar tudo mais tarde em Definições (Ctrl+,).")
        self.summary = label("", wrap=True)
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.summary)
        lay.addStretch()

        self._rebuild_outputs()
        self._sync_input()

    def _fill_audio(self):
        self.audio_combo.clear()
        self.audio_combo.addItem("(predefinido do sistema)", "")
        for d in self.audio:
            if d["outputs"] > 0:
                self.audio_combo.addItem(f"{d['name']}  [{d['host_api']}]", f"{d['name']}|{d['host_api']}")
        cur = f"{self.s.audio.device_name}|{self.s.audio.host_api}"
        i = self.audio_combo.findData(cur)
        self.audio_combo.setCurrentIndex(max(0, i))
        self.audio_msg.setText(self.hw_msgs.get("audio", ""))

    def _fill_input_sources(self):
        cur = self.in_ndi.currentText()
        self.in_ndi.clear()
        self.in_ndi.addItems(self.ndi_list)
        self.in_ndi.setCurrentText(cur or self.s.video_input.ndi_source)
        self.in_dl.clear()
        for d in self.decklinks:
            self.in_dl.addItem(f"{d['index'] + 1}: {d['name']}", d["index"])
        if not self.decklinks:
            self.in_dl.addItem("Nenhuma placa encontrada", 0)
        i = self.in_dl.findData(self.s.video_input.decklink_device)
        self.in_dl.setCurrentIndex(max(0, i))
        self._sync_input()

    def _sync_input(self):
        k = self.in_kind.currentData()
        self.in_ndi.setEnabled(k == VIDEO_NDI)
        self.in_dl.setEnabled(k == VIDEO_DECKLINK)
        self.in_dl_mode.setEnabled(k == VIDEO_DECKLINK)
        self.in_file.setEnabled(k == VIDEO_FILE)
        msgs = getattr(self, "hw_msgs", {})
        msg = ""
        if k == VIDEO_NDI:
            msg = msgs.get("ndi") or (f"{len(self.ndi_list)} fonte(s) NDI encontrada(s)." if self.ndi_list
                                      else "Nenhuma fonte NDI encontrada (pode escrever o nome à mão).")
        elif k == VIDEO_DECKLINK:
            msg = msgs.get("decklink") or f"{len(self.decklinks)} placa(s) DeckLink."
        self.in_msg.setText(msg)

    def _pick_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Vídeo para ensaio", "", "Vídeo (*.mp4 *.mov *.mkv *.avi *.mxf)")
        if path:
            self.in_file.setText(path)

    def _rebuild_outputs(self):
        if hasattr(self, "out_editors"):
            if self.out_editors:
                self.out_cfgs = [e.result() for e in self.out_editors]
            for e in self.out_editors:
                e.setParent(None)
                e.deleteLater()
        else:
            return
        self.out_editors = []
        for i, cfg in enumerate(self.out_cfgs):
            ed = OutputEditor(cfg, i, self.decklinks, lambda _=False, i=i: self._remove_output(i))
            self.out_box.addWidget(ed)
            self.out_editors.append(ed)

    def _add_output(self):
        self.out_cfgs = [e.result() for e in self.out_editors] + [VideoOutputSettings(ndi_name="BROADSport Overlay 2")]
        for e in self.out_editors:
            e.setParent(None)
        self.out_editors = []
        self._rebuild_outputs()

    def _add_fill_key_pair(self):
        """Duas saídas DeckLink: a 1.ª placa/porta em FILL e a seguinte em KEY (mesmo formato)."""
        cfgs = [e.result() for e in self.out_editors]
        dev = 0
        fmt = cfgs[0].decklink_mode if cfgs else "1080i50"
        cfgs += [VideoOutputSettings(kind=VIDEO_DECKLINK, mode=OUT_FILL, decklink_device=dev, decklink_mode=fmt),
                 VideoOutputSettings(kind=VIDEO_DECKLINK, mode=OUT_KEY, decklink_device=dev + 1, decklink_mode=fmt)]
        self.out_cfgs = cfgs
        for e in self.out_editors:
            e.setParent(None)
        self.out_editors = []
        self._rebuild_outputs()

    def _remove_output(self, i: int):
        cfgs = [e.result() for e in self.out_editors]
        if len(cfgs) <= 1:
            return
        cfgs.pop(i)
        for e in self.out_editors:
            e.setParent(None)
        self.out_editors = []
        self.out_cfgs = cfgs
        self._rebuild_outputs()

    # -- navegação --------------------------------------------------------------------
    def _goto(self, i: int):
        i = max(0, min(i, self.pages.count() - 1))
        if self.pages.currentIndex() != i:
            self.pages.setCurrentIndex(i)
        if self.steps.currentRow() != i:
            self.steps.setCurrentRow(i)
        self.back_btn.setEnabled(i > 0)
        last = i == self.pages.count() - 1
        self.next_btn.setText("Concluir ✔" if last else "Seguinte ▶")
        if last:
            self.summary.setText(self._summary_text())

    def _next(self):
        i = self.pages.currentIndex()
        if i == self.pages.count() - 1:
            self.finished.emit(self.collect())
        else:
            self._goto(i + 1)

    def collect(self) -> AppSettings:
        s = self.s
        s.language = self.lang.currentData()
        s.theme = self.theme.currentData()
        s.check_updates = self.updates.isChecked()
        s.network.equipment_interface = self.net_equip.currentData() or ""
        s.network.internet_interface = self.net_inet.currentData() or ""
        audio = self.audio_combo.currentData() or "|"
        s.audio.device_name, _, s.audio.host_api = audio.partition("|")
        vi = s.video_input
        vi.kind = self.in_kind.currentData()
        vi.ndi_source = self.in_ndi.currentText().strip()
        vi.decklink_device = self.in_dl.currentData() or 0
        vi.decklink_mode = self.in_dl_mode.currentData()
        vi.file_path = self.in_file.text().strip()
        s.outputs = [e.result() for e in self.out_editors]
        mv = s.multiview
        mv.enabled = self.mv_enabled.isChecked()
        mv.screens = [self.mv_screens.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.mv_screens.count())
                      if self.mv_screens.item(i).checkState() == Qt.CheckState.Checked]
        mv.columns = self.mv_cols.currentData() or 0
        mv.show_input = self.mv_input.isChecked()
        mv.over_video = self.mv_video.isChecked()
        s.first_run_done = True
        return s

    def _summary_text(self) -> str:
        s = self.collect()
        vi = s.video_input
        src = {VIDEO_NONE: "nenhuma", VIDEO_TEST: "padrão de teste", VIDEO_NDI: f"NDI «{vi.ndi_source}»",
               VIDEO_DECKLINK: f"DeckLink {vi.decklink_device + 1} ({vi.decklink_mode})",
               VIDEO_FILE: f"ficheiro {vi.file_path}"}.get(vi.kind, vi.kind)
        outs = []
        for o in s.outputs:
            if not o.enabled:
                continue
            where = f"NDI «{o.ndi_name}» {o.width}x{o.height}" if o.kind == VIDEO_NDI else \
                f"DeckLink {o.decklink_device + 1} ({o.decklink_mode})"
            outs.append(f"• {where} — {o.mode}")
        return (f"<b>Entrada:</b> {src}<br><b>Saídas:</b><br>{'<br>'.join(outs) or 'nenhuma'}<br>"
                f"<b>Rede equipamentos:</b> {s.network.equipment_interface or 'automático'}<br>"
                f"<b>Rede internet:</b> {s.network.internet_interface or 'automático'}<br>"
                f"<b>Áudio:</b> {s.audio.device_name or 'predefinido'}<br>"
                f"<b>Multiview:</b> {'ligado em ' + (', '.join(s.multiview.screens) or 'ecrã secundário') if s.multiview.enabled else 'desligado'}<br>"
                f"<b>Tema:</b> {s.theme} &nbsp; <b>Língua:</b> {s.language}")
