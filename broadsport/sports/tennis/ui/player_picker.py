"""Escolher um jogador: campo de nome com sugestões da base de dados, importação da ATP e ficha."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCompleter, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget

from broadsport.ui.widgets import button, label

from ..data.database import TennisDatabase, player_display_name
from .atp_search_dialog import AtpSearchDialog
from .player_dialog import PlayerDialog


def import_from_atp(parent, db: TennisDatabase, atp_id: str | None = None, query: str = "") -> int | None:
    """Importa da ATP (browser interno) e grava na base de dados. Devolve o id local do jogador."""
    from .atp_browser import import_with_browser, webengine_available

    if not webengine_available():   # sem browser interno: janela antiga de pesquisa
        dlg = AtpSearchDialog(db, query, parent)
        return dlg.player_id if dlg.exec() else None
    data = import_with_browser(parent, atp_id, query)
    if not data:
        return None
    data.pop("_missing", None)
    if not data.get("short_name") and data.get("last_name"):
        data["short_name"] = f"{(data.get('first_name') or '')[:1]}. {data['last_name']}".upper().strip(". ")
    return db.save_player(data)


class PlayerPicker(QWidget):
    """Campo de nome com sugestões da base de dados + botões ATP e editar."""

    def __init__(self, db: TennisDatabase, title: str, on_change):
        super().__init__()
        self.db, self.on_change = db, on_change
        self.player: dict = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(f"{title}: escreva o nome ou cole o link da ATP e carregue Enter")
        self.completer = QCompleter([])
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer.activated.connect(self._picked)
        self.edit.setCompleter(self.completer)
        self.edit.textEdited.connect(self._suggest)
        self.edit.returnPressed.connect(self._enter)
        row.addWidget(self.edit, 1)
        row.addWidget(button("ATP", self._atp, tooltip="Procurar no site oficial da ATP"))
        row.addWidget(button("✎", self._edit, tooltip="Ver/editar ficha (cria nova se não existir)"))
        lay.addLayout(row)
        self.info = label("", "Muted")
        lay.addWidget(self.info)
        self._map: dict[str, dict] = {}

    def _suggest(self, text: str):
        if len(text) < 2:
            return
        rows = self.db.search_players(text)
        self._map = {f"{player_display_name(r)} ({r.get('country_code') or '—'})": r for r in rows}
        self.completer.model().setStringList(list(self._map))  # type: ignore[attr-defined]

    def _picked(self, text: str):
        if text in self._map:
            self.set_player(self._map[text])

    def _enter(self):
        text = self.edit.text().strip()
        from ..data import atp
        if atp.looks_like_atp_link(text):
            pid = import_from_atp(self, self.db, atp_id=atp.id_from_url(text))
            if pid:
                self.set_player(self.db.get_player(pid))
            return
        rows = self.db.search_players(text, 2)
        if len(rows) == 1:
            self.set_player(rows[0])
        elif not rows:
            self._atp()

    def _atp(self):
        pid = import_from_atp(self, self.db, query=self.edit.text().strip())
        if pid:
            self.set_player(self.db.get_player(pid))

    def _edit(self):
        base = self.player or {"last_name": self.edit.text().strip()}
        dlg = PlayerDialog(self.db, base, self)
        if dlg.exec() and dlg.player_id:
            self.set_player(self.db.get_player(dlg.player_id))

    def set_player(self, p: dict | None):
        self.player = dict(p or {})
        self.edit.setText(player_display_name(self.player))
        bits = [self.player.get("country_code") or "", f"#{self.player['ranking']}" if self.player.get("ranking") else "",
                self.player.get("plays") or ""]
        self.info.setText("  ·  ".join(b for b in bits if b))
        self.on_change()
