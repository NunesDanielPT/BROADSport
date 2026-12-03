"""Janela LOGS (Live): tudo o que se fez durante o jogo, do mais recente para o mais antigo.

    hora      o quê                                              estado     [Apagar] / [Repor]
    15:42:10  Ponto C. ALCARAZ — Ás · 1-0  [40-15]               ativo
    15:42:02  Falta no 1.º serviço (C. ALCARAZ)                  ativo
    15:41:30  TAKE  Marcador                                     —

Apagar não deita nada fora: o ponto (ou a falta) fica riscado e o marcador é recalculado.
"Repor" volta a pô-lo, no sítio onde estava. Os TAKE/CLEAR de grafismo são só registo.
"""

from __future__ import annotations

import time
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QHBoxLayout, QHeaderView, QTableWidget,
                               QTableWidgetItem, QVBoxLayout)

from broadsport.ui.widgets import button, label

from ..engine.scoring import TennisMatch
from .correction_dialog import KIND_PT


class LogsDialog(QDialog):
    def __init__(self, match_getter: Callable[[], TennisMatch], names: list[str], ops: list[dict],
                 on_change: Callable[[], None], parent=None):
        super().__init__(parent)
        self.setWindowTitle("LOGS — operação deste jogo")
        self.resize(900, 680)
        self.get_match, self.names, self.ops, self.on_change = match_getter, names, ops, on_change
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.f_points, self.f_faults, self.f_gfx = (QCheckBox("Pontos"), QCheckBox("Faltas 1.º serviço"),
                                                    QCheckBox("Grafismo (TAKE/CLEAR)"))
        for c in (self.f_points, self.f_faults, self.f_gfx):
            c.setChecked(True)
            c.toggled.connect(lambda *_: self._fill())
            top.addWidget(c)
        top.addStretch()
        lay.addLayout(top)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Hora", "O que se fez", "Estado"])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._sel_changed)
        self.table.itemDoubleClicked.connect(lambda *_: self._toggle())
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.act_btn = button("Apagar", self._toggle, "Danger")
        row.addWidget(self.act_btn)
        row.addWidget(label("Duplo clique também apaga / repõe.", "Muted"))
        row.addStretch()
        row.addWidget(button("Fechar", self.accept, "Primary"))
        lay.addLayout(row)
        self.entries: list[dict] = []
        self._fill()

    # -- linhas ---------------------------------------------------------------------------
    def _build(self) -> list[dict]:
        m = self.get_match()
        after = {h["index"]: h for h in m.history()}
        out = []
        for i, r in enumerate(m.records):
            h = after.get(i)
            score = f" · {h['games']}  [{h['points']}]" if h else ""
            if self.f_points.isChecked():
                kind = KIND_PT.get(r.kind, r.kind)
                if r.kind in ("unforced_error", "forced_error", "out", "net", "double_fault"):
                    kind += f" de {self.names[1 - r.winner]}"      # o erro é de quem perdeu o ponto
                net = f" · {self.names[r.at_net]} na rede" if r.at_net in (0, 1) else ""
                out.append({"t": r.t, "text": f"Ponto {self.names[r.winner]} — {kind}{net}{score}",
                            "deleted": r.deleted, "kind": "point", "index": i})
            if self.f_faults.isChecked() and ((r.serve == 2 and r.kind != "double_fault") or r.fault_deleted):
                who = f" ({self.names[h['server']]})" if h else ""
                out.append({"t": r.t - 0.001, "text": f"Falta no 1.º serviço{who} — antes do ponto #{i + 1}",
                            "deleted": r.fault_deleted or r.deleted, "kind": "fault", "index": i,
                            "locked": r.deleted})
        if self.f_gfx.isChecked():
            for op in self.ops:
                out.append({"t": op["t"], "text": op["text"], "deleted": False, "kind": "gfx"})
        out.sort(key=lambda e: e["t"], reverse=True)
        return out

    def _fill(self):
        keep = self.table.currentRow()
        self.entries = self._build()
        self.table.setRowCount(len(self.entries))
        for r, e in enumerate(self.entries):
            state = "—" if e["kind"] == "gfx" else ("apagado" if e["deleted"] else "ativo")
            vals = [time.strftime("%H:%M:%S", time.localtime(e["t"])), e["text"], state]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if e["deleted"]:
                    f = it.font()
                    f.setStrikeOut(True)
                    it.setFont(f)
                    it.setForeground(QColor("#7A8494"))
                elif e["kind"] == "gfx":
                    it.setForeground(QColor("#A9B8CC"))
                it.setData(Qt.ItemDataRole.UserRole, r)
                self.table.setItem(r, c, it)
        if 0 <= keep < self.table.rowCount():
            self.table.selectRow(keep)
        self._sel_changed()

    def _current(self) -> dict | None:
        r = self.table.currentRow()
        return self.entries[r] if 0 <= r < len(self.entries) else None

    def _sel_changed(self):
        e = self._current()
        ok = e is not None and e["kind"] != "gfx" and not e.get("locked")
        self.act_btn.setEnabled(ok)
        self.act_btn.setText("Repor" if e and e["deleted"] else "Apagar")

    def _toggle(self):
        e = self._current()
        if not e or e["kind"] == "gfx" or e.get("locked"):
            return
        m = self.get_match()
        if e["kind"] == "point":
            (m.restore_record if e["deleted"] else m.delete_record)(e["index"])
        else:
            (m.restore_fault if e["deleted"] else m.delete_fault)(e["index"])
        self.on_change()
        self._fill()
