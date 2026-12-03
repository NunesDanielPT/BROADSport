"""Janela "Corrigir marcador" (LIVE): acertar pontos marcados por engano.

    Jogador A   [− ponto] [+ ponto]   [− jogo] [+ jogo]
    Jogador B   [− ponto] [+ ponto]   [− jogo] [+ jogo]
    Histórico: cada ponto (set, jogos, pontos depois dele, quem ganhou, tipo)
               [Apagar ponto] [Trocar quem ganhou] [Mudar tipo ▾]

"− ponto" tira o último ponto desse jogador; "+ ponto"/"+ jogo" acrescentam pontos de correção,
que mexem no marcador mas não contam para as estatísticas (servem também para entrar num jogo a
meio). Tudo é gravado logo, como um ponto normal.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QGridLayout, QHBoxLayout, QHeaderView,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from broadsport.ui.widgets import button, label

from ..engine.scoring import A, B, TennisMatch

KIND_PT = {"normal": "Ponto", "ace": "Ás", "double_fault": "Dupla falta", "winner": "Winner",
           "unforced_error": "Erro não forçado", "forced_error": "Erro forçado", "out": "Bola fora",
           "net": "Rede", "correction": "Correção"}


class CorrectionDialog(QDialog):
    def __init__(self, match_getter: Callable[[], TennisMatch], names: list[str], on_change: Callable[[], None],
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("Corrigir marcador")
        self.resize(820, 640)
        self.get_match, self.names, self.on_change = match_getter, names, on_change
        lay = QVBoxLayout(self)
        self.score = label("", "H2")
        lay.addWidget(self.score)

        grid = QGridLayout()
        for row, side in enumerate((A, B)):
            grid.addWidget(label(names[side], "H2"), row, 0)
            for col, (txt, fn) in enumerate((("− ponto", lambda s=side: self.get_match().remove_last_point_of(s)),
                                             ("+ ponto", lambda s=side: self.get_match().add_correction_point(s)),
                                             ("− jogo", lambda s=side: self.get_match().remove_game(s)),
                                             ("+ jogo", lambda s=side: self.get_match().add_game(s)))):
                grid.addWidget(button(txt, lambda _=False, f=fn: self._do(f)), row, col + 1)
        lay.addLayout(grid)
        lay.addWidget(label("“+ ponto” e “+ jogo” não contam para as estatísticas (servem para acertar o marcador "
                            "ou começar um jogo a meio).", "Muted", wrap=True))

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["#", "Set", "Jogos", "Pontos", "Ganhou", "Tipo"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.addWidget(button("Apagar ponto", lambda: self._on_selected(lambda m, i: m.delete_record(i)), "Danger"))
        row.addWidget(button("Trocar quem ganhou", lambda: self._on_selected(lambda m, i: m.swap_record_winner(i))))
        self.kind = QComboBox()
        for k, t in KIND_PT.items():
            self.kind.addItem(t, k)
        row.addWidget(self.kind)
        row.addWidget(button("Mudar tipo", lambda: self._on_selected(
            lambda m, i: m.set_record_kind(i, self.kind.currentData()))))
        row.addStretch()
        row.addWidget(button("Fechar", self.accept, "Primary"))
        lay.addLayout(row)
        self._fill()

    def _do(self, fn):
        try:
            fn()
        except ValueError as exc:
            self.score.setText(str(exc))
            return
        self.on_change()
        self._fill()

    def _on_selected(self, fn):
        r = self.table.currentRow()
        if r < 0:
            return
        index = int(self.table.item(r, 0).text()) - 1
        self._do(lambda: fn(self.get_match(), index))
        self.table.selectRow(min(r, self.table.rowCount() - 1))

    def _fill(self):
        m = self.get_match()
        sets = "  ".join(f"{s.games[0]}-{s.games[1]}" for s in m.sets)
        pts = "-".join(m.point_labels())
        self.score.setText(f"{self.names[0]}  vs  {self.names[1]}     {sets}   [{pts}]")
        hist = list(reversed(m.history()))            # o mais recente em cima
        self.table.setRowCount(len(hist))
        for r, h in enumerate(hist):
            vals = [str(h["index"] + 1), str(h["set"]), h["games"], h["points"], self.names[h["winner"]],
                    KIND_PT.get(h["kind"], h["kind"]) + (" (2.º serv.)" if h["serve"] == 2 else "")]
            for c, v in enumerate(vals):
                self.table.setItem(r, c, QTableWidgetItem(v))
