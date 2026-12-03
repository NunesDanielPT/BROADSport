"""OVERLAYCREATOR — o editor de grafismos (com base no GT Title do vMix).

Janela própria (minimiza, maximiza, deixa usar o resto do PC). Ao abrir escolhe-se o desporto
e só aparecem os grafismos desse desporto. O editor é o mesmo para todos os desportos;
o que muda é a lista de dados em "Ligar a dados…" (overlays/templates/catalog.py).

- Importar PSD (cada layer do Photoshop vira uma camada), GTZIP do vMix, imagens soltas
  (PNG/JPG, uma camada por imagem) ou criar do zero.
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
                               QMessageBox, QScrollArea, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from broadsport.overlays.templates import (EASINGS, EFFECTS, Layer, Template, TemplateOverlay, delete_template,
                                           import_gtzip,
                                           duplicate, import_psd, list_templates, templates_dir)
from broadsport.overlays.theme import Theme, load_theme

from .widgets import button, label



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
        # com keyframes a camada não está em (ly.x, ly.y): o editor diz onde está e como a mover
        self.pos_fn = lambda ly: (ly.x, ly.y)
        self.move_fn = None
        self._checker = None

    def redraw(self):
        if not self.tpl or not self.overlay:
            self.clear()
            return
        avail_w, avail_h = max(1, self.width() - 4), max(1, self.height() - 4)
        k = min(avail_w / self.tpl.width, avail_h / self.tpl.height)
        w, h = max(1, int(self.tpl.width * k)), max(1, int(self.tpl.height * k))
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        p = QPainter(img)
        if self._checker is None:             # xadrez = transparência (padrão feito uma vez)
            from PySide6.QtGui import QBrush
            pm = QPixmap(32, 32)
            pm.fill(QColor("#20262f"))
            q = QPainter(pm)
            q.fillRect(16, 0, 16, 16, QColor("#2a313c"))
            q.fillRect(0, 16, 16, 16, QColor("#2a313c"))
            q.end()
            self._checker = QBrush(pm)
        p.fillRect(0, 0, w, h, self._checker)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        self.overlay.draw_at(p, w, h, self.theme, self.t_in, self.t_out)
        if 0 <= self.selected < len(self.tpl.layers):
            ly = self.tpl.layers[self.selected]
            p.setOpacity(1)
            p.setPen(QPen(QColor("#D4FF3A"), 1.5, Qt.PenStyle.DashLine))
            lx, ly_ = self.pos_fn(ly)
            p.drawRect(QRectF(lx * k, ly_ * k, ly.w * k, ly.h * k))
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
            lx, ly_ = self.pos_fn(ly)
            if ly.visible and QRectF(lx, ly_, ly.w, ly.h).contains(pt):
                self.selected = i
                self.picked.emit(i)
                self._drag = (pt, lx, ly_)
                break
        self.redraw()

    def mouseMoveEvent(self, ev):
        if self._drag and 0 <= self.selected < len(self.tpl.layers):
            start, x, y = self._drag
            pt = self._to_tpl(ev.position())
            ly = self.tpl.layers[self.selected]
            nx, ny = round(x + pt.x() - start.x()), round(y + pt.y() - start.y())
            if self.move_fn:
                self.move_fn(ly, nx, ny)
            else:
                ly.x, ly.y = nx, ny
            self.redraw()

    def mouseReleaseEvent(self, ev):
        if self._drag:
            self._drag = None
            self.moved.emit()


class OverlayCreator(QDialog):
    closed = Signal()

    def __init__(self, parent=None, sport: str | None = None, theme_name: str = "default",
                 context: dict | None = None, select: str | None = None):
        # sem "pai": é uma janela à parte, com o seu botão na barra de tarefas
        super().__init__(None)
        self._owner = parent
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint
                            | Qt.WindowType.WindowCloseButtonHint)
        self.setWindowTitle("OVERLAYCREATOR")
        self.setObjectName("OverlayCreator")
        self.resize(1600, 940)
        self.sport = sport if sport and sport != "any" else ""
        self.base_context = context or {}
        self.context = {}
        self.tpl: Template | None = None
        self.overlay: TemplateOverlay | None = None
        self._loading = False
        self.dirty = False
        self.templates: list[Template] = []
        self._select_first = select

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 8)
        head = QHBoxLayout()
        title = label("OVERLAYCREATOR", "H1")
        head.addWidget(title)
        self.sport_lbl = label("", "H2")
        head.addWidget(self.sport_lbl)
        head.addStretch()
        self.change_btn = button("Mudar de desporto", self._choose_page)
        head.addWidget(self.change_btn)
        outer.addLayout(head)
        from PySide6.QtWidgets import QStackedWidget

        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_chooser())
        body = QWidget()
        self.stack.addWidget(body)

        root = QHBoxLayout(body)
        root.setContentsMargins(0, 0, 0, 0)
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
                         ("Importar GTZIP (vMix)…", self._import_gtzip),
                         ("Importar imagens (PNG/JPG)…", self._import_images), ("Duplicar", self._duplicate),
                         ("Abrir pasta", self._open_folder), ("Apagar", self._delete)):
            ll.addWidget(button(text, fn, "Danger" if text == "Apagar" else None))
        self.legacy_btn = button("", self._adopt_legacy)
        self.legacy_btn.setToolTip("Grafismos de versões antigas, guardados para \"todos os desportos\"")
        ll.addWidget(self.legacy_btn)
        split.addWidget(left)

        # --- ecrã
        mid = QWidget()
        ml = QVBoxLayout(mid)
        self.canvas = Canvas()
        self.canvas.theme = load_theme(theme_name)
        self.canvas.picked.connect(self._select_layer)
        self.canvas.moved.connect(self._canvas_moved)
        self.canvas.pos_fn = self._shown_pos
        self.canvas.move_fn = self._drag_layer
        vsplit = QSplitter(Qt.Orientation.Vertical)
        vsplit.addWidget(self.canvas)
        tw = QWidget()
        twl = QVBoxLayout(tw)
        twl.setContentsMargins(0, 4, 0, 0)
        tl = QHBoxLayout()
        self.play_btn = button("▶ Play", self._play, "Primary")
        self.play_btn.setToolTip("Espaço — toca a entrada (e o loop, se houver)")
        tl.addWidget(self.play_btn)
        tl.addWidget(button("⏸ Pausa", self._pause))
        tl.addWidget(button("■ Stop", self._stop))
        tl.addWidget(button("▶ Testar saída (CLEAR)", self._play_out))
        self.time_lbl = label("", "Muted")
        self.time_lbl.setMinimumWidth(150)
        tl.addWidget(self.time_lbl)
        tl.addStretch()
        self.loop_chk = QCheckBox("Loop no ar de")
        self.loop_a, self.loop_b = QDoubleSpinBox(), QDoubleSpinBox()
        for sp in (self.loop_a, self.loop_b):
            sp.setRange(0, 600)
            sp.setDecimals(2)
            sp.setSingleStep(0.1)
            sp.setSuffix(" s")
        self.loop_chk.setToolTip("Enquanto o grafismo está no ar, repete esta parte da linha de tempo "
                                 "(ex.: um brilho que passa, um logótipo que pulsa)")
        tl.addWidget(self.loop_chk)
        tl.addWidget(self.loop_a)
        tl.addWidget(label("a"))
        tl.addWidget(self.loop_b)
        self.loop_chk.toggled.connect(self._loop_changed)
        self.loop_a.valueChanged.connect(self._loop_changed)
        self.loop_b.valueChanged.connect(self._loop_changed)
        twl.addLayout(tl)
        from .timeline_view import TimelineView

        self.timeline = TimelineView()
        self.timeline.timeChanged.connect(self._timeline_time)
        self.timeline.layerPicked.connect(self._select_layer)
        self.timeline.changed.connect(self._timeline_edited)
        twl.addWidget(self.timeline, 1)
        vsplit.addWidget(tw)
        vsplit.setSizes([560, 230])
        ml.addWidget(vsplit, 1)
        self.t = 0.0
        self._play_mode = ""
        g = QGroupBox("Dados ligados — valores de teste (no ar vêm do jogo ou do operador)")
        gl = QVBoxLayout(g)
        self.fields_tbl = QTableWidget(0, 3)
        self.fields_tbl.setHorizontalHeaderLabels(["Campo", "O que é", "Valor de teste"])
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
        self.f_auto = QDoubleSpinBox()
        self.f_auto.setRange(0, 600)
        self.f_auto.setSuffix(" s (0 = fica no ar)")
        self.f_group = QComboBox()
        self.f_group.addItems(["", "lower", "center", "top"])
        self.f_group.setEditable(True)
        top.addRow("Nome", self.f_name)
        top.addRow("Sai sozinho após", self.f_auto)
        top.addRow("Grupo (substitui)", self.f_group)
        for wdg in (self.f_name,):
            wdg.editingFinished.connect(self._meta_changed)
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
        if self.sport:
            self.open_sport(self.sport, select)
        else:
            self._choose_page()

    # -- desporto -----------------------------------------------------------------------
    def _build_chooser(self) -> QWidget:
        from PySide6.QtWidgets import QGridLayout

        from broadsport.core.sports import all_sports, discover_sports

        if not all_sports():
            discover_sports()
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addStretch()
        lay.addWidget(label("Para que desporto é o grafismo?", "H1"), 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(label("Só aparecem os grafismos desse desporto, e os dados para ligar são os dele.",
                            "Muted"), 0, Qt.AlignmentFlag.AlignHCenter)
        grid = QGridLayout()
        sports = [sp for sp in all_sports() if sp.info.ready]
        for i, sp in enumerate(sports):
            b = button(f"{sp.info.icon}  {sp.info.name}", lambda _=False, sid=sp.info.id: self.open_sport(sid),
                       "Big")
            b.setMinimumSize(260, 90)
            grid.addWidget(b, i // 3, i % 3)
        box = QHBoxLayout()
        box.addStretch()
        box.addLayout(grid)
        box.addStretch()
        lay.addSpacing(18)
        lay.addLayout(box)
        lay.addStretch()
        return w

    def _choose_page(self):
        if self.dirty and self.tpl and QMessageBox.question(self, "Guardar", f"Guardar '{self.tpl.name}'?") == \
                QMessageBox.StandardButton.Yes:
            self._save(reload=False)
        self.dirty = False
        self.stack.setCurrentIndex(0)
        self.sport_lbl.setText("")
        self.change_btn.setVisible(False)

    def open_sport(self, sport: str, select: str | None = None):
        from broadsport.core.sports import get_sport
        from broadsport.overlays.templates.catalog import examples

        self.sport = sport
        sp = get_sport(sport)
        name = sp.info.name if sp else sport
        self.sport_lbl.setText(f"·  {name}")
        self.setWindowTitle(f"OVERLAYCREATOR — {name}")
        self.change_btn.setVisible(True)
        # valores de teste: os exemplos do desporto, por cima os dados reais do jogo aberto (se houver)
        self.context = {**examples(sport), **{k: v for k, v in self.base_context.items() if v not in ("", None)}}
        self.tpl, self.overlay = None, None
        self.canvas.tpl = self.canvas.overlay = None
        self.stack.setCurrentIndex(1)
        self._reload_list(select or self._select_first)

    # -- lista ------------------------------------------------------------------------
    def _reload_list(self, select: str | None = None):
        every = list_templates()
        self.templates = [t for t in every if t.sport == self.sport]     # sem misturar desportos
        legacy = [t for t in every if t.sport in ("any", "")]
        self.legacy_btn.setText(f"Trazer {len(legacy)} grafismo(s) antigo(s) sem desporto…")
        self.legacy_btn.setVisible(bool(legacy))
        self.tpl_list.blockSignals(True)
        self.tpl_list.clear()
        for t in self.templates:
            self.tpl_list.addItem(t.name)
        self.tpl_list.blockSignals(False)
        if not self.templates:
            self.tpl, self.overlay = None, None
            self.canvas.tpl = self.canvas.overlay = None
            self.canvas.redraw()
            self.layers.clear()
            self._build_props(None)
            self.fields_tbl.setRowCount(0)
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
        self.f_auto.setValue(self.tpl.auto_clear_s)
        self.f_group.setCurrentText(self.tpl.group)
        self.loop_chk.setChecked(self.tpl.has_loop())
        self.loop_a.setValue(self.tpl.loop_start)
        self.loop_b.setValue(self.tpl.loop_end)
        self._loading = False
        self.timeline.set_template(self.tpl)
        self._fill_layers()
        self._fill_fields()
        self._stop()
        self._set_time(self.timeline.main_end())      # abre "no ar": tudo já entrou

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

    def _adopt_legacy(self):
        """Grafismos antigos guardados para "todos": escolher quais passam a ser deste desporto."""
        from PySide6.QtWidgets import QDialogButtonBox, QListWidgetItem

        legacy = [t for t in list_templates() if t.sport in ("any", "")]
        if not legacy:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Grafismos antigos sem desporto")
        lay = QVBoxLayout(dlg)
        lay.addWidget(label(f"Escolha os que passam a ser de {self.sport_lbl.text().strip('· ')}:", "", wrap=True))
        lst = QListWidget()
        for t in legacy:
            it = QListWidgetItem(t.name)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Unchecked)
            lst.addItem(it)
        lay.addWidget(lst)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if not dlg.exec():
            return
        for i, t in enumerate(legacy):
            if lst.item(i).checkState() == Qt.CheckState.Checked:
                t.sport = self.sport
                t.save()
        self._reload_list()

    def _import_images(self):
        """Uma ou várias imagens (ex.: as camadas exportadas do Photoshop em PNG) -> um grafismo novo."""
        paths, _ = QFileDialog.getOpenFileNames(self, "Importar imagens", "", "Imagens (*.png *.jpg *.jpeg *.webp)")
        if not paths:
            return
        name, ok = QInputDialog.getText(self, "Importar imagens", "Nome do grafismo:", text=Path(paths[0]).stem)
        if not ok or not name.strip():
            return
        t = Template(name=name.strip(), sport=self.sport, source="images")
        folder = t.save()
        (folder / "camadas").mkdir(exist_ok=True)
        for i, src in enumerate(sorted(paths)):
            dst = folder / "camadas" / Path(src).name
            dst.write_bytes(Path(src).read_bytes())
            img = QImage(str(dst))
            w, h = (img.width(), img.height()) if not img.isNull() else (400, 300)
            # imagem do tamanho do ecrã fica no canto; as pequenas ficam ao centro
            x, y = (0, 0) if (w, h) == (t.width, t.height) else ((t.width - w) / 2, (t.height - h) / 2)
            t.layers.append(Layer(Path(src).stem[:40] or f"imagem{i + 1}", "image", x, y, w, h,
                                  src=f"camadas/{Path(src).name}"))
        t.save()
        self._reload_list(t.name)

    def _meta_changed(self, *_):
        if self._loading or not self.tpl:
            return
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
        if hasattr(self, "timeline"):
            self.timeline.set_template(self.tpl)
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
        self.timeline.set_selected(i)
        self.canvas.redraw()
        self._build_props(self.tpl.layers[i] if 0 <= i < len(self.tpl.layers) else None)

    def _canvas_moved(self):
        self.dirty = True
        i = self.canvas.selected
        if 0 <= i < len(self.tpl.layers):
            self._build_props(self.tpl.layers[i])

    def _build_props(self, ly: Layer | None):
        self._key_layer, self._key_spins = None, None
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
            trow = QHBoxLayout()
            tline = line("text")
            trow.addWidget(tline, 1)
            trow.addWidget(button("🔗 Ligar a dados…", lambda: self._link_data(ly, tline), "Primary"))
            self.props.addRow("Texto ou {campo}", trow)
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
            irow = QHBoxLayout()
            iline = line("src")
            irow.addWidget(iline, 1)
            irow.addWidget(button("🔗 Ligar a dados…", lambda: self._link_data(ly, iline), "Primary"))
            self.props.addRow("Imagem ou {campo}", irow)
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
        self._build_key_panel(ly)
        if ly.auto_out:
            ao = ly.auto_out
            self.props.addRow("Sai sozinha", label(f"{ao.get('effect')} aos {ao.get('delay', 0):.2f} s "
                                                   f"({ao.get('duration', 0):.2f} s)", "Muted"))
        # a altura certa só se sabe depois de o Qt arrumar as linhas novas
        QTimer.singleShot(0, lambda: self._props_widget.setMinimumHeight(self.props.sizeHint().height() + 12))

    # -- dados ------------------------------------------------------------------------
    def _link_data(self, ly: Layer, edit: QLineEdit):
        from .data_picker import DataPicker

        dlg = DataPicker(self, self.sport, image=ly.type == "image")
        if not dlg.exec() or not dlg.key:
            return
        token = "{" + dlg.key + "}"
        if ly.type == "image":
            ly.src = token
        else:
            cur = ly.text or ""
            # texto vazio, de exemplo ou só um campo: substitui; senão acrescenta no fim
            if not cur.strip() or cur == "Texto ou {campo}" or (cur.startswith("{") and cur.endswith("}")
                                                                and cur.count("{") == 1):
                ly.text = token
            else:
                ly.text = f"{cur} {token}"
        edit.setText(ly.text if ly.type == "text" else ly.src)
        self.dirty = True
        self.overlay._data_version += 1
        self.canvas.redraw()
        self._fill_fields()
        self._fill_layers(self.tpl.layers.index(ly))

    def _fill_fields(self):
        if not self.tpl:
            return
        from broadsport.overlays.templates.catalog import label_of

        self.fields_tbl.blockSignals(True)
        fields = self.tpl.fields()
        self.fields_tbl.setRowCount(len(fields))
        for r, f in enumerate(fields):
            it = QTableWidgetItem(f)
            it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.fields_tbl.setItem(r, 0, it)
            what = QTableWidgetItem(label_of(self.sport, f) or "— (escrito à mão / do operador)")
            what.setFlags(what.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.fields_tbl.setItem(r, 1, what)
            self.fields_tbl.setItem(r, 2, QTableWidgetItem(str(self.overlay.context().get(f, ""))))
        self.fields_tbl.blockSignals(False)

    def _field_changed(self, item):
        if item.column() == 2 and self.overlay:
            key = self.fields_tbl.item(item.row(), 0).text()
            self.overlay.set_manual(key, item.text())
            self.canvas.redraw()

    # -- linha de tempo -------------------------------------------------------------------
    def _set_time(self, t: float):
        """Mostra o grafismo no instante t da linha de tempo (depois de out_start: a saída)."""
        if not self.tpl:
            return
        self.t = max(0.0, t)
        o = self.timeline.out_start()
        if self.t < o:
            self.canvas.t_in, self.canvas.t_out = self.t, None
            if self.tpl.has_loop() and self.tpl.loop_start <= self.t <= self.tpl.loop_end:
                phase = "loop"
            else:
                phase = "entrada" if self.t < self.tpl.in_duration() else "no ar"
        else:
            # na saída a entrada fica como estava no fim
            self.canvas.t_in = self.timeline.main_end() - (0.001 if self.tpl.has_loop() else 0)
            self.canvas.t_out = self.t - o
            phase = "saída"
        self.time_lbl.setText(f"{self.t:5.2f} s · {phase}")
        self.timeline.set_time(self.t)
        self.canvas.redraw()
        self._update_key_panel()

    def _timeline_time(self, t: float):
        if self._anim_timer.isActive():
            self._pause()
        self._set_time(t)

    def _timeline_edited(self):
        self.dirty = True
        self.overlay._data_version += 1
        self._set_time(self.t)
        i = self.canvas.selected
        if 0 <= i < len(self.tpl.layers):
            self._build_props(self.tpl.layers[i])

    def _loop_changed(self, *_):
        if self._loading or not self.tpl:
            return
        if self.loop_chk.isChecked():
            a, b = self.loop_a.value(), self.loop_b.value()
            if b <= a + 0.05:         # zona vazia: propor 1 s depois do início
                b = a + 1.0
                self.loop_b.blockSignals(True)
                self.loop_b.setValue(b)
                self.loop_b.blockSignals(False)
            self.tpl.loop_start, self.tpl.loop_end = a, b
        else:
            self.tpl.loop_start = self.tpl.loop_end = 0.0
        self.dirty = True
        self.timeline.update()
        self._set_time(self.t)

    def _play(self):
        if not self.tpl:
            return
        if self.t >= self.timeline.main_end() - 0.01 and not self.tpl.has_loop():
            self.t = 0.0           # já estava no fim: recomeça
        self._play_mode = "in"
        self._t0 = time.monotonic() - self.t
        self._anim_timer.start(16)

    def _play_out(self):
        if not self.tpl:
            return
        self._play_mode = "out"
        self._t0 = time.monotonic() - self.timeline.out_start()
        self._anim_timer.start(16)

    def _pause(self):
        self._anim_timer.stop()
        self._play_mode = ""

    def _stop(self):
        self._pause()
        self._set_time(0.0)

    def _anim_step(self):
        t = time.monotonic() - self._t0
        tpl = self.tpl
        if self._play_mode == "in":
            if tpl.has_loop() and t >= tpl.loop_end:        # repete o loop até carregar em Pausa
                t = tpl.loop_start + (t - tpl.loop_start) % (tpl.loop_end - tpl.loop_start)
            elif not tpl.has_loop() and t >= self.timeline.main_end():
                self._pause()
                t = self.timeline.main_end()
        elif t >= self.timeline.total():
            self._pause()
            t = self.timeline.total()
        self._set_time(t)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Space and not isinstance(self.focusWidget(), (QLineEdit, QDoubleSpinBox,
                                                                                QSpinBox, QComboBox)):
            self._pause() if self._anim_timer.isActive() else self._play()
            return
        super().keyPressEvent(ev)

    # -- keyframes ------------------------------------------------------------------------
    def _t_line(self) -> float:
        from broadsport.overlays.templates import timeline_time
        return timeline_time(self.tpl, min(self.t, self.timeline.main_end()))

    def _shown_pos(self, ly: Layer) -> tuple[float, float]:
        from broadsport.overlays.templates import layer_keys_at

        kv = layer_keys_at(ly, self._t_line()) if self.tpl else {}
        return kv.get("x", ly.x), kv.get("y", ly.y)

    def _drag_layer(self, ly: Layer, x: float, y: float):
        """Arrastar no ecrã: com keyframes de posição, cria/muda o keyframe no instante atual."""
        from broadsport.overlays.templates import set_key

        t = self._t_line()
        if "x" in ly.keys:
            set_key(ly, "x", t, x)
        else:
            ly.x = x
        if "y" in ly.keys:
            set_key(ly, "y", t, y)
        else:
            ly.y = y
        self.overlay._data_version += 1
        self.timeline.update()

    def _build_key_panel(self, ly: Layer):
        from broadsport.overlays.templates import KEY_PROPS, PRESETS

        g = QGroupBox("Keyframes (linha de tempo)")
        gl = QVBoxLayout(g)
        self._key_t_lbl = label("", "Muted")
        gl.addWidget(self._key_t_lbl)
        form = QFormLayout()
        self._key_spins = {}
        for prop, title in KEY_PROPS.items():
            row = QHBoxLayout()
            sp = QDoubleSpinBox()
            if prop in ("x", "y"):
                sp.setRange(-5000, 5000)
                sp.setDecimals(0)
            elif prop == "rotation":
                sp.setRange(-3600, 3600)
                sp.setDecimals(1)
            else:
                sp.setRange(0, 10)
                sp.setDecimals(2)
                sp.setSingleStep(0.05)
            row.addWidget(sp, 1)
            kb = button("◆", lambda _=False, pr=prop: self._key_set(pr))
            kb.setToolTip(f"Guardar keyframe de {title} no instante atual")
            kb.setFixedWidth(38)
            row.addWidget(kb)
            form.addRow(title, row)
            self._key_spins[prop] = (sp, kb)
        gl.addLayout(form)
        row = QHBoxLayout()
        row.addWidget(button("◆ Keyframe de tudo aqui", self._key_all, "Primary"))
        row.addWidget(button("✕ Apagar keyframes aqui", self._key_delete))
        gl.addLayout(row)
        row = QHBoxLayout()
        self._preset = QComboBox()
        for k, v in PRESETS.items():
            self._preset.addItem(v, k)
        row.addWidget(self._preset, 1)
        self._preset_d = QDoubleSpinBox()
        self._preset_d.setRange(0.05, 20)
        self._preset_d.setValue(0.5)
        self._preset_d.setSuffix(" s")
        row.addWidget(self._preset_d)
        row.addWidget(button("Aplicar aqui", self._key_preset))
        gl.addWidget(label("Animação pronta a partir do instante atual:", "Muted"))
        gl.addLayout(row)
        if ly.keys:
            gl.addWidget(button("Apagar TODOS os keyframes desta camada", self._key_clear, "Danger"))
        self.props.addRow(g)
        self._key_layer = ly
        self._update_key_panel()

    def _update_key_panel(self):
        ly = getattr(self, "_key_layer", None)
        spins = getattr(self, "_key_spins", None)
        if ly is None or not spins:
            return
        import shiboken6

        from broadsport.overlays.templates import layer_keys_at

        if not shiboken6.isValid(self._key_t_lbl):
            return
        t = self._t_line()
        kv = layer_keys_at(ly, t)
        base = {"x": ly.x, "y": ly.y, "opacity": 1.0, "scale": 1.0, "rotation": 0.0, "reveal": 1.0}
        here = {prop for prop, track in ly.keys.items() for k in track if abs(k[0] - t) < 0.01}
        self._key_t_lbl.setText(f"No instante {t:.2f} s — ◆ cheio = há keyframe aqui")
        for prop, (sp, kb) in spins.items():
            sp.blockSignals(True)
            sp.setValue(float(kv.get(prop, base[prop])))
            sp.blockSignals(False)
            kb.setText("◆" if prop in here else "◇")

    def _key_set(self, prop: str):
        from broadsport.overlays.templates import set_key

        ly = self._key_layer
        set_key(ly, prop, self._t_line(), self._key_spins[prop][0].value())
        self._keys_changed()

    def _key_all(self):
        from broadsport.overlays.templates import set_key

        ly = self._key_layer
        t = self._t_line()
        for prop in ("x", "y", "opacity", "scale"):
            set_key(ly, prop, t, self._key_spins[prop][0].value())
        self._keys_changed()

    def _key_delete(self):
        from broadsport.overlays.templates import delete_keys_at

        if delete_keys_at(self._key_layer, self._t_line()):
            self._keys_changed()

    def _key_clear(self):
        self._key_layer.keys = {}
        self._keys_changed(rebuild=True)

    def _key_preset(self):
        from broadsport.overlays.templates import apply_preset

        apply_preset(self._key_layer, self._preset.currentData(), self._t_line(), self._preset_d.value())
        self._keys_changed(rebuild=True)

    def _keys_changed(self, rebuild: bool = False):
        self.dirty = True
        self.overlay._data_version += 1
        self.timeline.update()
        if rebuild:
            self._build_props(self._key_layer)
        self._set_time(self.t)

    def closeEvent(self, ev):
        if self.dirty and self.tpl and QMessageBox.question(self, "Guardar", f"Guardar '{self.tpl.name}'?") == \
                QMessageBox.StandardButton.Yes:
            self._save(reload=False)
        self._anim_timer.stop()
        super().closeEvent(ev)
        self.closed.emit()


TemplateEditor = OverlayCreator        # nome antigo (código e testes que ainda o usam)

_open: OverlayCreator | None = None


def open_overlay_creator(parent=None, sport: str | None = None, theme_name: str = "default",
                         context: dict | None = None, select: str | None = None, on_close=None) -> OverlayCreator:
    """Abre o OVERLAYCREATOR como janela à parte (não bloqueia o programa). Se já estiver aberto,
    traz-o para a frente (e muda para o desporto pedido)."""
    global _open
    import shiboken6

    if _open is not None and shiboken6.isValid(_open) and _open.isVisible():
        w = _open
        if sport and sport != "any" and sport != w.sport:
            w.base_context = context or {}
            w._choose_page()
            w.open_sport(sport, select)
        w.showNormal()
        w.raise_()
        w.activateWindow()
    else:
        w = OverlayCreator(parent, sport=sport, theme_name=theme_name, context=context, select=select)
        w.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        _open = w
        w.show()
    if on_close:
        w.closed.connect(on_close)
    return w
