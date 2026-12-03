"""Tutorial (Ajuda ▸ Tutorial e primeira utilização).

À esquerda as categorias (Início, Ténis ▸ Preparar, Base de dados, Testes, Tracking, Grafismo…,
Operação…), à direita a página com texto e imagens. O conteúdo está em broadsport/help/
(content/*.md e img/*.png) — edita-se sem mexer em código.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from broadsport import help as helpdocs

from .widgets import button, label

HTML_STYLE = """
h1 { font-size: 26px; margin-bottom: 6px; }
h2 { font-size: 19px; margin-top: 18px; color: #D4FF3A; }
h3 { font-size: 16px; margin-top: 16px; }
p, li { font-size: 14px; line-height: 150%; }
code { background: #1F2734; }
table { border-collapse: collapse; }
th, td { padding: 4px 10px; border: 1px solid #2A3342; }
"""


class HelpBrowser(QWidget):
    """Árvore de tópicos + página. Usado na janela de Ajuda e no ecrã de primeira utilização."""

    def __init__(self, start: str = ""):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.tree = QTreeWidget()
        self.tree.setObjectName("HelpNav")
        self.tree.setHeaderHidden(True)
        self.tree.setFixedWidth(290)
        self.tree.setIndentation(14)
        self.view = QTextBrowser()
        self.view.setObjectName("HelpView")
        self.view.setOpenExternalLinks(True)
        self.view.setSearchPaths([str(helpdocs.help_dir())])
        self.view.document().setDefaultStyleSheet(HTML_STYLE)
        self.view.document().setDocumentMargin(28)
        lay.addWidget(self.tree)
        lay.addWidget(self.view, 1)
        first = None
        for cat, items in helpdocs.TOPICS:
            top = QTreeWidgetItem([cat])
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            top.setFlags(top.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.tree.addTopLevelItem(top)
            first = self._add(top, items, first, start)
            top.setExpanded(cat == "Início")          # cada desporto abre-se com um clique
        self.tree.currentItemChanged.connect(self._show)
        self.tree.itemClicked.connect(lambda it, _c: it.setExpanded(not it.isExpanded())
                                      if it.childCount() else None)
        if first is not None:
            self._reveal(first)
            self.tree.setCurrentItem(first)

    def _reveal(self, item):
        p = item.parent()
        while p is not None:
            p.setExpanded(True)
            p = p.parent()

    def _add(self, parent, items, first, start):
        for title, target in items:
            it = QTreeWidgetItem([title])
            parent.addChild(it)
            if isinstance(target, list):
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                first = self._add(it, target, first, start)
            else:
                it.setData(0, Qt.ItemDataRole.UserRole, target)
                if first is None or target == start:
                    first = it
        return first

    def _show(self, item, _prev=None):
        name = item.data(0, Qt.ItemDataRole.UserRole) if item else None
        if name:
            self.view.setMarkdown(helpdocs.read(name))
            self.view.verticalScrollBar().setValue(0)

    def open_topic(self, name: str) -> None:
        it = self._find(self.tree.invisibleRootItem(), name)
        if it is not None:
            self._reveal(it)
            self.tree.setCurrentItem(it)

    def _find(self, parent, name):
        for i in range(parent.childCount()):
            c = parent.child(i)
            if c.data(0, Qt.ItemDataRole.UserRole) == name:
                return c
            found = self._find(c, name)
            if found is not None:
                return found
        return None


class TutorialDialog(QDialog):
    """Ajuda ▸ Tutorial (não bloqueia: pode ficar aberto ao lado enquanto se trabalha)."""

    def __init__(self, parent=None, start: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Tutorial — BROADSport")
        self.setMinimumSize(980, 620)
        self.resize(1320, 860)
        self.setSizeGripEnabled(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 10)
        self.browser = HelpBrowser(start)
        lay.addWidget(self.browser, 1)
        row = QHBoxLayout()
        row.setContentsMargins(16, 0, 16, 0)
        row.addStretch()
        row.addWidget(button("Fechar", self.close, "Primary"))
        lay.addLayout(row)


class TutorialPage(QWidget):
    """Primeira utilização: o mesmo tutorial, com "Continuar" para a configuração do hardware."""

    finished = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("Page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 14)
        head = QHBoxLayout()
        head.setContentsMargins(24, 16, 24, 8)
        col = QVBoxLayout()
        col.addWidget(label("Como usar o BROADSport", "H1"))
        col.addWidget(label("Leia o que precisar — o tutorial fica sempre em Ajuda ▸ Tutorial.", "Muted"))
        head.addLayout(col, 1)
        lay.addLayout(head)
        lay.addWidget(HelpBrowser(), 1)
        nav = QHBoxLayout()
        nav.setContentsMargins(24, 0, 24, 0)
        nav.addStretch()
        nav.addWidget(button("Continuar para a configuração ▶", self.finished.emit, "Primary"))
        lay.addLayout(nav)
