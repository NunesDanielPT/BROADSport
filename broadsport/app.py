"""Arranque da aplicação."""

from __future__ import annotations

import logging
import logging.handlers
import sys
import traceback


def _setup_logging() -> None:
    from broadsport.core.paths import logs_dir

    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = logging.handlers.RotatingFileHandler(logs_dir() / "broadsport.log", maxBytes=5_000_000, backupCount=3,
                                              encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(sh)


def main() -> int:
    _setup_logging()
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QMessageBox

    from broadsport.core.i18n import set_language
    from broadsport.core.settings import load_settings
    from broadsport.core.sports import discover_sports
    from broadsport.ui.main_window import MainWindow
    from broadsport.ui.style import QSS
    from broadsport.version import APP_NAME
    from broadsport.video.engine import BroadcastEngine

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    # o browser interno (importar da ATP) tem de ser carregado antes de criar a aplicação
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    try:
        import PySide6.QtWebEngineWidgets  # noqa: F401
    except Exception:
        logging.getLogger("broadsport").warning("Browser interno (QtWebEngine) indisponível")
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    from PySide6.QtGui import QIcon

    from broadsport.core.paths import app_dir
    for icon in (app_dir() / "assets" / "icon.png", app_dir() / "packaging" / "icon.png"):
        if icon.exists():
            app.setWindowIcon(QIcon(str(icon)))
            break

    def excepthook(et, ev, tb):  # erros inesperados: registar e avisar, sem fechar a emissão
        logging.getLogger("broadsport").error("Erro não tratado:\n%s", "".join(traceback.format_exception(et, ev, tb)))
        try:
            QMessageBox.warning(None, APP_NAME, f"Ocorreu um erro (o programa continua):\n{ev}")
        except Exception:
            pass

    sys.excepthook = excepthook

    settings = load_settings()
    from broadsport.core.performance import apply_all

    apply_all(settings)            # prioridade do processo e placa gráfica (Definições ▸ Desempenho)
    set_language(settings.language)
    discover_sports()
    engine = BroadcastEngine(settings)
    if settings.first_run_done:
        engine.start()
    win = MainWindow(settings, engine)
    win.show()
    return app.exec()
