"""Pesquisa de jogadores na ATP sem browser interno (plano B quando o QtWebEngine não existe)."""

from __future__ import annotations

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
                               QVBoxLayout)

from broadsport.ui.widgets import button, label, run_async

from ..data import atp
from ..data.database import TennisDatabase


# ---------------------------------------------------------------------------
# Pesquisa no site da ATP
# ---------------------------------------------------------------------------

class AtpSearchDialog(QDialog):
    """Pesquisa jogadores na ATP, importa a ficha e a foto para a base de dados local."""

    def __init__(self, db: TennisDatabase, query: str = "", parent=None):
        super().__init__(parent)
        self.db = db
        self.player_id: int | None = None
        self.setWindowTitle("Procurar jogador na ATP")
        self.resize(620, 520)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.q = QLineEdit(query)
        self.q.setPlaceholderText("Nome do jogador (ex.: Sinner)")
        self.q.returnPressed.connect(self.search)
        row.addWidget(self.q)
        row.addWidget(button("Pesquisar", self.search, "Primary"))
        lay.addLayout(row)
        self.results = QListWidget()
        self.results.itemDoubleClicked.connect(lambda *_: self.import_selected())
        lay.addWidget(self.results, 1)
        self.msg = label("", "Muted", wrap=True)
        lay.addWidget(self.msg)
        alt = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("…ou cole o link do perfil ATP (https://www.atptour.com/en/players/…/s0ag/overview)")
        alt.addWidget(self.url)
        alt.addWidget(button("Importar link", self.import_url))
        lay.addLayout(alt)
        btns = QHBoxLayout()
        btns.addWidget(button("Abrir pesquisa no browser", self.open_browser))
        btns.addStretch()
        btns.addWidget(button("Cancelar", self.reject))
        self.import_btn = button("Importar selecionado", self.import_selected, "Primary")
        btns.addWidget(self.import_btn)
        lay.addLayout(btns)
        if query:
            self.search()

    def search(self):
        text = self.q.text().strip()
        if atp.looks_like_atp_link(text):   # colaram um link na caixa de pesquisa
            self._import(atp.id_from_url(text))
            return
        if len(text) < 2:
            return
        self.msg.setText("A pesquisar…")
        self.results.clear()
        run_async(lambda: atp.search(text), self._show, self._fail)

    def _show(self, hits):
        self.results.clear()
        for h in hits:
            it = QListWidgetItem(f"{h.name}   ({h.atp_id})")
            it.setData(Qt.ItemDataRole.UserRole, h.atp_id)
            self.results.addItem(it)
        self.msg.setText(f"{len(hits)} resultado(s). Duplo clique para importar." if hits else "Sem resultados.")

    def _fail(self, err: str):
        self.msg.setText(f"⚠ {err}\nPode abrir a pesquisa no browser, copiar o link do perfil e colá-lo em baixo, "
                         f"ou criar o jogador à mão.")

    def open_browser(self):
        QDesktopServices.openUrl(QUrl(atp.browser_search_url(self.q.text().strip())))

    def import_url(self):
        pid = atp.id_from_url(self.url.text())
        if not pid:
            self.msg.setText("Link inválido. Deve conter /players/<nome>/<id>/")
            return
        self._import(pid)

    def import_selected(self):
        it = self.results.currentItem()
        if it:
            self._import(it.data(Qt.ItemDataRole.UserRole))

    def _import(self, atp_id: str):
        self.msg.setText(f"A importar {atp_id}…")
        self.import_btn.setEnabled(False)

        run_async(lambda: atp.import_player(atp_id), self._imported, self._import_failed)

    def _imported(self, data):
        self.player_id = self.db.save_player(data)
        self.accept()

    def _import_failed(self, err):
        self.import_btn.setEnabled(True)
        self._fail(err)
