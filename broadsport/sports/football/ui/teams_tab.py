"""Preparação ▸ Equipas: criar equipas (logótipo, cores, treinador) e os jogadores de cada uma.

À esquerda a lista de equipas; à direita a ficha da equipa e a tabela de jogadores
(editável diretamente: número, nome, posição…). Tudo grava sozinho.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QColorDialog, QFileDialog, QFormLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from broadsport.ui.widgets import button, label

from ..data.database import POSITIONS, FootballDatabase

COLS = [("number", "N.º", 50), ("first_name", "Nome", 130), ("last_name", "Apelido", 140),
        ("short_name", "Nome na camisola", 140), ("position", "Pos.", 70), ("role", "Posição detalhada", 150),
        ("country_code", "País (3 letras)", 90), ("nationality", "Nacionalidade", 110),
        ("birth_date", "Nascimento (AAAA-MM-DD)", 150), ("height_cm", "Altura (cm)", 80), ("foot", "Pé", 80),
        ("captain", "Capitão", 60), ("active", "No plantel", 70)]


class TeamsTab(QWidget):
    changed = Signal()             # equipas/jogadores mudaram (a preparação recarrega as listas)

    def __init__(self, db: FootballDatabase):
        super().__init__()
        self.db = db
        self.team_id = None
        self._loading = False
        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addWidget(label("Equipas", "H2"))
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._select)
        ll.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addWidget(button("+ Nova equipa", self._new, "Primary"))
        row.addWidget(button("Apagar", self._delete, "Danger"))
        ll.addLayout(row)
        api = QHBoxLayout()
        api.addWidget(button("Importar equipa…", self._api_import, "Primary",
                             tooltip="Equipa, plantel, fotos e treinador da API-Football "
                                     "(chave em Definições ▸ Dados desportivos)"))
        self.update_btn = button("Atualizar plantel", self._api_refresh,
                                 tooltip="Voltar a ler o plantel da API-Football: entram os novos, "
                                         "atualizam-se os que ficam, os que saíram ficam fora do plantel")
        api.addWidget(self.update_btn)
        ll.addLayout(api)
        self.api_status = label("", "Muted", wrap=True)
        ll.addWidget(self.api_status)
        ll.addWidget(button("Criar equipas de exemplo", self._examples,
                            tooltip="Duas equipas inventadas com plantel e logótipo, para experimentar"))
        left.setMinimumWidth(260)
        split.addWidget(left)

        right = QWidget()
        rl = QVBoxLayout(right)
        g = QGroupBox("Equipa")
        f = QFormLayout(g)
        self.f_name, self.f_short, self.f_city, self.f_stadium = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        self.f_short.setMaxLength(4)
        self.f_short.setPlaceholderText("3 letras no marcador (ex.: AEX)")
        self.f_coach = QLineEdit()
        for w in (self.f_name, self.f_short, self.f_city, self.f_stadium, self.f_coach):
            w.editingFinished.connect(self._save_team)
        f.addRow("Nome", self.f_name)
        f.addRow("Nome curto", self.f_short)
        f.addRow("Cidade", self.f_city)
        f.addRow("Estádio", self.f_stadium)
        f.addRow("Treinador", self.f_coach)
        crow = QHBoxLayout()
        self.c1, self.c2 = QPushButton(), QPushButton()
        for b, key in ((self.c1, "color1"), (self.c2, "color2")):
            b.setFixedSize(90, 30)
            b.clicked.connect(lambda _=False, k=key: self._pick_color(k))
            crow.addWidget(b)
        crow.addStretch()
        f.addRow("Cores (principal / secundária)", _wrap(crow))
        lrow = QHBoxLayout()
        self.logo_view = QLabel()
        self.logo_view.setFixedSize(90, 90)
        self.logo_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_view.setStyleSheet("border: 1px dashed #3A4556; border-radius: 6px;")
        lrow.addWidget(self.logo_view)
        lrow.addWidget(button("Logótipo…", lambda: self._pick_image("logo")))
        self.coach_view = QLabel()
        self.coach_view.setFixedSize(70, 90)
        self.coach_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.coach_view.setStyleSheet("border: 1px dashed #3A4556; border-radius: 6px;")
        lrow.addWidget(self.coach_view)
        lrow.addWidget(button("Foto do treinador…", lambda: self._pick_image("coach_photo")))
        lrow.addStretch()
        f.addRow("Imagens", _wrap(lrow))
        rl.addWidget(g)

        g = QGroupBox("Jogadores")
        gl = QVBoxLayout(g)
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels([c[1] for c in COLS])
        for i, c in enumerate(COLS):
            self.table.setColumnWidth(i, c[2])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.itemChanged.connect(self._cell_changed)
        gl.addWidget(self.table, 1)
        prow = QHBoxLayout()
        prow.addWidget(button("+ Jogador", self._add_player, "Primary"))
        prow.addWidget(button("Foto do jogador…", self._player_photo))
        prow.addWidget(button("Apagar jogador", self._del_player, "Danger"))
        prow.addStretch()
        prow.addWidget(label("Posição: GR, DEF, MED ou AVA. Capitão / No plantel: 1 ou 0.", "Muted"))
        gl.addLayout(prow)
        rl.addWidget(g, 1)
        split.addWidget(right)
        split.setSizes([280, 1300])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)
        self.refresh()

    # -- lista ----------------------------------------------------------------------------
    def refresh(self, select=None):
        select = select or self.team_id
        self.list.blockSignals(True)
        self.list.clear()
        for t in self.db.teams():
            it = QListWidgetItem(f"{t['short_name'] or '—':<4}  {t['name']}")
            it.setData(Qt.ItemDataRole.UserRole, t["id"])
            if t.get("logo"):
                it.setIcon(QPixmap(t["logo"]).scaled(28, 28, Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation))
            self.list.addItem(it)
        self.list.blockSignals(False)
        row = next((i for i in range(self.list.count())
                    if self.list.item(i).data(Qt.ItemDataRole.UserRole) == select), 0 if self.list.count() else -1)
        if row >= 0:
            self.list.setCurrentRow(row)
            self._select(self.list.currentItem())
        else:
            self.team_id = None
            self._load_team(None)

    def _select(self, item, _prev=None):
        if item is None:
            return
        self.team_id = item.data(Qt.ItemDataRole.UserRole)
        self._load_team(self.db.get_team(self.team_id))

    def _load_team(self, t: dict | None):
        self._loading = True
        t = t or {}
        self.f_name.setText(t.get("name", ""))
        self.f_short.setText(t.get("short_name", ""))
        self.f_city.setText(t.get("city", ""))
        self.f_stadium.setText(t.get("stadium", ""))
        self.f_coach.setText(t.get("coach", ""))
        for b, key in ((self.c1, "color1"), (self.c2, "color2")):
            col = t.get(key) or "#444444"
            b.setStyleSheet(f"background:{col}; border:1px solid #888;")
            b.setText(col)
        for view, key in ((self.logo_view, "logo"), (self.coach_view, "coach_photo")):
            pix = QPixmap(t.get(key) or "")
            view.setPixmap(pix.scaled(view.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                      Qt.TransformationMode.SmoothTransformation) if not pix.isNull() else QPixmap())
            view.setText("" if not pix.isNull() else "—")
        self._fill_players()
        for w in (self.f_name, self.f_short, self.f_city, self.f_stadium, self.f_coach, self.table):
            w.setEnabled(bool(t))
        self.update_btn.setEnabled(bool(t.get("api_id")))
        self._loading = False

    def _fill_players(self):
        self.table.blockSignals(True)
        rows = self.db.players(self.team_id) if self.team_id else []
        self.table.setRowCount(len(rows))
        for r, p in enumerate(rows):
            for c, (key, _t, _w) in enumerate(COLS):
                v = p.get(key)
                it = QTableWidgetItem("" if v is None else str(v))
                it.setData(Qt.ItemDataRole.UserRole, p["id"])
                if p.get("photo_path") and key == "last_name":
                    it.setToolTip(p["photo_path"])
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)

    # -- equipa -------------------------------------------------------------------------------
    def _new(self):
        n = 1
        names = {t["name"] for t in self.db.teams()}
        while f"Equipa nova {n}" in names:
            n += 1
        tid = self.db.save_team({"name": f"Equipa nova {n}", "short_name": f"EQ{n}"[:3]})
        self.refresh(tid)
        self.f_name.setFocus()
        self.f_name.selectAll()
        self.changed.emit()

    def _delete(self):
        if not self.team_id:
            return
        if QMessageBox.question(self, "Apagar equipa", "Apagar a equipa e todos os jogadores dela?") \
                != QMessageBox.StandardButton.Yes:
            return
        self.db.delete_team(self.team_id)
        self.team_id = None
        self.refresh()
        self.changed.emit()

    # -- API-Football -------------------------------------------------------------------------
    def _api_import(self):
        from .api_import import ImportTeamDialog, ensure_key

        key = ensure_key(self)
        if not key:
            return
        dlg = ImportTeamDialog(self, self.db, key)
        if dlg.exec() and dlg.team_id:
            self.refresh(dlg.team_id)
            self.changed.emit()

    def _api_refresh(self):
        from .api_import import ensure_key, run_import

        t = self.db.get_team(self.team_id) if self.team_id else None
        if not t or not t.get("api_id") or not ensure_key(self):
            return
        self.update_btn.setEnabled(False)

        def done(_rep):
            self.api_status.setText("")
            self.refresh(self.team_id)
            self.changed.emit()

        run_import(self, self.db, t["api_id"], done, self.api_status,
                   lambda _e: self.update_btn.setEnabled(True))

    def _examples(self):
        from ..data.samples import create_examples

        ids = create_examples(self.db)
        self.refresh(ids[0] if ids else None)
        self.changed.emit()

    def _save_team(self):
        if self._loading or not self.team_id:
            return
        name = self.f_name.text().strip()
        if not name:
            return
        try:
            self.db.save_team({"id": self.team_id, "name": name, "short_name": self.f_short.text().strip().upper(),
                               "city": self.f_city.text().strip(), "stadium": self.f_stadium.text().strip(),
                               "coach": self.f_coach.text().strip()})
        except Exception as exc:     # nome repetido
            QMessageBox.warning(self, "Equipa", f"Não foi possível gravar: {exc}")
            return
        it = self.list.currentItem()
        if it:
            it.setText(f"{self.f_short.text().strip().upper() or '—':<4}  {name}")
        self.changed.emit()

    def _pick_color(self, key: str):
        if not self.team_id:
            return
        cur = (self.db.get_team(self.team_id) or {}).get(key) or "#FFFFFF"
        col = QColorDialog.getColor(QColor(cur), self, "Cor da equipa")
        if col.isValid():
            self.db.save_team({"id": self.team_id, key: col.name().upper()})
            self._load_team(self.db.get_team(self.team_id))
            self.changed.emit()

    def _pick_image(self, key: str):
        if not self.team_id:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Imagem", "", "Imagens (*.png *.jpg *.jpeg *.svg *.webp)")
        if not path:
            return
        t = self.db.get_team(self.team_id)
        kind = "logos" if key == "logo" else "fotos"
        stored = self.db.store_image(path, kind, f"{t['name']}-{key}")
        self.db.save_team({"id": self.team_id, key: stored})
        self._load_team(self.db.get_team(self.team_id))
        self.refresh(self.team_id)
        self.changed.emit()

    # -- jogadores ------------------------------------------------------------------------------
    def _add_player(self):
        if not self.team_id:
            return
        used = {p["number"] for p in self.db.players(self.team_id)}
        n = next(i for i in range(1, 100) if i not in used)
        self.db.save_player({"team_id": self.team_id, "number": n, "position": "MED", "active": 1})
        self._fill_players()
        self.changed.emit()

    def _del_player(self):
        r = self.table.currentRow()
        if r < 0:
            return
        pid = self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
        self.db.delete_player(pid)
        self._fill_players()
        self.changed.emit()

    def _player_photo(self):
        r = self.table.currentRow()
        if r < 0:
            return
        pid = self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
        path, _ = QFileDialog.getOpenFileName(self, "Foto do jogador", "", "Imagens (*.png *.jpg *.jpeg *.webp)")
        if path:
            p = self.db.get_player(pid)
            stored = self.db.store_image(path, "fotos", f"{p.get('team_id')}-{p.get('number')}-{p.get('last_name')}")
            self.db.save_player({"id": pid, "photo_path": stored})
            self.changed.emit()

    def _cell_changed(self, item: QTableWidgetItem):
        pid = item.data(Qt.ItemDataRole.UserRole)
        key = COLS[item.column()][0]
        val = item.text().strip()
        if key in ("number", "height_cm"):
            val = int(val) if val.isdigit() else None
        elif key in ("captain", "active"):
            val = 1 if val.lower() in ("1", "s", "sim", "x", "true") else 0
        elif key == "position":
            val = val.upper()[:3]
            if val not in {p[0] for p in POSITIONS}:
                val = "MED"
        elif key == "country_code":
            val = val.upper()[:3]
        self.db.save_player({"id": pid, key: val})
        if key == "last_name" and not (self.db.get_player(pid) or {}).get("short_name"):
            self.db.save_player({"id": pid, "short_name": val})
            self._fill_players()
        self.changed.emit()


def _wrap(layout) -> QWidget:
    w = QWidget()
    layout.setContentsMargins(0, 0, 0, 0)
    w.setLayout(layout)
    return w

