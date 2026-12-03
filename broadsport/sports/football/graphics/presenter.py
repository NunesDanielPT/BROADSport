"""Liga o jogo (engine) aos grafismos: põe os dados certos em cada overlay.

push_all() corre a cada evento e a cada segundo (relógio). Os grafismos "de momento"
(jogador, cartão, golo, substituição…) são preenchidos quando o operador carrega no botão.
"""

from __future__ import annotations

from broadsport.overlays.templates import flatten

from ..data.database import age_from
from ..engine.match import AWAY, HOME, FootballMatch


def team_info(t: dict | None, fallback: str) -> dict:
    t = t or {}
    return {"id": t.get("id"), "name": t.get("name") or fallback, "short": (t.get("short_name") or
            (t.get("name") or fallback)[:3]).upper(), "color1": t.get("color1") or "#C8102E",
            "color2": t.get("color2") or "#FFFFFF", "logo": t.get("logo") or "", "coach": t.get("coach") or "",
            "coach_photo": t.get("coach_photo") or "", "stadium": t.get("stadium") or ""}


class FootballPresenter:
    def __init__(self, manager):
        self.mgr = manager
        self.teams = [team_info(None, "Casa"), team_info(None, "Fora")]
        self.setup: dict = {}
        self.style = "detalhado"
        self.competition_logo = ""

    def common(self, m: FootballMatch) -> dict:
        clock, extra = m.clock.display()
        phase = m.clock.phase()
        short_phase = {"1.ª parte": "1.ª P", "2.ª parte": "2.ª P", "1.ª parte do prolongamento": "PROL. 1",
                       "2.ª parte do prolongamento": "PROL. 2", "Penáltis": "PENÁLTIS"}.get(phase, phase)
        s = self.setup
        return {"home": self.teams[HOME], "away": self.teams[AWAY], "score": m.score(), "clock": clock,
                "extra": extra, "phase": phase, "phase_short": short_phase, "stoppage": m.clock.stoppage,
                "reds": (m.red_cards(HOME), m.red_cards(AWAY)), "style": self.style,
                "competition": s.get("competition", ""), "competition_logo": self.competition_logo,
                "round": s.get("round", ""), "stadium": s.get("stadium", ""), "date": s.get("date", "")}

    def push_all(self, m: FootballMatch) -> None:
        base = self.common(m)
        for oid in ("scorebug", "match_intro", "stoppage", "var", "replay", "message"):
            ov = self.mgr.get(oid)
            if ov:
                ov.update_data(**base)
        if m.rules.track_fouls and self.mgr.get("scorebug"):
            self.mgr.get("scorebug").update_data(fouls=(m.fouls_in_period(HOME), m.fouls_in_period(AWAY)),
                                                 foul_limit=m.rules.foul_limit)
        res = self.mgr.get("result")
        if res:
            so = m.shootout()
            title = {"INTERVALO": "Intervalo"}.get(m.clock.phase(), "Resultado")
            if m.clock.in_break and m.clock.period >= m.rules.periods:
                title = "Resultado final"
            res.update_data(**base, title=title, scorers=[m.scorers(HOME), m.scorers(AWAY)],
                            shootout=f"{sum(so[0])}-{sum(so[1])}" if so[0] or so[1] else "")
        st = self.mgr.get("stats")
        if st:
            st.update_data(**base, rows=m.stats(), title="Estatísticas")
        so = self.mgr.get("shootout")
        if so:
            so.update_data(**base, kicks=m.shootout(), total=m.rules.shootout_kicks)
        of = self.mgr.get("officials")
        if of:
            of.update_data(style=self.style, **{k: self.setup.get(k, "") for k in
                                               ("referee", "assistant1", "assistant2", "fourth", "var", "avar")})
        sp = self.mgr.get("sponsors")
        if sp:
            sp.update_data(logos=self.setup.get("sponsors") or [], seconds=self.setup.get("sponsor_seconds", 6))

    # -- grafismos de momento ------------------------------------------------------------------
    def push_player(self, m: FootballMatch, side: int, player: dict, full: dict | None = None) -> None:
        pl = dict(player or {})
        if full:
            pl.update(role=full.get("role", ""), age=age_from(full.get("birth_date")),
                      nationality=full.get("nationality", ""), country_code=full.get("country_code", ""),
                      photo_path=full.get("photo_path", ""), height_cm=full.get("height_cm"))
        self._moment("player", m, side, player=pl)

    def push_coach(self, m: FootballMatch, side: int) -> None:
        t = self.teams[side]
        coach = (m.lineups[side].get("coach") or t.get("coach") or "")
        self._moment("coach", m, side, name=coach, photo=t.get("coach_photo", ""))

    def push_lineup(self, m: FootballMatch, side: int) -> None:
        self._moment("lineup", m, side, lineup=m.lineups[side], team_side=side)

    def push_event(self, m: FootballMatch, ev) -> None:
        """Depois de um golo / cartão / falta / substituição: prepara o grafismo (o operador faz o TAKE)."""
        side = ev.team
        if ev.kind in ("goal", "penalty_goal", "own_goal"):
            self._moment("goal", m, side if ev.kind != "own_goal" else 1 - side, player=ev.player or {},
                         minute=ev.minute, kind=ev.kind)
        elif ev.kind in ("yellow", "second_yellow", "red"):
            self._moment("card", m, side, player=ev.player or {}, minute=ev.minute, card=ev.kind)
        elif ev.kind == "foul":
            self._moment("foul", m, side, player=ev.player or {}, minute=ev.minute,
                         count=m.count(side, "foul") if ev.player is None else
                         sum(1 for e in m.active() if e.kind == "foul" and e.team == side
                             and (e.player or {}).get("id") == (ev.player or {}).get("id")))
        elif ev.kind == "sub":
            self._moment("substitution", m, side, out=ev.player or {}, inn=ev.player2 or {}, minute=ev.minute)

    def _moment(self, oid: str, m: FootballMatch, side: int, **data) -> None:
        ov = self.mgr.get(oid)
        if ov:
            ov.update_data(**self.common(m), team=self.teams[side], **data)


def football_context(pres: FootballPresenter, m: FootballMatch, data: dict | None = None) -> dict:
    """Campos {…} para os grafismos do utilizador: home.name, away.logo, score.home, clock, player.name…"""
    data = data or {}
    c = pres.common(m)
    ctx = {"home": dict(pres.teams[HOME]), "away": dict(pres.teams[AWAY]),
           "score": {"home": c["score"][0], "away": c["score"][1], "line": f"{c['score'][0]}-{c['score'][1]}"},
           "clock": c["clock"], "extra": c["extra"], "minute": m.clock.minute_label(), "phase": c["phase"],
           "event": {"competition": c["competition"], "round": c["round"], "stadium": c["stadium"],
                     "logo": c["competition_logo"], "date": c["date"]},
           "scorers": {"home": " · ".join(m.scorers(HOME)), "away": " · ".join(m.scorers(AWAY))}}
    s = pres.setup or {}
    ctx["arbitragem"] = {k: s.get(k, "") for k in ("referee", "assistant1", "assistant2", "fourth", "var", "avar")}
    ctx["producao"] = {"arbitro": s.get("referee", ""), "comentador1": s.get("commentator1", ""),
                       "comentador2": s.get("commentator2", "")}
    for k in ("player", "team", "out", "inn"):
        if isinstance(data.get(k), dict):
            ctx[k] = data[k]
    for k, v in data.items():
        if isinstance(v, (str, int, float)) and not isinstance(v, bool):
            ctx[f"dados.{k}"] = v
    for label, a, b in m.stats():
        key = "".join(ch if ch.isalnum() else "_" for ch in label.lower()).strip("_")
        ctx[f"stats.{key}.home"], ctx[f"stats.{key}.away"] = a, b
    return flatten(ctx)
