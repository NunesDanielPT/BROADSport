"""Relatório do jogo de futebol em PDF: resultado, marcadores, onzes, substituições, cartões,
estatísticas e todos os lances pela ordem (Preparação ▸ jogo terminado ▸ Exportar relatório PDF)."""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

from .data.database import FootballDatabase
from .engine.match import AWAY, HOME, KINDS, FootballMatch, pdesc

CSS = """
body { font-family: 'Segoe UI', 'DejaVu Sans', Arial; font-size: 9.5pt; color: #111; }
h1 { font-size: 20pt; margin: 0; color: #0B1F3A; }
h2 { font-size: 13pt; margin-top: 14px; margin-bottom: 4px; color: #0B1F3A; border-bottom: 1px solid #0B1F3A; }
.muted { color: #666; }
table { border-collapse: collapse; }
th { background: #0B1F3A; color: white; padding: 4px 8px; text-align: left; }
td { padding: 3px 8px; border-bottom: 1px solid #DDD; vertical-align: top; }
.big { font-size: 22pt; font-weight: bold; }
.del { color: #999; text-decoration: line-through; }
"""


def _e(v) -> str:
    return html.escape(str(v if v is not None else ""))


def build_html(db: FootballDatabase, uid: str) -> str:
    row = db.get_match(uid)
    if not row:
        raise ValueError("Jogo não encontrado")
    s = row.get("setup") or {}
    data = row.get("data") or {}
    m = FootballMatch.from_dict(data) if data.get("rules") else FootballMatch()
    if not data.get("rules"):
        m.lineups = s.get("lineups") or m.lineups
    teams = [db.get_team(row.get("home_id")) or {"name": "Casa"}, db.get_team(row.get("away_id")) or {"name": "Fora"}]
    names = [t.get("name") for t in teams]
    sc = m.score()
    so = m.shootout()
    out = [f"<html><head><style>{CSS}</style></head><body>"]
    title = " · ".join(x for x in (s.get("competition"), s.get("round")) if x) or "Jogo de futebol"
    out.append(f"<h1>{_e(title)}</h1><p class='muted'>{_e(s.get('stadium') or '')} &nbsp; {_e(s.get('date') or '')}"
               f" &nbsp; Árbitro: {_e(s.get('referee') or '—')} &nbsp; VAR: {_e(s.get('var') or '—')}</p>")
    out.append("<table width='100%'><tr>"
               f"<td width='40%' align='right'><span class='big'>{_e(names[0])}</span></td>"
               f"<td width='20%' align='center'><span class='big'>{sc[0]} - {sc[1]}</span>"
               + (f"<br>({sum(so[0])}-{sum(so[1])} g.p.)" if so[0] or so[1] else "") +
               f"</td><td width='40%'><span class='big'>{_e(names[1])}</span></td></tr>"
               f"<tr><td align='right'>{'<br>'.join(_e(x) for x in m.scorers(HOME))}</td><td></td>"
               f"<td>{'<br>'.join(_e(x) for x in m.scorers(AWAY))}</td></tr></table>")

    out.append("<h2>Onzes iniciais</h2><table width='100%'><tr>")
    for side in (HOME, AWAY):
        lu = m.lineups[side] or {}
        rows = "".join(f"<tr><td>{_e(p.get('number'))}</td><td>{_e(p.get('name'))}"
                       f"{' (C)' if p.get('captain') else ''}</td></tr>" for p in lu.get("starting", []))
        bench = ", ".join(f"{p.get('number')} {p.get('short') or p.get('name')}" for p in lu.get("bench", []))
        out.append(f"<td width='50%'><b>{_e(names[side])}</b> ({_e(lu.get('formation', ''))})"
                   f"<table width='100%'>{rows}</table><p class='muted'>Suplentes: {_e(bench)}<br>"
                   f"Treinador: {_e(lu.get('coach') or teams[side].get('coach') or '—')}</p></td>")
    out.append("</tr></table>")

    out.append("<h2>Estatísticas</h2><table width='100%'>"
               f"<tr><th>{_e(names[0])}</th><th style='text-align:center'></th>"
               f"<th style='text-align:right'>{_e(names[1])}</th></tr>")
    for label, a, b in m.stats():
        out.append(f"<tr><td>{_e(a)}</td><td align='center' class='muted'>{_e(label)}</td>"
                   f"<td align='right'>{_e(b)}</td></tr>")
    out.append("</table>")

    out.append("<h2>Lances</h2><table width='100%'><tr><th>Minuto</th><th>Equipa</th><th>Lance</th>"
               "<th>Jogador</th></tr>")
    for e in m.events:
        who = pdesc(e.player) + (f" ⇄ {pdesc(e.player2)}" if e.player2 else "")
        cls = " class='del'" if e.deleted else ""
        out.append(f"<tr{cls}><td>{_e(e.minute)}</td><td>{_e(names[e.team])}</td>"
                   f"<td>{_e(KINDS.get(e.kind, e.kind))}{' (apagado)' if e.deleted else ''}</td><td>{_e(who)}</td></tr>")
    out.append("</table>")
    out.append(f"<p class='muted'>Relatório gerado pelo BROADSport em {datetime.now():%d/%m/%Y %H:%M}.</p>"
               "</body></html>")
    return "".join(out)


def export_pdf(db: FootballDatabase, uid: str, path: str | Path) -> Path:
    from PySide6.QtCore import QMarginsF, QSizeF
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument

    path = Path(path)
    writer = QPdfWriter(str(path))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                     QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter))
    writer.setResolution(150)
    writer.setTitle("Relatório do jogo — BROADSport")
    page = writer.pageLayout().paintRectPixels(writer.resolution()).size()
    doc = QTextDocument()
    doc.documentLayout().setPaintDevice(writer)
    doc.setPageSize(QSizeF(page.width(), page.height()))
    doc.setHtml(build_html(db, uid))
    doc.print_(writer)
    return path
