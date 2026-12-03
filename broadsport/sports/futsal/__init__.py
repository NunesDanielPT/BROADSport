"""Desporto: Futsal (relógio parado, faltas acumuladas). Usa o motor partilhado de equipa.

Relógio parado e faltas acumuladas por parte
(a partir da 6.ª falta há livre direto sem barreira). Usa o motor partilhado de equipa."""

from broadsport.core.sports import SportInfo, SportModule, register_sport
from broadsport.sports._shared.team.clock import TeamSportRules
from broadsport.tracking.court import CourtSpec, register_court

RULES = TeamSportRules("Futsal", periods=2, period_minutes=20, stop_clock=True, track_fouls=True, foul_limit=5,
                       extra_time_minutes=5)
register_court("futsal", CourtSpec("Futsal", 40.0, 20.0, 1.0, 1.0, grid=(20, 40), ignore_net_x=0.0))


@register_sport
class FutsalModule(SportModule):
    info = SportInfo(id="futsal", name="Futsal", icon="🥅", color="#F28C28", order=30,
                     description="Relógio parado, faltas acumuladas por parte")

    def create_workspace(self, engine):
        from broadsport.sports._shared.team.workspace import TeamWorkspace

        return TeamWorkspace(engine, "futsal", RULES)
