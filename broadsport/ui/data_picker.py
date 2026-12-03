"""OVERLAYCREATOR ▸ "Ligar a dados…": escolher o dado do desporto que uma camada mostra.

Lista por grupos (Equipa A, Equipa B, Resultado, Jogador, Estatísticas…) com um exemplo de
cada valor. Duplo clique (ou "Ligar") devolve a chave, ex.: "home.name". Com `image=True`
mostra só os dados que são imagens (logótipos, fotos, bandeiras) e o resto fica escondido.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from broadsport.overlays.templates.catalog import IMAGE, groups

from .widgets import button, label


class DataPicker(QDialog):
    def __init__(self, parent, sport: str, image: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Ligar a dados")
        self.resize(620, 640)
        self.key = ""
        self.image = image
        lay = QVBoxLayout(self)
        lay.addWidget(label("Escolha o que esta camada mostra. No ar o valor vem sozinho do jogo; "
                            "aqui vê um exemplo.", "Muted", wrap=True))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Procurar (ex.: logótipo, golos, nome)…")
        self.search.textChanged.connect(self._filter)
        lay.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Dado", "Exemplo", "Campo"])
        self.tree.setColumnWidth(0, 260)
        self.tree.setColumnWidth(1, 170)
        self.tree.itemDoubleClicked.connect(lambda it, _c: self._accept(it))
        lay.addWidget(self.tree, 1)
        for g, items in groups(sport):
            shown = [x for x in items if (x[3] == IMAGE) == image]
            if not shown:
                continue
            top = QTreeWidgetItem([g])
            top.setFlags(top.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            self.tree.addTopLevelItem(top)
            for key, lab, ex, _t in shown:
                it = QTreeWidgetItem([lab, ex if ex else ("(imagem)" if image else ""), "{" + key + "}"])
                it.setData(0, Qt.ItemDataRole.UserRole, key)
                top.addChild(it)
            top.setExpanded(True)
        row = QHBoxLayout()
        row.addWidget(label("Dica: num texto pode juntar vários, ex.: {home.short} {score.home}-{score.away} "
                            "{away.short}", "Muted", wrap=True), 1)
        row.addWidget(button("Cancelar", self.reject))
        row.addWidget(button("Ligar", lambda: self._accept(self.tree.currentItem()), "Primary"))
        lay.addLayout(row)

    def _filter(self, text: str):
        t = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            any_shown = False
            for j in range(top.childCount()):
                ch = top.child(j)
                hit = not t or t in ch.text(0).lower() or t in ch.text(2).lower() or t in top.text(0).lower()
                ch.setHidden(not hit)
                any_shown |= hit
            top.setHidden(not any_shown)

    def _accept(self, it):
        key = it.data(0, Qt.ItemDataRole.UserRole) if it is not None else None
        if key:
            self.key = key
            self.accept()
