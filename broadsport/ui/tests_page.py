"""Aba "Testes": barras + identificação do veículo + tom de 1 kHz ("mil ciclos") para a continuidade.

Enquanto o sinal de teste está ativo, TODAS as saídas (NDI e DeckLink) enviam a imagem de teste
e o áudio, em vez do grafismo. O botão fica vermelho e a barra de estado avisa.
"""

from __future__ import annotations

import dataclasses
import logging

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLineEdit,
                               QSpinBox, QVBoxLayout, QWidget)

from broadsport.core.settings import save_settings
from broadsport.video.testsignal import AUDIO_MODES, PICTURES, SignalSettings, ToneGenerator

from .widgets import PreviewWidget, button, label, restyle

log = logging.getLogger(__name__)


class LocalMonitor:
    """Ouvir o tom na placa de som escolhida (canais 1 e 2 do teste -> esquerdo e direito)."""

    def __init__(self, cfg: SignalSettings, device_name: str = ""):
        import sounddevice as sd

        self.gen = ToneGenerator(cfg)
        device = None
        if device_name:
            for i, d in enumerate(sd.query_devices()):
                if d["name"] == device_name and d["max_output_channels"] >= 2:
                    device = i
                    break

        def callback(outdata, frames, _time, _status):
            block = self.gen.next(frames)
            outdata[:, 0] = block[0]
            outdata[:, 1] = block[1] if block.shape[0] > 1 else 0

        self.stream = sd.OutputStream(samplerate=48000, channels=2, dtype="float32", device=device,
                                      callback=callback)
        self.stream.start()

    def stop(self):
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass


class TestsPage(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.setObjectName("Page")
        self.engine = engine
        saved = engine.settings.test_signal or {}
        allowed = {f.name for f in dataclasses.fields(SignalSettings)}
        self.cfg = SignalSettings(**{k: v for k, v in saved.items() if k in allowed})
        pr = engine.settings.production
        self.cfg.obvan = pr.obvan or self.cfg.obvan
        self.cfg.line2 = pr.ident_line or self.cfg.line2
        self.cfg.line3 = pr.ident_line3 or self.cfg.line3
        self.monitor: LocalMonitor | None = None

        root = QHBoxLayout(self)
        left = QVBoxLayout()
        root.addLayout(left, 2)
        self.preview = PreviewWidget(engine, fps=8)
        left.addWidget(self.preview, 1)
        self.status = label("", "Status")
        left.addWidget(self.status)
        self.go = button("ENVIAR SINAL DE TESTE", self.toggle, "Big")
        self.go.setMinimumHeight(70)
        self.go.setToolTip("Substitui o grafismo em TODAS as saídas pelas barras + tom")
        left.addWidget(self.go)

        right = QVBoxLayout()
        root.addLayout(right, 1)
        g = QGroupBox("Identificação")
        f = QFormLayout(g)
        self.obvan = QLineEdit(self.cfg.obvan)
        self.obvan.setPlaceholderText("Nome do OBVAN / régie")
        self.line2 = QLineEdit(self.cfg.line2)
        self.line2.setPlaceholderText("Evento / local")
        self.line3 = QLineEdit(self.cfg.line3)
        self.line3.setPlaceholderText("Contacto / notas")
        self.picture = QComboBox()
        for k, v in PICTURES.items():
            self.picture.addItem(v, k)
        self.picture.setCurrentIndex(max(0, self.picture.findData(self.cfg.picture)))
        self.clock = QCheckBox("Mostrar relógio")
        self.clock.setChecked(self.cfg.show_clock)
        f.addRow("Veículo", self.obvan)
        f.addRow("Linha 2", self.line2)
        f.addRow("Linha 3", self.line3)
        f.addRow("Imagem", self.picture)
        f.addRow(self.clock)
        right.addWidget(g)

        g = QGroupBox("Áudio — mil ciclos")
        f = QFormLayout(g)
        self.audio_on = QCheckBox("Enviar tom")
        self.audio_on.setChecked(self.cfg.audio_enabled)
        self.channels = QComboBox()
        for n in (2, 4, 8, 16):
            self.channels.addItem(f"{n} canais", n)
        self.channels.setCurrentIndex(max(0, self.channels.findData(self.cfg.channels)))
        self.mode = QComboBox()
        for k, v in AUDIO_MODES.items():
            self.mode.addItem(v, k)
        self.mode.setCurrentIndex(max(0, self.mode.findData(self.cfg.mode)))
        self.single = QSpinBox()
        self.single.setRange(1, 16)
        self.single.setValue(self.cfg.channel)
        self.freq = QDoubleSpinBox()
        self.freq.setRange(20, 20000)
        self.freq.setDecimals(0)
        self.freq.setSuffix(" Hz")
        self.freq.setValue(self.cfg.frequency)
        self.level = QComboBox()
        self.level.setEditable(True)
        for t, v in (("-18 dBFS (EBU)", -18.0), ("-20 dBFS (SMPTE)", -20.0), ("-12 dBFS", -12.0)):
            self.level.addItem(t, v)
        i = self.level.findData(self.cfg.level_dbfs)
        if i >= 0:
            self.level.setCurrentIndex(i)
        else:
            self.level.setCurrentText(f"{self.cfg.level_dbfs:g} dBFS")
        self.listen = QCheckBox("Ouvir na placa de som (canais 1 e 2)")
        f.addRow(self.audio_on)
        f.addRow("Canais", self.channels)
        f.addRow("Modo", self.mode)
        f.addRow("Canal (modo 'só um canal')", self.single)
        f.addRow("Frequência", self.freq)
        f.addRow("Nível", self.level)
        f.addRow(self.listen)
        self.channel_map = label("", "Muted", wrap=True)
        f.addRow(self.channel_map)
        right.addWidget(g)
        right.addWidget(label("O sinal de teste substitui o grafismo em todas as saídas (NDI e DeckLink). "
                              "Nas saídas DeckLink o áudio vai embebido no SDI.", "Muted", wrap=True))
        right.addStretch()

        for w in (self.obvan, self.line2, self.line3):
            w.editingFinished.connect(self._apply)
        for w in (self.picture, self.channels, self.mode):
            w.currentIndexChanged.connect(self._apply)
        self.level.currentTextChanged.connect(self._apply)
        for w in (self.clock, self.audio_on):
            w.toggled.connect(self._apply)
        self.single.valueChanged.connect(self._apply)
        self.freq.valueChanged.connect(self._apply)
        self.listen.toggled.connect(self._toggle_listen)
        self._apply()
        self._refresh_state()

    # -- configuração ---------------------------------------------------------------
    def _level_value(self) -> float:
        data = self.level.currentData()
        if data is not None and self.level.currentText() == self.level.itemText(self.level.currentIndex()):
            return float(data)
        txt = self.level.currentText().lower().replace("dbfs", "").replace(",", ".").strip()
        try:
            return min(0.0, float(txt))
        except ValueError:
            return -18.0

    def _apply(self, *_):
        c = self.cfg   # o mesmo objeto que o motor usa: as mudanças entram logo no ar
        c.obvan, c.line2, c.line3 = self.obvan.text().strip(), self.line2.text().strip(), self.line3.text().strip()
        c.picture, c.show_clock = self.picture.currentData(), self.clock.isChecked()
        c.audio_enabled, c.channels = self.audio_on.isChecked(), self.channels.currentData()
        c.mode, c.channel = self.mode.currentData(), min(self.single.value(), c.channels)
        c.frequency, c.level_dbfs = self.freq.value(), self._level_value()
        self.single.setEnabled(c.mode == "single")
        self.engine._test_frame = None            # redesenhar a imagem já
        live = [str(i + 1) for i, on in enumerate(ToneGenerator(c).channel_mask()) if on] if c.audio_enabled else []
        extra = " (esquerdos com corte de 250 ms a cada 3 s)" if c.mode == "ebu" else ""
        self.channel_map.setText(f"Tom nos canais: {', '.join(live) or 'nenhum'}{extra}")
        # guardar
        s = self.engine.settings
        s.test_signal = dataclasses.asdict(c)
        s.production.obvan, s.production.ident_line, s.production.ident_line3 = c.obvan, c.line2, c.line3
        try:
            save_settings(s)
        except OSError:
            pass

    def showEvent(self, ev):
        """A identificação é a mesma do painel Produção: ao abrir a aba, trazer o que lá foi escrito."""
        pr = self.engine.settings.production
        for w, value in ((self.obvan, pr.obvan), (self.line2, pr.ident_line), (self.line3, pr.ident_line3)):
            if value and w.text() != value:
                w.setText(value)
        self._apply()
        if not self.preview.timer.isActive():   # parado por shutdown() quando se saiu do ecrã
            self.preview.timer.start()
        self._refresh_state()
        super().showEvent(ev)

    # -- ligar / desligar -------------------------------------------------------------
    def toggle(self):
        if self.engine.test_signal is None:
            self.engine.start_test(self.cfg)
        else:
            self.engine.stop_test()
        self._refresh_state()

    def _refresh_state(self):
        on = self.engine.test_signal is not None
        self.go.setText("PARAR SINAL DE TESTE" if on else "ENVIAR SINAL DE TESTE")
        restyle(self.go, "OnAir" if on else "Big")
        self.go.setMinimumHeight(70)
        self.status.setText("● SINAL DE TESTE NO AR EM TODAS AS SAÍDAS" if on else "Grafismo normal nas saídas")
        self.status.setStyleSheet("color:#E5383B;" if on else "")

    def _toggle_listen(self, on: bool):
        if self.monitor:
            self.monitor.stop()
            self.monitor = None
        if on:
            try:
                self.monitor = LocalMonitor(self.cfg, self.engine.settings.audio.device_name)
            except Exception as exc:
                log.warning("Monitor local: %s", exc)
                self.listen.blockSignals(True)
                self.listen.setChecked(False)
                self.listen.blockSignals(False)
                self.channel_map.setText(f"⚠ Não foi possível abrir a placa de som: {exc}")

    def shutdown(self):
        """Ao sair do ecrã: pára de ouvir, mas o sinal de teste continua se estiver ligado."""
        self._toggle_listen(False)
        self.preview.timer.stop()

