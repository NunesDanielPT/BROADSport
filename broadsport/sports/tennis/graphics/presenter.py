"""Ponte entre o jogo e os grafismos: transforma o estado do encontro nos dados de cada overlay.

Liga o motor de pontuação aos grafismos: transforma o estado do encontro nos
dados que cada overlay precisa. O ecrã de trabalho chama push_all() sempre que
há um ponto novo, e os grafismos atualizam-se sozinhos no ar."""

from __future__ import annotations

import re
import time

from broadsport.overlays.base import OverlayManager

from ..data.database import player_short
from ..engine.scoring import TennisMatch
from ..engine.stats import STAT_SETS, stat_table


def sets_payload(m: TennisMatch) -> list[dict]:
    out = []
    for i, st in enumerate(m.sets):
        if st.winner is None and i == len(m.sets) - 1 and st.games == [0, 0] and not m.in_tiebreak \
                and len(m.sets) > 1 and m.finished:
            continue
        out.append({"games": list(st.games), "tiebreak": list(st.tiebreak) if st.tiebreak else None,
                    "winner": st.winner, "match_tiebreak": st.match_tiebreak})
    if m.in_tiebreak and m.current_set.match_tiebreak:
        out[-1]["tiebreak"] = list(m.points)
    return out


class TennisPresenter:
    def __init__(self, manager: OverlayManager):
        self.mgr = manager
        self.players: list[dict] = [{}, {}]
        self.seeds = ["", ""]
        self.event = {"tournament": "", "round": "", "court": ""}
        self.started_at: float | None = None
        self.auto_highlight = True
        self.movement: dict = {"distance_m": [0.0, 0.0], "heatmaps": [None, None]}
        self.h2h: tuple[int, int] | None = None

    def names(self) -> list[str]:
        return [player_short(p) or ("JOGADOR A", "JOGADOR B")[i] for i, p in enumerate(self.players)]

    def countries(self) -> list[str]:
        return [p.get("country_code", "") if p else "" for p in self.players]

    def duration_text(self) -> str:
        if not self.started_at:
            return ""
        secs = int(time.time() - self.started_at)
        return f"{secs // 3600}h{(secs % 3600) // 60:02d}"

    def push_all(self, m: TennisMatch) -> None:
        names, countries = self.names(), self.countries()
        sb = self.mgr.get("scorebug")
        if sb:
            sb.update_data(names=names, countries=countries, sets=sets_payload(m), points=m.point_labels(),
                           server=m.server, finished=m.finished, winner=m.winner, status=m.game_status(),
                           tiebreak_target=m.tiebreak_target, seeds=self.seeds)
        hl = self.mgr.get("highlight")
        if hl and self.auto_highlight:
            h = m.highlight()
            if h:
                hl.update_data(label=h[0], name=names[h[1]])
                if not hl.is_on and sb and sb.is_on:
                    self.mgr.take("highlight")
            elif hl.is_on:
                self.mgr.clear("highlight")
        tb = self.mgr.get("tournament_bug")
        if tb:
            tb.update_data(**self.event)
        res = self.mgr.get("result")
        if res:
            res.update_data(names=[f"{p.get('first_name', '')} {p.get('last_name', '')}".strip().upper() or names[i]
                                   for i, p in enumerate(self.players)],
                            countries=countries, sets=sets_payload(m), winner=m.winner,
                            title=self._result_title(m),
                            duration=self.duration_text())
        mu = self.mgr.get("matchup")
        if mu:
            mu.update_data(player_a=self.players[0], player_b=self.players[1], h2h=self.h2h, **self.event)
        pvp = self.mgr.get("pvp")
        if pvp:
            pvp.update_data(player_a=self.players[0], player_b=self.players[1], seeds=self.seeds, **self.event)
        pc = self.mgr.get("player_card")
        if pc:
            pc.update_data(logo=self.event.get("logo", ""))
        hm = self.mgr.get("heatmap")
        if hm:
            hm.update_data(names=names, **self.movement)

    @staticmethod
    def _result_title(m: TennisMatch) -> str:
        done = len([s for s in m.sets if s.winner is not None])
        if m.finished:
            return "RESULTADO FINAL"
        return f"FIM DO {done}.º SET" if done else "RESULTADO"

    def push_stats(self, m: TennisMatch, set_name: str = "Resumo do encontro", title: str | None = None) -> None:
        from ..engine.stats import PlayerStats

        extra = (PlayerStats(distance_m=self.movement["distance_m"][0]),
                 PlayerStats(distance_m=self.movement["distance_m"][1]))
        rows = stat_table(m, STAT_SETS.get(set_name), extra)
        st = self.mgr.get("stats")
        if st:
            st.update_data(rows=rows, names=self.names(), countries=self.countries(),
                           title=title or f"ESTATÍSTICAS · {set_name}")

    def push_player_card(self, side: int, pos: str = "left") -> None:
        """Ficha do jogador `side` (0 = A, 1 = B), à esquerda ou à direita do ecrã."""
        ov = self.mgr.get("player_card")
        if ov:
            ov.update_data(player=self.players[side] or {"last_name": self.names()[side]},
                           logo=self.event.get("logo", ""), pos=pos)

    def push_player_intro(self, side: int) -> None:
        ov = self.mgr.get("player_intro")
        if ov:
            ov.update_data(player=self.players[side] or {"last_name": self.names()[side]})


def _slug(text: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def template_context(pres: "TennisPresenter", m: TennisMatch, side: int = 0) -> dict:
    """Campos disponíveis nos grafismos personalizados: {player.last_name}, {player_a.age}, {score.points_a}, ...

    `player.*` = o jogador escolhido no painel (A ou B) — para títulos de um só jogador.
    A lista completa aparece no editor de grafismos (tabela de campos) e em docs/GRAFISMOS-PSD.md.
    """
    from broadsport.overlays.draw import flag_path
    from broadsport.overlays.templates import flatten

    from ..data.countries import country_name
    from ..data.database import age_from

    ctx: dict = {}
    names = pres.names()
    for s_, key in ((0, "player_a"), (1, "player_b")):
        pl = dict(pres.players[s_] or {})
        pl.pop("skills", None)
        pl["name"] = f"{pl.get('first_name', '')} {pl.get('last_name', '')}".strip()
        pl["short"] = names[s_] if pl.get("last_name") or pl.get("short_name") else ""
        pl["age"] = age_from(pl.get("birth_date")) or ""
        pl["birth_year"] = (pl.get("birth_date") or "")[:4]
        pl["country_name"] = country_name(pl.get("country_code"), pl.get("nationality"))
        pl["flag_path"] = flag_path(pl.get("country_code", "")) or ""
        pl["seed"] = pres.seeds[s_] if s_ < len(pres.seeds) else ""
        ctx[key] = {k: v for k, v in pl.items() if v not in (None, "")}
    ctx["player"] = ctx["player_b" if side == 1 else "player_a"]
    pts = m.point_labels()
    sc = {"points_a": pts[0], "points_b": pts[1], "sets_a": m.sets_won(0), "sets_b": m.sets_won(1),
          "games_a": m.current_set.games[0], "games_b": m.current_set.games[1], "line": m.score_line(),
          "server": names[m.server], "status": m.game_status(), "winner": names[m.winner] if m.finished else ""}
    for i, st in enumerate(m.sets, 1):
        sc[f"set{i}_a"], sc[f"set{i}_b"] = st.games
    hl = m.highlight()
    sc["highlight"] = f"{hl[0]} {names[hl[1]]}" if hl else ""
    ctx["score"] = sc
    ctx["event"] = dict(pres.event)
    ctx["event"]["vs"] = "" if pres.event.get("logo") else "VS"     # "VS" só quando não há logótipo
    ctx["event"]["sem_logo"] = "" if pres.event.get("logo") else pres.event.get("tournament", "")
    ctx["score"]["title"] = TennisPresenter._result_title(m)
    ctx["duration"] = pres.duration_text()
    try:
        from ..engine.stats import PlayerStats, stat_table

        extra = (PlayerStats(distance_m=pres.movement["distance_m"][0]),
                 PlayerStats(distance_m=pres.movement["distance_m"][1]))
        ctx["stats"] = {_slug(label): {"a": va, "b": vb} for label, va, vb in stat_table(m, None, extra)}
    except Exception:
        pass
    if pres.h2h:
        ctx["h2h"] = {"a": pres.h2h[0], "b": pres.h2h[1]}
    return flatten(ctx)
