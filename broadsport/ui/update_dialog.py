"""Janela de atualização: novidades, download com progresso e instalação."""

from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QProgressBar, QTextBrowser, QVBoxLayout

from broadsport.core import updates
from broadsport.version import __version__

from .widgets import button, label


class _Signals(QObject):
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)


class UpdateDialog(QDialog):
    """Mostra a versão nova; 'Atualizar agora' descarrega, instala e reabre o programa."""

    def __init__(self, rel: dict, on_quit, parent=None):
        super().__init__(parent)
        self.rel, self.on_quit = rel, on_quit
        self._cancel = False
        self.setWindowTitle("Atualização disponível")
        self.resize(620, 480)
        lay = QVBoxLayout(self)
        lay.addWidget(label(f"Há uma versão nova do BROADSport: {rel['tag']}", "H2"))
        lay.addWidget(label(f"Instalada: {__version__}", "Muted"))
        notes = QTextBrowser()
        notes.setOpenExternalLinks(True)
        notes.setMarkdown(rel.get("notes") or "_Sem notas de versão._")
        lay.addWidget(notes, 1)
        self.bar = QProgressBar()
        self.bar.setVisible(False)
        lay.addWidget(self.bar)
        self.msg = label("", "Muted", wrap=True)
        lay.addWidget(self.msg)
        if not updates.can_self_update():
            self.msg.setText("Esta cópia corre a partir do código: atualize com 'git pull' "
                             "ou instale o BROADSport-Setup.exe da página da versão.")
        row = QHBoxLayout()
        row.addWidget(button("Ver página da versão", lambda: QDesktopServices.openUrl(QUrl(rel["url"]))))
        row.addStretch()
        self.later = button("Mais tarde", self._later)
        row.addWidget(self.later)
        self.go = button("Atualizar agora", self._start, "Primary")
        self.go.setEnabled(updates.can_self_update())
        row.addWidget(self.go)
        lay.addLayout(row)
        self.sig = _Signals()
        self.sig.progress.connect(self._progress)
        self.sig.done.connect(self._install)
        self.sig.failed.connect(self._failed)

    def _later(self):
        self._cancel = True
        self.reject()

    def _start(self):
        self.go.setEnabled(False)
        self.bar.setVisible(True)
        self.bar.setRange(0, 0)
        self.msg.setText("A descarregar…")

        def work():
            try:
                path = updates.download(self.rel, lambda d, t: self.sig.progress.emit(d, t), lambda: self._cancel)
            except Exception as exc:
                self.sig.failed.emit(str(exc))
                return
            self.sig.done.emit(str(path))

        threading.Thread(target=work, daemon=True).start()

    def _progress(self, done: int, total: int):
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
            self.msg.setText(f"A descarregar… {done / 1048576:.0f} de {total / 1048576:.0f} MB")

    def _failed(self, err: str):
        self.bar.setVisible(False)
        self.go.setEnabled(True)
        self.msg.setText(f"⚠ Não foi possível atualizar: {err}")

    def _install(self, path: str):
        from pathlib import Path

        self.msg.setText("A instalar… o BROADSport vai fechar e voltar a abrir sozinho.")
        try:
            updates.run_installer(Path(path))
        except Exception as exc:
            self._failed(f"o instalador não arrancou ({exc})")
            return
        self.accept()
        self.on_quit()   # fecha a app (guarda tudo) para o instalador poder substituir os ficheiros
