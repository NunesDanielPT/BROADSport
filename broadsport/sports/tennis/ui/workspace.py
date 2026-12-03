"""Ecrã do ténis (o padel também o usa, com as regras dele) — dois modos:

  PREPARAÇÃO  (prep_view.py)  lista de jogos do dia; para cada um: jogadores, torneio,
                              formato, árbitro, comentadores; base de dados; editor de
                              grafismos; aba Testes (barras + mil ciclos).
  LIVE        (live_view.py)  só os botões de operação: pontos, TAKE/CLEAR, tracking.

Fluxo:  Preparação ──▶ IR PARA LIVE ──▶ Live ──▶ Terminar jogo ──▶ Preparação (próximo jogo)
                                          └──▶ ◀ Preparação (jogo fica em pausa, volta-se depois)

Gravação: cada ponto vai logo para a base de dados e `settings.session` diz que jogo
está no LIVE e que grafismos estão no ar. Se o software ou o PC forem abaixo, ao abrir
o BROADSport entra direto neste jogo, no LIVE, com o marcador no ar — é só continuar.
"""

from __future__ import annotations

import json
import logging

from PySide6.QtWidgets import QStackedWidget, QVBoxLayout, QWidget

from broadsport.core.paths import data_dir
from broadsport.core.settings import save_settings

from ..data.database import TennisDatabase
from ..engine.scoring import PRESETS, TennisMatch
from .live_view import LiveView
from .prep_view import PrepView

log = logging.getLogger(__name__)


class TennisWorkspace(QWidget):
    HAS_PREP = True      # a janela principal não acrescenta a aba Testes: está na preparação
    HELP = ("Q / P — ponto jogador A / B\nF — falta no 1.º serviço\nCtrl+Z — desfazer ponto\n"
            "S — marcador (TAKE/CLEAR)\n\n(atalhos ativos no modo LIVE)")

    def __init__(self, engine, sport_id: str = "tennis", presets: dict | None = None,
                 default_preset: str = "atp_bo3"):
        super().__init__()
        self.engine, self.sport_id = engine, sport_id
        self.presets = presets or PRESETS
        self.db = TennisDatabase(sport_id=sport_id)
        self._import_old_autosave()

        self.prep = PrepView(engine, self.db, sport_id, self.presets, default_preset)
        self.live = LiveView(engine, self.db, sport_id, self.presets)
        self.prep.go_live.connect(self.go_live)
        self.prep.overrides_changed.connect(self.live.apply_overrides)
        self.prep.calibrated.connect(self.live.set_calibration)
        self.live.back.connect(self.back_to_prep)
        self.live.on_air_changed.connect(self._on_air_changed)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.prep)
        self.stack.addWidget(self.live)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.stack)
        self._resume()

    # -- modos ------------------------------------------------------------------------
    @property
    def mode(self) -> str:
        return "live" if self.stack.currentWidget() is self.live else "prep"

    @property
    def custom(self):
        """Usado pelo menu Grafismo ▸ Editor (Ctrl+G): abre com os dados do jogo certo."""
        return self.live.custom if self.mode == "live" else self.prep

    def go_live(self, uid: str, on_air: list[str] | None = None):
        if self.live.uid and self.live.uid != uid:
            self.live.shutdown_match()        # grava o jogo anterior (fica em pausa) e tira o grafismo dele
        if not self.live.load(uid, on_air):
            return
        self.prep.on_air_uid = uid
        self.stack.setCurrentWidget(self.live)
        self.live.setFocus()
        self._store_session(uid, "live")

    def back_to_prep(self, finished: bool):
        uid = self.live.uid
        if finished:
            self.live.uid = None
            self.prep.on_air_uid = None
        self._store_session(None if finished else uid, "prep")
        self.stack.setCurrentWidget(self.prep)
        nxt = None
        if finished:   # selecionar o próximo jogo preparado
            nxt = next((p["uid"] for p in self.db.plans() if p["status"] == "prepared"), None)
        self.prep.refresh_list(nxt or uid)

    # -- sessão (recuperação depois de crash) ---------------------------------------------
    def _store_session(self, uid: str | None, mode: str):
        s = self.engine.settings.session
        s.sport, s.match_uid, s.mode = self.sport_id, uid or "", mode
        if mode != "live":
            s.on_air = []
        self._persist()

    def _on_air_changed(self, ids: list):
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
        if s.sport == self.sport_id and s.mode == "live" and s.match_uid:
            row = self.db.get_match(s.match_uid)
            if row:
                log.info("A retomar o jogo %s no LIVE", s.match_uid)
                self.go_live(s.match_uid, list(s.on_air))
                return
        if s.sport == self.sport_id and s.match_uid and self.db.get_match(s.match_uid):
            self.prep.on_air_uid = s.match_uid
            self.live.load(s.match_uid)          # jogo em pausa: pronto para "VOLTAR AO LIVE"
            self.prep.refresh_list(s.match_uid)

    def _import_old_autosave(self):
        """Versões ≤ 0.1.8 gravavam o jogo em curso num JSON: passa para a lista de jogos."""
        path = data_dir() / f"encontro-em-curso-{self.sport_id}.json"
        if not path.exists():
            return
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            m = TennisMatch.from_dict(payload["match"])
            if m.records and not m.finished and not self.db.get_match(payload.get("uid", "")):
                pa, pb = (payload.get("players") or [None, None])[:2]
                ev = payload.get("event") or {}
                uid = self.db.create_plan({**ev, "first_server": m.first_server}, pa, pb)
                tracking = dict(payload.get("tracking") or {}, started_at=payload.get("started_at"))
                self.db.save_match(uid, m.to_dict(), player_a_id=pa, player_b_id=pb, round_name=ev.get("round", ""),
                                   court=ev.get("court", ""), tracking=tracking, score_line=m.score_line(),
                                   status="live")
                self.db.update_plan(uid, {**ev, "first_server": m.first_server}, pa, pb)
            path.rename(path.with_suffix(".json.importado"))
        except Exception:
            log.exception("importar autosave antigo")

    def shutdown(self):
        """Fechar o desporto (ou o programa): grava tudo. A sessão fica como está, para retomar."""
        self.prep.shutdown()
        self.live.shutdown()
