"""Escolher o que aparece no multiview (e por que ordem).

Saídas ▸ "Escolher o que aparece no multiview…" (para todos os jogos) ou, no ténis/padel,
Preparação ▸ Jogo ▸ "Multiview deste jogo…" (aplica-se quando o jogo vai para o Live).
Lista vazia = mostrar tudo (como antes).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QListWidget, QListWidgetItem, QVBoxLayout

from .widgets import button, label

FIXED = [("pgm", "PREVIEW (entrada + grafismo, só para ver — na saída vai só fill + key)"), ("input", "ENTRADA (vídeo limpo)")]


def available_tiles(engine) -> list[tuple[str, str]]:
    """PGM, ENTRADA e os grafismos ligados a botões do ecrã aberto (os outros não se podem escolher)."""
    ovs = sorted(engine.overlays.in_use(), key=lambda o: (-o.layer, o.name))
    return FIXED + [(o.id, o.name) for o in ovs]


class MultiviewChooser(QDialog):
    def __init__(self, engine, chosen: list[str] | None, parent=None, title: str = "Multiview"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(520, 640)
        lay = QVBoxLayout(self)
        lay.addWidget(label("Marque o que quer ver no multiview. A ordem da lista é a ordem no ecrã "
                            "(▲ ▼ para mudar). Só aparecem os grafismos ligados a um botão do desporto aberto.",
                            "Muted", wrap=True))
        self.list = QListWidget()
        tiles = available_tiles(engine)
        names = dict(tiles)
        chosen = list(chosen or [])
        order = [t for t in chosen if t in names] + [t for t, _ in tiles if t not in chosen]
        for tid in order:
            it = QListWidgetItem(names[tid])
            it.setData(Qt.ItemDataRole.UserRole, tid)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            on = (tid in chosen) if chosen else True
            it.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            self.list.addItem(it)
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addWidget(button("▲", lambda: self._move(-1)))
        row.addWidget(button("▼", lambda: self._move(1)))
        row.addWidget(button("Tudo", lambda: self._all(True)))
        row.addWidget(button("Nada", lambda: self._all(False)))
        row.addStretch()
        row.addWidget(button("Cancelar", self.reject))
        row.addWidget(button("Guardar", self.accept, "Primary"))
        lay.addLayout(row)

    def _move(self, d: int):
        r = self.list.currentRow()
        if r < 0 or not 0 <= r + d < self.list.count():
            return
        it = self.list.takeItem(r)
        self.list.insertItem(r + d, it)
        self.list.setCurrentRow(r + d)

    def _all(self, on: bool):
        for i in range(self.list.count()):
            self.list.item(i).setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)

    def chosen(self) -> list[str]:
        out = [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())
               if self.list.item(i).checkState() == Qt.CheckState.Checked]
        return out
