"""Desporto: Futebol. Usa o motor partilhado de equipa (broadsport/sports/_shared/team)."""

from broadsport.core.sports import SportInfo, SportModule, register_sport
from broadsport.sports._shared.team.clock import TeamSportRules
from broadsport.tracking.court import CourtSpec, register_court

RULES = TeamSportRules("Futebol", periods=2, period_minutes=45, extra_time_minutes=15)
register_court("football", CourtSpec("Futebol", 105.0, 68.0, 2.0, 2.0, grid=(34, 52), ignore_net_x=0.0))


@register_sport
class FootballModule(SportModule):
    info = SportInfo(id="football", name="Futebol", icon="⚽", color="#3BB273", order=20,
                     description="Marcador com relógio, golos, cartões e compensação")

    def create_workspace(self, engine):
        from broadsport.sports._shared.team.workspace import TeamWorkspace

        return TeamWorkspace(engine, "football", RULES)
