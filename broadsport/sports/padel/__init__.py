"""Desporto: Padel (regras, campo e registo; reutiliza o motor do ténis).

Tudo o que é do padel está aqui: regras (formatos), medidas do campo e registo no menu.
A pontuação, as estatísticas e o ecrã de trabalho reutilizam o motor do ténis
(broadsport/sports/tennis) porque a contagem é igual (15-30-40, sets, tie-break).
Base de dados própria: padel.sqlite.
"""

from broadsport.core.sports import SportInfo, SportModule, register_sport
from broadsport.tracking.court import CourtSpec, register_court

register_court("padel", CourtSpec("Padel", 20.0, 10.0, 0.5, 0.5, grid=(20, 40), ignore_net_x=0.0))


def presets():
    from broadsport.sports.tennis.engine.scoring import MatchFormat

    return {
        "padel_golden": MatchFormat("Padel — ponto de ouro", advantage=False, doubles=True),
        "padel_adv": MatchFormat("Padel — vantagens", doubles=True),
        "padel_one_set": MatchFormat("Padel — 1 set, ponto de ouro", best_of=1, advantage=False, doubles=True),
        "padel_super_tb": MatchFormat("Padel — 2 sets + super tie-break", advantage=False, doubles=True,
                                      final_set="match_tiebreak"),
    }


@register_sport
class PadelModule(SportModule):
    info = SportInfo(id="padel", name="Padel", icon="🏓", color="#4BC0E6", order=15,
                     description="Marcador de padel (vantagens ou ponto de ouro), estatísticas e tracking")

    def create_workspace(self, engine):
        from broadsport.sports.tennis.ui.workspace import TennisWorkspace

        return TennisWorkspace(engine, sport_id="padel", presets=presets(), default_preset="padel_golden")
