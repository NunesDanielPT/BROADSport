"""Grafismos do futebol — cada um em dois estilos: DETALHADO e SIMPLES.

O estilo escolhe-se na Preparação ▸ Grafismos (data["style"] = "detalhado" | "simples").
Detalhado: logótipos, fotos, cores da equipa, mais informação. Simples: número e nome, limpo.
Todos usam as cores do TEMA mais as cores de cada equipa (base de dados).

Dados comuns (TeamPresenter.push_all): home / away (equipa: name, short, color1, color2, logo, coach),
score, clock, extra, phase, competition, competition_logo, round, stadium, style.
"""

from __future__ import annotations

import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen

from broadsport.overlays.base import Overlay
from broadsport.overlays.draw import (ALIGN_C, ALIGN_L, ALIGN_R, draw_flag, fit_font, flag_path, logo, panel, photo,
                                      text, text_width)

from .formations import positions

W = QFont.Weight


# ---------------------------------------------------------------------------
# ajudas
# ---------------------------------------------------------------------------

def _col(c, fallback="#444444") -> QColor:
    q = QColor(c or fallback)
    return q if q.isValid() else QColor(fallback)


def team_badge(p: QPainter, r: QRectF, team: dict, t, s: float) -> None:
    """Logótipo da equipa, ou um círculo com as cores e as 3 letras se não houver logótipo."""
    if logo(p, r, (team or {}).get("logo")):
        return
    d = min(r.width(), r.height())
    c = QRectF(r.center().x() - d / 2, r.center().y() - d / 2, d, d)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(_col(team.get("color2"), "#FFFFFF"), max(2.0, d * 0.06)))
    p.setBrush(_col(team.get("color1")))
    p.drawEllipse(c)
    p.restore()
    short = (team or {}).get("short") or "?"
    text(p, c, short, t.font(d * 0.3, W.Black), _col(team.get("color2"), "#FFFFFF"), ALIGN_C)


def color_bar(p, r: QRectF, team: dict) -> None:
    panel(p, r, _col(team.get("color1")))


def simple(d: dict) -> bool:
    return d.get("style") == "simples"


def lower_third_box(p, t, s, x, y, w, h, team: dict | None = None):
    r = QRectF(x * s, y * s, w * s, h * s)
    panel(p, r, t.color("panel"), 8 * s)
    if team:
        color_bar(p, QRectF(r.left(), r.top(), 10 * s, r.height()), team)
    return r


def card_icon(p, r: QRectF, color: str) -> None:
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawRoundedRect(r, r.width() * 0.12, r.width() * 0.12)
    p.restore()


YELLOW, RED = "#FFD400", "#E5383B"


# ---------------------------------------------------------------------------
# Marcador
# ---------------------------------------------------------------------------

class FootballScorebug(Overlay):
    id = "scorebug"
    name = "Marcador"
    layer = 50
    slide_px = 0

    def draw(self, p, w, h, t, s):
        d = self.data
        home, away = d.get("home") or {}, d.get("away") or {}
        score = d.get("score", (0, 0))
        clock, extra = d.get("clock", "00:00"), d.get("extra", "")
        reds = d.get("reds", (0, 0))
        x, y = t.pos("scorebug", w, h)
        hgt = 50 * s
        det = not simple(d)
        logo_w = 50 * s if det else 0
        team_w, score_w, clock_w = 92 * s, 96 * s, 104 * s
        total = logo_w * 2 + team_w * 2 + score_w + clock_w
        r = QRectF(x, y, total, hgt)
        panel(p, r, t.color("panel"), 6 * s)
        cx = x
        for i, team in ((0, home), (1, away)):
            if det and i == 0:
                team_badge(p, QRectF(cx + 6 * s, y + 5 * s, logo_w - 12 * s, hgt - 10 * s), team, t, s)
                cx += logo_w
            cell = QRectF(cx, y, team_w, hgt)
            color_bar(p, QRectF(cell.left(), y + hgt - 5 * s, team_w, 5 * s), team)
            text(p, cell, (team.get("short") or ("CAS", "FOR")[i]).upper(), t.font(26 * s, W.Bold), t.color("text"),
                 ALIGN_C)
            for k in range(min(3, reds[i])):          # vermelhos: retângulos pequenos por cima
                card_icon(p, QRectF(cell.left() + 8 * s + k * 12 * s, y - 12 * s, 9 * s, 13 * s), RED)
            cx += team_w
            if i == 0:
                sc = QRectF(cx, y, score_w, hgt)
                panel(p, sc, t.color("accent"))
                text(p, sc, f"{score[0]} - {score[1]}", t.font(30 * s, W.Bold), t.color("accent_text"), ALIGN_C)
                cx += score_w
            if det and i == 1:
                team_badge(p, QRectF(cx + 6 * s, y + 5 * s, logo_w - 12 * s, hgt - 10 * s), team, t, s)
                cx += logo_w
        ck = QRectF(cx, y, clock_w, hgt)
        panel(p, ck, t.color("panel_alt"), 6 * s)
        text(p, ck, clock, t.font(28 * s, W.DemiBold), t.color("text"), ALIGN_C)
        sub_y = y + hgt + 4 * s
        stoppage = d.get("stoppage") or 0
        if extra or stoppage:
            tab = QRectF(ck.left(), sub_y, clock_w, 30 * s)
            panel(p, tab, t.color("highlight"), 4 * s)
            text(p, tab, extra or f"+{stoppage}", t.font(20 * s, W.Bold), t.color("highlight_text"), ALIGN_C)
        phase = d.get("phase_short", "")
        if phase:
            f = t.font(16 * s, W.DemiBold)
            pw = text_width(phase, f) + 20 * s
            tab = QRectF(x, sub_y, pw, 26 * s)
            panel(p, tab, t.color("panel"), 4 * s)
            text(p, tab, phase, f, t.color("text_muted"), ALIGN_C)
        fouls = d.get("fouls")
        if fouls:          # futsal: faltas acumuladas
            f = t.font(15 * s, W.DemiBold)
            for i in (0, 1):
                tab = QRectF(x + logo_w + i * (team_w + score_w + logo_w), sub_y + 30 * s, team_w, 24 * s)
                panel(p, tab, t.color("highlight") if fouls[i] >= d.get("foul_limit", 5) else t.color("panel"), 4 * s)
                text(p, tab, f"FALTAS {fouls[i]}", f, t.color("text"), ALIGN_C)


# ---------------------------------------------------------------------------
# Apresentação do jogo: equipa X vs equipa Y
# ---------------------------------------------------------------------------

class MatchIntro(Overlay):
    id = "match_intro"
    name = "Apresentação do jogo"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        home, away = d.get("home") or {}, d.get("away") or {}
        if simple(d):
            r = lower_third_box(p, t, s, 360, 860, 1200, 120)
            hw = r.width() / 2 - 70 * s
            for i, team in ((0, home), (1, away)):
                cell = QRectF(r.left() + (20 * s if i == 0 else r.width() / 2 + 50 * s), r.top(), hw, 80 * s)
                color_bar(p, QRectF(cell.left(), cell.bottom() - 6 * s, cell.width(), 6 * s), team)
                text(p, cell, (team.get("name") or "").upper(), fit_font(t, team.get("name", "").upper(), hw, 40 * s,
                                                                         W.Bold), t.color("text"), ALIGN_C)
            text(p, QRectF(r.center().x() - 50 * s, r.top(), 100 * s, 80 * s), "VS", t.font(34 * s, W.Black),
                 t.color("accent"), ALIGN_C)
            sub = " · ".join(x for x in (d.get("competition"), d.get("round"), d.get("stadium")) if x)
            text(p, QRectF(r.left(), r.top() + 80 * s, r.width(), 34 * s), sub.upper(), t.font(18 * s, W.DemiBold),
                 t.color("text_muted"), ALIGN_C)
            return
        r = QRectF(260 * s, 200 * s, 1400 * s, 640 * s)
        panel(p, r, t.color("panel"), 14 * s)
        head = QRectF(r.left(), r.top(), r.width(), 90 * s)
        panel(p, head, t.color("primary_light"), 14 * s)
        if not logo(p, QRectF(r.left() + 24 * s, r.top() + 10 * s, 140 * s, 70 * s), d.get("competition_logo")):
            pass
        title = " · ".join(x for x in (d.get("competition"), d.get("round")) if x).upper()
        text(p, head.adjusted(170 * s, 0, -170 * s, 0), title, fit_font(t, title, r.width() - 340 * s, 32 * s, W.Bold),
             t.color("text"), ALIGN_C)
        for i, team in ((0, home), (1, away)):
            cx = r.left() + (r.width() * 0.25 if i == 0 else r.width() * 0.75)
            team_badge(p, QRectF(cx - 150 * s, r.top() + 120 * s, 300 * s, 300 * s), team, t, s)
            name = (team.get("name") or ("Casa", "Fora")[i]).upper()
            text(p, QRectF(cx - 300 * s, r.top() + 440 * s, 600 * s, 60 * s), name,
                 fit_font(t, name, 560 * s, 46 * s, W.Bold), t.color("text"), ALIGN_C)
            color_bar(p, QRectF(cx - 120 * s, r.top() + 506 * s, 240 * s, 6 * s), team)
            if team.get("coach"):
                text(p, QRectF(cx - 300 * s, r.top() + 520 * s, 600 * s, 34 * s), f"TREINADOR  {team['coach']}".upper(),
                     t.font(18 * s, W.DemiBold), t.color("text_muted"), ALIGN_C)
        vs = QRectF(r.center().x() - 60 * s, r.top() + 230 * s, 120 * s, 90 * s)
        panel(p, vs, t.color("accent"), 8 * s)
        text(p, vs, "VS", t.font(48 * s, W.Black), t.color("accent_text"), ALIGN_C)
        sub = " · ".join(x for x in (d.get("stadium"), d.get("date")) if x)
        text(p, QRectF(r.left(), r.bottom() - 60 * s, r.width(), 40 * s), sub.upper(), t.font(20 * s, W.DemiBold),
             t.color("text_muted"), ALIGN_C)


# ---------------------------------------------------------------------------
# Onze inicial / esquema tático
# ---------------------------------------------------------------------------

class LineupPitch(Overlay):
    """data: side (0/1), lineup {formation, starting[], bench[], coach}, team."""

    id = "lineup"
    name = "Onze inicial / esquema"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        team = d.get("team") or {}
        lu = d.get("lineup") or {}
        starting = lu.get("starting") or []
        formation = lu.get("formation", "4-3-3")
        if simple(d):
            self._list(p, t, s, team, lu, formation)
            return
        r = QRectF(160 * s, 110 * s, 1600 * s, 860 * s)
        panel(p, r, t.color("panel"), 14 * s)
        head = QRectF(r.left(), r.top(), r.width(), 96 * s)
        panel(p, head, t.color("primary_light"), 14 * s)
        team_badge(p, QRectF(r.left() + 20 * s, r.top() + 8 * s, 80 * s, 80 * s), team, t, s)
        text(p, QRectF(r.left() + 120 * s, r.top(), 900 * s, 96 * s), (team.get("name") or "").upper(),
             t.font(40 * s, W.Bold), t.color("text"), ALIGN_L)
        text(p, QRectF(r.right() - 420 * s, r.top(), 400 * s, 96 * s), formation, t.font(44 * s, W.Black),
             t.color("accent"), ALIGN_R)
        # campo (vertical: baliza em baixo)
        pitch = QRectF(r.left() + 30 * s, r.top() + 120 * s, 1060 * s, 710 * s)
        self._pitch(p, pitch, s)
        pts = positions(formation)
        color = _col(team.get("color1"))
        ring = _col(team.get("color2"), "#FFFFFF")
        for i, pl in enumerate(starting[:11]):
            px, py = pts[i] if i < len(pts) else (0.5, 0.5)
            cx = pitch.left() + (1 - py) * pitch.width()       # y do ataque -> horizontal
            cy = pitch.bottom() - (0.06 + px * 0.88) * pitch.height()
            rad = 30 * s
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(ring, 4 * s))
            p.setBrush(QColor("#FFD400") if (pl.get("pos") == "GR") else color)
            p.drawEllipse(QPointF(cx, cy), rad, rad)
            p.restore()
            num_col = QColor("#111111") if pl.get("pos") == "GR" else ring
            text(p, QRectF(cx - rad, cy - rad, 2 * rad, 2 * rad), str(pl.get("number", "")),
                 t.font(26 * s, W.Black), num_col, ALIGN_C)
            name = (pl.get("short") or pl.get("name") or "").upper() + (" (C)" if pl.get("captain") else "")
            nr = QRectF(cx - 110 * s, cy + rad + 2 * s, 220 * s, 30 * s)
            nf = fit_font(t, name, 216 * s, 20 * s, W.Bold)
            tw = min(216 * s, text_width(name, nf)) + 14 * s
            panel(p, QRectF(cx - tw / 2, nr.top(), tw, nr.height()), QColor(0, 0, 0, 170), 4 * s)
            text(p, nr, name, nf, QColor("#FFFFFF"), ALIGN_C)
        # suplentes e treinador
        side = QRectF(pitch.right() + 30 * s, pitch.top(), r.right() - pitch.right() - 60 * s, pitch.height())
        text(p, QRectF(side.left(), side.top(), side.width(), 36 * s), "SUPLENTES", t.font(20 * s, W.Bold),
             t.color("accent"), ALIGN_L)
        bench = lu.get("bench") or []
        rh = min(40 * s, (side.height() - 140 * s) / max(1, len(bench)))
        for k, pl in enumerate(bench[:12]):
            yy = side.top() + 44 * s + k * rh
            text(p, QRectF(side.left(), yy, 60 * s, rh), str(pl.get("number", "")), t.font(rh * 0.6, W.Bold),
                 t.color("accent"), ALIGN_R)
            text(p, QRectF(side.left() + 76 * s, yy, side.width() - 76 * s, rh), (pl.get("name") or "").upper(),
                 t.font(rh * 0.5, W.DemiBold), t.color("text"), ALIGN_L)
        coach = lu.get("coach") or team.get("coach")
        if coach:
            cy0 = side.bottom() - 80 * s
            text(p, QRectF(side.left(), cy0, side.width(), 30 * s), "TREINADOR", t.font(18 * s, W.Bold),
                 t.color("accent"), ALIGN_L)
            text(p, QRectF(side.left(), cy0 + 30 * s, side.width(), 44 * s), coach.upper(),
                 fit_font(t, coach.upper(), side.width(), 30 * s, W.Bold), t.color("text"), ALIGN_L)

    @staticmethod
    def _pitch(p, r: QRectF, s: float) -> None:
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor("#2E7D4F"))
        g.setColorAt(1, QColor("#256B43"))
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 8 * s, 8 * s)
        stripe = r.height() / 10
        for k in range(0, 10, 2):
            p.fillRect(QRectF(r.left(), r.top() + k * stripe, r.width(), stripe), QColor(255, 255, 255, 12))
        p.setPen(QPen(QColor(255, 255, 255, 170), 3 * s))
        p.setBrush(Qt.BrushStyle.NoBrush)
        inner = r.adjusted(16 * s, 16 * s, -16 * s, -16 * s)
        p.drawRect(inner)
        p.drawLine(QPointF(inner.left(), inner.top()), QPointF(inner.right(), inner.top()))
        cx = inner.center().x()
        p.drawArc(QRectF(cx - 90 * s, inner.top() - 90 * s, 180 * s, 180 * s), 180 * 16, 180 * 16)
        box_w, box_h = inner.width() * 0.6, inner.height() * 0.22
        p.drawRect(QRectF(cx - box_w / 2, inner.bottom() - box_h, box_w, box_h))
        p.drawRect(QRectF(cx - box_w / 4, inner.bottom() - box_h / 2.6, box_w / 2, box_h / 2.6))
        p.drawArc(QRectF(cx - 80 * s, inner.bottom() - box_h - 50 * s, 160 * s, 100 * s), 0, 180 * 16)
        p.restore()

    @staticmethod
    def _list(p, t, s, team, lu, formation):
        r = QRectF(120 * s, 170 * s, 620 * s, 760 * s)
        panel(p, r, t.color("panel"), 10 * s)
        color_bar(p, QRectF(r.left(), r.top(), r.width(), 8 * s), team)
        text(p, QRectF(r.left() + 24 * s, r.top() + 16 * s, r.width() - 48 * s, 56 * s), (team.get("name") or "").upper(),
             fit_font(t, (team.get("name") or "").upper(), r.width() - 180 * s, 34 * s, W.Bold), t.color("text"), ALIGN_L)
        text(p, QRectF(r.left() + 24 * s, r.top() + 16 * s, r.width() - 48 * s, 56 * s), formation,
             t.font(28 * s, W.Bold), t.color("accent"), ALIGN_R)
        for k, pl in enumerate((lu.get("starting") or [])[:11]):
            yy = r.top() + 90 * s + k * 56 * s
            panel(p, QRectF(r.left() + 20 * s, yy, r.width() - 40 * s, 50 * s), t.color("panel_alt"), 4 * s)
            text(p, QRectF(r.left() + 30 * s, yy, 70 * s, 50 * s), str(pl.get("number", "")), t.font(28 * s, W.Bold),
                 t.color("accent"), ALIGN_C)
            name = (pl.get("name") or "").upper() + ("  (C)" if pl.get("captain") else "")
            text(p, QRectF(r.left() + 110 * s, yy, r.width() - 150 * s, 50 * s), name, t.font(24 * s, W.DemiBold),
                 t.color("text"), ALIGN_L)
        coach = lu.get("coach") or team.get("coach")
        if coach:
            text(p, QRectF(r.left() + 24 * s, r.bottom() - 50 * s, r.width() - 48 * s, 40 * s),
                 f"TREINADOR  {coach}".upper(), t.font(20 * s, W.DemiBold), t.color("text_muted"), ALIGN_L)


# ---------------------------------------------------------------------------
# Rodapés (lower thirds): jogador, treinador, cartão, falta, substituição, golo
# ---------------------------------------------------------------------------

class PlayerLowerThird(Overlay):
    """data: player {number, name, short, pos, role, age, nationality, country_code, photo_path, height_cm}, team."""

    id = "player"
    name = "Jogador"
    layer = 30
    group = "lower"

    def draw(self, p, w, h, t, s):
        d = self.data
        pl, team = d.get("player") or {}, d.get("team") or {}
        if simple(d):
            r = lower_third_box(p, t, s, 140, 870, 760, 100, team)
            text(p, QRectF(r.left() + 24 * s, r.top(), 110 * s, r.height()), str(pl.get("number", "")),
                 t.font(54 * s, W.Black), t.color("accent"), ALIGN_C)
            name = (pl.get("name") or "").upper()
            text(p, QRectF(r.left() + 150 * s, r.top(), r.width() - 170 * s, r.height()), name,
                 fit_font(t, name, r.width() - 170 * s, 44 * s, W.Bold), t.color("text"), ALIGN_L)
            return
        r = lower_third_box(p, t, s, 140, 820, 1100, 170, team)
        photo(p, QRectF(r.left() + 10 * s, r.top(), 150 * s, r.height()), pl.get("photo_path"), t, 0,
              str(pl.get("number", "")))
        nx = r.left() + 180 * s
        text(p, QRectF(nx, r.top() + 12 * s, 110 * s, 90 * s), str(pl.get("number", "")), t.font(70 * s, W.Black),
             _col(team.get("color1")) if team.get("color1") else t.color("accent"), ALIGN_L)
        name = (pl.get("name") or "").upper()
        text(p, QRectF(nx + 120 * s, r.top() + 14 * s, 620 * s, 60 * s), name,
             fit_font(t, name, 620 * s, 46 * s, W.Bold), t.color("text"), ALIGN_L)
        bits = [pl.get("role") or {"GR": "Guarda-redes", "DEF": "Defesa", "MED": "Médio", "AVA": "Avançado"}.get(
            pl.get("pos", ""), "")]
        if pl.get("age"):
            bits.append(f"{pl['age']} anos")
        if pl.get("height_cm"):
            bits.append(f"{pl['height_cm']} cm")
        text(p, QRectF(nx + 120 * s, r.top() + 76 * s, 620 * s, 34 * s), "  ·  ".join(b for b in bits if b).upper(),
             t.font(20 * s, W.DemiBold), t.color("accent"), ALIGN_L)
        nat = pl.get("nationality") or ""
        fp = flag_path(pl.get("country_code", ""))
        if fp:
            draw_flag(p, QRectF(nx + 120 * s, r.top() + 118 * s, 54 * s, 36 * s), fp, 3 * s)
        text(p, QRectF(nx + (184 if fp else 120) * s, r.top() + 116 * s, 500 * s, 40 * s), nat.upper(),
             t.font(20 * s, W.DemiBold), t.color("text_muted"), ALIGN_L)
        team_badge(p, QRectF(r.right() - 150 * s, r.top() + 20 * s, 130 * s, 130 * s), team, t, s)


class CoachLowerThird(Overlay):
    id = "coach"
    name = "Treinador"
    layer = 30
    group = "lower"

    def draw(self, p, w, h, t, s):
        d = self.data
        team = d.get("team") or {}
        name = (d.get("name") or team.get("coach") or "").upper()
        r = lower_third_box(p, t, s, 140, 860, 900 if not simple(d) else 760, 120, team)
        x0 = r.left() + 24 * s
        if not simple(d):
            if not photo(p, QRectF(r.left() + 10 * s, r.top(), 110 * s, r.height()), d.get("photo"), t, 0, ""):
                team_badge(p, QRectF(r.left() + 20 * s, r.top() + 15 * s, 90 * s, 90 * s), team, t, s)
            x0 = r.left() + 140 * s
        text(p, QRectF(x0, r.top() + 10 * s, r.right() - x0 - 20 * s, 60 * s), name,
             fit_font(t, name, r.right() - x0 - 20 * s, 44 * s, W.Bold), t.color("text"), ALIGN_L)
        text(p, QRectF(x0, r.top() + 70 * s, r.right() - x0 - 20 * s, 36 * s),
             f"TREINADOR · {(team.get('name') or '').upper()}", t.font(20 * s, W.DemiBold), t.color("accent"), ALIGN_L)


class CardLowerThird(Overlay):
    """data: card "yellow" | "second_yellow" | "red", player, team, minute."""

    id = "card"
    name = "Cartão"
    layer = 32
    group = "lower"
    auto_clear_s = 8.0

    def draw(self, p, w, h, t, s):
        d = self.data
        pl, team = d.get("player") or {}, d.get("team") or {}
        kind = d.get("card", "yellow")
        r = lower_third_box(p, t, s, 140, 860, 900 if not simple(d) else 760, 110, team)
        cx = r.left() + 30 * s
        if kind == "second_yellow":
            card_icon(p, QRectF(cx, r.top() + 18 * s, 48 * s, 70 * s), YELLOW)
            card_icon(p, QRectF(cx + 22 * s, r.top() + 24 * s, 48 * s, 70 * s), RED)
            cx += 26 * s
        else:
            card_icon(p, QRectF(cx, r.top() + 20 * s, 48 * s, 70 * s), YELLOW if kind == "yellow" else RED)
        x0 = cx + 76 * s
        label = {"yellow": "CARTÃO AMARELO", "second_yellow": "2.º AMARELO — EXPULSO", "red": "CARTÃO VERMELHO"}[kind]
        name = f"{pl.get('number', '')}  {(pl.get('name') or '').upper()}".strip()
        text(p, QRectF(x0, r.top() + 8 * s, r.right() - x0 - 150 * s, 56 * s), name,
             fit_font(t, name, r.right() - x0 - 150 * s, 40 * s, W.Bold), t.color("text"), ALIGN_L)
        text(p, QRectF(x0, r.top() + 62 * s, r.right() - x0 - 150 * s, 36 * s),
             f"{label}  {d.get('minute', '')}", t.font(20 * s, W.Bold),
             QColor(YELLOW) if kind == "yellow" else QColor(RED), ALIGN_L)
        if not simple(d):
            team_badge(p, QRectF(r.right() - 120 * s, r.top() + 10 * s, 90 * s, 90 * s), team, t, s)


class FoulLowerThird(Overlay):
    id = "foul"
    name = "Falta"
    layer = 31
    group = "lower"
    auto_clear_s = 6.0

    def draw(self, p, w, h, t, s):
        d = self.data
        pl, team = d.get("player") or {}, d.get("team") or {}
        r = lower_third_box(p, t, s, 140, 870, 760, 100, team)
        tag = QRectF(r.left() + 24 * s, r.top() + 26 * s, 130 * s, 48 * s)
        panel(p, tag, t.color("highlight"), 6 * s)
        text(p, tag, "FALTA", t.font(24 * s, W.Black), t.color("highlight_text"), ALIGN_C)
        name = f"{pl.get('number', '')}  {(pl.get('name') or '').upper()}".strip()
        extra = f"   {d.get('count')}.ª falta" if d.get("count") and not simple(d) else ""
        text(p, QRectF(r.left() + 176 * s, r.top(), r.width() - 196 * s, r.height()), name + extra,
             fit_font(t, name + extra, r.width() - 196 * s, 36 * s, W.Bold), t.color("text"), ALIGN_L)


class SubstitutionLowerThird(Overlay):
    """data: out, inn (jogadores), team, minute."""

    id = "substitution"
    name = "Substituição"
    layer = 31
    group = "lower"
    auto_clear_s = 9.0

    def draw(self, p, w, h, t, s):
        d = self.data
        team = d.get("team") or {}
        r = lower_third_box(p, t, s, 140, 820, 980 if not simple(d) else 820, 170, team)
        x0 = r.left() + 34 * s
        if not simple(d):
            team_badge(p, QRectF(r.right() - 140 * s, r.top() + 20 * s, 120 * s, 120 * s), team, t, s)
        for k, (pl, arrow, col) in enumerate(((d.get("inn") or {}, "▲", "#2ECC71"), (d.get("out") or {}, "▼", RED))):
            yy = r.top() + 14 * s + k * 74 * s
            text(p, QRectF(x0, yy, 50 * s, 66 * s), arrow, t.font(34 * s, W.Black), QColor(col), ALIGN_C)
            text(p, QRectF(x0 + 60 * s, yy, 90 * s, 66 * s), str(pl.get("number", "")), t.font(40 * s, W.Black),
                 t.color("accent"), ALIGN_C)
            name = (pl.get("name") or "").upper()
            text(p, QRectF(x0 + 160 * s, yy, 600 * s, 66 * s), name, fit_font(t, name, 600 * s, 38 * s, W.Bold),
                 t.color("text") if k == 0 else t.color("text_muted"), ALIGN_L)


class GoalGraphic(Overlay):
    """data: player, team, minute, kind (goal / penalty_goal / own_goal), score."""

    id = "goal"
    name = "Golo"
    layer = 33
    group = "lower"
    auto_clear_s = 10.0

    def draw(self, p, w, h, t, s):
        d = self.data
        pl, team = d.get("player") or {}, d.get("team") or {}
        score = d.get("score", (0, 0))
        kind = d.get("kind", "goal")
        word = {"own_goal": "AUTOGOLO", "penalty_goal": "GOLO DE PENÁLTI"}.get(kind, "GOLO")
        if simple(d):
            r = lower_third_box(p, t, s, 140, 860, 900, 120, team)
            tag = QRectF(r.left() + 24 * s, r.top() + 30 * s, 150 * s, 60 * s)
            panel(p, tag, t.color("accent"), 6 * s)
            text(p, tag, "GOLO", t.font(30 * s, W.Black), t.color("accent_text"), ALIGN_C)
            name = f"{pl.get('number', '')}  {(pl.get('name') or '').upper()}  {d.get('minute', '')}".strip()
            text(p, QRectF(r.left() + 196 * s, r.top(), r.width() - 216 * s, r.height()), name,
                 fit_font(t, name, r.width() - 216 * s, 38 * s, W.Bold), t.color("text"), ALIGN_L)
            return
        r = QRectF(260 * s, 760 * s, 1400 * s, 230 * s)
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0, _col(team.get("color1")))
        g.setColorAt(0.55, t.color("primary"))
        g.setColorAt(1, t.color("primary"))
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, 12 * s, 12 * s)
        p.restore()
        team_badge(p, QRectF(r.left() + 30 * s, r.top() + 25 * s, 180 * s, 180 * s), team, t, s)
        text(p, QRectF(r.left() + 240 * s, r.top() + 10 * s, 700 * s, 110 * s), word,
             fit_font(t, word, 700 * s, 96 * s, W.Black), t.color("accent"), ALIGN_L)
        name = f"{pl.get('number', '')}  {(pl.get('name') or '').upper()}".strip()
        text(p, QRectF(r.left() + 244 * s, r.top() + 124 * s, 700 * s, 56 * s), name,
             fit_font(t, name, 700 * s, 42 * s, W.Bold), t.color("text"), ALIGN_L)
        text(p, QRectF(r.left() + 244 * s, r.top() + 176 * s, 700 * s, 40 * s), d.get("minute", ""),
             t.font(28 * s, W.DemiBold), t.color("text_muted"), ALIGN_L)
        sc = QRectF(r.right() - 400 * s, r.top() + 45 * s, 360 * s, 140 * s)
        panel(p, sc, t.color("panel_alt"), 10 * s)
        home, away = d.get("home") or {}, d.get("away") or {}
        text(p, sc, f"{score[0]} - {score[1]}", t.font(76 * s, W.Black), t.color("text"), ALIGN_C)
        text(p, QRectF(sc.left(), sc.bottom() + 2 * s, sc.width() / 2, 30 * s), (home.get("short") or "").upper(),
             t.font(20 * s, W.Bold), t.color("text_muted"), ALIGN_C)
        text(p, QRectF(sc.center().x(), sc.bottom() + 2 * s, sc.width() / 2, 30 * s), (away.get("short") or "").upper(),
             t.font(20 * s, W.Bold), t.color("text_muted"), ALIGN_C)


# ---------------------------------------------------------------------------
# Equipa de arbitragem, patrocinadores, compensação, replay, VAR
# ---------------------------------------------------------------------------

class OfficialsCard(Overlay):
    """data: referee, assistant1, assistant2, fourth, var, avar."""

    id = "officials"
    name = "Equipa de arbitragem"
    layer = 30
    group = "lower"

    def draw(self, p, w, h, t, s):
        d = self.data
        rows = [("ÁRBITRO", d.get("referee")), ("ÁRBITRO ASSISTENTE 1", d.get("assistant1")),
                ("ÁRBITRO ASSISTENTE 2", d.get("assistant2")), ("4.º ÁRBITRO", d.get("fourth")),
                ("VAR", d.get("var")), ("AVAR", d.get("avar"))]
        rows = [r for r in rows if r[1]] or [("ÁRBITRO", "—")]
        if simple(d):
            rows = rows[:1]
        r = QRectF(140 * s, (990 - 60 - 52 * len(rows)) * s, 820 * s, (60 + 52 * len(rows)) * s)
        panel(p, r, t.color("panel"), 8 * s)
        text(p, QRectF(r.left() + 24 * s, r.top() + 8 * s, r.width(), 44 * s), "EQUIPA DE ARBITRAGEM",
             t.font(22 * s, W.Bold), t.color("accent"), ALIGN_L)
        for k, (role, name) in enumerate(rows):
            yy = r.top() + 56 * s + k * 52 * s
            text(p, QRectF(r.left() + 24 * s, yy, 300 * s, 46 * s), role, t.font(17 * s, W.DemiBold),
                 t.color("text_muted"), ALIGN_L)
            text(p, QRectF(r.left() + 330 * s, yy, r.width() - 350 * s, 46 * s), (name or "").upper(),
                 t.font(28 * s, W.Bold), t.color("text"), ALIGN_L)


class SponsorBug(Overlay):
    """Patrocinadores: os logótipos vão rodando no canto (data: logos [caminhos], seconds)."""

    id = "sponsors"
    name = "Patrocinadores"
    layer = 20

    def anim_key(self, now, duration):
        logos = self.data.get("logos") or []
        per = max(2.0, float(self.data.get("seconds", 6)))
        return (super().anim_key(now, duration), int(time.time() / per) % max(1, len(logos)))

    def draw(self, p, w, h, t, s):
        logos = self.data.get("logos") or []
        if not logos:
            return
        per = max(2.0, float(self.data.get("seconds", 6)))
        cur = logos[int(time.time() / per) % len(logos)]
        r = QRectF(w - 340 * s, h - 160 * s, 280 * s, 100 * s)
        panel(p, r, QColor(255, 255, 255, 235), 8 * s)
        logo(p, r.adjusted(14 * s, 10 * s, -14 * s, -10 * s), cur)


class StoppageBoard(Overlay):
    """Placa do 4.º árbitro: +N minutos."""

    id = "stoppage"
    name = "Tempo de compensação"
    layer = 45
    auto_clear_s = 12.0

    def draw(self, p, w, h, t, s):
        n = self.data.get("minutes", 0)
        x, y = t.pos("scorebug", w, h)
        r = QRectF(x, y + 96 * s, 300 * s, 120 * s)
        panel(p, r, QColor("#111111"), 10 * s)
        text(p, QRectF(r.left(), r.top() + 6 * s, r.width(), 30 * s), "COMPENSAÇÃO", t.font(18 * s, W.Bold),
             t.color("text_muted"), ALIGN_C)
        text(p, QRectF(r.left(), r.top() + 30 * s, r.width(), 86 * s), f"+{n}", t.font(70 * s, W.Black),
             QColor("#3BFF6B"), ALIGN_C)


class ReplayBug(Overlay):
    id = "replay"
    name = "Replay"
    layer = 60
    slide_px = 0

    def draw(self, p, w, h, t, s):
        r = QRectF(w - 300 * s, 54 * s, 240 * s, 64 * s)
        panel(p, r, t.color("panel"), 8 * s)
        panel(p, QRectF(r.left(), r.top(), 10 * s, r.height()), t.color("highlight"))
        blink = int(time.time() * 2) % 2 == 0
        dot = QRectF(r.left() + 26 * s, r.center().y() - 9 * s, 18 * s, 18 * s)
        if blink:
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(t.color("highlight"))
            p.drawEllipse(dot)
            p.restore()
        text(p, QRectF(dot.right() + 12 * s, r.top(), r.width() - 70 * s, r.height()), "REPLAY",
             t.font(32 * s, W.Black), t.color("text"), ALIGN_L)

    def anim_key(self, now, duration):
        return (super().anim_key(now, duration), int(time.time() * 2) % 2)


class VarCheck(Overlay):
    """data: check (ex.: "POSSÍVEL PENÁLTI"), decision (vazio enquanto verifica)."""

    id = "var"
    name = "VAR"
    layer = 46

    def draw(self, p, w, h, t, s):
        d = self.data
        x, y = t.pos("scorebug", w, h)
        r = QRectF(x, y + 96 * s, 560 * s, 96 * s)
        panel(p, r, QColor("#111111"), 8 * s)
        tag = QRectF(r.left() + 14 * s, r.top() + 14 * s, 110 * s, 68 * s)
        panel(p, tag, QColor("#FFFFFF"), 6 * s)
        text(p, tag, "VAR", t.font(34 * s, W.Black), QColor("#111111"), ALIGN_C)
        dec = d.get("decision") or ""
        top = "DECISÃO" if dec else "A VERIFICAR"
        text(p, QRectF(tag.right() + 20 * s, r.top() + 8 * s, 400 * s, 34 * s), top, t.font(18 * s, W.Bold),
             t.color("accent"), ALIGN_L)
        val = (dec or d.get("check") or "").upper()
        text(p, QRectF(tag.right() + 20 * s, r.top() + 40 * s, 410 * s, 50 * s), val, fit_font(t, val, 410 * s, 32 * s,
                                                                                               W.Bold),
             QColor("#FFFFFF"), ALIGN_L)


# ---------------------------------------------------------------------------
# Resultado (intervalo / final), estatísticas, penáltis
# ---------------------------------------------------------------------------

class ResultCard(Overlay):
    """data: title, score, scorers [[...], [...]], home, away, competition."""

    id = "result"
    name = "Resultado (intervalo / final)"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        home, away = d.get("home") or {}, d.get("away") or {}
        score = d.get("score", (0, 0))
        scorers = d.get("scorers") or [[], []]
        simple_ = simple(d)
        hgt = 300 if simple_ else 300 + 34 * max(len(scorers[0]), len(scorers[1]), 1)
        r = QRectF(360 * s, (540 - hgt / 2) * s, 1200 * s, hgt * s)
        panel(p, r, t.color("panel"), 12 * s)
        head = QRectF(r.left(), r.top(), r.width(), 70 * s)
        panel(p, head, t.color("primary_light"), 12 * s)
        text(p, head, (d.get("title") or "RESULTADO").upper(), t.font(30 * s, W.Bold), t.color("text"), ALIGN_C)
        mid = r.top() + 80 * s
        for i, team in ((0, home), (1, away)):
            cx = r.left() + (r.width() * 0.22 if i == 0 else r.width() * 0.78)
            if not simple_:
                team_badge(p, QRectF(cx - 70 * s, mid + 10 * s, 140 * s, 140 * s), team, t, s)
            name = (team.get("name") or "").upper()
            nw = 480 if not simple_ else 380          # no simples o nome fica ao lado do resultado
            ncx = cx if not simple_ else r.left() + (r.width() * (0.175 if i == 0 else 0.825))
            text(p, QRectF(ncx - nw / 2 * s, mid + (156 if not simple_ else 75) * s, nw * s, 50 * s), name,
                 fit_font(t, name, (nw - 20) * s, 34 * s, W.Bold), t.color("text"), ALIGN_C)
        sc = QRectF(r.center().x() - 160 * s, mid + 30 * s, 320 * s, 140 * s)
        panel(p, sc, t.color("accent"), 10 * s)
        text(p, sc, f"{score[0]} - {score[1]}", t.font(84 * s, W.Black), t.color("accent_text"), ALIGN_C)
        if d.get("shootout"):
            text(p, QRectF(sc.left(), sc.bottom(), sc.width(), 36 * s), f"({d['shootout']} g.p.)",
                 t.font(22 * s, W.Bold), t.color("text_muted"), ALIGN_C)
        if not simple_:
            y0 = mid + 220 * s
            for i in (0, 1):
                for k, line in enumerate(scorers[i][:8]):
                    rr = QRectF(r.left() + 30 * s + (r.width() / 2) * i, y0 + k * 34 * s, r.width() / 2 - 60 * s, 34 * s)
                    text(p, rr, "⚽ " + line, t.font(20 * s, W.DemiBold), t.color("text"),
                         ALIGN_L if i == 0 else ALIGN_R)


class FootballStats(Overlay):
    """data: rows [(rótulo, casa, fora)], home, away, title."""

    id = "stats"
    name = "Estatísticas"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        rows = d.get("rows") or []
        home, away = d.get("home") or {}, d.get("away") or {}
        rh = 58
        r = QRectF(460 * s, (540 - (110 + rh * len(rows)) / 2) * s, 1000 * s, (110 + rh * len(rows)) * s)
        panel(p, r, t.color("panel"), 12 * s)
        head = QRectF(r.left(), r.top(), r.width(), 90 * s)
        for i, team in ((0, home), (1, away)):
            if not simple(d):
                team_badge(p, QRectF(r.left() + 20 * s if i == 0 else r.right() - 90 * s, r.top() + 10 * s, 70 * s,
                                     70 * s), team, t, s)
            text(p, QRectF(r.left() + (110 if i == 0 else 500) * s, r.top(), 390 * s, 90 * s),
                 (team.get("short") or "").upper(), t.font(34 * s, W.Bold), t.color("text"),
                 ALIGN_L if i == 0 else ALIGN_R)
        text(p, head, (d.get("title") or "ESTATÍSTICAS").upper(), t.font(22 * s, W.Bold), t.color("accent"), ALIGN_C)
        for k, (label, va, vb) in enumerate(rows):
            yy = r.top() + 100 * s + k * rh * s
            row = QRectF(r.left() + 20 * s, yy, r.width() - 40 * s, (rh - 8) * s)
            panel(p, row, t.color("panel_alt"), 4 * s)
            text(p, row.adjusted(20 * s, 0, 0, 0), str(va), t.font(28 * s, W.Bold), t.color("text"), ALIGN_L)
            text(p, row, label.upper(), t.font(18 * s, W.DemiBold), t.color("text_muted"), ALIGN_C)
            text(p, row.adjusted(0, 0, -20 * s, 0), str(vb), t.font(28 * s, W.Bold), t.color("text"), ALIGN_R)
            if not simple(d):
                try:
                    a, b = float(str(va).rstrip("%")), float(str(vb).rstrip("%"))
                except ValueError:
                    continue
                tot = a + b
                if tot > 0:
                    bar = QRectF(row.left(), row.bottom() - 5 * s, row.width(), 5 * s)
                    panel(p, QRectF(bar.left(), bar.top(), bar.width() * a / tot, bar.height()),
                          _col(home.get("color1")))
                    panel(p, QRectF(bar.left() + bar.width() * a / tot, bar.top(), bar.width() * b / tot,
                                    bar.height()), _col(away.get("color1")))


class ShootoutCard(Overlay):
    """data: kicks [[True, False...], [...]], home, away, total (5)."""

    id = "shootout"
    name = "Penáltis (desempate)"
    layer = 40
    group = "lower"

    def draw(self, p, w, h, t, s):
        d = self.data
        kicks = d.get("kicks") or [[], []]
        total = max(int(d.get("total", 5)), len(kicks[0]), len(kicks[1]))
        r = QRectF(460 * s, 800 * s, 1000 * s, 190 * s)
        panel(p, r, t.color("panel"), 10 * s)
        for i, team in ((0, d.get("home") or {}), (1, d.get("away") or {})):
            yy = r.top() + 20 * s + i * 80 * s
            team_badge(p, QRectF(r.left() + 20 * s, yy, 70 * s, 70 * s), team, t, s)
            text(p, QRectF(r.left() + 100 * s, yy, 140 * s, 70 * s), (team.get("short") or "").upper(),
                 t.font(30 * s, W.Bold), t.color("text"), ALIGN_L)
            for k in range(total):
                c = QRectF(r.left() + 260 * s + k * 62 * s, yy + 12 * s, 46 * s, 46 * s)
                p.save()
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                if k < len(kicks[i]):
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor("#2ECC71") if kicks[i][k] else QColor(RED))
                else:
                    p.setPen(QPen(QColor("#5A6B85"), 3 * s))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(c)
                p.restore()
            text(p, QRectF(r.right() - 120 * s, yy, 100 * s, 70 * s), str(sum(kicks[i])), t.font(48 * s, W.Black),
                 t.color("accent"), ALIGN_R)


class MessageBanner(Overlay):
    id = "message"
    name = "Mensagem"
    layer = 30
    group = "lower"

    def draw(self, p, w, h, t, s):
        d = self.data
        r = QRectF(360 * s, 880 * s, 1200 * s, 110 * s)
        panel(p, r, t.color("panel"), 10 * s)
        txt = (d.get("text") or "").upper()
        text(p, QRectF(r.left(), r.top() + 8 * s, r.width(), 64 * s), txt, fit_font(t, txt, r.width() - 40 * s, 44 * s,
                                                                                    W.Bold), t.color("text"), ALIGN_C)
        if d.get("subtext"):
            text(p, QRectF(r.left(), r.top() + 66 * s, r.width(), 36 * s), d["subtext"], t.font(22 * s, W.Normal),
                 t.color("text_muted"), ALIGN_C)


ALL_OVERLAYS = [FootballScorebug, MatchIntro, LineupPitch, PlayerLowerThird, CoachLowerThird, CardLowerThird,
                FoulLowerThird, SubstitutionLowerThird, GoalGraphic, OfficialsCard, SponsorBug, StoppageBoard,
                ReplayBug, VarCheck, ResultCard, FootballStats, ShootoutCard, MessageBanner]

