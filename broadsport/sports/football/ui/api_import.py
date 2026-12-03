"""Equipas ▸ "Importar equipa…" e "Atualizar plantel" (API-Football).

A chave e a explicação estão em Definições ▸ Dados desportivos. Tudo o que vai à internet
corre numa thread, para a janela não congelar.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QVBoxLayout, QWidget)

from broadsport.ui.widgets import button, label, run_async

from ..data import apifootball as af


def sports_settings(widget: QWidget):
    """As definições atuais (as da janela principal, se já foram mudadas nas Definições)."""
    win = widget.window()
    s = getattr(win, "settings", None)
    if s is None or not hasattr(s, "sports_data"):
        from broadsport.core.settings import load_settings
        s = load_settings()
    return s.sports_data


def open_settings(widget: QWidget) -> None:
    win = widget.window()
    if hasattr(win, "show_settings"):
        win.show_settings("Dados desportivos")
    else:
        QMessageBox.information(widget, "Dados desportivos",
                                "Abra Definições ▸ Dados desportivos e cole a chave da API-Football.")


def ensure_key(widget: QWidget) -> str:
    key = sports_settings(widget).api_key
    if key:
        return key
    box = QMessageBox(widget)
    box.setWindowTitle("Falta a chave da API-Football")
    box.setText("Para importar equipas é preciso uma chave (grátis) da API-Football.\n\n"
                "Em Definições ▸ Dados desportivos explica onde se inscrever e onde colar a chave.")
    go = box.addButton("Abrir as Definições", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is go:
        open_settings(widget)
    return sports_settings(widget).api_key


class _Progress(QObject):
    text = Signal(str)


def run_import(widget: QWidget, db, api_team_id: int, on_done, status_label=None, on_fail=None) -> None:
    """Importa/atualiza numa thread e mostra o relatório no fim."""
    sd = sports_settings(widget)
    api = af.ApiFootball(sd.api_key)
    prog = _Progress()
    if status_label is not None:
        prog.text.connect(status_label.setText)
    download = af._download if sd.download_photos else (lambda _u: "")

    def work():
        return af.import_team(db, api, api_team_id, season=sd.season or None, progress=prog.text.emit,
                              download=download)

    def done(rep):
        msg = (f"Jogadores novos: {rep['added']}\nAtualizados: {rep['updated']}\n"
               f"Saíram do plantel (ficam guardados, fora do plantel): {rep['left']}\n"
               f"Pedidos gastos: {rep['requests']}")
        if rep["notes"]:
            msg += "\n\n" + "\n".join(rep["notes"])
        QMessageBox.information(widget, "Plantel importado", msg)
        on_done(rep)

    def fail(err):
        if status_label is not None:
            status_label.setText("")
        QMessageBox.warning(widget, "API-Football", str(err))
        if on_fail:
            on_fail(err)

    widget._import_progress = prog            # manter vivo até acabar
    run_async(work, done, fail)


class ImportTeamDialog(QDialog):
    """Procurar a equipa pelo nome e escolher qual importar."""

    def __init__(self, parent, db, key: str):
        super().__init__(parent)
        self.setWindowTitle("Importar equipa — API-Football")
        self.resize(620, 560)
        self.db = db
        self.api = af.ApiFootball(key)
        self.team_id = None
        lay = QVBoxLayout(self)
        lay.addWidget(label("Escreva o nome da equipa (pelo menos 3 letras), por exemplo \"Benfica\" ou "
                            "\"Sporting\". Cada pesquisa gasta 1 pedido do plano.", "Muted", wrap=True))
        row = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("Nome da equipa")
        self.q.returnPressed.connect(self._search)
        row.addWidget(self.q, 1)
        row.addWidget(button("Procurar", self._search, "Primary"))
        lay.addLayout(row)
        self.results = QListWidget()
        self.results.itemDoubleClicked.connect(lambda _i: self._import())
        lay.addWidget(self.results, 1)
        self.status = label("", "Muted", wrap=True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        row.addWidget(button("Definições da API…", lambda: open_settings(self)))
        row.addStretch()
        row.addWidget(button("Fechar", self.reject))
        self.import_btn = button("Importar equipa e plantel", self._import, "Primary")
        row.addWidget(self.import_btn)
        lay.addLayout(row)

    def _search(self):
        text = self.q.text().strip()
        self.status.setText("A procurar…")
        self.results.clear()

        def got(rows):
            self.status.setText(f"{len(rows)} resultado(s)." if rows else "Nada encontrado. Tente outro nome.")
            for t in rows:
                extra = ", ".join(x for x in (t["country"], t["city"], t["stadium"]) if x)
                it = QListWidgetItem(f"{t['name']}  ({t['code'] or '—'})   {extra}"
                                     + ("   · seleção" if t["national"] else ""))
                it.setData(Qt.ItemDataRole.UserRole, t["id"])
                self.results.addItem(it)
                if t["logo"]:
                    run_async(lambda u=t["logo"]: af._download(u),
                              lambda path, item=it: item.setIcon(QPixmap(path)) if path else None)
            if rows:
                self.results.setCurrentRow(0)
        run_async(lambda: self.api.search_teams(text), got, lambda e: self.status.setText(f"⚠ {e}"))

    def _import(self):
        it = self.results.currentItem()
        if it is None:
            return
        self.import_btn.setEnabled(False)

        def done(rep):
            self.team_id = rep["team_id"]
            self.accept()

        run_import(self, self.db, it.data(Qt.ItemDataRole.UserRole), done, self.status,
                   lambda _e: self.import_btn.setEnabled(True))
