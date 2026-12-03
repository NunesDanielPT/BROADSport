"""Equipas de EXEMPLO (inventadas) com logótipos gerados — para experimentar o programa sem dados.

Na Preparação ▸ Equipas: "Criar equipas de exemplo". Os logótipos verdadeiros escolhem-se em
cada equipa (Logótipo…). Nada aqui é de clubes reais.
"""

from __future__ import annotations

from pathlib import Path

from broadsport.core.paths import data_dir

FIRST = ["Rui", "Tiago", "André", "Bruno", "Diogo", "Hugo", "Nuno", "Pedro", "Ricardo", "Gonçalo", "Miguel",
         "João", "Vasco", "Rafael", "Leandro", "Fábio", "Marco", "Sérgio", "Daniel", "Filipe", "Carlos", "Luís"]
LAST = ["Almeida", "Barros", "Carvalho", "Duarte", "Esteves", "Faria", "Gomes", "Henriques", "Lopes", "Martins",
        "Neves", "Oliveira", "Pinto", "Queirós", "Ramos", "Sousa", "Teixeira", "Vieira", "Antunes", "Cardoso",
        "Mendes", "Moreira"]
#            número, posição, papel
SQUAD = [(1, "GR", "Guarda-redes"), (2, "DEF", "Lateral direito"), (3, "DEF", "Defesa central"),
         (4, "DEF", "Defesa central"), (5, "DEF", "Lateral esquerdo"), (6, "MED", "Médio defensivo"),
         (8, "MED", "Médio centro"), (10, "MED", "Médio ofensivo"), (7, "AVA", "Extremo direito"),
         (9, "AVA", "Ponta de lança"), (11, "AVA", "Extremo esquerdo"), (12, "GR", "Guarda-redes"),
         (13, "DEF", "Defesa central"), (14, "DEF", "Lateral"), (15, "MED", "Médio"), (16, "MED", "Médio"),
         (17, "AVA", "Extremo"), (18, "AVA", "Avançado"), (19, "MED", "Médio"), (20, "DEF", "Defesa"),
         (21, "AVA", "Avançado"), (99, "GR", "Guarda-redes")]

TEAMS = [
    {"name": "Atlético Exemplo", "short_name": "AEX", "city": "Vila Exemplo", "stadium": "Estádio Municipal Exemplo",
     "color1": "#C8102E", "color2": "#FFFFFF", "coach": "Manuel Ferreira", "seed": 0},
    {"name": "União Demonstração", "short_name": "UDM", "city": "Porto Demo", "stadium": "Campo da União",
     "color1": "#1D4ED8", "color2": "#FFD400", "coach": "Jorge Rocha", "seed": 7},
]


def make_logo(path: Path, initials: str, c1: str, c2: str) -> None:
    """Emblema genérico (escudo com as iniciais)."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen

    img = QImage(512, 512, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    shield = QPainterPath()
    shield.moveTo(56, 40)
    shield.lineTo(456, 40)
    shield.lineTo(456, 250)
    shield.quadTo(456, 420, 256, 490)
    shield.quadTo(56, 420, 56, 250)
    shield.closeSubpath()
    p.setPen(QPen(QColor(c2), 22))
    p.setBrush(QColor(c1))
    p.drawPath(shield)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(c2))
    p.drawRect(QRectF(56, 150, 400, 40))
    p.drawEllipse(QPointF(256, 98), 30, 30)
    p.setPen(QColor(c2))
    f = QFont("DejaVu Sans", 120, QFont.Weight.Black)
    p.setFont(f)
    p.drawText(QRectF(56, 190, 400, 220), Qt.AlignmentFlag.AlignCenter, initials[:3])
    p.end()
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path))


def create_examples(db) -> list[int]:
    """Cria as 2 equipas de exemplo (se ainda não existirem) com 22 jogadores cada. Devolve os ids."""
    ids = []
    folder = data_dir() / db.SPORT_ID / "logos"
    for t in TEAMS:
        found = [x for x in db.teams() if x["name"] == t["name"]]
        if found:
            ids.append(found[0]["id"])
            continue
        logo = folder / f"exemplo-{t['short_name'].lower()}.png"
        make_logo(logo, t["short_name"], t["color1"], t["color2"])
        data = {k: v for k, v in t.items() if k != "seed"}
        tid = db.save_team({**data, "logo": str(logo)})
        ids.append(tid)
        for k, (num, pos, role) in enumerate(SQUAD):
            fn = FIRST[(k + t["seed"]) % len(FIRST)]
            ln = LAST[(k * 3 + t["seed"]) % len(LAST)]
            db.save_player({"team_id": tid, "number": num, "first_name": fn, "last_name": ln, "short_name": ln,
                            "position": pos, "role": role, "country_code": "POR", "nationality": "Portugal",
                            "birth_date": f"{1990 + (k * 7 + t['seed']) % 14}-0{1 + k % 9}-1{k % 9}",
                            "height_cm": 172 + (k * 5) % 22, "foot": "Esquerdo" if k % 4 == 0 else "Direito",
                            "captain": 1 if num == 10 else 0})
    comp = data_dir() / db.SPORT_ID / "logos" / "exemplo-liga.png"
    make_logo(comp, "LIGA", "#0B1F3A", "#D4FF3A")
    db.save_competition("Liga Exemplo", str(comp), "2026/27")
    return ids
