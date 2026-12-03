"""Versões EDITÁVEIS dos grafismos do ténis/padel.

Os grafismos originais são desenhados em código (overlays.py). Para os poder mudar no
editor (cores, letra, posições, animações, imagens de fundo...), "Criar versão editável"
gera aqui um template com as mesmas informações e liga-o ao botão. A partir daí é um
grafismo como outro qualquer: edita-se, duplica-se, guarda-se em presets.

Para acrescentar um: escreva uma função que devolve a lista de camadas e junte-a a STARTERS.
Campos disponíveis: ver docs/GRAFISMOS-PSD.md (ou a tabela de campos no editor).
"""

from __future__ import annotations

from broadsport.overlays.templates import Layer, Template

PANEL, PANEL2, ACCENT, MUTED = "#E60B1F3A", "#FF16335C", "#D4FF3A", "#A9B8CC"
IN_FADE = {"effect": "fade", "delay": 0.0, "duration": 0.35, "ease": "out_cubic"}
OUT_FADE = {"effect": "fade", "delay": 0.0, "duration": 0.25, "ease": "out_cubic"}


def _anim(effect: str, delay: float = 0.0, duration: float = 0.4, ease: str = "out_cubic") -> dict:
    return {"effect": effect, "delay": delay, "duration": duration, "ease": ease}


def box(id_, x, y, w, h, fill=PANEL, radius=10, a_in=None):
    return Layer(id=id_, type="rect", x=x, y=y, w=w, h=h, fill=fill, radius=radius,
                 anim_in=a_in or _anim("wipe_center_x", 0, 0.45), anim_out=dict(OUT_FADE))


def txt(id_, text, x, y, w, h, size=40, weight=700, color="#FFFFFF", align="left", fallback=None, delay=0.2,
        effect="fade", upper=True):
    return Layer(id=id_, type="text", text=text, x=x, y=y, w=w, h=h, size=size, weight=weight, color=color,
                 align=align, uppercase=upper, fallback=fallback, anim_in=_anim(effect, delay, 0.4),
                 anim_out=dict(OUT_FADE))


def img(id_, src, x, y, w, h, delay=0.25, keep=True, effect="fade"):
    return Layer(id=id_, type="image", src=src, x=x, y=y, w=w, h=h, keep_aspect=keep,
                 anim_in=_anim(effect, delay, 0.4), anim_out=dict(OUT_FADE))


# ---------------------------------------------------------------------------
def pvp():
    """Jogador A à esquerda, logótipo ao meio, jogador B à direita, com bandeiras e nacionalidades."""
    y = 840
    return [
        box("FUNDO", 180, y, 1560, 170),
        box("CENTRO", 830, y - 20, 260, 210, fill=PANEL2, a_in=_anim("pop", 0.15, 0.45, "out_back")),
        img("LOGO", "{event.logo}", 848, y - 2, 224, 174, delay=0.35, effect="scale"),
        txt("VS", "{event.vs}", 830, y - 20, 260, 210, size=80, weight=900, color=ACCENT, align="center", delay=0.35),
        img("BANDEIRA_A", "{player_a.flag_path}", 210, y + 53, 96, 64, effect="slide_left"),
        txt("NOME_A", "{player_a.name}", 330, y + 26, 480, 70, size=52, fallback="JOGADOR A", effect="slide_left"),
        txt("PAIS_A", "{player_a.country_name}", 330, y + 100, 480, 40, size=28, weight=600, color=ACCENT,
            delay=0.3),
        img("BANDEIRA_B", "{player_b.flag_path}", 1614, y + 53, 96, 64, effect="slide_right"),
        txt("NOME_B", "{player_b.name}", 1110, y + 26, 480, 70, size=52, align="right", fallback="JOGADOR B",
            effect="slide_right"),
        txt("PAIS_B", "{player_b.country_name}", 1110, y + 100, 480, 40, size=28, weight=600, color=ACCENT,
            align="right", delay=0.3),
    ]


def matchup():
    lay = [box("FUNDO", 370, 250, 1180, 560), box("TOPO", 370, 250, 1180, 64, fill=PANEL2),
           txt("TITULO", "{event.tournament} · {event.round}", 370, 250, 1180, 64, size=28, align="center",
               fallback="APRESENTAÇÃO"),
           img("LOGO", "{event.logo}", 860, 330, 200, 90, delay=0.3)]
    for side, x, al in (("a", 400, "center"), ("b", 1270, "center")):
        lay += [img(f"FOTO_{side.upper()}", f"{{player_{side}.photo_path}}", x, 340, 250, 300, keep=False),
                txt(f"NOME_{side.upper()}", f"{{player_{side}.name}}", x - 30, 650, 310, 44, size=30, align=al),
                img(f"BANDEIRA_{side.upper()}", f"{{player_{side}.flag_path}}", x + 95, 705, 60, 40)]
    for i, (label, field, suffix) in enumerate((("RANKING", "ranking", ""), ("IDADE", "age", ""),
                                                ("ALTURA", "height_cm", " cm"), ("PESO", "weight_kg", " kg"),
                                                ("PROFISSIONAL", "turned_pro", ""))):
        y = 440 + i * 62
        lay += [box(f"LINHA{i + 1}", 670, y, 580, 52, fill=PANEL2, radius=4,
                    a_in=_anim("fade", 0.2 + i * 0.05, 0.3)),
                txt(f"VAL{i + 1}_A", f"{{player_a.{field}}}{suffix}", 686, y, 200, 52, size=26, fallback="—",
                    delay=0.3 + i * 0.05),
                txt(f"ROT{i + 1}", label, 670, y, 580, 52, size=17, color=ACCENT, align="center",
                    delay=0.3 + i * 0.05),
                txt(f"VAL{i + 1}_B", f"{{player_b.{field}}}{suffix}", 1034, y, 200, 52, size=26, align="right",
                    fallback="—", delay=0.3 + i * 0.05)]
    return lay


def player_intro():
    return [box("FUNDO", 150, 820, 980, 160, a_in=_anim("wipe_left", 0, 0.45)),
            img("FOTO", "{player.photo_path}", 150, 820, 150, 160, keep=False, delay=0.2),
            txt("PRIMEIRO_NOME", "{player.first_name}", 324, 830, 600, 32, size=24, weight=400, color=MUTED),
            txt("APELIDO", "{player.last_name}", 324, 858, 600, 56, size=48, fallback="JOGADOR",
                effect="slide_left"),
            img("BANDEIRA", "{player.flag_path}", 1030, 840, 76, 50),
            txt("RANKING", "RANKING {player.ranking}", 324, 920, 260, 36, size=22, color=ACCENT, delay=0.35),
            txt("IDADE", "{player.age} ANOS", 590, 920, 180, 36, size=22, color=ACCENT, delay=0.4),
            txt("ALTURA", "{player.height_cm} CM", 780, 920, 180, 36, size=22, color=ACCENT, delay=0.45),
            txt("TREINADOR", "TREINADOR {player.coach}", 324, 950, 780, 28, size=16, weight=500, color=MUTED,
                delay=0.5)]


def tournament_bug():
    return [box("FUNDO", 1380, 60, 480, 80, a_in=_anim("wipe_left", 0, 0.4)),
            box("BARRA", 1380, 60, 8, 80, fill=ACCENT, radius=0),
            img("LOGO", "{event.logo}", 1398, 68, 100, 64),
            txt("TORNEIO", "{event.tournament}", 1510, 66, 340, 40, size=26, fallback="TORNEIO"),
            txt("RONDA", "{event.round} {event.court}", 1510, 104, 340, 30, size=18, weight=400, color=MUTED)]


def scorebug():
    lay = [box("FUNDO", 60, 50, 620, 110, a_in=_anim("wipe_left", 0, 0.35))]
    for i, side in enumerate(("a", "b")):
        y = 56 + i * 50
        lay += [img(f"BANDEIRA_{side.upper()}", f"{{player_{side}.flag_path}}", 74, y + 8, 44, 30, delay=0.1),
                txt(f"NOME_{side.upper()}", f"{{player_{side}.last_name}}", 130, y, 240, 46, size=28, delay=0.1),
                txt(f"SET1_{side.upper()}", f"{{score.set1_{side}}}", 380, y, 50, 46, size=28, align="center",
                    fallback="", delay=0.15),
                txt(f"SET2_{side.upper()}", f"{{score.set2_{side}}}", 430, y, 50, 46, size=28, align="center",
                    fallback="", delay=0.15),
                txt(f"SET3_{side.upper()}", f"{{score.set3_{side}}}", 480, y, 50, 46, size=28, align="center",
                    fallback="", delay=0.15),
                box(f"FUNDO_PONTOS_{side.upper()}", 540, y + 2, 130, 44, fill=PANEL2, radius=4,
                    a_in=_anim("fade", 0.15, 0.3)),
                txt(f"PONTOS_{side.upper()}", f"{{score.points_{side}}}", 540, y, 130, 46, size=30,
                    color=ACCENT, align="center", delay=0.2)]
    return lay


def result():
    lay = [box("FUNDO", 460, 380, 1000, 320), box("TOPO", 460, 380, 1000, 64, fill=PANEL2),
           txt("TITULO", "{score.title}", 460, 380, 1000, 64, size=28, align="center"),
           txt("DURACAO", "{duration}", 460, 640, 1000, 40, size=22, weight=400, color=MUTED, align="center")]
    for i, side in enumerate(("a", "b")):
        y = 470 + i * 80
        lay += [img(f"BANDEIRA_{side.upper()}", f"{{player_{side}.flag_path}}", 490, y + 12, 66, 44),
                txt(f"NOME_{side.upper()}", f"{{player_{side}.name}}", 580, y, 520, 70, size=36)]
        for n in (1, 2, 3, 4, 5):
            lay.append(txt(f"SET{n}_{side.upper()}", f"{{score.set{n}_{side}}}", 1110 + (n - 1) * 66, y, 60, 70,
                           size=38, align="center", fallback="", delay=0.3))
    return lay


def highlight():
    return [box("FUNDO", 60, 168, 620, 52, fill="#FFE5383B", radius=6, a_in=_anim("wipe_down", 0, 0.3)),
            txt("TEXTO", "{score.highlight}", 76, 168, 590, 52, size=26, delay=0.1)]


def message():
    return [box("FUNDO", 360, 880, 1200, 120, a_in=_anim("wipe_center_x", 0, 0.4)),
            txt("MENSAGEM", "{dados.text}", 380, 890, 1160, 64, size=44, align="center"),
            txt("SUBTEXTO", "{dados.subtext}", 380, 950, 1160, 40, size=24, weight=400, color=MUTED,
                align="center", fallback="")]


def serve_speed():
    return [box("FUNDO", 1500, 880, 360, 120, a_in=_anim("wipe_left", 0, 0.35)),
            txt("ROTULO", "VELOCIDADE DE SERVIÇO", 1516, 888, 330, 30, size=16, color=ACCENT),
            txt("VELOCIDADE", "{dados.kmh} KM/H", 1516, 918, 330, 60, size=48),
            txt("NOME", "{dados.name}", 1516, 968, 330, 28, size=16, weight=400, color=MUTED, fallback="")]


def referee():
    return [box("FUNDO", 150, 860, 760, 120, a_in=_anim("wipe_left", 0, 0.4)),
            box("BARRA", 150, 860, 10, 120, fill=ACCENT, radius=0),
            txt("ARBITRO", "{producao.arbitro}", 180, 872, 700, 60, size=44, fallback="ÁRBITRO"),
            txt("FUNCAO", "{producao.funcao_arbitro}", 180, 932, 700, 36, size=24, weight=400, color=ACCENT,
                fallback="ÁRBITRO DE CADEIRA")]


def commentators():
    return [box("FUNDO", 150, 860, 1000, 120, a_in=_anim("wipe_left", 0, 0.4)),
            txt("ROTULO", "COMENTÁRIO", 180, 868, 900, 32, size=20, color=ACCENT),
            txt("COMENTADOR_1", "{producao.comentador1}", 180, 904, 470, 60, size=38),
            txt("COMENTADOR_2", "{producao.comentador2}", 660, 904, 470, 60, size=38, fallback="")]


def ident():
    return [box("FUNDO", 0, 0, 1920, 1080, fill="#FF0B1F3A", radius=0, a_in=_anim("fade", 0, 0.3)),
            txt("OBVAN", "{producao.obvan}", 0, 380, 1920, 140, size=110, align="center", fallback="OBVAN"),
            txt("LINHA2", "{producao.linha2}", 0, 530, 1920, 70, size=48, weight=400, color=ACCENT, align="center",
                fallback=""),
            txt("RELOGIO", "{event.tournament}", 0, 620, 1920, 60, size=36, weight=400, color=MUTED,
                align="center", fallback="")]


def drone():
    return [box("FUNDO", 1560, 60, 300, 56, radius=6, a_in=_anim("wipe_left", 0, 0.3)),
            txt("TEXTO", "{dados.text}", 1576, 60, 270, 56, size=22, fallback="IMAGEM DE DRONE")]


# id do botão -> (nome do template, função das camadas)
STARTERS = {
    "pvp": ("Player vs Player", pvp),
    "matchup": ("Apresentação do encontro", matchup),
    "player_intro": ("Apresentação do jogador", player_intro),
    "tournament_bug": ("Torneio - ronda", tournament_bug),
    "scorebug": ("Marcador", scorebug),
    "result": ("Resultado", result),
    "highlight": ("Break - Set - Match point", highlight),
    "message": ("Mensagem", message),
    "serve_speed": ("Velocidade de serviço", serve_speed),
    "referee": ("Árbitro", referee),
    "commentators": ("Comentadores", commentators),
    "ident": ("Identificação OBVAN", ident),
    "drone": ("Drone", drone),
}


def create_editable(oid: str, sport: str) -> Template | None:
    """Cria (sem apagar nada) um template editável para o botão `oid`. Nome livre: "X (editável)", "X (editável 2)"..."""
    if oid not in STARTERS:
        return None
    from broadsport.overlays.templates import list_templates

    base, fn = STARTERS[oid]
    taken = {t.name for t in list_templates(None)}
    name, n = f"{base} (editável)", 2
    while name in taken:
        name, n = f"{base} (editável {n})", n + 1
    tpl = Template(name=name, sport=sport, layers=fn(), group="lower" if oid in ("pvp", "player_intro") else "")
    tpl.save()
    return tpl
