"""Relatório do jogo em PDF (Preparação ▸ jogo terminado ▸ Exportar relatório PDF).

O que leva:
  - torneio, ronda, campo, data, árbitro e comentadores;
  - jogadores, resultado por sets (com tie-breaks), vencedor e duração;
  - estatísticas completas (A vs B) e, se houve tracking, distâncias e mapa de calor;
  - todos os pontos, pela ordem, com o marcador depois de cada um;
  - pontos apagados/corrigidos e o registo de grafismo (TAKE/CLEAR).

Feito com o Qt (QTextDocument + QPdfWriter): não precisa de mais nada instalado.
"""

from __future__ import annotations

import html
import time
from datetime import datetime
from pathlib import Path

from .data.countries import country_name
from .data.database import TennisDatabase, age_from
from .engine.scoring import TennisMatch
from .engine.stats import PlayerStats, stat_table
from .ui.correction_dialog import KIND_PT

CSS = """
body { font-family: 'Segoe UI', 'DejaVu Sans', Arial; font-size: 9.5pt; color: #111; }
h1 { font-size: 20pt; margin: 0; color: #0B1F3A; }
h2 { font-size: 13pt; margin-top: 16px; margin-bottom: 4px; color: #0B1F3A; border-bottom: 1px solid #0B1F3A; }
.muted { color: #666; }
table { border-collapse: collapse; }
th { background: #0B1F3A; color: white; padding: 4px 8px; text-align: left; }
td { padding: 3px 8px; border-bottom: 1px solid #DDD; }
.big td { font-size: 13pt; font-weight: bold; padding: 6px 10px; }
.win { color: #0B7A33; }
.del { color: #999; text-decoration: line-through; }
"""


def _e(v) -> str:
    return html.escape(str(v if v is not None else ""))


def _name(p: dict | None, fallback: str) -> str:
    p = p or {}
    return f"{p.get('first_name', '')} {p.get('last_name', '')}".strip() or fallback


def build_html(db: TennisDatabase, uid: str, images: dict, page_width: int = 1000) -> str:
    row = db.get_match(uid)
    if not row:
        raise ValueError("Jogo não encontrado")
    s = row.get("setup") or {}
    data = row.get("data") or {}
    m = TennisMatch.from_dict(data) if data.get("format") else TennisMatch()
    pa = db.get_player(row["player_a_id"]) if row.get("player_a_id") else {}
    pb = db.get_player(row["player_b_id"]) if row.get("player_b_id") else {}
    names = [_name(pa, "Jogador A"), _name(pb, "Jogador B")]
    tracking = dict(row.get("tracking") or {})
    started = tracking.get("started_at")
    active = [r for r in m.records if not r.deleted]
    ended = active[-1].t if active else None
    dur = ""
    if started and ended and ended > started:
        secs = int(ended - started)
        dur = f"{secs // 3600}h{(secs % 3600) // 60:02d}"

    out = [f"<html><head><style>{CSS}</style></head><body>"]
    title = " · ".join(x for x in (s.get("tournament"), s.get("round")) if x) or "Jogo"
    when = row.get("played_at") or ""
    try:
        when = datetime.fromisoformat(when).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        pass
    out.append(f"<h1>{_e(title)}</h1>")
    out.append(f"<p class='muted'>{_e(s.get('court') or '')} &nbsp; {_e(when)} &nbsp; "
               f"Formato: {_e(m.format.name)}<br>"
               f"Árbitro: {_e(s.get('referee') or '—')} &nbsp; Comentadores: "
               f"{_e(', '.join(c for c in (s.get('commentators') or []) if c) or '—')}</p>")

    # jogadores + resultado
    out.append("<h2>Resultado</h2><table class='big' width='100%'>")
    for side, p in ((0, pa), (1, pb)):
        sets = "".join(
            f"<td align='center'>{st.games[side]}"
            + (f"<sup>{st.tiebreak[side]}</sup>" if st.tiebreak and st.winner is not None and st.winner != side
               else "") + "</td>"
            for st in m.sets if st.winner is not None or sum(st.games))
        win = " class='win'" if m.winner == side else ""
        nat = country_name((p or {}).get("country_code"), (p or {}).get("nationality"))
        seed = (s.get("seeds") or ["", ""])[side]
        out.append(f"<tr><td{win}>{'✔ ' if m.winner == side else ''}{_e(names[side])}"
                   f"{' [' + _e(seed) + ']' if seed else ''} <span class='muted'>{_e(nat)}</span></td>{sets}</tr>")
    out.append("</table>")
    status = {"finished": "Terminado", "live": "A decorrer / interrompido", "prepared": "Ainda não começou"}
    res = f"Vencedor: <b>{_e(names[m.winner])}</b>" if m.finished else status.get(row.get("status"), "")
    out.append(f"<p>{res} &nbsp; {_e(m.score_line())} &nbsp; {('Duração: ' + dur) if dur else ''} &nbsp; "
               f"{len(active)} pontos</p>")

    # fichas
    out.append("<h2>Jogadores</h2><table width='100%'><tr><th></th>"
               f"<th>{_e(names[0])}</th><th>{_e(names[1])}</th></tr>")
    for label, key, fmt in (("Ranking", "ranking", "#{}"), ("Idade", None, "{}"), ("Altura", "height_cm", "{} cm"),
                            ("Peso", "weight_kg", "{} kg"), ("Profissional desde", "turned_pro", "{}"),
                            ("Treinador", "coach", "{}"), ("Joga", "plays", "{}")):
        vals = []
        for p in (pa or {}, pb or {}):
            v = age_from(p.get("birth_date")) if key is None else p.get(key)
            vals.append(fmt.format(int(v) if isinstance(v, float) else v) if v not in (None, "") else "—")
        out.append(f"<tr><td>{label}</td><td>{_e(vals[0])}</td><td>{_e(vals[1])}</td></tr>")
    out.append("</table>")

    # estatísticas
    dist = tracking.get("distance_m") or [0, 0]
    extra = (PlayerStats(distance_m=float(dist[0] or 0)), PlayerStats(distance_m=float(dist[1] or 0)))
    out.append("<h2>Estatísticas</h2><table width='100%'>"
               f"<tr><th>{_e(names[0])}</th><th style='text-align:center'></th>"
               f"<th style='text-align:right'>{_e(names[1])}</th></tr>")
    for label, va, vb in stat_table(m, None, extra):
        out.append(f"<tr><td>{_e(va)}</td><td align='center' class='muted'>{_e(label)}</td>"
                   f"<td align='right'>{_e(vb)}</td></tr>")
    out.append("</table>")
    if "heatmap" in images:
        out.append("<h2>Tracking — onde andou cada jogador</h2>"
                   f"<p>{_e(names[0])}: {float(dist[0] or 0):.0f} m &nbsp; · &nbsp; "
                   f"{_e(names[1])}: {float(dist[1] or 0):.0f} m</p><img src='heatmap' width='{int(page_width * 0.95 * 96 / 150)}'>")

    # ponto a ponto
    out.append("<h2>Ponto a ponto</h2><table width='100%'><tr><th>#</th><th>Hora</th><th>Set</th>"
               "<th>Jogos</th><th>Pontos</th><th>Ganhou</th><th>Tipo</th></tr>")
    after = {h["index"]: h for h in m.history()}
    for i, r in enumerate(m.records):
        h = after.get(i)
        kind = KIND_PT.get(r.kind, r.kind) + (" · 2.º serviço" if r.serve == 2 and r.kind != "double_fault" else "")
        hora = time.strftime("%H:%M:%S", time.localtime(r.t))
        if r.deleted:
            out.append(f"<tr class='del'><td>{i + 1}</td><td>{hora}</td><td colspan='3'>apagado</td>"
                       f"<td>{_e(names[r.winner])}</td><td>{_e(kind)}</td></tr>")
        else:
            out.append(f"<tr><td>{i + 1}</td><td>{hora}</td><td>{h['set']}</td><td>{_e(h['games'])}</td>"
                       f"<td>{_e(h['points'])}</td><td>{_e(names[r.winner])}</td><td>{_e(kind)}</td></tr>")
    out.append("</table>")

    ops = tracking.get("ops") or []
    if ops:
        out.append("<h2>Grafismo no ar</h2><table width='100%'><tr><th>Hora</th><th>O quê</th></tr>")
        for op in ops:
            out.append(f"<tr><td>{time.strftime('%H:%M:%S', time.localtime(op['t']))}</td>"
                       f"<td>{_e(op['text'])}</td></tr>")
        out.append("</table>")
    out.append(f"<p class='muted'>Relatório gerado pelo BROADSport em {datetime.now():%d/%m/%Y %H:%M}.</p>")
    out.append("</body></html>")
    return "".join(out)


def _heatmap_image(db: TennisDatabase, uid: str, names: list[str]):
    """Mapa de calor (o mesmo grafismo do programa) como imagem, ou None se não houve tracking."""
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter

    from broadsport.overlays.theme import load_theme

    from .graphics.overlays import CourtHeatmap

    tr = (db.get_match(uid) or {}).get("tracking") or {}
    heats = tr.get("heatmaps")
    if not heats or not any(np.asarray(h).sum() > 0 for h in heats):
        return None
    ov = CourtHeatmap()
    ov.update_data(names=names, distance_m=tr.get("distance_m") or [0, 0],
                   heatmaps=[np.asarray(h, np.float32) for h in heats], margin_m=tuple(tr.get("margin_m") or (5, 3)))
    img = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    ov.draw(p, 1920, 1080, load_theme("default"), 1.0)
    p.end()
    # cortar ao que foi desenhado
    ptr = img.constBits()
    arr = np.frombuffer(ptr, np.uint8, img.sizeInBytes()).reshape(1080, img.bytesPerLine() // 4, 4)[:, :1920]
    ys, xs = np.nonzero(arr[..., 3])
    if len(xs) == 0:
        return None
    return img.copy(int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


def export_pdf(db: TennisDatabase, uid: str, path: str | Path) -> Path:
    from PySide6.QtCore import QMarginsF, QSizeF, QUrl
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument

    row = db.get_match(uid)
    pa = db.get_player(row["player_a_id"]) if row and row.get("player_a_id") else {}
    pb = db.get_player(row["player_b_id"]) if row and row.get("player_b_id") else {}
    names = [_name(pa, "Jogador A"), _name(pb, "Jogador B")]
    images = {}
    heat = _heatmap_image(db, uid, names)
    if heat is not None:
        images["heatmap"] = heat
    path = Path(path)
    writer = QPdfWriter(str(path))
    writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
                                     QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter))
    writer.setResolution(150)
    writer.setTitle("Relatório do jogo — BROADSport")
    page = writer.pageLayout().paintRectPixels(writer.resolution()).size()
    doc = QTextDocument()
    doc.documentLayout().setPaintDevice(writer)      # pontos da letra = pontos no papel
    doc.setPageSize(QSizeF(page.width(), page.height()))
    for key, img in images.items():
        doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(key), img)
    doc.setHtml(build_html(db, uid, images, page_width=page.width()))
    doc.print_(writer)
    return path
