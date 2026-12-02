"""Desportos de equipa com relógio: Futebol e Futsal (mesmo motor, regras diferentes)."""

from broadsport.core.sports import SportInfo, SportModule, register_sport


@register_sport
class FootballModule(SportModule):
    info = SportInfo(id="football", name="Futebol", icon="⚽", color="#3BB273", order=20,
                     description="Marcador com relógio, golos, cartões e compensação")

    def create_workspace(self, engine):
        from .ui.workspace import TeamWorkspace

        return TeamWorkspace(engine, "football")


@register_sport
class FutsalModule(SportModule):
    info = SportInfo(id="futsal", name="Futsal", icon="🥅", color="#F28C28", order=30,
                     description="Relógio parado, faltas acumuladas por parte")

    def create_workspace(self, engine):
        from .ui.workspace import TeamWorkspace

        return TeamWorkspace(engine, "futsal")
