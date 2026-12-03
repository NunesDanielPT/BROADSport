"""Janelas do ténis: pesquisa ATP, ficha do jogador, calibração do campo."""

from __future__ import annotations

import json

import numpy as np
from PySide6.QtCore import QPointF, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QGridLayout, QHBoxLayout,
                               QHeaderView, QScrollArea,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
                               QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from broadsport.tracking.court import Calibration
from broadsport.ui.widgets import bgra_to_qimage, button, label, run_async

from .. import atp
from ..database import PLAYER_FIELDS, TennisDatabase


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


# ---------------------------------------------------------------------------
# Ficha do jogador
# ---------------------------------------------------------------------------

class PlayerDialog(QDialog):
    """Ficha do jogador. Cabe em qualquer ecrã: o formulário faz scroll e os botões ficam sempre visíveis."""

    def __init__(self, db: TennisDatabase, player: dict | None = None, parent=None):
        super().__init__(parent)
        self.db = db
        self.player = dict(player or {})
        self.player_id: int | None = self.player.get("id")
        self.setWindowTitle("Jogador")
        self.setSizeGripEnabled(True)
        outer = QVBoxLayout(self)

        # importar da ATP a partir de um link (qualquer página do jogador serve)
        atp_row = QHBoxLayout()
        self.atp_link = QLineEdit()
        self.atp_link.setPlaceholderText("Link do jogador na ATP (ex.: …/players/carlos-alcaraz/a0e2/overview) — "
                                         "ou deixe vazio e carregue em 'Ler da ATP' para procurar")
        self.atp_link.returnPressed.connect(self._from_atp)
        atp_row.addWidget(self.atp_link, 1)
        self.atp_btn = button("Ler da ATP", self._from_atp, "Primary")
        atp_row.addWidget(self.atp_btn)
        outer.addLayout(atp_row)
        self.atp_msg = label("", "Muted", wrap=True)
        outer.addWidget(self.atp_msg)
        # plano B quando a ATP recusa o programa: o operador abre no browser dele e copia
        self.manual_row = QWidget()
        mr = QHBoxLayout(self.manual_row)
        mr.setContentsMargins(0, 0, 0, 0)
        mr.addWidget(button("1. Abrir dados no browser", self._open_data_page))
        mr.addWidget(label("→ Ctrl+A, Ctrl+C →", "Muted"))
        mr.addWidget(button("2. Colar dados copiados", self._paste_data, "Primary"))
        mr.addWidget(button("Abrir foto no browser", self._open_photo_page,
                            tooltip="Guarde a imagem e escolha-a no campo Fotografia"))
        mr.addStretch()
        self.manual_row.setVisible(False)
        outer.addWidget(self.manual_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("Page")
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        lay = QVBoxLayout(body)
        top = QHBoxLayout()
        self.photo = QLabel()
        self.photo.setFixedSize(110, 140)
        self.photo.setStyleSheet("background:#0E1218; border:1px solid #2A3342;")
        self.photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(self.photo)
        top.addWidget(label("Os campos vazios não aparecem no grafismo.\nAs 'skills' são livres: estilo de jogo, "
                            "superfície preferida, pancada mais forte…", "Muted", wrap=True), 1)
        lay.addLayout(top)

        # formulário em duas colunas para não ficar enorme
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        self.fields: dict[str, QWidget] = {}
        row = col = 0
        for colname, text, kind in PLAYER_FIELDS:
            val = self.player.get(colname)
            if kind == "int":
                w = QSpinBox()
                w.setRange(0, 1_000_000)
                w.setSpecialValueText("—")
                w.setValue(int(val or 0))
            elif kind == "multiline":
                w = QPlainTextEdit(val or "")
                w.setFixedHeight(60)
            elif kind == "file":
                w = QWidget()
                hl = QHBoxLayout(w)
                hl.setContentsMargins(0, 0, 0, 0)
                edit = QLineEdit(val or "")
                hl.addWidget(edit)
                hl.addWidget(button("…", lambda _=False, e=edit: self._pick_photo(e)))
                w.edit = edit  # type: ignore[attr-defined]
                edit.textChanged.connect(self._show_photo)
            else:
                w = QLineEdit(str(val or ""))
            self.fields[colname] = w
            wide = kind in ("multiline", "file")
            if wide and col == 1:
                row, col = row + 1, 0
            grid.addWidget(label(text), row, col * 2)
            grid.addWidget(w, row, col * 2 + 1, 1, 3 if wide else 1)
            if wide:
                row, col = row + 1, 0
            else:
                col += 1
                if col == 2:
                    row, col = row + 1, 0
        lay.addLayout(grid)
        lay.addWidget(label("Skills", "H2"))
        self.skills = QTableWidget(0, 2)
        self.skills.setHorizontalHeaderLabels(["Característica", "Valor"])
        self.skills.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.skills.setMinimumHeight(120)
        try:
            sk = json.loads(self.player.get("skills") or "{}")
        except ValueError:
            sk = {}
        for k, v in sk.items():
            self._add_skill(k, str(v))
        lay.addWidget(self.skills)
        sr = QHBoxLayout()
        sr.addWidget(button("+ skill", lambda: self._add_skill("", "")))
        sr.addWidget(button("− skill", lambda: self.skills.removeRow(self.skills.currentRow())))
        sr.addStretch()
        lay.addLayout(sr)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        outer.addWidget(bb)
        self._show_photo()
        if self.player.get("atp_id"):
            self.atp_link.setText(f"https://www.atptour.com/en/players/-/{self.player['atp_id']}/overview")
        # tamanho: no máximo 90 % do ecrã
        screen = (parent.screen() if parent is not None else self.screen()).availableGeometry()
        self.resize(min(900, int(screen.width() * 0.9)), min(780, int(screen.height() * 0.9)))

    def _from_atp(self):
        text = self.atp_link.text().strip()
        pid = atp.id_from_url(text) or (text.lower() if len(text) == 4 and text.isalnum() else None)
        if text and not pid:
            self.atp_msg.setText("Link inválido: deve ter /players/<nome>/<id>/ (ex.: …/carlos-alcaraz/a0e2/overview).")
            return
        from .atp_browser import import_with_browser, webengine_available

        if webengine_available():
            # browser verdadeiro dentro do programa: é assim que a ATP entrega os dados
            data = import_with_browser(self, pid, query="" if pid else self.fields["last_name"].text().strip())
            if data:
                self._atp_done(data)
            return
        self.atp_btn.setEnabled(False)
        self.atp_msg.setText(f"A ler a ficha e a foto de {pid} na ATP…")
        run_async(lambda: atp.import_player(pid), self._atp_done, self._atp_failed)

    def _atp_done(self, data: dict):
        self.atp_btn.setEnabled(True)
        for colname, _, kind in PLAYER_FIELDS:
            if colname not in data or data[colname] in (None, ""):
                continue
            w = self.fields[colname]
            if kind == "int":
                try:
                    w.setValue(int(data[colname]))
                except (TypeError, ValueError):
                    pass
            elif kind == "file":
                w.edit.setText(str(data[colname]))
            elif kind == "multiline":
                w.setPlainText(str(data[colname]))
            else:
                w.setText(str(data[colname]))
        if not self.fields["short_name"].text() and data.get("last_name"):
            first = (data.get("first_name") or "")[:1]
            self.fields["short_name"].setText(f"{first}. {data['last_name']}".upper().strip(". "))
        missing = data.get("_missing") or ([] if data.get("photo_path") else ["fotografia"])
        if data.get("atp_id") and not self.atp_link.text().strip():
            self.atp_link.setText(f"https://www.atptour.com/en/players/-/{data['atp_id']}/overview")
        self.atp_msg.setText("✔ Dados lidos da ATP. Confirme e carregue em Guardar."
                             + (f" (Não veio: {', '.join(missing)}.)" if missing else ""))

    def _atp_failed(self, err: str):
        import logging
        logging.getLogger(__name__).warning("Importar da ATP falhou: %s", err)
        self.atp_btn.setEnabled(True)
        self.manual_row.setVisible(True)
        self.atp_msg.setText(f"⚠ A ATP não respondeu ao programa ({err}).\nPlano B: abra os dados no seu browser, "
                             f"selecione tudo (Ctrl+A), copie (Ctrl+C) e carregue em 'Colar dados copiados'.")

    def _current_id(self) -> str | None:
        text = self.atp_link.text().strip()
        return atp.id_from_url(text) or (text.lower() if len(text) == 4 and text.isalnum() else None) \
            or (self.fields["atp_id"].text().strip() or None)

    def _open_data_page(self):
        pid = self._current_id()
        if pid:
            QDesktopServices.openUrl(QUrl(atp.profile_url(pid)))

    def _open_photo_page(self):
        pid = self._current_id()
        if pid:
            QDesktopServices.openUrl(QUrl(atp.headshot_url(pid)))

    def _paste_data(self):
        from PySide6.QtWidgets import QApplication

        try:
            data = atp.parse_profile_text(QApplication.clipboard().text(), self._current_id() or "")
        except Exception as exc:
            self.atp_msg.setText(f"⚠ {exc}")
            return
        pid = data.get("atp_id")

        def with_photo():
            if pid:
                photo = atp.download_headshot(pid)
                if photo:
                    data["photo_path"] = photo
            return data

        self.atp_msg.setText("Dados colados. A tentar a foto…")
        run_async(with_photo, self._atp_done, lambda e: self._atp_done(data))

    def _add_skill(self, k: str, v: str):
        r = self.skills.rowCount()
        self.skills.insertRow(r)
        self.skills.setItem(r, 0, QTableWidgetItem(k))
        self.skills.setItem(r, 1, QTableWidgetItem(v))

    def _pick_photo(self, edit: QLineEdit):
        path, _ = QFileDialog.getOpenFileName(self, "Fotografia", "", "Imagens (*.png *.jpg *.jpeg *.webp)")
        if path:
            edit.setText(path)

    def _show_photo(self, *_):
        w = self.fields.get("photo_path")
        path = w.edit.text() if w is not None else ""
        pix = QPixmap(path) if path else QPixmap()
        if pix.isNull():
            self.photo.setText("sem foto")
        else:
            self.photo.setPixmap(pix.scaled(self.photo.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))

    def save(self):
        data = {}
        for col, _, kind in PLAYER_FIELDS:
            w = self.fields[col]
            if kind == "int":
                data[col] = w.value() or None
            elif kind == "multiline":
                data[col] = w.toPlainText()
            elif kind == "file":
                data[col] = w.edit.text()
            else:
                data[col] = w.text().strip()
        if not data["first_name"] and not data["last_name"]:
            QMessageBox.warning(self, "Jogador", "Escreva pelo menos o nome ou o apelido.")
            return
        data["country_code"] = (data.get("country_code") or "").upper()[:3]
        skills = {}
        for r in range(self.skills.rowCount()):
            k = (self.skills.item(r, 0).text() if self.skills.item(r, 0) else "").strip()
            v = self.skills.item(r, 1).text() if self.skills.item(r, 1) else ""
            if k:
                skills[k] = v
        data["skills"] = skills
        if self.player_id:
            data["id"] = self.player_id
        self.player_id = self.db.save_player(data)
        self.accept()


# ---------------------------------------------------------------------------
# Calibração do campo
# ---------------------------------------------------------------------------

class ClickImage(QLabel):
    def __init__(self, img: np.ndarray):
        super().__init__()
        self.base = QPixmap.fromImage(bgra_to_qimage(img))
        self.points: list[tuple[float, float]] = []
        self.setMinimumSize(960, 540)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.on_change = None

    def resizeEvent(self, e):
        self.redraw()
        super().resizeEvent(e)

    def redraw(self):
        pix = self.base.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(Qt.GlobalColor.yellow, 3))
        pts = [QPointF(x * pix.width(), y * pix.height()) for x, y in self.points]
        for i, pt in enumerate(pts):
            p.drawEllipse(pt, 7, 7)
            p.drawText(pt + QPointF(10, -10), str(i + 1))
            if i:
                p.drawLine(pts[i - 1], pt)
        if len(pts) == 4:
            p.drawLine(pts[3], pts[0])
        p.end()
        self._geom = ((self.width() - pix.width()) / 2, (self.height() - pix.height()) / 2, pix.width(), pix.height())
        self.setPixmap(pix)

    def mousePressEvent(self, ev):
        x0, y0, w, h = self._geom
        x, y = (ev.position().x() - x0) / w, (ev.position().y() - y0) / h
        if 0 <= x <= 1 and 0 <= y <= 1 and len(self.points) < 4:
            self.points.append((x, y))
            self.redraw()
            if self.on_change:
                self.on_change()


class CalibrationDialog(QDialog):
    ORDER = ["canto PERTO-ESQUERDA (linha de fundo mais perto da câmara, lado esquerdo)",
             "canto PERTO-DIREITA", "canto LONGE-DIREITA (linha de fundo do lado de lá)", "canto LONGE-ESQUERDA"]

    def __init__(self, engine, sport: str = "tennis", parent=None):
        super().__init__(parent)
        self.sport = sport
        self.setWindowTitle("Calibrar campo")
        lay = QVBoxLayout(self)
        frame = engine.latest_input()
        img = frame.bgra if frame is not None else engine.program_frame()
        lay.addWidget(label("Clique nos 4 cantos EXTERIORES do campo (linhas de pares), pela ordem indicada. "
                            "Use a câmara principal, a mesma que vai ser analisada.", wrap=True))
        self.hint = label("", "Status")
        lay.addWidget(self.hint)
        self.img = ClickImage(img)
        self.img.on_change = self._update
        old = Calibration.load(sport)
        if old.valid:
            self.img.points = [tuple(p) for p in old.image_points]
        lay.addWidget(self.img, 1)
        row = QHBoxLayout()
        row.addWidget(button("Recomeçar", self._reset))
        row.addStretch()
        row.addWidget(button("Cancelar", self.reject))
        self.save_btn = button("Guardar calibração", self._save, "Primary")
        row.addWidget(self.save_btn)
        lay.addLayout(row)
        self.resize(1280, 860)
        self._update()

    def _reset(self):
        self.img.points = []
        self.img.redraw()
        self._update()

    def _update(self):
        n = len(self.img.points)
        self.hint.setText(f"Clique no {self.ORDER[n]}" if n < 4 else "Pronto. Confirme que o contorno bate certo com o campo.")
        self.save_btn.setEnabled(n == 4)

    def _save(self):
        cal = Calibration(self.sport, [list(p) for p in self.img.points])
        cal.save()
        self.calibration = cal
        self.accept()
