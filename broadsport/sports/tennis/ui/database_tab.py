"""Separador "Base de dados" do ténis/padel: jogadores, encontros, exportar e importar."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QHeaderView, QLineEdit, QMessageBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from broadsport.core.paths import exports_dir
from broadsport.ui.widgets import button, label

from ..data.database import TennisDatabase, age_from, player_display_name
from .player_dialog import PlayerDialog
from .player_picker import import_from_atp


class DatabaseTab(QWidget):
    def __init__(self, db: TennisDatabase, sport_id: str):
        super().__init__()
        self.db, self.sport_id = db, sport_id
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.db_filter = QLineEdit()
        self.db_filter.setPlaceholderText("Filtrar jogadores…")
        self.db_filter.textChanged.connect(self._fill_players)
        top.addWidget(self.db_filter, 1)
        top.addWidget(button("+ Novo jogador", self._db_new))
        top.addWidget(button("Procurar na ATP", self._db_atp))
        top.addWidget(button("Editar", self._db_edit))
        top.addWidget(button("Apagar", self._db_delete, "Danger"))
        lay.addLayout(top)
        self.players_tbl = QTableWidget(0, 8)
        self.players_tbl.setHorizontalHeaderLabels(["Nome", "País", "Ranking", "Idade", "Altura", "Mão", "Títulos",
                                                    "ID ATP"])
        self.players_tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.players_tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.players_tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.players_tbl.setAlternatingRowColors(True)
        self.players_tbl.doubleClicked.connect(self._db_edit)
        lay.addWidget(self.players_tbl, 2)

        lay.addWidget(label("Encontros guardados", "H2"))
        self.matches_tbl = QTableWidget(0, 6)
        self.matches_tbl.setHorizontalHeaderLabels(["Data", "Torneio", "Ronda", "Jogador A", "Jogador B", "Resultado"])
        self.matches_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.matches_tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.matches_tbl, 1)

        io = QHBoxLayout()
        io.addWidget(label("Exportar / importar:", "Muted"))
        io.addWidget(button("Exportar JSON", self._export_json))
        io.addWidget(button("Exportar CSV (Excel)", self._export_csv))
        io.addWidget(button("Cópia da base (.sqlite)", self._export_sqlite))
        io.addSpacing(20)
        io.addWidget(button("Importar JSON", self._import_json))
        io.addWidget(button("Importar jogadores CSV", self._import_csv))
        io.addStretch()
        lay.addLayout(io)
        self._fill_players()
        self.fill_matches()

    def _fill_players(self, *_):


        text = self.db_filter.text().strip()
        rows = self.db.search_players(text, 5000) if text else self.db.all_players()
        self.players_tbl.setRowCount(len(rows))
        for r, p in enumerate(rows):
            vals = [player_display_name(p), p.get("country_code") or "", p.get("ranking") or "",
                    age_from(p.get("birth_date")) or "", p.get("height_cm") or "", p.get("plays") or "",
                    p.get("titles") or "", p.get("atp_id") or ""]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                it.setData(Qt.ItemDataRole.UserRole, p["id"])
                self.players_tbl.setItem(r, c, it)

    def fill_matches(self):
        rows = self.db.recent_matches()
        self.matches_tbl.setRowCount(len(rows))
        for r, m in enumerate(rows):
            for c, v in enumerate([m["played_at"][:16].replace("T", " "), m.get("tournament") or "", m["round"],
                                   m.get("player_a") or "", m.get("player_b") or "", m["score_line"]]):
                self.matches_tbl.setItem(r, c, QTableWidgetItem(str(v or "")))

    def _selected_player_id(self) -> int | None:
        it = self.players_tbl.item(self.players_tbl.currentRow(), 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _db_new(self):
        if PlayerDialog(self.db, None, self).exec():
            self._fill_players()

    def _db_atp(self):
        if import_from_atp(self, self.db, query=self.db_filter.text().strip()):
            self._fill_players()

    def _db_edit(self, *_):
        pid = self._selected_player_id()
        if pid and PlayerDialog(self.db, self.db.get_player(pid), self).exec():
            self._fill_players()

    def _db_delete(self):
        pid = self._selected_player_id()
        if pid and QMessageBox.question(self, "Apagar", "Apagar este jogador da base de dados?") == \
                QMessageBox.StandardButton.Yes:
            try:
                self.db.delete_player(pid)
            except Exception as exc:
                QMessageBox.warning(self, "Apagar", f"Não foi possível apagar (tem encontros associados?)\n{exc}")
            self._fill_players()

    def _export_json(self):
        path, _ = QFileDialog.getSaveFileName(self, "Exportar base de dados",
                                              str(exports_dir() / f"{self.sport_id}-{time.strftime('%Y%m%d')}.json"),
                                              "JSON (*.json)")
        if path:
            self.db.export_json(path)
            QMessageBox.information(self, "Exportar", f"Base de dados exportada para:\n{path}")

    def _export_csv(self):
        folder = QFileDialog.getExistingDirectory(self, "Pasta para os CSV", str(exports_dir()))
        if folder:
            files = self.db.export_csv(folder)
            QMessageBox.information(self, "Exportar", "Criados:\n" + "\n".join(str(f) for f in files))

    def _export_sqlite(self):
        path, _ = QFileDialog.getSaveFileName(self, "Cópia da base de dados",
                                              str(exports_dir() / f"{self.sport_id}-{time.strftime('%Y%m%d')}.sqlite"),
                                              "SQLite (*.sqlite)")
        if path:
            self.db.backup_sqlite(path)

    def _import_json(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar base de dados", str(exports_dir()), "JSON (*.json)")
        if not path:
            return
        try:
            counts = self.db.import_json(path)
        except Exception as exc:
            QMessageBox.warning(self, "Importar", str(exc))
            return
        QMessageBox.information(self, "Importar", "\n".join(f"{k}: {v} registo(s)" for k, v in counts.items()))
        self._fill_players()
        self.fill_matches()

    def _import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar jogadores (CSV)", "", "CSV (*.csv)")
        if path:
            try:
                n = self.db.import_csv("players", path)
            except Exception as exc:
                QMessageBox.warning(self, "Importar", str(exc))
                return
            QMessageBox.information(self, "Importar", f"{n} jogador(es) importados/atualizados.")
            self._fill_players()
