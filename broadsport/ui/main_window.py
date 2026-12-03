"""Janela principal: tutorial ▸ configuração ▸ menu de desportos ▸ ecrã do desporto."""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QMessageBox, QStackedWidget, QVBoxLayout, QWidget

from broadsport.core.settings import AppSettings, save_settings
from broadsport.core.sports import get_sport
from broadsport.version import APP_NAME, __version__
from broadsport.video.engine import BroadcastEngine

from .home import HomePage
from .setup_wizard import SetupWizard
from .tutorial import TutorialPage
from .widgets import button, label

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    def __init__(self, settings: AppSettings, engine: BroadcastEngine):
        super().__init__()
        self.settings, self.engine = settings, engine
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1600, 950)
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.workspace: QWidget | None = None
        from .multiview import MultiviewController

        self.multiview = MultiviewController(engine)
        from PySide6.QtWidgets import QApplication as _QApp
        _QApp.instance().installEventFilter(self)
        self._build_menu()
        if settings.first_run_done:
            QTimer.singleShot(800, self._apply_multiview)

        self.status = self.statusBar()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_status)
        self.timer.start(1000)

        if settings.check_updates:
            QTimer.singleShot(4000, self.check_updates)
            self._update_timer = QTimer(self)        # e de 6 em 6 horas, para eventos longos
            self._update_timer.timeout.connect(self.check_updates)
            self._update_timer.start(6 * 3600 * 1000)

        if not settings.tutorial_seen:
            self.show_tutorial()
        elif not settings.first_run_done:
            self.show_setup(first_run=True)
        else:
            self.show_home()
            self._resume_session()

    def _resume_session(self):
        """Se o software foi abaixo a meio de um jogo, abrir logo esse jogo no LIVE."""
        ses = self.settings.session
        if ses.mode == "live" and ses.sport and get_sport(ses.sport):
            log.info("Sessão anterior em LIVE (%s) — a retomar", ses.sport)
            self.open_sport(ses.sport)
            self.status.showMessage("Jogo retomado onde estava. Confirme o marcador e continue.", 15000)

    # -- menus --------------------------------------------------------------------
    def _build_menu(self):
        mb = self.menuBar()
        m = mb.addMenu("&Ficheiro")
        a = QAction("Menu de desportos", self)
        a.setShortcut(QKeySequence("Ctrl+H"))
        a.triggered.connect(self.show_home)
        m.addAction(a)
        m.addSeparator()
        a = QAction("Sair", self)
        a.setShortcut(QKeySequence("Ctrl+Q"))
        a.triggered.connect(self.close)
        m.addAction(a)

        m = mb.addMenu("&Saídas")
        a = QAction("Tirar todo o grafismo do ar", self)
        a.setShortcut(QKeySequence("Escape"))
        a.triggered.connect(self.engine.overlays.clear_all)
        m.addAction(a)
        m.addSeparator()
        self.mv_action = QAction("Multiview nos ecrãs secundários", self)
        self.mv_action.setCheckable(True)
        self.mv_action.setChecked(self.settings.multiview.enabled)
        self.mv_action.setShortcut(QKeySequence("Ctrl+M"))
        self.mv_action.toggled.connect(self._toggle_multiview)
        m.addAction(self.mv_action)
        self.mv_zoom = QAction("Multiview: ampliar os grafismos para ler (não muda o ar)", self, checkable=True)
        self.mv_zoom.setChecked(self.settings.multiview.zoom)
        self.mv_zoom.setShortcut(QKeySequence("Ctrl+Shift+M"))
        self.mv_zoom.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)
        self.mv_zoom.toggled.connect(self._toggle_mv_zoom)
        m.addAction(self.mv_zoom)
        a = QAction("Escolher o que aparece no multiview…", self)
        a.triggered.connect(self._choose_multiview)
        m.addAction(a)
        a = QAction("Abrir multiview numa janela (teste)", self)
        a.triggered.connect(lambda: self.multiview.open_test_window(self.settings.multiview))
        m.addAction(a)
        m.addSeparator()
        a = QAction("Reiniciar entrada/saídas de vídeo", self)
        a.triggered.connect(lambda: self.engine.restart(self.settings))
        m.addAction(a)

        m = mb.addMenu("&Grafismo")
        a = QAction("OVERLAYCREATOR (criar e editar grafismos)...", self)
        a.setShortcut(QKeySequence("Ctrl+G"))
        a.triggered.connect(self._open_template_editor)
        m.addAction(a)

        m = mb.addMenu("&Definições")
        a = QAction("Definições...", self)
        a.setShortcut(QKeySequence("Ctrl+,"))
        a.triggered.connect(lambda: self.show_settings())
        m.addAction(a)
        a = QAction("Assistente de configuração inicial...", self)
        a.triggered.connect(lambda: self.show_setup(first_run=False))
        m.addAction(a)

        m = mb.addMenu("A&juda")
        a = QAction("Tutorial", self)
        a.setShortcut(QKeySequence("F1"))
        a.triggered.connect(lambda: self.open_help())
        m.addAction(a)
        a = QAction("Procurar atualizações", self)
        a.triggered.connect(lambda: self.check_updates(manual=True))
        m.addAction(a)
        a = QAction("Novidades", self)
        a.triggered.connect(lambda: self.show_settings("Novidades"))
        m.addAction(a)
        a = QAction("Atalhos de teclado", self)
        a.triggered.connect(lambda: self.show_settings("Atalhos"))
        m.addAction(a)
        a = QAction("Sobre", self)
        a.triggered.connect(lambda: self.show_settings("Sobre"))
        m.addAction(a)

    # -- navegação --------------------------------------------------------------------
    def _set_page(self, w: QWidget):
        old = self.stack.currentWidget()
        self.stack.addWidget(w)
        self.stack.setCurrentWidget(w)
        if old is not None:
            self.stack.removeWidget(old)
            old.deleteLater()

    def open_help(self, start: str = ""):
        """Ajuda ▸ Tutorial (F1): janela à parte, o ecrã atual (e o jogo) continuam."""
        from .tutorial import TutorialDialog

        dlg = getattr(self, "_help", None)
        if dlg is None:
            dlg = self._help = TutorialDialog(self, start)
        elif start:
            dlg.browser.open_topic(start)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def show_tutorial(self):
        page = TutorialPage()
        page.finished.connect(self._tutorial_done)
        self._set_page(page)

    def _tutorial_done(self):
        self.settings.tutorial_seen = True
        save_settings(self.settings)
        if not self.settings.first_run_done:
            self.show_setup(first_run=True)
        else:
            self.show_home()

    def show_settings(self, tab: str = ""):
        """Definições numa janela com separadores (por cima do ecrã atual: o jogo continua no ar)."""
        from .settings_dialog import SettingsDialog

        dlg = SettingsDialog(self.settings, self, check_updates=lambda manual: self.check_updates(manual),
                             shortcuts_text=self._shortcuts_text(), tab=tab)
        if dlg.exec() and dlg.result_settings is not None:
            self._apply_settings(dlg.result_settings)

    def show_setup(self, first_run: bool):
        # o ecrã atual vai ser destruído: fechar já o desporto / testes, enquanto os objetos existem
        self._close_workspace()
        page = SetupWizard(self.settings, first_run=first_run)
        page.finished.connect(self._setup_done)
        page.cancelled.connect(self.show_home)
        self._set_page(page)

    def _setup_done(self, s: AppSettings):
        self._apply_settings(s)
        self.show_home()

    def _apply_settings(self, s: AppSettings):
        s.session = self.settings.session        # o jogo em curso não é da conta das definições
        self.settings = s
        self.engine.settings = s
        save_settings(s)
        from broadsport.core.performance import apply_all

        apply_all(s)
        try:
            self.engine.restart(s)
        except Exception as exc:
            QMessageBox.warning(self, "Vídeo", f"Não foi possível iniciar o vídeo:\n{exc}")
        self.mv_action.blockSignals(True)
        self.mv_action.setChecked(s.multiview.enabled)
        self.mv_zoom.setChecked(s.multiview.zoom)
        self.mv_action.blockSignals(False)
        self._apply_multiview()

    def show_home(self):
        self._close_workspace()
        page = HomePage()
        page.sport_chosen.connect(self.open_sport)
        page.open_settings.connect(lambda: self.show_settings())
        page.open_tests.connect(self.show_tests)
        self._set_page(page)

    def show_tests(self):
        """Aba Testes sem abrir nenhum desporto (ex.: antes do jogo, para a continuidade)."""
        from .tests_page import TestsPage

        self._close_workspace()
        container = QWidget()
        container.setObjectName("Page")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(8, 6, 8, 6)
        bar = QHBoxLayout()
        bar.addWidget(button("◀ Desportos", self.show_home))
        bar.addWidget(label("Testes de sinal", "H2"))
        bar.addStretch()
        lay.addLayout(bar)
        self.tests_page = TestsPage(self.engine)
        lay.addWidget(self.tests_page, 1)
        self._set_page(container)

    def open_sport(self, sport_id: str):
        sport = get_sport(sport_id)
        if not sport:
            return
        self._close_workspace()
        self.engine.overlays.overlays.clear()
        try:
            ws = sport.create_workspace(self.engine)
        except Exception as exc:
            log.exception("Workspace")
            QMessageBox.critical(self, sport.info.name, f"Erro a abrir o desporto:\n{exc}")
            return
        container = QWidget()
        container.setObjectName("Page")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(8, 6, 8, 6)
        bar = QHBoxLayout()
        bar.addWidget(button("◀ Desportos", self.show_home))
        bar.addWidget(label(f"{sport.info.icon}  {sport.info.name}", "H2"))
        bar.addStretch()
        bar.addWidget(button("TIRAR TUDO DO AR (Esc)", self.engine.overlays.clear_all, "Danger"))
        lay.addLayout(bar)
        # desportos sem modo Preparação: separador do desporto + separador "Testes" (barras e mil ciclos)
        from PySide6.QtWidgets import QTabWidget

        from .tests_page import TestsPage

        if getattr(ws, "HAS_PREP", False):
            # o desporto tem modo Preparação/Live e a aba Testes está dentro da preparação
            lay.addWidget(ws, 1)
        else:
            tabs = QTabWidget()
            tabs.addTab(ws, f"{sport.info.icon}  {sport.info.name}")
            self.tests_page = TestsPage(self.engine)
            tabs.addTab(self.tests_page, "Testes")
            lay.addWidget(tabs, 1)
        self.workspace = ws
        self.engine.overlays.in_use_fn = lambda w=ws: _button_overlays(w)
        self._set_page(container)
        self.settings.last_sport = sport_id
        save_settings(self.settings)

    def _close_workspace(self):
        self.engine.overlays.in_use_fn = lambda: set()   # sem desporto aberto: só PGM / entrada
        from shiboken6 import isValid   # o Qt pode já ter apagado o ecrã (ex.: trocado por outra página)

        tp = getattr(self, "tests_page", None)
        if tp is not None:
            if isValid(tp):
                tp.shutdown()
            self.tests_page = None
        if self.workspace is not None:
            close = getattr(self.workspace, "shutdown", None) if isValid(self.workspace) else None
            if close:
                try:
                    close()
                except Exception:
                    log.exception("shutdown do workspace")
            self.engine.overlays.clear_all()
            self.workspace = None

    # -- estado --------------------------------------------------------------------------
    def _apply_multiview(self):
        msg = self.multiview.apply(self.settings.multiview)
        if self.settings.multiview.enabled:
            self.status.showMessage(msg, 8000)
        self.activateWindow()   # a interface continua no ecrã principal

    def _choose_multiview(self):
        from .multiview_choose import MultiviewChooser

        dlg = MultiviewChooser(self.engine, self.settings.multiview.items, self, "Multiview — o que aparece")
        if dlg.exec():
            self.settings.multiview.items = dlg.chosen()
            save_settings(self.settings)

    def _toggle_multiview(self, on: bool):
        self.settings.multiview.enabled = on
        save_settings(self.settings)
        self._apply_multiview()

    def _update_status(self):
        parts = [f"{k}: {v}" for k, v in self.engine.status.items()]
        if self.engine.test_signal is not None:
            parts.insert(0, "● SINAL DE TESTE NO AR")
        parts.append(f"saída {self.engine.output_fps:.1f} fps")
        self.status.showMessage("   |   ".join(parts))

    def _open_template_editor(self):
        custom = getattr(self.workspace, "custom", None)
        if custom is not None:
            custom.open_editor()
            return
        from .template_editor import open_overlay_creator

        open_overlay_creator(self, theme_name=self.settings.theme)

    def check_updates(self, manual: bool = False):
        from broadsport.core import updates

        from .update_dialog import UpdateDialog
        from .widgets import run_async

        def done(rel):
            if rel:
                self.status.showMessage(f"Há uma versão nova: {rel['tag']}", 15000)
                UpdateDialog(rel, self._quit_for_update, self).exec()
            elif manual:
                QMessageBox.information(self, "Atualização", f"Já tem a versão mais recente ({__version__}).")

        def fail(err):
            if manual:
                QMessageBox.warning(self, "Atualização", f"Não foi possível verificar:\n{err}")

        run_async(updates.check, done, fail)

    def _quit_for_update(self):
        from PySide6.QtWidgets import QApplication

        self.close()          # guarda o encontro, pára o vídeo e grava as definições
        QApplication.quit()

    def eventFilter(self, obj, ev):
        """Ctrl+Shift+1…9/0 (e ←/→, Backspace): um quadro do multiview em ecrã inteiro, em qualquer ecrã."""
        from PySide6.QtCore import QEvent

        if ev.type() == QEvent.Type.KeyPress and self.multiview.windows and not ev.isAutoRepeat():
            from .multiview import solo_key

            act = solo_key(ev)
            if act:
                self.multiview.handle(act)
                return True
        return super().eventFilter(obj, ev)

    def _toggle_mv_zoom(self, on: bool) -> None:
        self.settings.multiview.zoom = on
        self.multiview.set_zoom(on)
        try:
            save_settings(self.settings)
        except OSError:
            pass
        self.statusBar().showMessage("Multiview: grafismos ampliados para ler (no ar não muda)" if on
                                     else "Multiview: posição real no ecrã", 4000)

    def _shortcuts_text(self) -> str:
        text = "Esc — tirar todo o grafismo do ar\nCtrl+H — menu de desportos\nCtrl+G — OVERLAYCREATOR (editor de grafismos)\n" \
               "Ctrl+, — definições\nCtrl+M — multiview\n" \
               "Ctrl+Shift+M — multiview: ampliar os grafismos para ler (só no multiview)\n" \
               "Ctrl+Shift+1…9, 0 = 10 — multiview: esse quadro em ecrã inteiro (2 números seguidos = 11, 12…; " \
               "o mesmo número outra vez ou Ctrl+Shift+Backspace volta à grelha; Ctrl+Shift+←/→ anterior/seguinte)"
        sport_help = getattr(self.workspace, "HELP", "")   # cada desporto define os seus atalhos
        if sport_help:
            text += "\n\nNeste desporto:\n" + sport_help
        return text

    def closeEvent(self, ev):
        self.multiview.close()
        self._close_workspace()
        self.engine.stop()
        save_settings(self.settings)
        super().closeEvent(ev)


def _button_overlays(ws) -> set[str]:
    """Ids dos grafismos ligados a botões TAKE/CLEAR do ecrã do desporto (para o multiview)."""
    from shiboken6 import isValid

    from .widgets import OverlayButton

    if not isValid(ws):
        return set()
    return {b.overlay_id for b in ws.findChildren(OverlayButton) if b.overlay_id}
