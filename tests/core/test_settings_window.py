"""Definições: janela com separadores e sem o erro "QTimer already deleted" ao trocar de ecrã."""

import pytest

pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture()
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    from PySide6.QtWidgets import QMessageBox

    from broadsport.core.settings import AppSettings
    from broadsport.core.sports import discover_sports
    from broadsport.ui.main_window import MainWindow
    from broadsport.video.engine import BroadcastEngine

    errors = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: errors.append(a))
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: errors.append(a))
    discover_sports()
    s = AppSettings(first_run_done=True, tutorial_seen=True, check_updates=False)
    w = MainWindow(s, BroadcastEngine(s))
    yield w, errors
    w.close()


def test_wizard_after_tests_page_does_not_touch_deleted_timer(window):
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    w, errors = window
    for open_screen in (w.show_tests, lambda: w.open_sport("tennis"), lambda: w.open_sport("football")):
        open_screen()
        w.show_setup(first_run=False)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)   # o Qt apaga o ecrã antigo
        QApplication.processEvents()
        w._setup_done(w.settings)           # antes: "Internal C++ object (QTimer) already deleted"
    assert errors == []


def test_settings_dialog_tabs_and_save(window):
    from broadsport.ui.settings_dialog import SettingsDialog

    w, _ = window
    w.open_sport("tennis")
    dlg = SettingsDialog(w.settings, w, shortcuts_text=w._shortcuts_text(), tab="Sobre")
    tabs = [dlg.forms.pages.tabText(i) for i in range(dlg.forms.pages.count())]
    assert tabs == ["Geral", "Rede", "Áudio", "Entrada de vídeo", "Saídas", "Multiview", "Desempenho", "Dados desportivos", "Atalhos", "Atualizações",
                    "Novidades", "Sobre"]
    assert dlg.forms.pages.tabText(dlg.forms.pages.currentIndex()) == "Sobre"
    dlg.forms.updates.setChecked(False)
    dlg._save()
    w.settings.session.mode = "live"
    w._apply_settings(dlg.result_settings)
    assert w.settings.check_updates is False and w.engine.settings is w.settings
    assert w.workspace is not None          # o desporto continua aberto


def test_sports_data_page_saves_key(window):
    from broadsport.ui.settings_dialog import SettingsDialog

    w, _ = window
    dlg = SettingsDialog(w.settings, w, tab="Dados desportivos")
    assert dlg.forms.pages.tabText(dlg.forms.pages.currentIndex()) == "Dados desportivos"
    dlg.api_key.setText("  abc123  ")
    dlg.api_season.setValue(2025)
    dlg._save()
    assert dlg.result_settings.sports_data.api_key == "abc123"
    assert dlg.result_settings.sports_data.season == 2025
