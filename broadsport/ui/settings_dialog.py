"""Janela "Definições" (Ctrl+,) — menu lateral com as secções, como no MapSim.

    Geral | Rede | Áudio | Entrada de vídeo | Saídas | Multiview | Desempenho | Dados desportivos | Atalhos | Atualizações |
    Novidades | Sobre

Pode ser redimensionada; cada página faz scroll sozinha. Abre por cima do que estiver
aberto (o jogo continua no ar) e só muda alguma coisa ao carregar em "Guardar".

Os separadores de hardware são os mesmos formulários da configuração inicial
(setup_wizard.py): mudar um campo lá muda aqui também.
"""

from __future__ import annotations

import re
from datetime import date

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (QDialog, QFormLayout, QHBoxLayout, QLabel, QScrollArea, QTextBrowser,
                               QVBoxLayout, QWidget)

from broadsport.core.paths import app_dir, data_dir
from broadsport.core.settings import AppSettings
from broadsport.version import APP_NAME, AUTHOR, GITHUB_REPO, __version__

from .setup_wizard import SetupWizard
from .widgets import button, label

GITHUB_USER = GITHUB_REPO.split("/")[0]


class NavPages(QWidget):
    """Menu lateral + páginas (mais limpo do que separadores: cabe tudo e não há setas).

    Tem a mesma "cara" que um QTabWidget (addTab, tabText, count...) para o resto do código.
    """

    def __init__(self):
        super().__init__()
        from PySide6.QtWidgets import QListWidget, QStackedWidget

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.nav = QListWidget()
        self.nav.setObjectName("SettingsNav")
        self.nav.setFixedWidth(210)
        self.stack = QStackedWidget()
        self.stack.setObjectName("SettingsBody")
        lay.addWidget(self.nav)
        lay.addWidget(self.stack, 1)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)

    def addTab(self, w: QWidget, title: str) -> int:
        self.nav.addItem(title)
        i = self.stack.addWidget(w)
        if self.nav.currentRow() < 0:
            self.nav.setCurrentRow(0)
        return i

    def removeTab(self, i: int) -> None:
        w = self.stack.widget(i)
        self.stack.removeWidget(w)
        self.nav.takeItem(i)

    def count(self) -> int:
        return self.stack.count()

    def tabText(self, i: int) -> str:
        return self.nav.item(i).text()

    def currentIndex(self) -> int:
        return self.nav.currentRow()

    def setCurrentIndex(self, i: int) -> None:
        self.nav.setCurrentRow(i)

    def widget(self, i: int) -> QWidget:
        return self.stack.widget(i)


class _Forms(SetupWizard):
    """Os formulários da configuração inicial, mas cada passo vira um separador com scroll."""

    def __init__(self, settings: AppSettings):          # noqa: D107 — não chama o __init__ do assistente
        QWidget.__init__(self)
        import copy

        self.s = copy.deepcopy(settings)
        self.first_run = False
        self.ndi_list, self.decklinks, self.audio = [], [], []
        self.pages = NavPages()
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
        lay.setContentsMargins(28, 22, 28, 22)
        lay.setSpacing(10)
        lay.addWidget(label(title, "H1"))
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
        self.setObjectName("SettingsDialog")
        self.setMinimumSize(900, 600)
        self.resize(1180, 780)
        self.setSizeGripEnabled(True)
        self.check_updates = check_updates
        self.result_settings: AppSettings | None = None

        self.forms = _Forms(settings)
        tabs = self.forms.pages
        tabs.addTab(self._scroll(self._performance(settings)), "Desempenho")
        tabs.addTab(self._scroll(self._sports_data(settings)), "Dados desportivos")
        tabs.addTab(self._scroll(self._shortcuts(shortcuts_text)), "Atalhos")
        tabs.addTab(self._scroll(self._updates()), "Atualizações")
        tabs.addTab(self._news(), "Novidades")
        tabs.addTab(self._scroll(self._about()), "Sobre")
        for i in range(tabs.count()):
            if tabs.tabText(i) == tab:
                tabs.setCurrentIndex(i)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 12)
        lay.addWidget(self.forms, 1)
        nav = QHBoxLayout()
        nav.setContentsMargins(16, 0, 16, 0)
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
    def _performance(self, settings: AppSettings) -> QWidget:
        from PySide6.QtWidgets import QCheckBox, QComboBox

        from broadsport.core import performance as perf

        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(28, 22, 28, 22)
        lay.addWidget(label("Desempenho", "H1"))
        f = QFormLayout()
        self.prio = QComboBox()
        for t, d in (("Alta (recomendado em emissão)", "high"), ("Acima do normal", "above_normal"),
                     ("Normal", "normal")):
            self.prio.addItem(t, d)
        self.prio.setCurrentIndex(max(0, self.prio.findData(settings.performance.priority)))
        f.addRow("Prioridade do programa", self.prio)
        self.gpu_pref = QComboBox()
        for t, d in (("Alto desempenho — placa dedicada (NVIDIA / AMD)", "high_performance"),
                     ("Deixar o Windows decidir", "auto"), ("Poupança de energia — placa integrada", "power_saving")):
            self.gpu_pref.addItem(t, d)
        self.gpu_pref.setCurrentIndex(max(0, self.gpu_pref.findData(settings.performance.gpu_preference)))
        f.addRow("Placa gráfica do programa", self.gpu_pref)
        lay.addLayout(f)
        lay.addWidget(label("A placa gráfica fica gravada no Windows (Definições ▸ Ecrã ▸ Gráficos) e vale a partir "
                            "do próximo arranque.", "Muted", wrap=True))

        lay.addSpacing(14)
        lay.addWidget(label("Tracking dos jogadores (IA)", "H2"))
        f = QFormLayout()
        self.track_gpu = QCheckBox("Usar a placa gráfica (DirectML / CUDA). Desligado = só CPU (lento).")
        self.track_gpu.setChecked(settings.tracking.use_gpu)
        f.addRow(self.track_gpu)
        self.track_dev = QComboBox()
        self.track_dev.addItem(f"GPU {settings.tracking.gpu_device}", settings.tracking.gpu_device)
        f.addRow("Placa para o tracking", self.track_dev)
        self.track_every = QComboBox()
        for t, d in (("Todas as imagens", 1), ("1 em cada 2 (recomendado)", 2), ("1 em cada 3", 3), ("1 em cada 5", 5)):
            self.track_every.addItem(t, d)
        self.track_every.setCurrentIndex(max(0, self.track_every.findData(settings.tracking.every_n_frames)))
        f.addRow("Analisar", self.track_every)
        lay.addLayout(f)
        row = QHBoxLayout()
        row.addWidget(button("Testar o detetor", self._test_detector, "Primary"))
        self.det_result = label(f"Motores disponíveis: {', '.join(perf.onnx_engines())}", "Muted", wrap=True)
        row.addWidget(self.det_result, 1)
        lay.addLayout(row)
        lay.addStretch()

        from .widgets import run_async

        def got(names):
            cur = settings.tracking.gpu_device
            self.track_dev.clear()
            for i, n in enumerate(names or ["(placa predefinida)"]):
                self.track_dev.addItem(f"GPU {i}: {n}", i)
            self.track_dev.setCurrentIndex(max(0, self.track_dev.findData(cur)))
        run_async(perf.list_gpus, got, lambda _e: None)
        return w

    def _sports_data(self, settings: AppSettings) -> QWidget:
        from PySide6.QtWidgets import QCheckBox, QLineEdit, QSpinBox

        from broadsport.sports.football.data import apifootball as af

        sd = settings.sports_data
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(28, 22, 28, 22)
        lay.addWidget(label("Dados desportivos", "H1"))
        lay.addWidget(label(
            "Para não ter de escrever as equipas à mão, o BROADSport pode importar automaticamente a equipa, "
            "o plantel (número, nome, posição, nacionalidade, data de nascimento, altura), as fotos dos "
            "jogadores, o treinador e o logótipo. Depois basta \"Atualizar plantel\" quando houver mudanças.",
            "Muted", wrap=True))

        lay.addSpacing(10)
        lay.addWidget(label("De onde vêm os dados", "H2"))
        lay.addWidget(label(
            "<b>API-Football</b> (da API-SPORTS, api-sports.io) — um serviço feito para programas como este, com "
            "mais de 1100 competições (Liga Portugal, Liga 2, Taça, UEFA Champions/Europa/Conference, ligas "
            "europeias, seleções…).", "", wrap=True))
        lay.addWidget(_link(af.DOCS_URL, "Documentação da API-Football ↗"))

        lay.addSpacing(10)
        lay.addWidget(label("É preciso inscrição (grátis)", "H2"))
        lay.addWidget(label(
            "1. Crie uma conta em <b>dashboard.api-football.com</b> — o plano <b>Free</b> não pede cartão.<br>"
            "2. No painel, copie a <b>API Key</b> (em \"Account ▸ My Access\").<br>"
            "3. Cole a chave abaixo, carregue em <b>Testar ligação</b> e depois em <b>Guardar</b>.<br>"
            "4. Futebol ▸ Preparação ▸ Equipas ▸ <b>Importar equipa…</b>", "", wrap=True))
        row = QHBoxLayout()
        row.addWidget(_link(af.SIGNUP_URL, "Criar conta grátis ↗"))
        row.addSpacing(18)
        row.addWidget(_link(af.DASHBOARD_URL, "Abrir o painel (ver a chave e os pedidos) ↗"))
        row.addStretch()
        lay.addLayout(row)

        lay.addSpacing(10)
        f = QFormLayout()
        keyrow = QHBoxLayout()
        self.api_key = QLineEdit(sd.api_key)
        self.api_key.setPlaceholderText("cole aqui a API Key (32 caracteres)")
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        keyrow.addWidget(self.api_key, 1)
        show = QCheckBox("Mostrar")
        show.toggled.connect(lambda on: self.api_key.setEchoMode(
            QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        keyrow.addWidget(show)
        f.addRow("Chave da API (API Key)", keyrow)
        self.api_season = QSpinBox()
        self.api_season.setRange(0, 2100)
        self.api_season.setSpecialValueText(f"Automática ({af.current_season()}/{af.current_season() + 1 - 2000})")
        self.api_season.setValue(sd.season or 0)
        f.addRow("Época", self.api_season)
        self.api_photos = QCheckBox("Descarregar as fotos dos jogadores e os logótipos")
        self.api_photos.setChecked(sd.download_photos)
        f.addRow(self.api_photos)
        lay.addLayout(f)
        row = QHBoxLayout()
        row.addWidget(button("Testar ligação", self._test_api, "Primary"))
        self.api_result = label("O teste não gasta pedidos do plano.", "Muted", wrap=True)
        row.addWidget(self.api_result, 1)
        lay.addLayout(row)

        lay.addSpacing(10)
        lay.addWidget(label("Limites e cuidados", "H2"))
        lay.addWidget(label(
            "• Plano grátis: <b>100 pedidos por dia</b> (renova à meia-noite UTC). Importar ou atualizar uma "
            "equipa gasta cerca de 5 pedidos — dá para ~20 equipas por dia. As fotos e logótipos não contam.<br>"
            "• No plano grátis algumas épocas recentes podem não ter as fichas completas; nesse caso entram o "
            "número, posição, idade e foto, e o resto pode ser preenchido à mão.<br>"
            "• Importe as equipas na véspera, com internet — no dia do jogo tudo fica guardado neste PC e não é "
            "preciso ligação.<br>"
            "• A chave é pessoal: fica só neste computador (no ficheiro de definições) e só é enviada à "
            "API-Football. Não a partilhe.<br>"
            "• Os nomes, fotos e logótipos pertencem aos clubes e fornecedores; confirme que tem direito a usá-los "
            "na emissão. O que mudar à mão (nome na camisola, cores) não é apagado ao atualizar.<br>"
            "• Porque não o Transfermarkt ou outros sites: os termos desses sites proíbem a recolha automática.",
            "", wrap=True))
        lay.addStretch()
        return w

    def _test_api(self):
        from broadsport.sports.football.data.apifootball import ApiFootball

        from .widgets import run_async

        key = self.api_key.text().strip()
        if not key:
            self.api_result.setText("⚠ Cole primeiro a chave.")
            return
        self.api_result.setText("A testar…")

        def ok(st):
            plan = st["plan"] or "?"
            who = f" — {st['name']}" if st["name"] else ""
            end = f", válido até {st['end']}" if st["end"] else ""
            self.api_result.setText(f"✔ Ligado{who}. Plano {plan}{end}. "
                                    f"Pedidos hoje: {st['used']} de {st['limit']}.")
        run_async(lambda: ApiFootball(key).status(), ok, lambda e: self.api_result.setText(f"⚠ {e}"))

    def _test_detector(self):
        import time

        import numpy as np

        from broadsport.tracking.detector import create_detector

        from .widgets import run_async

        use_gpu, dev = self.track_gpu.isChecked(), self.track_dev.currentData() or 0
        self.det_result.setText("A testar…")

        def work():
            t = time.monotonic()
            d = create_detector("", use_gpu, dev)
            load = time.monotonic() - t
            img = np.zeros((1080, 1920, 3), np.uint8)
            d.detect(img)
            t = time.monotonic()
            for _ in range(5):
                d.detect(img)
            return d.name, load, (time.monotonic() - t) / 5

        run_async(work, lambda r: self.det_result.setText(
            f"✔ {r[0]} — carregou em {r[1]:.1f} s, {1 / max(r[2], 1e-3):.0f} análises/s"),
            lambda e: self.det_result.setText(f"⚠ {e}"))

    def _shortcuts(self, text: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(28, 22, 28, 22)
        lay.addWidget(label("Atalhos de teclado", "H1"))
        lab = QLabel(text.replace("\n", "<br>") or "—")
        lab.setTextFormat(Qt.TextFormat.RichText)
        lab.setStyleSheet("font-family: Consolas, monospace; font-size: 13px;")
        lay.addWidget(lab)
        lay.addStretch()
        return w

    def _updates(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(28, 22, 28, 22)
        lay.addWidget(label("Atualizações", "H1"))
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
        view.setObjectName("NewsView")
        view.document().setDocumentMargin(24)
        view.setOpenExternalLinks(True)
        view.setMarkdown(_changelog())
        return view

    def _about(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(28, 22, 28, 22)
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
        r = self.forms.collect()
        r.performance.priority = self.prio.currentData()
        r.performance.gpu_preference = self.gpu_pref.currentData()
        r.tracking.use_gpu = self.track_gpu.isChecked()
        r.tracking.gpu_device = self.track_dev.currentData() or 0
        r.tracking.every_n_frames = self.track_every.currentData() or 2
        r.sports_data.api_key = self.api_key.text().strip()
        r.sports_data.season = self.api_season.value()
        r.sports_data.download_photos = self.api_photos.isChecked()
        self.result_settings = r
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
