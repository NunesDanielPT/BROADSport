"""Grafismos do ténis: marcador, apresentações, estatísticas, mapa de calor, resultado, mensagens.

Cada classe é um grafismo que o operador põe no ar (TAKE) ou tira (CLEAR).
Os dados chegam por update_data(...) a partir do ecrã de trabalho (workspace).
Medidas pensadas para 1080p; `s` faz a escala para outras resoluções.

Lista:
  TennisScorebug        marcador permanente (canto superior esquerdo)
  TennisHighlightBanner BREAK POINT / SET POINT / MATCH POINT (automático)
  TournamentBug         nome do torneio, ronda e campo (canto superior direito)
  PlayerIntro           apresentação de um jogador (terço inferior)
  MatchupCard           apresentação do encontro (os dois jogadores + H2H)
  StatsTable            tabela de estatísticas A vs B
  CourtHeatmap          campo visto de cima com mapa de calor e distância percorrida
  ResultCard            resultado final / resultado de set
  MessageBanner         mensagem livre (Desafio, Interrupção por chuva, Tempo médico...)
  ServeSpeed            velocidade do serviço
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen

from broadsport.overlays.base import Overlay
from broadsport.overlays.draw import logo as draw_logo
from broadsport.overlays.draw import (ALIGN_C, ALIGN_L, ALIGN_R, comparison_bar, country_chip, fit_font, panel,
                                      photo, serve_dot, text, text_width)
from broadsport.overlays.theme import Theme

W = QFont.Weight


# ---------------------------------------------------------------------------
# Marcador
# ---------------------------------------------------------------------------

class TennisScorebug(Overlay):
    id = "scorebug"
    name = "Marcador"
    layer = 50
    slide_px = 0

    def draw(self, p: QPainter, w, h, t: Theme, s):
        d = self.data
        names = d.get("names", ["JOGADOR A", "JOGADOR B"])
        countries = d.get("countries", ["", ""])
        sets = d.get("sets", [])                    # [{"games":[a,b], "tiebreak":[a,b]|None, "winner":0|1|None}]
        pts = d.get("points", ("0", "0"))
        server = d.get("server", 0)
        finished = d.get("finished", False)
        status = d.get("status", "")
        seeds = d.get("seeds", ["", ""])

        x, y = t.pos("scorebug", w, h)
        row_h = 44 * s
        pad = 10 * s
        name_font = t.font(27 * s, W.DemiBold)
        name_w = max(text_width(n, name_font) for n in names) + 8 * s
        seed_font = t.font(17 * s, W.Normal)
        seed_w = max(text_width(sd, seed_font) for sd in seeds) + (6 * s if any(seeds) else 0)
        name_w = max(name_w + seed_w, 170 * s)
        chip_w = 50 * s if any(countries) else 0
        set_w = 40 * s
        pt_w = 64 * s
        dot_w = 22 * s
        total_w = dot_w + chip_w + name_w + pad + set_w * max(1, len(sets)) + (0 if finished else pt_w)
        rect = QRectF(x, y, total_w, row_h * 2)

        panel(p, rect, t.color("panel"), 6 * s)
        # linha divisória
        p.save()
        p.setPen(QPen(t.color("primary_light"), max(1.0, 1.5 * s)))
        p.drawLine(QPointF(x + 6 * s, y + row_h), QPointF(rect.right() - (0 if finished else pt_w) - 4 * s, y + row_h))
        p.restore()

        for side in (0, 1):
            ry = y + side * row_h
            cx = x
            if not finished and server == side:
                serve_dot(p, QPointF(cx + dot_w / 2 + 2 * s, ry + row_h / 2), 5.5 * s, t)
            cx += dot_w
            if chip_w:
                country_chip(p, QRectF(cx, ry + 9 * s, chip_w - 8 * s, row_h - 18 * s), countries[side], t)
                cx += chip_w
            won = finished and d.get("winner") == side
            text(p, QRectF(cx, ry, name_w, row_h), names[side], name_font,
                 t.color("accent") if won else t.color("text"))
            if seeds[side]:
                nx = cx + text_width(names[side], name_font) + 6 * s
                text(p, QRectF(nx, ry + 3 * s, seed_w, row_h), seeds[side], seed_font, t.color("text_muted"))
            cx += name_w + pad
            for i, st in enumerate(sets):
                g = st["games"]
                current = st.get("winner") is None and not finished and i == len(sets) - 1
                won_set = st.get("winner") == side
                col = t.color("text") if (current or won_set) else t.color("text_muted")
                weight = W.Bold if (current or won_set) else W.Normal
                label = f"[{st['tiebreak'][side]}]" if st.get("match_tiebreak") and st.get("tiebreak") else str(g[side])
                cell = QRectF(cx, ry, set_w, row_h)
                if current:
                    panel(p, cell.adjusted(1 * s, 4 * s, -1 * s, -4 * s), t.color("panel_alt"), 3 * s)
                text(p, cell, label, t.font(26 * s, weight), col, ALIGN_C)
                tb = st.get("tiebreak")
                if tb and not st.get("match_tiebreak") and st.get("winner") is not None and st["winner"] != side:
                    text(p, QRectF(cx + set_w * 0.58, ry + 4 * s, set_w * 0.5, row_h * 0.45), str(tb[side]),
                         t.font(14 * s, W.DemiBold), t.color("text_muted"), ALIGN_C)
                cx += set_w
            if not finished:
                cell = QRectF(rect.right() - pt_w, ry, pt_w, row_h)
                panel(p, cell.adjusted(0, 0 if side else 0, 0, 0), t.color("accent"),
                      0)
                text(p, cell, pts[side], t.font(27 * s, W.Bold), t.color("accent_text"), ALIGN_C)
        if not finished:  # cantos arredondados da coluna dos pontos
            pass
        if status in ("tiebreak", "match_tiebreak"):
            label = "SUPER TIE-BREAK" if status == "match_tiebreak" or d.get("tiebreak_target", 7) == 10 else "TIE-BREAK"
            f = t.font(16 * s, W.Bold)
            tw = text_width(label, f) + 20 * s
            tab = QRectF(rect.right() - tw, rect.top() - 26 * s, tw, 24 * s)
            panel(p, tab, t.color("accent"), 4 * s)
            text(p, tab, label, f, t.color("accent_text"), ALIGN_C)


class TennisHighlightBanner(Overlay):
    """Aparece por baixo do marcador. O workspace põe-no/tira-o automaticamente."""
    id = "highlight"
    name = "Break/Set/Match point"
    layer = 49
    slide_px = -20

    def draw(self, p, w, h, t, s):
        label = self.data.get("label", "BREAK POINT")
        name = self.data.get("name", "")
        x, y = t.pos("scorebug", w, h)
        f = t.font(20 * s, W.Bold)
        txt = f"{label}  ·  {name}" if name else label
        tw = text_width(txt, f) + 28 * s
        r = QRectF(x, y + 88 * s + 6 * s, tw, 32 * s)
        panel(p, r, t.color("highlight"), 4 * s)
        text(p, r, txt, f, t.color("highlight_text"), ALIGN_C)


class TournamentBug(Overlay):
    id = "tournament_bug"
    name = "Torneio / Ronda"
    layer = 40

    def draw(self, p, w, h, t, s):
        d = self.data
        title = (d.get("tournament", "") or "TORNEIO").upper()
        sub = " · ".join(x for x in (d.get("round", ""), d.get("court", "")) if x)
        x, y = t.pos("tournament_bug", w, h, (95, 6))
        f1, f2 = t.font(24 * s, W.Bold), t.font(18 * s, W.Normal)
        bh = (70 if sub else 44) * s
        lw = bh * 1.5 if d.get("logo") else 0          # logótipo do evento à esquerda
        bw = max(text_width(title, f1), text_width(sub, f2)) + 36 * s + lw
        r = QRectF(x - bw, y, bw, bh)
        panel(p, r, t.color("panel"), 6 * s)
        panel(p, QRectF(r.left(), r.top(), 6 * s, r.height()), t.color("accent"))
        if lw:
            draw_logo(p, QRectF(r.left() + 12 * s, r.top() + 6 * s, lw - 12 * s, bh - 12 * s), d["logo"])
        tx = r.left() + 18 * s + lw
        text(p, QRectF(tx, r.top() + 6 * s, bw - 24 * s - lw, 34 * s), title, f1, t.color("text"))
        if sub:
            text(p, QRectF(tx, r.top() + 38 * s, bw - 24 * s - lw, 26 * s), sub, f2, t.color("text_muted"))


# ---------------------------------------------------------------------------
# Apresentações
# ---------------------------------------------------------------------------

def initials(pl: dict) -> str:
    return "".join(x[:1] for x in (pl.get("first_name", ""), pl.get("last_name", "")) if x).upper()


def _player_facts(pl: dict) -> list[tuple[str, str]]:
    from ..data.database import age_from

    facts = []
    if pl.get("ranking"):
        facts.append(("RANKING", f"#{pl['ranking']}"))
    age = age_from(pl.get("birth_date"))
    if age:
        facts.append(("IDADE", str(age)))
    if pl.get("height_cm"):
        facts.append(("ALTURA", f"{int(pl['height_cm'])} cm"))
    if pl.get("weight_kg"):
        facts.append(("PESO", f"{int(pl['weight_kg'])} kg"))
    if pl.get("turned_pro"):
        facts.append(("PROFISSIONAL", str(pl["turned_pro"])))
    if pl.get("career_high"):
        facts.append(("MELHOR RANK.", f"#{pl['career_high']}"))
    if pl.get("plays"):
        facts.append(("JOGA", str(pl["plays"])))
    if pl.get("titles"):
        facts.append(("TÍTULOS", str(pl["titles"])))
    return facts


class PlayerIntro(Overlay):
    id = "player_intro"
    name = "Apresentação do jogador"
    layer = 30
    group = "lower"

    def draw(self, p, w, h, t, s):
        pl = self.data.get("player") or {}
        x, y = t.pos("lower_third", w, h, (8, 78))
        facts = _player_facts(pl)[:6]
        photo_w = 150 * s
        bw = max(760 * s, photo_w + 40 * s + 140 * s * max(1, len(facts)))
        bh = 150 * s
        r = QRectF(x, y - bh + 40 * s, bw, bh)
        panel(p, r, t.color("panel"), 8 * s)
        photo(p, QRectF(r.left(), r.top(), photo_w, bh), pl.get("photo_path"), t, 8 * s, initials(pl))
        cx = r.left() + photo_w + 24 * s
        first, last = pl.get("first_name", ""), pl.get("last_name", "")
        text(p, QRectF(cx, r.top() + 10 * s, bw - photo_w - 40 * s, 30 * s), first.upper(),
             t.font(24 * s, W.Normal), t.color("text_muted"))
        name_font = fit_font(t, last.upper(), bw - photo_w - 140 * s, 46 * s, W.Bold)
        text(p, QRectF(cx, r.top() + 36 * s, bw - photo_w - 140 * s, 52 * s), last.upper(), name_font, t.color("text"))
        country_chip(p, QRectF(r.right() - 96 * s, r.top() + 22 * s, 76 * s, 40 * s), pl.get("country_code", ""), t)
        if pl.get("coach"):
            text(p, QRectF(r.right() - 420 * s, r.top() + 66 * s, 400 * s, 24 * s), f"TREINADOR  {pl['coach']}".upper(),
                 t.font(15 * s, W.DemiBold), t.color("text_muted"), ALIGN_R)
        fy = r.top() + 96 * s
        col_w = (bw - photo_w - 40 * s) / max(1, len(facts))
        for i, (label, value) in enumerate(facts):
            fx = cx + i * col_w
            text(p, QRectF(fx, fy - 4 * s, col_w, 20 * s), label, t.font(14 * s, W.DemiBold), t.color("accent"))
            text(p, QRectF(fx, fy + 14 * s, col_w, 32 * s), value, t.font(24 * s, W.DemiBold), t.color("text"))


class MatchupCard(Overlay):
    id = "matchup"
    name = "Apresentação do encontro"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        pa, pb = d.get("player_a") or {}, d.get("player_b") or {}
        bw, bh = 1180 * s, 500 * s
        r = QRectF((w - bw) / 2, (h - bh) / 2 + 40 * s, bw, bh)
        panel(p, r, t.color("panel"), 10 * s)
        head = QRectF(r.left(), r.top(), bw, 60 * s)
        panel(p, head, t.color("primary_light"), 10 * s)
        title = " · ".join(x for x in (d.get("tournament", ""), d.get("round", "")) if x) or "APRESENTAÇÃO"
        text(p, head, title.upper(), t.font(26 * s, W.Bold), t.color("text"), ALIGN_C)

        ph_w, ph_h = 250 * s, 300 * s
        for side, pl in ((0, pa), (1, pb)):
            px = r.left() + 30 * s if side == 0 else r.right() - 30 * s - ph_w
            photo(p, QRectF(px, r.top() + 84 * s, ph_w, ph_h), pl.get("photo_path"), t, 8 * s, initials(pl))
            name = f"{pl.get('first_name', '')} {pl.get('last_name', '')}".strip().upper() or ("JOGADOR A", "JOGADOR B")[side]
            nf = fit_font(t, name, ph_w + 60 * s, 30 * s, W.Bold)
            text(p, QRectF(px - 30 * s, r.top() + 84 * s + ph_h + 12 * s, ph_w + 60 * s, 40 * s), name, nf,
                 t.color("text"), ALIGN_C)
            country_chip(p, QRectF(px + ph_w / 2 - 34 * s, r.top() + 84 * s + ph_h + 58 * s, 68 * s, 34 * s),
                         pl.get("country_code", ""), t)

        # comparação ao centro
        rows = []
        from ..data.database import age_from
        for label, fa, fb in (
            ("RANKING", pa.get("ranking") and f"#{pa['ranking']}", pb.get("ranking") and f"#{pb['ranking']}"),
            ("IDADE", age_from(pa.get("birth_date")), age_from(pb.get("birth_date"))),
            ("ALTURA", pa.get("height_cm") and f"{int(pa['height_cm'])} cm",
             pb.get("height_cm") and f"{int(pb['height_cm'])} cm"),
            ("PESO", pa.get("weight_kg") and f"{int(pa['weight_kg'])} kg", pb.get("weight_kg") and f"{int(pb['weight_kg'])} kg"),
            ("PROFISSIONAL", pa.get("turned_pro"), pb.get("turned_pro")),
            ("MELHOR RANK.", pa.get("career_high") and f"#{pa['career_high']}",
             pb.get("career_high") and f"#{pb['career_high']}"),
            ("JOGA", pa.get("plays"), pb.get("plays")),
            ("TÍTULOS", pa.get("titles"), pb.get("titles")),
        ):
            if fa or fb:
                rows.append((label, str(fa or "—"), str(fb or "—")))
        h2h = d.get("h2h")
        if h2h:
            rows.append(("CONFRONTOS", str(h2h[0]), str(h2h[1])))
        cx0, cx1 = r.left() + 30 * s + ph_w + 20 * s, r.right() - 30 * s - ph_w - 20 * s
        cy = r.top() + 100 * s
        if d.get("logo"):    # logótipo do evento ao centro, por cima da comparação
            if draw_logo(p, QRectF(cx0, r.top() + 72 * s, cx1 - cx0, 90 * s), d["logo"]):
                cy += 80 * s
        rh = min(56 * s, (r.bottom() - 40 * s - cy) / max(1, len(rows)))
        for label, va, vb in rows:
            row = QRectF(cx0, cy, cx1 - cx0, rh - 8 * s)
            panel(p, row, t.color("panel_alt"), 4 * s)
            text(p, row.adjusted(16 * s, 0, 0, 0), va, t.font(26 * s, W.Bold), t.color("text"), ALIGN_L)
            text(p, row, label, t.font(17 * s, W.DemiBold), t.color("accent"), ALIGN_C)
            text(p, row.adjusted(0, 0, -16 * s, 0), vb, t.font(26 * s, W.Bold), t.color("text"), ALIGN_R)
            cy += rh


def _name_box(p: QPainter, r: QRectF, s: float, t) -> None:
    """Caixa de nome do P vs P: cores do tema (mais escura nas pontas) e um traço de destaque em baixo."""
    from PySide6.QtGui import QBrush, QLinearGradient

    g = QLinearGradient(r.topLeft(), r.topRight())
    dark, light = t.color("primary"), t.color("primary_light")
    for pos, col in ((0, dark), (0.12, light), (0.88, light), (1, dark)):
        g.setColorAt(pos, col)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(r, 4 * s, 4 * s)
    p.restore()
    panel(p, QRectF(r.left(), r.bottom() - 4 * s, r.width(), 4 * s), t.color("accent"))


class PlayerVsPlayer(Overlay):
    """Logótipo do evento grande ao centro; por baixo o jogador A (nome + país), "VS" e o jogador B.
    Sem logótipo aparece o nome do torneio. Versão editável: Preparação ▸ Grafismos ▸ Editar."""

    id = "pvp"
    name = "Player vs Player"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        from ..data.countries import country_name

        d = self.data
        logo_r = QRectF(660 * s, 370 * s, 600 * s, 400 * s)
        if not draw_logo(p, logo_r, d.get("logo")):
            title = (d.get("tournament") or "").upper()
            if title:
                text(p, logo_r, title, fit_font(t, title, logo_r.width(), 90 * s, W.Black), t.color("text"), ALIGN_C)
        white = t.color("text")
        for side, x in ((0, 497), (1, 1032)):
            pl = d.get("player_a" if side == 0 else "player_b") or {}
            r = QRectF(x * s, 797 * s, 408 * s, 83 * s)
            _name_box(p, r, s, t)
            name = f"{pl.get('first_name', '')} {pl.get('last_name', '')}".strip() or ("Jogador A", "Jogador B")[side]
            nat = country_name(pl.get("country_code"), pl.get("nationality")) or pl.get("country_code") or ""
            text(p, QRectF(r.left() + 10 * s, r.top() + 6 * s, r.width() - 20 * s, 44 * s), name,
                 fit_font(t, name, r.width() - 20 * s, 32 * s, W.Bold), white, ALIGN_C)
            text(p, QRectF(r.left(), r.top() + 48 * s, r.width(), 28 * s), nat, t.font(21 * s, W.Bold), white,
                 ALIGN_C)
        vs = QRectF(929 * s, 814 * s, 77 * s, 55 * s)
        panel(p, vs, t.color("accent"), 3 * s)
        text(p, vs, "VS", t.font(32 * s, W.Black), t.color("accent_text"), ALIGN_C)


class PlayerCard(Overlay):
    """Ficha do jogador: caixa com barra de destaque (cores do tema), nome ao centro e linhas
    PAÍS / IDADE / NASCIDO EM / ALTURA / PESO / RANKING ATP / PROFISSIONAL DESDE / TREINADOR.
    Versão editável (logótipos, rodapé, cores...): Preparação ▸ Grafismos ▸ Editar."""

    id = "player_card"
    name = "Ficha do jogador"
    layer = 30
    group = "card"

    def draw(self, p, w, h, t, s):
        from ..data.countries import country_name
        from ..data.database import age_from

        if self.data.get("pos") == "right":        # espelhar: a ficha passa para o lado direito
            p.translate((1920 - 2 * 87 - 527) * s, 0)
        pl = self.data.get("player") or {}
        yellow, white = t.color("accent"), t.color("text")       # "yellow" = cor de destaque do tema
        r = QRectF(87 * s, 215 * s, 527 * s, 645 * s)
        panel(p, r, t.color("panel"))
        panel(p, QRectF(r.left(), r.top(), 22 * s, r.height()), yellow)
        draw_logo(p, QRectF(510 * s, 228 * s, 90 * s, 64 * s), self.data.get("logo"))
        name = f"{pl.get('first_name', '')} {pl.get('last_name', '')}".strip() or "Jogador"
        text(p, QRectF(120 * s, 300 * s, 480 * s, 60 * s), name, fit_font(t, name, 460 * s, 38 * s, W.Bold),
             white, ALIGN_C)
        panel(p, QRectF(295 * s, 364 * s, 130 * s, 3 * s), white)
        rows = [("PAÍS", country_name(pl.get("country_code"), pl.get("nationality"))),
                ("IDADE", age_from(pl.get("birth_date"))), ("NASCIDO EM", (pl.get("birth_date") or "")[:4]),
                ("ALTURA", pl.get("height_cm") and f"{int(pl['height_cm'])}cm"),
                ("PESO", pl.get("weight_kg") and f"{int(pl['weight_kg'])}kg"), None,
                ("RANKING", pl.get("ranking")), ("PROFISSIONAL DESDE", pl.get("turned_pro")),
                ("TREINADOR", pl.get("coach"))]
        y = 392 * s
        for row in rows:
            if row is None:
                y += 30 * s
                continue
            lab, val = row
            text(p, QRectF(150 * s, y, 270 * s, 44 * s), lab, t.font(19 * s, W.DemiBold), yellow, ALIGN_L)
            text(p, QRectF(330 * s, y, 260 * s, 44 * s), str(val or "—"), t.font(26 * s, W.Bold), white, ALIGN_R)
            y += 47 * s
        panel(p, QRectF(120 * s, 846 * s, 480 * s, 4 * s), yellow)


# ---------------------------------------------------------------------------
# Estatísticas
# ---------------------------------------------------------------------------

def _num(v: str) -> float:
    v = v.replace("%", "").replace("km", "").replace("m", "").strip()
    if "/" in v:
        v = v.split("/")[0]
    try:
        return float(v)
    except ValueError:
        return 0.0


class StatsTable(Overlay):
    id = "stats"
    name = "Estatísticas"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        rows = d.get("rows", [])
        names = d.get("names", ["A", "B"])
        countries = d.get("countries", ["", ""])
        title = d.get("title", "ESTATÍSTICAS")
        bw = 980 * s
        rh = 50 * s
        head_h = 120 * s
        bh = head_h + rh * len(rows) + 20 * s
        r = QRectF((w - bw) / 2, (h - bh) / 2 + 30 * s, bw, bh)
        panel(p, r, t.color("panel"), 10 * s)
        top = QRectF(r.left(), r.top(), bw, 46 * s)
        panel(p, top, t.color("primary_light"), 10 * s)
        text(p, top, title.upper(), t.font(22 * s, W.Bold), t.color("accent"), ALIGN_C)
        nf = t.font(32 * s, W.Bold)
        ny = r.top() + 54 * s
        for side in (0, 1):
            nr = QRectF(r.left() + 30 * s, ny, bw / 2 - 40 * s, 56 * s) if side == 0 else \
                QRectF(r.center().x() + 10 * s, ny, bw / 2 - 40 * s, 56 * s)
            text(p, nr, names[side], nf, t.color("player_a" if side == 0 else "player_b"),
                 ALIGN_L if side == 0 else ALIGN_R)
        y = r.top() + head_h
        for i, (label, va, vb) in enumerate(rows):
            row = QRectF(r.left() + 20 * s, y, bw - 40 * s, rh - 6 * s)
            if i % 2 == 0:
                panel(p, row, t.color("panel_alt"), 4 * s)
            text(p, row.adjusted(14 * s, 0, 0, 0), va, t.font(28 * s, W.Bold), t.color("text"), ALIGN_L)
            text(p, row, label.upper(), t.font(19 * s, W.DemiBold), t.color("text_muted"), ALIGN_C)
            text(p, row.adjusted(0, 0, -14 * s, 0), vb, t.font(28 * s, W.Bold), t.color("text"), ALIGN_R)
            a, b = _num(va), _num(vb)
            if a or b:
                comparison_bar(p, QRectF(row.left() + 240 * s, row.bottom() - 5 * s, row.width() - 480 * s, 3 * s),
                               a, b, t)
            y += rh
        del countries


# ---------------------------------------------------------------------------
# Campo + mapa de calor (tracking)
# ---------------------------------------------------------------------------

COURT_L, COURT_W, SINGLES_W = 23.77, 10.97, 8.23
SERVICE_FROM_NET = 6.40


def heat_image(grid: np.ndarray, color: QColor) -> QImage:
    """Transforma uma grelha (linhas x colunas) numa imagem semitransparente colorida."""
    g = np.asarray(grid, dtype=np.float32)
    if g.size == 0 or g.max() <= 0:
        return QImage()
    import cv2

    g = cv2.GaussianBlur(g, (0, 0), 1.2)
    g = g / g.max()
    hh, ww = g.shape
    rgba = np.zeros((hh, ww, 4), dtype=np.uint8)
    # gradiente: cor do jogador -> amarelo -> vermelho nas zonas mais usadas
    c = np.array([color.blue(), color.green(), color.red()], dtype=np.float32)
    hot = np.array([0, 60, 255], dtype=np.float32)
    mix = (c[None, None, :] * (1 - g[..., None] ** 2) + hot[None, None, :] * (g[..., None] ** 2))
    alpha = np.clip(g * 1.6, 0, 1) * 210
    rgba[..., :3] = (mix * alpha[..., None] / 255).astype(np.uint8)  # pré-multiplicado
    rgba[..., 3] = alpha.astype(np.uint8)
    img = QImage(rgba.data, ww, hh, ww * 4, QImage.Format.Format_ARGB32_Premultiplied)
    return img.copy()


def draw_court(p: QPainter, r: QRectF, t: Theme, s: float, surround: bool = True) -> None:
    """Campo visto de cima, comprido na horizontal. r = área do campo de pares."""
    if surround:
        panel(p, r.adjusted(-30 * s, -30 * s, 30 * s, 30 * s), t.color("court").darker(130), 6 * s)
    panel(p, r, t.color("court"))
    p.save()
    p.setPen(QPen(t.color("court_lines"), max(1.5, 2.2 * s)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    sx = r.width() / COURT_L
    sy = r.height() / COURT_W
    p.drawRect(r)
    alley = (COURT_W - SINGLES_W) / 2 * sy
    p.drawLine(QPointF(r.left(), r.top() + alley), QPointF(r.right(), r.top() + alley))
    p.drawLine(QPointF(r.left(), r.bottom() - alley), QPointF(r.right(), r.bottom() - alley))
    cx = r.center().x()
    sl = SERVICE_FROM_NET * sx
    p.drawLine(QPointF(cx - sl, r.top() + alley), QPointF(cx - sl, r.bottom() - alley))
    p.drawLine(QPointF(cx + sl, r.top() + alley), QPointF(cx + sl, r.bottom() - alley))
    p.drawLine(QPointF(cx - sl, r.center().y()), QPointF(cx + sl, r.center().y()))
    p.setPen(QPen(t.color("court_lines"), max(2.0, 4 * s)))
    p.drawLine(QPointF(cx, r.top() - 8 * s), QPointF(cx, r.bottom() + 8 * s))  # rede
    p.restore()


class CourtHeatmap(Overlay):
    id = "heatmap"
    name = "Mapa de calor / distância"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        names = d.get("names", ["A", "B"])
        heat = d.get("heatmaps", [None, None])     # grelhas em coordenadas de campo (metade de cada jogador)
        dist = d.get("distance_m", [0.0, 0.0])
        show = d.get("show", [True, True])
        margin_x = d.get("margin_m", (5.0, 3.0))   # área fora das linhas incluída na grelha
        bw, bh = 1240 * s, 640 * s
        r = QRectF((w - bw) / 2, (h - bh) / 2 + 30 * s, bw, bh)
        panel(p, r, t.color("panel"), 10 * s)
        top = QRectF(r.left(), r.top(), bw, 50 * s)
        panel(p, top, t.color("primary_light"), 10 * s)
        text(p, top, d.get("title", "ZONAS DE JOGO E DISTÂNCIA PERCORRIDA"), t.font(22 * s, W.Bold), t.color("accent"),
             ALIGN_C)
        # campo: a grelha cobre o campo + margens (zona atrás da linha de fundo e lateral)
        avail = QRectF(r.left() + 30 * s, top.bottom() + 20 * s, bw - 60 * s, bh - 50 * s - 20 * s - 100 * s)
        total_l, total_w = COURT_L + 2 * margin_x[0], COURT_W + 2 * margin_x[1]
        k = min(avail.width() / total_l, avail.height() / total_w)
        area = QRectF(avail.center().x() - total_l * k / 2, avail.center().y() - total_w * k / 2,
                      total_l * k, total_w * k)
        court = QRectF(area.left() + margin_x[0] * k, area.top() + margin_x[1] * k, COURT_L * k, COURT_W * k)
        panel(p, area, t.color("court").darker(135), 6 * s)
        draw_court(p, court, t, s, surround=False)
        p.save()
        p.setClipRect(area)
        for side in (0, 1):
            g = heat[side] if side < len(heat) else None
            if show[side] and g is not None and len(g):
                img = heat_image(np.asarray(g), t.color("player_a" if side == 0 else "player_b"))
                if not img.isNull():
                    p.drawImage(area, img)
        p.restore()
        # legendas
        for side in (0, 1):
            col = t.color("player_a" if side == 0 else "player_b")
            box = QRectF(r.left() + 30 * s if side == 0 else r.center().x() + 30 * s, r.bottom() - 74 * s,
                         bw / 2 - 60 * s, 56 * s)
            panel(p, QRectF(box.left(), box.top() + 18 * s, 18 * s, 18 * s), col, 9 * s)
            text(p, box.adjusted(30 * s, 0, 0, 0), names[side], t.font(28 * s, W.Bold), t.color("text"))
            dv = dist[side] if side < len(dist) else 0
            dtxt = f"{dv / 1000:.2f} km" if dv >= 1000 else f"{dv:.0f} m"
            text(p, box, dtxt, t.font(28 * s, W.Bold), t.color("accent"), ALIGN_R)


# ---------------------------------------------------------------------------
# Resultado, mensagens, velocidade
# ---------------------------------------------------------------------------

class ResultCard(Overlay):
    id = "result"
    name = "Resultado"
    layer = 30
    group = "center"

    def draw(self, p, w, h, t, s):
        d = self.data
        names = d.get("names", ["A", "B"])
        countries = d.get("countries", ["", ""])
        sets = d.get("sets", [])
        title = d.get("title", "RESULTADO FINAL")
        winner = d.get("winner")
        col_w = 74 * s
        name_w = 520 * s
        bw = 60 * s + name_w + col_w * max(1, len(sets)) + 40 * s
        rh = 80 * s
        bh = 70 * s + rh * 2 + (46 * s if d.get("duration") else 20 * s)
        r = QRectF((w - bw) / 2, h * 0.62 - bh / 2, bw, bh)
        panel(p, r, t.color("panel"), 10 * s)
        top = QRectF(r.left(), r.top(), bw, 54 * s)
        panel(p, top, t.color("accent"), 10 * s)
        text(p, top, title.upper(), t.font(26 * s, W.Bold), t.color("accent_text"), ALIGN_C)
        for side in (0, 1):
            ry = top.bottom() + 8 * s + side * rh
            country_chip(p, QRectF(r.left() + 24 * s, ry + 20 * s, 62 * s, 38 * s), countries[side], t)
            col = t.color("accent") if winner == side else t.color("text")
            text(p, QRectF(r.left() + 104 * s, ry, name_w - 60 * s, rh), names[side], t.font(38 * s, W.Bold), col)
            cx = r.left() + 60 * s + name_w
            for st in sets:
                g = st["games"]
                lbl = f"[{st['tiebreak'][side]}]" if st.get("match_tiebreak") and st.get("tiebreak") else str(g[side])
                strong = st.get("winner") == side
                text(p, QRectF(cx, ry, col_w, rh), lbl, t.font(40 * s, W.Bold if strong else W.Normal),
                     t.color("text") if strong else t.color("text_muted"), ALIGN_C)
                tb = st.get("tiebreak")
                if tb and not st.get("match_tiebreak") and st.get("winner") is not None and st["winner"] != side:
                    text(p, QRectF(cx + col_w * 0.6, ry + 10 * s, col_w * 0.4, 24 * s), str(tb[side]),
                         t.font(18 * s), t.color("text_muted"), ALIGN_C)
                cx += col_w
        if d.get("duration"):
            text(p, QRectF(r.left(), r.bottom() - 44 * s, bw, 36 * s), f"DURAÇÃO  {d['duration']}",
                 t.font(20 * s, W.DemiBold), t.color("text_muted"), ALIGN_C)


class MessageBanner(Overlay):
    id = "message"
    name = "Mensagem"
    layer = 45
    group = "lower"

    def draw(self, p, w, h, t, s):
        msg = (self.data.get("text") or "").upper()
        sub = self.data.get("subtext", "")
        if not msg:
            return
        x, y = t.pos("lower_third", w, h, (8, 78))
        f1, f2 = t.font(36 * s, W.Bold), t.font(22 * s, W.Normal)
        bw = max(text_width(msg, f1), text_width(sub, f2)) + 70 * s
        bh = (96 if sub else 64) * s
        r = QRectF(x, y, bw, bh)
        panel(p, r, t.color("panel"), 6 * s)
        panel(p, QRectF(r.left(), r.top(), 10 * s, bh), t.color("highlight" if self.data.get("alert") else "accent"))
        text(p, QRectF(r.left() + 32 * s, r.top() + 8 * s, bw, 50 * s), msg, f1, t.color("text"))
        if sub:
            text(p, QRectF(r.left() + 32 * s, r.top() + 56 * s, bw, 32 * s), sub, f2, t.color("text_muted"))


class ServeSpeed(Overlay):
    id = "serve_speed"
    name = "Velocidade do serviço"
    layer = 46
    auto_clear_s = 5.0

    def draw(self, p, w, h, t, s):
        kmh = self.data.get("kmh")
        if not kmh:
            return
        name = self.data.get("name", "")
        x, y = t.pos("scorebug", w, h)
        r = QRectF(x, y + 140 * s, 380 * s, 70 * s)
        panel(p, r, t.color("panel"), 6 * s)
        text(p, QRectF(r.left() + 18 * s, r.top() + 6 * s, 350 * s, 24 * s),
             f"VELOCIDADE DO SERVIÇO · {name}".upper(), t.font(14 * s, W.DemiBold), t.color("accent"))
        text(p, QRectF(r.left() + 18 * s, r.top() + 26 * s, 270 * s, 42 * s), f"{int(kmh)} km/h",
             t.font(34 * s, W.Bold), t.color("text"))


ALL_OVERLAYS = [TennisScorebug, TennisHighlightBanner, TournamentBug, PlayerIntro, PlayerCard, MatchupCard,
                PlayerVsPlayer, StatsTable,
                CourtHeatmap, ResultCard, MessageBanner, ServeSpeed]
