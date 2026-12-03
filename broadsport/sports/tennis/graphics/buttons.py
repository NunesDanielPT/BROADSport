"""Botões do ténis/padel cujo grafismo pode ser trocado por um grafismo do utilizador.

Na preparação (separador Grafismos) ou com o botão direito em cima do botão no LIVE,
escolhe-se, por exemplo, o PLAYER VS PLAYER do OPEN BELÉM para o botão
"Apresentação do encontro". Os nomes, fotos, bandeiras, rankings, logótipo do evento...
continuam a vir da base de dados (ver `button_context`).
"""

from __future__ import annotations

from broadsport.core.settings import save_settings
from broadsport.overlays.templates.importers.bindings import rebind_template
from broadsport.overlays.templates.override import find_template

from ..engine.scoring import TennisMatch
from .presenter import template_context

# (id do overlay, nome no ecrã)
BUTTONS: list[tuple[str, str]] = [
    ("scorebug", "Marcador"),
    ("tournament_bug", "Torneio / ronda"),
    ("player_intro", "Apresentação do jogador (A e B)"),
    ("player_card", "Ficha do jogador (A e B)"),
    ("pvp", "Player vs Player"),
    ("matchup", "Apresentação do encontro (comparação)"),
    ("stats", "Estatísticas"),
    ("heatmap", "Mapa de calor / distância"),
    ("result", "Resultado (set / final)"),
    ("highlight", "Break / Set / Match point"),
    ("message", "Mensagem"),
    ("serve_speed", "Velocidade de serviço"),
    ("referee", "Árbitro"),
    ("commentators", "Comentadores"),
    ("ident", "Identificação (OBVAN)"),
    ("drone", "Drone"),
]
BUTTON_IDS = [oid for oid, _ in BUTTONS]


def button_context(pres, m: TennisMatch, production, data: dict) -> dict:
    """{campos} de um grafismo do utilizador posto num botão: os do editor + produção + o que o botão envia."""
    side = 0
    pl = data.get("player") or {}
    pb = pres.players[1] or {}
    if pl and ((pl.get("id") and pl.get("id") == pb.get("id")) or
               (not pl.get("id") and pl.get("last_name") and pl.get("last_name") == pb.get("last_name"))):
        side = 1
    ctx = template_context(pres, m, side)
    pr = production
    ctx.update({k: v for k, v in {
        "producao.arbitro": pr.referee, "producao.funcao_arbitro": pr.referee_role,
        "producao.comentador1": pr.commentator1, "producao.comentador2": pr.commentator2,
        "producao.obvan": pr.obvan, "producao.linha2": pr.ident_line}.items() if v})
    for k, v in data.items():
        if isinstance(v, (str, int, float)) and not isinstance(v, bool) and v != "":
            ctx[f"dados.{k}"] = v
    return ctx


def assign(settings, sport: str, oid: str, template_name: str) -> int:
    """Escolhe o grafismo de um botão ('' = original). Liga camadas pelo nome; devolve quantas ligou."""
    key = f"{sport}:{oid}"
    linked = 0
    if template_name:
        settings.graphics_overrides[key] = template_name
        tpl = find_template(template_name, sport)
        if tpl is not None:
            linked = rebind_template(tpl, sport)
            if linked:
                tpl.save()
    else:
        settings.graphics_overrides.pop(key, None)
    try:
        save_settings(settings)
    except OSError:
        pass
    return linked


# -- presets de grafismo ---------------------------------------------------------------
# settings.overlay_presets = {"tennis": {"OPEN BELÉM": {"matchup": "PLAYER VS PLAYER", ...}, ...}}
def presets(settings, sport: str) -> dict[str, dict]:
    return settings.overlay_presets.setdefault(sport, {})


def current_choice(settings, sport: str) -> dict[str, str]:
    pre = f"{sport}:"
    return {k[len(pre):]: v for k, v in settings.graphics_overrides.items() if k.startswith(pre)}


def save_preset(settings, sport: str, name: str) -> None:
    presets(settings, sport)[name] = current_choice(settings, sport)
    _persist(settings)


def load_preset(settings, sport: str, name: str) -> bool:
    chosen = presets(settings, sport).get(name)
    if chosen is None:
        return False
    pre = f"{sport}:"
    for k in [k for k in settings.graphics_overrides if k.startswith(pre)]:
        del settings.graphics_overrides[k]
    settings.graphics_overrides.update({pre + oid: tpl for oid, tpl in chosen.items() if tpl})
    settings.active_overlay_preset[sport] = name
    _persist(settings)
    return True


def delete_preset(settings, sport: str, name: str) -> None:
    presets(settings, sport).pop(name, None)
    if settings.active_overlay_preset.get(sport) == name:
        settings.active_overlay_preset.pop(sport, None)
    _persist(settings)


def _persist(settings):
    try:
        save_settings(settings)
    except OSError:
        pass
