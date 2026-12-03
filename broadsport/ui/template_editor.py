"""Editor de grafismos personalizados (tipo GT Title Designer do vMix).

- Importar PSD (cada layer do Photoshop vira uma camada) ou criar do zero.
- Camadas de texto, imagem e retângulo; arrastar no ecrã para mover.
- Animação de entrada/saída por camada (efeito, atraso, duração, curva).
- Campos {…} ligados aos dados do desporto, com valores de teste para o preview.
- ▶ Testar animação: entrada, pausa e saída.
"""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QMessageBox, QScrollArea, QSlider, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from broadsport.overlays.templates import (EASINGS, EFFECTS, Layer, Template, TemplateOverlay, delete_template,
                                           import_gtzip,
                                           duplicate, import_psd, list_templates, templates_dir)
from broadsport.overlays.theme import Theme, load_theme

from .widgets import button, label

HOLD_S = 1.2   # tempo no ar durante o teste de animação


class Canvas(QLabel):
    """Mostra o template e deixa arrastar a camada selecionada."""

    moved = Signal()
    picked = Signal(int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(640, 360)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background:#000; border:1px solid #2A3342;")
        self.tpl: Template | None = None
        self.overlay: TemplateOverlay | None = None
        self.theme: Theme = Theme()
        self.selected = -1
        self.t_in: float | None = 99.0
        self.t_out: float | None = None
        self._geom = (0, 0, 1, 1)
        self._drag: tuple[QPointF, float, float] | None = None

    def redraw(self):
        if not self.tpl or not self.overlay:
            self.clear()
            return
        avail_w, avail_h = max(1, self.width() - 4), max(1, self.height() - 4)
        k = min(avail_w / self.tpl.width, avail_h / self.tpl.height)
        w, h = max(1, int(self.tpl.width * k)), max(1, int(self.tpl.height * k))
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor("#20262f"))
        p = QPainter(img)
        cell = 16
        for yy in range(0, h, cell):          # xadrez = transparência
            for xx in range(0, w, cell):
                if (xx // cell + yy // cell) % 2:
                    p.fillRect(xx, yy, cell, cell, QColor("#2a313c"))
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        self.overlay.draw_at(p, w, h, self.theme, self.t_in, self.t_out)
        if 0 <= self.selected < len(self.tpl.layers):
            ly = self.tpl.layers[self.selected]
            p.setOpacity(1)
            p.setPen(QPen(QColor("#D4FF3A"), 1.5, Qt.PenStyle.DashLine))
            p.drawRect(QRectF(ly.x * k, ly.y * k, ly.w * k, ly.h * k))
        p.end()
        self._geom = ((self.width() - w) / 2, (self.height() - h) / 2, k, 1)
        self.setPixmap(QPixmap.fromImage(img))

    def resizeEvent(self, e):
        self.redraw()
        super().resizeEvent(e)

    def _to_tpl(self, pos) -> QPointF:
        x0, y0, k, _ = self._geom
        return QPointF((pos.x() - x0) / k, (pos.y() - y0) / k)

    def mousePressEvent(self, ev):
        if not self.tpl:
            return
        pt = self._to_tpl(ev.position())
        for i in range(len(self.tpl.layers) - 1, -1, -1):   # de cima para baixo
            ly = self.tpl.layers[i]
            if ly.visible and QRectF(ly.x, ly.y, ly.w, ly.h).contains(pt):
                self.selected = i
                self.picked.emit(i)
                self._drag = (pt, ly.x, ly.y)
                break
        self.redraw()

    def mouseMoveEvent(self, ev):
        if self._drag and 0 <= self.selected < len(self.tpl.layers):
            start, x, y = self._drag
            pt = self._to_tpl(ev.position())
            ly = self.tpl.layers[self.selected]
            ly.x, ly.y = round(x + pt.x() - start.x()), round(y + pt.y() - start.y())
            self.redraw()

    def mouseReleaseEvent(self, ev):
        if self._drag:
            self._drag = None
            self.moved.emit()


class TemplateEditor(QDialog):
    def __init__(self, parent=None, sport: str = "any", theme_name: str = "default", context: dict | None = None,
                 select: str | None = None):
        super().__init__(parent)
        self.setWindowTitle("Editor de grafismos")
        self.resize(1500, 900)
        self.sport = sport
        self.context = context or {}
        self.tpl: Template | None = None
        self.overlay: TemplateOverlay | None = None
        self._loading = False
        self.dirty = False

        root = QHBoxLayout(self)
        split = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(split)

        # --- lista de templates
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(label("Grafismos", "H2"))
        self.tpl_list = QListWidget()
        self.tpl_list.currentRowChanged.connect(self._open_index)
        ll.addWidget(self.tpl_list, 1)
        for text, fn in (("+ Novo", self._new), ("Importar PSD…", self._import_psd),
                         ("Importar GTZIP (vMix)…", self._import_gtzip), ("Duplicar", self._duplicate),
                         ("Abrir pasta", self._open_folder), ("Apagar", self._delete)):
            ll.addWidget(button(text, fn, "Danger" if text == "Apagar" else None))
        split.addWidget(left)

        # --- ecrã
        mid = QWidget()
        ml = QVBoxLayout(mid)
        self.canvas = Canvas()
        self.canvas.theme = load_theme(theme_name)
        self.canvas.picked.connect(self._select_layer)
        self.canvas.moved.connect(self._canvas_moved)
        ml.addWidget(self.canvas, 1)
        tl = QHBoxLayout()
        self.play_btn = button("▶ Testar animação", self._play, "Primary")
        tl.addWidget(self.play_btn)
        self.scrub = QSlider(Qt.Orientation.Horizontal)
        self.scrub.setRange(0, 1000)
        self.scrub.setValue(1000)
        self.scrub.valueChanged.connect(self._scrub)
        tl.addWidget(label("Linha de tempo:"))
        tl.addWidget(self.scrub, 1)
        self.time_lbl = label("", "Muted")
        tl.addWidget(self.time_lbl)
        ml.addLayout(tl)
        g = QGroupBox("Campos {…} — valores de teste (no ar vêm do desporto ou do operador)")
        gl = QVBoxLayout(g)
        self.fields_tbl = QTableWidget(0, 2)
        self.fields_tbl.setHorizontalHeaderLabels(["Campo", "Valor de teste"])
        self.fields_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.fields_tbl.itemChanged.connect(self._field_changed)
        self.fields_tbl.setMaximumHeight(170)
        gl.addWidget(self.fields_tbl)
        ml.addWidget(g)
        split.addWidget(mid)

        # --- camadas e propriedades
        right = QWidget()
        rl = QVBoxLayout(right)
        top = QFormLayout()
        self.f_name = QLineEdit()
        self.f_sport = QComboBox()
        from broadsport.core.sports import all_sports

        self.f_sport.addItem("Todos os desportos", "any")
        for sp in all_sports():
            if sp.info.ready:
                self.f_sport.addItem(sp.info.name, sp.info.id)
        self.f_auto = QDoubleSpinBox()
        self.f_auto.setRange(0, 600)
        self.f_auto.setSuffix(" s (0 = fica no ar)")
        self.f_group = QComboBox()
        self.f_group.addItems(["", "lower", "center", "top"])
        self.f_group.setEditable(True)
        top.addRow("Nome", self.f_name)
        top.addRow("Desporto", self.f_sport)
        top.addRow("Sai sozinho após", self.f_auto)
        top.addRow("Grupo (substitui)", self.f_group)
        for wdg in (self.f_name,):
            wdg.editingFinished.connect(self._meta_changed)
        self.f_sport.currentIndexChanged.connect(self._meta_changed)
        self.f_auto.valueChanged.connect(self._meta_changed)
        self.f_group.currentTextChanged.connect(self._meta_changed)
        rl.addLayout(top)

        rl.addWidget(label("Camadas (a de baixo da lista fica por cima)", "Muted"))
        self.layers = QListWidget()
        self.layers.setMinimumHeight(170)
        self.layers.currentRowChanged.connect(self._select_layer)
        rl.addWidget(self.layers, 1)
        lb = QHBoxLayout()
        for text, fn in (("+ Texto", lambda: self._add_layer("text")), ("+ Imagem", lambda: self._add_layer("image")),
                         ("+ Retângulo", lambda: self._add_layer("rect")), ("▲", lambda: self._move_layer(-1)),
                         ("▼", lambda: self._move_layer(1)), ("✕", self._del_layer)):
            lb.addWidget(button(text, fn))
        rl.addLayout(lb)
        self.props = QFormLayout()
        pw = QWidget()
        self._props_widget = pw
        pw.setObjectName("Page")
        pw.setLayout(self.props)
        props_scroll = QScrollArea()
        props_scroll.setWidgetResizable(True)
        props_scroll.setWidget(pw)
        rl.addWidget(props_scroll, 2)
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(button("Fechar", self.close))
        bottom.addWidget(button("Guardar", self._save, "Primary"))
        rl.addLayout(bottom)
        split.addWidget(right)
        split.setSizes([230, 860, 420])

        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._anim_step)
        self._reload_list(select)

    # -- lista ------------------------------------------------------------------------
    def _reload_list(self, select: str | None = None):
        self.templates = list_templates()
        self.tpl_list.blockSignals(True)
        self.tpl_list.clear()
        for t in self.templates:
            self.tpl_list.addItem(f"{t.name}   [{t.sport}]")
        self.tpl_list.blockSignals(False)
        idx = next((i for i, t in enumerate(self.templates) if t.name == select), 0 if self.templates else -1)
        if idx >= 0:
            self.tpl_list.setCurrentRow(idx)
            self._open_index(idx)

    def _open_index(self, i: int):
        if i < 0 or i >= len(self.templates):
            return
        if self.dirty and self.tpl and QMessageBox.question(self, "Guardar", f"Guardar '{self.tpl.name}'?") == \
                QMessageBox.StandardButton.Yes:
            self._save(reload=False)
        self.tpl = Template.load(self.templates[i].folder)
        self.overlay = TemplateOverlay(self.tpl)
        self.overlay.update_data(**self.context)
        self.canvas.tpl, self.canvas.overlay, self.canvas.selected = self.tpl, self.overlay, -1
        self.dirty = False
        self._loading = True
        self.f_name.setText(self.tpl.name)
        self.f_sport.setCurrentIndex(max(0, self.f_sport.findData(self.tpl.sport)))
        self.f_auto.setValue(self.tpl.auto_clear_s)
        self.f_group.setCurrentText(self.tpl.group)
        self._loading = False
        self._fill_layers()
        self._fill_fields()
        self.scrub.setValue(1000)
        self._scrub(1000)

    def _new(self):
        name, ok = QInputDialog.getText(self, "Novo grafismo", "Nome:")
        if ok and name.strip():
            t = Template(name=name.strip(), sport=self.sport)
            t.layers = [Layer("fundo", "rect", 120, 820, 820, 140, fill="#E60B1F3A", radius=8),
                        Layer("texto", "text", 160, 840, 740, 100, text="{texto}", size=56)]
            t.save()
            self._reload_list(t.name)

    def _import_psd(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar PSD", "", "Photoshop (*.psd *.psb)")
        if not path:
            return
        name, ok = QInputDialog.getText(self, "Importar PSD", "Nome do grafismo:", text=Path(path).stem)
        if not ok:
            return
        try:
            t = import_psd(path, name.strip() or Path(path).stem, sport=self.sport)
        except Exception as exc:
            QMessageBox.warning(self, "PSD", f"Não foi possível importar:\n{exc}")
            return
        QMessageBox.information(self, "PSD", f"{len(t.layers)} camadas importadas.\nCampos ligados: "
                                f"{', '.join(t.fields()) or 'nenhum (renomeie layers para {campo})'}")
        self._reload_list(t.name)

    def _import_gtzip(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar título do vMix", "", "vMix GT Title (*.gtzip)")
        if not path:
            return
        name, ok = QInputDialog.getText(self, "Importar GTZIP", "Nome do grafismo:", text=Path(path).stem)
        if not ok:
            return
        try:
            rep = import_gtzip(path, name.strip() or Path(path).stem, sport=self.sport)
        except Exception as exc:
            QMessageBox.warning(self, "GTZIP", f"Não foi possível importar:\n{exc}")
            return
        msg = (f"{len(rep.template.layers)} camadas importadas.\n\nCampos: "
               f"{', '.join(rep.fields) or 'nenhum'}")
        if rep.skipped:
            msg += "\n\nNão importado (ainda não suportado):\n• " + "\n• ".join(rep.skipped[:15])
        QMessageBox.information(self, "GTZIP", msg)
        self._reload_list(rep.template.name)

    def _duplicate(self):
        if not self.tpl:
            return
        name, ok = QInputDialog.getText(self, "Duplicar", "Nome da cópia:", text=f"{self.tpl.name} (cópia)")
        if ok and name.strip():
            self._save(reload=False)
            t = duplicate(self.tpl, name.strip())
            self._reload_list(t.name)

    def _open_folder(self):
        folder = self.tpl.folder if self.tpl and self.tpl.folder else templates_dir()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _delete(self):
        if self.tpl and QMessageBox.question(self, "Apagar", f"Apagar '{self.tpl.name}'?") == \
                QMessageBox.StandardButton.Yes:
            delete_template(self.tpl)
            self.tpl, self.dirty = None, False
            self._reload_list()

    def _meta_changed(self, *_):
        if self._loading or not self.tpl:
            return
        self.tpl.sport = self.f_sport.currentData()
        self.tpl.auto_clear_s = self.f_auto.value()
        self.tpl.group = self.f_group.currentText().strip()
        self.dirty = True

    def _save(self, reload: bool = True):
        if not self.tpl:
            return
        new_name = self.f_name.text().strip() or self.tpl.name
        self._meta_changed()
        if new_name != self.tpl.name:
            self.tpl.name = new_name
        self.tpl.save()
        self.dirty = False
        if reload:
            self._reload_list(self.tpl.name)

    # -- camadas ------------------------------------------------------------------------
    def _fill_layers(self, select: int = -1):
        self.layers.blockSignals(True)
        self.layers.clear()
        icons = {"text": "T", "image": "▣", "rect": "■"}
        for ly in self.tpl.layers:
            extra = ly.text if ly.type == "text" else ly.src if ly.type == "image" else ly.fill
            self.layers.addItem(f"{icons.get(ly.type, '?')}  {ly.id}   {extra[:30]}" + ("" if ly.visible else "  (oculta)"))
        self.layers.blockSignals(False)
        if select >= 0:
            self.layers.setCurrentRow(select)
            self._select_layer(select)
        else:
            self._build_props(None)

    def _add_layer(self, kind: str):
        if not self.tpl:
            return
        n = len(self.tpl.layers)
        ly = Layer(f"{kind}{n + 1}", kind, 200, 200, 600 if kind != "image" else 300, 100 if kind != "image" else 300)
        if kind == "text":
            ly.text = "Texto ou {campo}"
        elif kind == "image":
            path, _ = QFileDialog.getOpenFileName(self, "Imagem", "", "Imagens (*.png *.jpg *.jpeg *.webp)")
            if path and self.tpl.folder:
                dst = self.tpl.folder / "camadas" / Path(path).name
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(Path(path).read_bytes())
                ly.src = f"camadas/{Path(path).name}"
                img = QImage(str(dst))
                if not img.isNull():
                    ly.w, ly.h = img.width(), img.height()
        self.tpl.layers.append(ly)
        self.dirty = True
        self._fill_layers(n)
        self._fill_fields()

    def _move_layer(self, delta: int):
        i = self.layers.currentRow()
        j = i + delta
        if self.tpl and 0 <= i < len(self.tpl.layers) and 0 <= j < len(self.tpl.layers):
            L = self.tpl.layers
            L[i], L[j] = L[j], L[i]
            self.dirty = True
            self._fill_layers(j)

    def _del_layer(self):
        i = self.layers.currentRow()
        if self.tpl and 0 <= i < len(self.tpl.layers):
            self.tpl.layers.pop(i)
            self.dirty = True
            self._fill_layers()
            self._fill_fields()
            self.canvas.selected = -1
            self.canvas.redraw()

    def _select_layer(self, i: int):
        if not self.tpl:
            return
        if self.layers.currentRow() != i:
            self.layers.blockSignals(True)
            self.layers.setCurrentRow(i)
            self.layers.blockSignals(False)
        self.canvas.selected = i
        self.canvas.redraw()
        self._build_props(self.tpl.layers[i] if 0 <= i < len(self.tpl.layers) else None)

    def _canvas_moved(self):
        self.dirty = True
        i = self.canvas.selected
        if 0 <= i < len(self.tpl.layers):
            self._build_props(self.tpl.layers[i])

    def _build_props(self, ly: Layer | None):
        while self.props.rowCount():
            self.props.removeRow(0)
        if ly is None:
            self.props.addRow(label("Selecione uma camada (na lista ou clicando no ecrã).", "Muted", wrap=True))
            self._props_widget.setMinimumHeight(0)
            return

        def changed():
            self.dirty = True
            self.overlay._data_version += 1
            self.canvas.redraw()
            self._fill_fields()

        def line(attr):
            w = QLineEdit(str(getattr(ly, attr)))
            w.editingFinished.connect(lambda: (setattr(ly, attr, w.text()), changed(),
                                               self._fill_layers(self.tpl.layers.index(ly))))
            return w

        def num(attr, lo=-10000, hi=10000, dec=0):
            w = QDoubleSpinBox() if dec else QSpinBox()
            w.setRange(lo, hi)
            if dec:
                w.setDecimals(dec)
                w.setSingleStep(0.05)
            w.setValue(getattr(ly, attr))
            w.valueChanged.connect(lambda v: (setattr(ly, attr, v), changed()))
            return w

        def check(attr, text):
            w = QCheckBox(text)
            w.setChecked(bool(getattr(ly, attr)))
            w.toggled.connect(lambda v: (setattr(ly, attr, v), changed()))
            return w

        def css(val):
            c = QColor(val)
            fg = "#000" if c.lightness() > 140 else "#fff"
            return f"background:{val}; color:{fg};"

        def color(attr):
            b = button(getattr(ly, attr))
            b.setStyleSheet(css(getattr(ly, attr)))

            def pick():
                c = QColorDialog.getColor(QColor(getattr(ly, attr)), self, "Cor",
                                          QColorDialog.ColorDialogOption.ShowAlphaChannel)
                if c.isValid():
                    val = c.name(QColor.NameFormat.HexArgb) if c.alpha() < 255 else c.name()
                    setattr(ly, attr, val.upper())
                    b.setText(val.upper())
                    b.setStyleSheet(css(val))
                    changed()
            b.clicked.connect(pick)
            return b

        def combo(items, attr_get, attr_set):
            c = QComboBox()
            c.addItems(items)
            c.setCurrentText(attr_get())
            c.currentTextChanged.connect(lambda v: (attr_set(v), changed()))
            return c

        self.props.addRow("ID", line("id"))
        self.props.addRow(check("visible", "Visível"))
        for title, pair in (("Posição (x, y)", ("x", "y")), ("Tamanho (l, a)", ("w", "h"))):
            row_ = QHBoxLayout()
            for a in pair:
                row_.addWidget(num(a))
            self.props.addRow(title, row_)
        self.props.addRow("Opacidade", num("opacity", 0, 1, 2))
        self.props.addRow("Rotação (graus)", num("rotation", -360, 360, 1))
        if ly.type == "text":
            self.props.addRow("Texto ou {campo}", line("text"))
            fb = QLineEdit(ly.fallback or "")
            fb.setPlaceholderText("mostrado quando o campo está vazio")
            fb.editingFinished.connect(lambda: (setattr(ly, "fallback", fb.text() or None), changed()))
            self.props.addRow("Texto por defeito", fb)
            self.props.addRow("Letra (vazio = tema)", line("font"))
            self.props.addRow("Tamanho", num("size", 4, 500))
            self.props.addRow("Peso", combo(["300", "400", "600", "700", "900"], lambda: str(ly.weight),
                                            lambda v: setattr(ly, "weight", int(v))))
            self.props.addRow("Cor", color("color"))
            self.props.addRow("Alinhamento", combo(["left", "center", "right"], lambda: ly.align,
                                                   lambda v: setattr(ly, "align", v)))
            self.props.addRow("Vertical", combo(["top", "center", "bottom"], lambda: ly.valign,
                                                lambda v: setattr(ly, "valign", v)))
            self.props.addRow(check("uppercase", "MAIÚSCULAS"))
            self.props.addRow(check("fit", "Encolher para caber"))
        elif ly.type == "image":
            self.props.addRow("Imagem ou {campo}", line("src"))
            self.props.addRow(check("keep_aspect", "Manter proporção"))
        else:
            self.props.addRow("Forma", combo(["rect", "ellipse"], lambda: ly.shape, lambda v: setattr(ly, "shape", v)))
            self.props.addRow("Cor", color("fill"))
            self.props.addRow("Cantos", num("radius", 0, 500))
            if not ly.stroke:
                ly.stroke = ""
            self.props.addRow("Contorno (px)", num("stroke_width", 0, 100, 1))
            self.props.addRow("Cor do contorno", color("stroke") if ly.stroke else button(
                "Escolher…", lambda: (setattr(ly, "stroke", "#FFFFFFFF"), self._build_props(ly))))
        for key, title in (("anim_in", "Entrada"), ("anim_out", "Saída")):
            a = getattr(ly, key)
            row = QHBoxLayout()
            eff = QComboBox()
            eff.setEditable(True)          # aceita combinações, ex.: "fade+fly_left"
            for k_, desc in EFFECTS.items():
                eff.addItem(k_)
                eff.setItemData(eff.count() - 1, desc, Qt.ItemDataRole.ToolTipRole)
            eff.setCurrentText(a.get("effect", "fade"))
            eff.currentTextChanged.connect(lambda v, a=a: (a.__setitem__("effect", v), changed()))
            row.addWidget(eff)
            for k, suffix in (("delay", " s atraso"), ("duration", " s")):
                sp = QDoubleSpinBox()
                sp.setRange(0, 30)
                sp.setDecimals(2)
                sp.setSingleStep(0.05)
                sp.setSuffix(suffix)
                sp.setValue(float(a.get(k, 0)))
                sp.valueChanged.connect(lambda v, a=a, k=k: (a.__setitem__(k, v), changed()))
                row.addWidget(sp)
            ea = QComboBox()
            ea.addItems(EASINGS)
            ea.setCurrentText(a.get("ease", "out_cubic"))
            ea.currentTextChanged.connect(lambda v, a=a: (a.__setitem__("ease", v), changed()))
            row.addWidget(ea)
            self.props.addRow(title, row)
        if ly.auto_out:
            ao = ly.auto_out
            self.props.addRow("Sai sozinha", label(f"{ao.get('effect')} aos {ao.get('delay', 0):.2f} s "
                                                   f"({ao.get('duration', 0):.2f} s)", "Muted"))
        # a altura certa só se sabe depois de o Qt arrumar as linhas novas
        QTimer.singleShot(0, lambda: self._props_widget.setMinimumHeight(self.props.sizeHint().height() + 12))

    # -- campos ------------------------------------------------------------------------
    def _fill_fields(self):
        if not self.tpl:
            return
        self.fields_tbl.blockSignals(True)
        fields = self.tpl.fields()
        self.fields_tbl.setRowCount(len(fields))
        for r, f in enumerate(fields):
            it = QTableWidgetItem(f)
            it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.fields_tbl.setItem(r, 0, it)
            self.fields_tbl.setItem(r, 1, QTableWidgetItem(str(self.overlay.context().get(f, ""))))
        self.fields_tbl.blockSignals(False)

    def _field_changed(self, item):
        if item.column() == 1 and self.overlay:
            key = self.fields_tbl.item(item.row(), 0).text()
            self.overlay.set_manual(key, item.text())
            self.canvas.redraw()

    # -- linha de tempo -------------------------------------------------------------------
    def _total(self) -> float:
        return self.tpl.in_duration() + HOLD_S + self.tpl.out_duration() if self.tpl else 1.0

    def _set_time(self, t: float):
        if not self.tpl:
            return
        tin = self.tpl.in_duration()
        if t <= tin + HOLD_S:
            self.canvas.t_in, self.canvas.t_out = t, None
            phase = "entrada" if t < tin else "no ar"
        else:
            self.canvas.t_in, self.canvas.t_out = t, t - tin - HOLD_S
            phase = "saída"
        self.time_lbl.setText(f"{t:4.2f} s · {phase}")
        self.canvas.redraw()

    def _scrub(self, v: int):
        if self._anim_timer.isActive():
            return
        total = self._total()
        if v >= 1000:   # "no ar": tudo já entrou (antes de saídas automáticas)
            self.canvas.t_in, self.canvas.t_out = (self.tpl.in_duration() + 0.01 if self.tpl else 99.0), None
            self.time_lbl.setText("no ar")
            self.canvas.redraw()
        else:
            self._set_time(total * v / 1000)

    def _play(self):
        self._t0 = time.monotonic()
        self._anim_timer.start(16)

    def _anim_step(self):
        t = time.monotonic() - self._t0
        total = self._total()
        if t > total + 0.3:
            self._anim_timer.stop()
            self.scrub.setValue(1000)
            self._scrub(1000)
            return
        self.scrub.blockSignals(True)
        self.scrub.setValue(int(min(1.0, t / total) * 999))
        self.scrub.blockSignals(False)
        self._set_time(t)

    def closeEvent(self, ev):
        if self.dirty and self.tpl and QMessageBox.question(self, "Guardar", f"Guardar '{self.tpl.name}'?") == \
                QMessageBox.StandardButton.Yes:
            self._save(reload=False)
        super().closeEvent(ev)
