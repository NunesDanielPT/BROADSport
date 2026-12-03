"""Ecrã do futebol: PREPARAÇÃO (prep_view.py) e LIVE (live_view.py), como no ténis.

Grava a cada lance e de 5 em 5 segundos (relógio); settings.session diz que jogo está no Live,
por isso depois de uma falha o programa volta direto ao jogo, com o relógio acertado (se estava
a andar, soma o tempo que passou).
"""

from __future__ import annotations

import logging

from PySide6.QtWidgets import QStackedWidget, QVBoxLayout, QWidget

from broadsport.core.settings import save_settings

from ..data.database import FootballDatabase
from .live_view import FootballLiveView
from .prep_view import FootballPrepView

log = logging.getLogger(__name__)


class FootballWorkspace(QWidget):
    HAS_PREP = True
    HELP = ("Ctrl+Espaço — iniciar / parar o relógio\nS — marcador (TAKE/CLEAR)\nR — replay\n"
            "Ctrl+Z — desfazer o último lance\n\n(no Live: escolha o jogador na lista e carregue no lance)")

    def __init__(self, engine, sport_id: str = "football"):
        super().__init__()
        self.engine, self.sport_id = engine, sport_id
        self.db = FootballDatabase(sport_id=sport_id)
        self.prep = FootballPrepView(engine, self.db, sport_id)
        self.live = FootballLiveView(engine, self.db, sport_id)
        self.prep.go_live.connect(self.go_live)
        self.prep.overrides_changed.connect(self.live.apply_overrides)
        self.live.back.connect(self.back_to_prep)
        self.live.on_air_changed.connect(self._on_air_changed)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.prep)
        self.stack.addWidget(self.live)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.stack)
        self._resume()

    @property
    def mode(self) -> str:
        return "live" if self.stack.currentWidget() is self.live else "prep"

    @property
    def custom(self):
        return self.live.custom if self.mode == "live" else self.prep

    def go_live(self, uid: str, on_air: list[str] | None = None):
        if self.live.uid and self.live.uid != uid:
            self.live.shutdown_match()
        if not self.live.load(uid, on_air):
            return
        self.prep.on_air_uid = uid
        self.stack.setCurrentWidget(self.live)
        self._store(uid, "live")

    def back_to_prep(self, finished: bool):
        uid = self.live.uid
        if finished:
            self.live.uid = None
            self.prep.on_air_uid = None
        self._store(None if finished else uid, "prep")
        self.stack.setCurrentWidget(self.prep)
        nxt = next((p["uid"] for p in self.db.plans() if p["status"] == "prepared"), None) if finished else None
        self.prep.refresh_list(nxt or uid)

    def _store(self, uid, mode):
        s = self.engine.settings.session
        s.sport, s.match_uid, s.mode = self.sport_id, uid or "", mode
        if mode != "live":
            s.on_air = []
        self._persist()

    def _on_air_changed(self, ids):
        s = self.engine.settings.session
        if self.mode == "live" and s.on_air != ids:
            s.on_air = list(ids)
            self._persist()

    def _persist(self):
        try:
            save_settings(self.engine.settings)
        except OSError:
            log.exception("gravar sessão")

    def _resume(self):
        s = self.engine.settings.session
        if s.sport == self.sport_id and s.match_uid and self.db.get_match(s.match_uid):
            if s.mode == "live":
                self.go_live(s.match_uid, list(s.on_air))
            else:
                self.prep.on_air_uid = s.match_uid
                self.live.load(s.match_uid)
                self.prep.refresh_list(s.match_uid)

    def shutdown(self):
        self.prep.shutdown()
        self.live.shutdown()
