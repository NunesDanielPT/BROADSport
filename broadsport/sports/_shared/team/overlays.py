"""Grafismos PARTILHADOS dos desportos de equipa: marcador com relógio, golo, cartão, faltas acumuladas, mensagem."""

from __future__ import annotations

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QFont

from broadsport.overlays.base import Overlay
from broadsport.overlays.draw import ALIGN_C, ALIGN_L, panel, text, text_width

W = QFont.Weight


class TeamScorebug(Overlay):
    id = "scorebug"
    name = "Marcador"
    layer = 50
    slide_px = 0

    def draw(self, p, w, h, t, s):
        d = self.data
        teams = d.get("teams", ["CAS", "FOR"])
        colors = d.get("colors", ["#C8102E", "#1D4ED8"])
        score = d.get("score", (0, 0))
        clock, extra = d.get("clock", "00:00"), d.get("extra", "")
        period = d.get("period_label", "")
        fouls = d.get("fouls")
        x, y = t.pos("scorebug", w, h)
        hgt = 48 * s
        team_w, score_w, clock_w = 96 * s, 84 * s, 112 * s
        total = team_w * 2 + score_w + clock_w
        r = QRectF(x, y, total, hgt)
        panel(p, r, t.color("panel"), 6 * s)
        cx = x
        for i in (0, 1):
            cell = QRectF(cx, y, team_w, hgt)
            panel(p, QRectF(cell.left() + (0 if i == 0 else team_w - 6 * s), y, 6 * s, hgt), QColor(colors[i]))
            text(p, cell, teams[i], t.font(26 * s, W.Bold), t.color("text"), ALIGN_C)
            cx += team_w
            if i == 0:
                sc = QRectF(cx, y, score_w, hgt)
                panel(p, sc, t.color("accent"))
                text(p, sc, f"{score[0]}-{score[1]}", t.font(30 * s, W.Bold), t.color("accent_text"), ALIGN_C)
                cx += score_w
        ck = QRectF(cx, y, clock_w, hgt)
        panel(p, ck, t.color("panel_alt"), 6 * s)
        text(p, ck, clock, t.font(28 * s, W.DemiBold), t.color("text"), ALIGN_C)
        sub_y = y + hgt + 4 * s
        if period:
            f = t.font(16 * s, W.DemiBold)
            pw = text_width(period, f) + 20 * s
            tab = QRectF(x, sub_y, pw, 26 * s)
            panel(p, tab, t.color("panel"), 4 * s)
            text(p, tab, period, f, t.color("text_muted"), ALIGN_C)
        if extra:
            tab = QRectF(ck.left(), sub_y, clock_w, 30 * s)
            panel(p, tab, t.color("highlight"), 4 * s)
            text(p, tab, extra, t.font(20 * s, W.Bold), t.color("highlight_text"), ALIGN_C)
        if fouls:
            f = t.font(16 * s, W.DemiBold)
            label = f"FALTAS  {fouls[0]} · {fouls[1]}"
            fw = text_width(label, f) + 20 * s
            tab = QRectF(x + team_w * 2 + score_w - fw, sub_y, fw, 26 * s)
            panel(p, tab, t.color("panel"), 4 * s)
            text(p, tab, label, f, t.color("text"), ALIGN_C)


class GoalBanner(Overlay):
    id = "goal"
    name = "Golo"
    layer = 40
    group = "lower"
    auto_clear_s = 8.0

    def draw(self, p, w, h, t, s):
        d = self.data
        x, y = t.pos("lower_third", w, h, (8, 78))
        title = d.get("title", "GOLO")
        player = d.get("player", "")
        team = d.get("team", "")
        minute = d.get("minute", "")
        bw, bh = 760 * s, 110 * s
        r = QRectF(x, y, bw, bh)
        panel(p, r, t.color("panel"), 8 * s)
        badge = QRectF(r.left(), r.top(), 190 * s, bh)
        panel(p, badge, QColor(d.get("color", "#D4FF3A")), 8 * s)
        text(p, badge, title, t.font(40 * s, W.Bold), t.color("text"), ALIGN_C)
        text(p, QRectF(badge.right() + 24 * s, r.top() + 10 * s, bw - 240 * s, 52 * s), player.upper() or team,
             t.font(40 * s, W.Bold), t.color("text"), ALIGN_L)
        text(p, QRectF(badge.right() + 24 * s, r.top() + 62 * s, bw - 240 * s, 36 * s),
             " · ".join(x for x in (team, minute) if x), t.font(24 * s, W.Normal), t.color("text_muted"), ALIGN_L)


class CardBanner(GoalBanner):
    id = "card"
    name = "Cartão"


class TeamMessage(Overlay):
    id = "message"
    name = "Mensagem"
    layer = 45
    group = "lower"

    def draw(self, p, w, h, t, s):
        msg = (self.data.get("text") or "").upper()
        if not msg:
            return
        x, y = t.pos("lower_third", w, h, (8, 78))
        f = t.font(36 * s, W.Bold)
        r = QRectF(x, y, text_width(msg, f) + 70 * s, 64 * s)
        panel(p, r, t.color("panel"), 6 * s)
        panel(p, QRectF(r.left(), r.top(), 10 * s, r.height()), t.color("accent"))
        text(p, r.adjusted(32 * s, 0, 0, 0), msg, f, t.color("text"))


ALL_OVERLAYS = [TeamScorebug, GoalBanner, CardBanner, TeamMessage]
