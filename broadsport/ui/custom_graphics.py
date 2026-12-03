"""Painel do operador para os grafismos personalizados (templates, PSD e GTZIP do vMix).

Usado por todos os desportos: escolhe o template, preenche os campos manuais,
faz TAKE/CLEAR e abre o editor. Os campos ligados aos dados do desporto são
atualizados sozinhos através de `update_context()`.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QGroupBox, QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

from broadsport.overlays.templates import TemplateOverlay, ensure_examples, list_templates

from .widgets import OverlayButton, button, label


class CustomGraphicsPanel(QGroupBox):
    def __init__(self, engine, sport: str, context: Callable[[], dict], player_names: Callable[[], list] | None = None):
        """player_names: se for dado, aparece a escolha 'Jogador A/B' para os campos {player.*}."""
        super().__init__("Grafismos personalizados (templates / PSD / GTZIP)")
        self.engine, self.sport, self.get_context = engine, sport, context
        self.mgr = engine.overlays
        ensure_examples()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.currentIndexChanged.connect(self._selected)
        row.addWidget(self.combo, 1)
        row.addWidget(button("⟳", self.reload, tooltip="Recarregar lista"))
        row.addWidget(button("Editor…", self.open_editor))
        lay.addLayout(row)
        self.side = 0
        self.player_names = player_names
        if player_names:
            self.side_combo = QComboBox()
            self.side_combo.setToolTip("Jogador usado nos campos {player.…} (ex.: o seu título de estatísticas)")
            self.side_combo.currentIndexChanged.connect(self._side_changed)
            lay.addWidget(self.side_combo)
            self._fill_sides()
        self.fields = QTableWidget(0, 2)
        self.fields.setHorizontalHeaderLabels(["Campo", "Valor"])
        self.fields.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.fields.verticalHeader().setVisible(False)
        self.fields.setMaximumHeight(160)
        self.fields.itemChanged.connect(self._field_changed)
        lay.addWidget(self.fields)
        self.hint = label("Campos a cinzento vêm do jogo; os outros escreve-os aqui.", "Muted", wrap=True)
        lay.addWidget(self.hint)
        self.take_btn = OverlayButton("TAKE / CLEAR", "", self.mgr, self.update_context)
        lay.addWidget(self.take_btn)
        self.overlays: dict[str, TemplateOverlay] = {}
        self.reload()

    def _fill_sides(self):
        names = self.player_names() if self.player_names else []
        self.side_combo.blockSignals(True)
        cur = self.side
        self.side_combo.clear()
        for i, n in enumerate(names[:2]):
            self.side_combo.addItem(f"Jogador {'AB'[i]}: {n}")
        self.side_combo.setCurrentIndex(cur)
        self.side_combo.blockSignals(False)

    def _side_changed(self, i: int):
        self.side = max(0, i)
        self.update_context()
        self._fill_fields()

    def current(self) -> TemplateOverlay | None:
        return self.overlays.get(self.combo.currentData() or "")

    def reload(self, select: str | None = None):
        keep = select or self.combo.currentData()
        templates = list_templates(self.sport)
        live = {f"tpl:{t.name}": t for t in templates}
        for oid, ov in list(self.overlays.items()):
            if oid in live:
                ov.set_template(live[oid])
            elif not ov.is_on:
                self.mgr.overlays.pop(oid, None)
                self.overlays.pop(oid)
        for oid, t in live.items():
            if oid not in self.overlays:
                self.overlays[oid] = self.mgr.add(TemplateOverlay(t))
        self.combo.blockSignals(True)
        self.combo.clear()
        for t in templates:
            self.combo.addItem(t.name, f"tpl:{t.name}")
        i = self.combo.findData(keep)
        self.combo.setCurrentIndex(max(0, i))
        self.combo.blockSignals(False)
        self._selected()

    def _selected(self, *_):
        ov = self.current()
        self.take_btn.overlay_id = ov.id if ov else ""
        self.take_btn.setEnabled(ov is not None)
        self.update_context()
        self._fill_fields()
        self.take_btn.refresh()

    def _fill_fields(self):
        ov = self.current()
        self.fields.blockSignals(True)
        if not ov:
            self.fields.setRowCount(0)
            self.fields.blockSignals(False)
            return
        ctx = ov.data
        names = ov.template.fields()
        self.fields.setRowCount(len(names))
        for r, f in enumerate(names):
            key = QTableWidgetItem(f)
            key.setFlags(key.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.fields.setItem(r, 0, key)
            auto = f in ctx and f not in ov.manual
            val = QTableWidgetItem(str(ov.manual.get(f, ctx.get(f, ""))))
            if auto:
                val.setForeground(Qt.GlobalColor.gray)
                val.setToolTip("Vem do jogo. Escreva por cima para fixar outro valor (apague para voltar).")
            self.fields.setItem(r, 1, val)
        self.fields.blockSignals(False)

    def _field_changed(self, item):
        ov = self.current()
        if ov and item.column() == 1:
            key = self.fields.item(item.row(), 0).text()
            value = item.text()
            if value == "" or value == str(ov.data.get(key, "")):
                ov.manual.pop(key, None)
                ov._data_version += 1
            else:
                ov.set_manual(key, value)

    def update_context(self):
        if self.player_names and hasattr(self, "side_combo"):
            names = self.player_names()
            for i, n in enumerate(names[:2]):
                if i < self.side_combo.count() and self.side_combo.itemText(i) != f"Jogador {'AB'[i]}: {n}":
                    self._fill_sides()
                    break
        try:
            ctx = self.get_context()
        except Exception:
            return
        for ov in self.overlays.values():
            if ov.data != ctx:
                ov.data = dict(ctx)
                ov._data_version += 1

    def open_editor(self):
        from .template_editor import TemplateEditor

        self.update_context()
        dlg = TemplateEditor(self, sport=self.sport, theme_name=self.engine.settings.theme,
                             context=self.get_context())
        dlg.exec()
        self.reload()

    def refresh_button(self):
        self.take_btn.refresh()
