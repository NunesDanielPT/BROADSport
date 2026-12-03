"""Janela "Definições" (Ctrl+,) — separadores, como no MapSim.

    Geral | Rede | Áudio | Entrada de vídeo | Saídas | Multiview | Atalhos | Atualizações | Novidades | Sobre

Tamanho fixo; só o conteúdo de cada separador faz scroll. Abre por cima do que estiver
aberto (o jogo continua no ar) e só muda alguma coisa ao carregar em "Guardar".

Os separadores de hardware são os mesmos formulários da configuração inicial
(setup_wizard.py): mudar um campo lá muda aqui também.
"""

from __future__ import annotations

import re
from datetime import date

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (QDialog, QFormLayout, QHBoxLayout, QLabel, QScrollArea, QTabWidget, QTextBrowser,
                               QVBoxLayout, QWidget)

from broadsport.core.paths import app_dir, data_dir
from broadsport.core.settings import AppSettings
from broadsport.version import APP_NAME, AUTHOR, GITHUB_REPO, __version__

from .setup_wizard import SetupWizard
from .widgets import button, label

GITHUB_USER = GITHUB_REPO.split("/")[0]


class _Forms(SetupWizard):
    """Os formulários da configuração inicial, mas cada passo vira um separador com scroll."""

    def __init__(self, settings: AppSettings):          # noqa: D107 — não chama o __init__ do assistente
        QWidget.__init__(self)
        import copy

        self.s = copy.deepcopy(settings)
        self.first_run = False
        self.ndi_list, self.decklinks, self.audio = [], [], []
        self.pages = QTabWidget()
        self.pages.setDocumentMode(True)
        self.scan_btn = button("⟳ Procurar hardware outra vez", self.scan)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.pages)
        self._build_pages()
        self.pages.removeTab(self.pages.count() - 1)   # "Resumo" só faz sentido no assistente
        self.scan()

    def _page(self, title: str, help_text: str):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label(help_text, "Muted", wrap=True))
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QScrollArea.Shape.NoFrame)
        sa.setWidget(w)
        short = {"Placas de rede": "Rede", "Placa de áudio": "Áudio",
                 "Multiview (ecrãs secundários / HDMI)": "Multiview"}.get(title, title)
        self.pages.addTab(sa, short)
        return w, lay

    def _goto(self, i: int):   # o assistente usa isto para navegar; aqui não há passos
        pass


class SettingsDialog(QDialog):
    def __init__(self, settings: AppSettings, parent=None, check_updates=None, shortcuts_text: str = "",
                 tab: str = ""):
        super().__init__(parent)
        self.setWindowTitle(f"Definições — {APP_NAME}")
        self.setModal(True)
        self.setFixedSize(1000, 720)
        self.check_updates = check_updates
        self.result_settings: AppSettings | None = None

        self.forms = _Forms(settings)
        tabs = self.forms.pages
        tabs.addTab(self._scroll(self._shortcuts(shortcuts_text)), "Atalhos")
        tabs.addTab(self._scroll(self._updates()), "Atualizações")
        tabs.addTab(self._news(), "Novidades")
        tabs.addTab(self._scroll(self._about()), "Sobre")
        for i in range(tabs.count()):
            if tabs.tabText(i) == tab:
                tabs.setCurrentIndex(i)

        lay = QVBoxLayout(self)
        lay.addWidget(self.forms, 1)
        nav = QHBoxLayout()
        nav.addWidget(self.forms.scan_btn)
        nav.addStretch()
        nav.addWidget(button("Cancelar", self.reject))
        nav.addWidget(button("Guardar", self._save, "Primary"))
        lay.addLayout(nav)

    @staticmethod
    def _scroll(w: QWidget) -> QScrollArea:
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QScrollArea.Shape.NoFrame)
        sa.setWidget(w)
        return sa

    # -- separadores próprios -----------------------------------------------------------
    def _shortcuts(self, text: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Atalhos de teclado", "H2"))
        lab = QLabel(text.replace("\n", "<br>") or "—")
        lab.setTextFormat(Qt.TextFormat.RichText)
        lab.setStyleSheet("font-family: Consolas, monospace; font-size: 13px;")
        lay.addWidget(lab)
        lay.addStretch()
        return w

    def _updates(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(label("Atualizações", "H2"))
        f = QFormLayout()
        self.forms.updates.setParent(None)                # a caixa passa do "Geral" para aqui
        f.addRow(self.forms.updates)
        f.addRow("Versão instalada", QLabel(f"<b>{__version__}</b>"))
        f.addRow("Onde vêm", _link(f"https://github.com/{GITHUB_REPO}/releases",
                                   f"github.com/{GITHUB_REPO}/releases"))
        lay.addLayout(f)
        row = QHBoxLayout()
        b = button("Procurar agora", self._check_now, "Primary")
        b.setEnabled(self.check_updates is not None)
        row.addWidget(b)
        row.addStretch()
        lay.addLayout(row)
        lay.addWidget(label("O programa também procura sozinho ao abrir e de 6 em 6 horas. Ao atualizar, "
                            "o jogo em curso fica gravado e o BROADSport volta a abrir no mesmo ponto.",
                            "Muted", wrap=True))
        lay.addStretch()
        return w

    def _check_now(self):
        if self.check_updates:
            self.check_updates(True)

    def _news(self) -> QWidget:
        view = QTextBrowser()
        view.setOpenExternalLinks(True)
        view.setMarkdown(_changelog())
        return view

    def _about(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        head = QHBoxLayout()
        icon = QLabel()
        for p in (app_dir() / "assets" / "icon.png", app_dir() / "packaging" / "icon.png"):
            if p.exists():
                icon.setPixmap(QPixmap(str(p)).scaled(84, 84, Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation))
                break
        head.addWidget(icon)
        col = QVBoxLayout()
        title = QLabel(APP_NAME.upper())
        title.setStyleSheet("font-size: 26px; letter-spacing: 6px; font-weight: 300;")
        col.addWidget(title)
        col.addWidget(label("Grafismo de broadcast desportivo · NDI e Blackmagic DeckLink", "Muted"))
        col.addWidget(QLabel(f"Versão {__version__}"))
        head.addLayout(col, 1)
        lay.addLayout(head)
        f = QFormLayout()
        f.addRow("Criador", QLabel(f"<b>{AUTHOR}</b>"))
        f.addRow("GitHub", _link(f"https://github.com/{GITHUB_USER}", f"github.com/{GITHUB_USER}"))
        f.addRow("Atualizações", _link(f"https://github.com/{GITHUB_REPO}/releases", f"github.com/{GITHUB_REPO}"))
        f.addRow("Dados do jogador", QLabel("Site oficial da ATP (atptour.com)"))
        f.addRow("Tecnologia", QLabel("Python · Qt (PySide6) · NumPy · OpenCV · ONNX Runtime · NDI® · DeckLink"))
        f.addRow("Pasta de dados", _link(QUrl.fromLocalFile(str(data_dir())).toString(), str(data_dir())))
        lay.addLayout(f)
        row = QHBoxLayout()
        row.addWidget(button("Abrir pasta de dados", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(data_dir())))))
        row.addWidget(button("Abrir registos (logs)", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(data_dir() / "logs")))))
        row.addStretch()
        lay.addLayout(row)
        lay.addWidget(label(f"© {date.today().year} {AUTHOR}. NDI® é marca registada da Vizrt; DeckLink é da "
                            "Blackmagic Design.", "Muted", wrap=True))
        lay.addStretch()
        return w

    # -- guardar -------------------------------------------------------------------------
    def _save(self):
        self.result_settings = self.forms.collect()
        self.accept()


def _link(url: str, text: str) -> QLabel:
    lab = QLabel(f'<a href="{url}" style="color:#D4FF3A">{text}</a>')
    lab.setOpenExternalLinks(True)
    lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
    return lab


def _changelog() -> str:
    """CHANGELOG.md que vem com o programa; a versão instalada fica marcada."""
    for p in (app_dir() / "CHANGELOG.md", app_dir() / "assets" / "CHANGELOG.md"):
        if p.exists():
            text = p.read_text(encoding="utf-8")
            text = re.sub(rf"^## {re.escape(__version__)}\s*$", f"## {__version__} — instalada", text, flags=re.M)
            return text.replace("# BROADSport — novidades", "", 1)
    return f"Veja as novidades em https://github.com/{GITHUB_REPO}/releases"
