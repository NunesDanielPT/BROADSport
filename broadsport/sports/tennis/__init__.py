"""Desporto: Ténis (e Padel, que usa o mesmo motor com outras regras)."""

from broadsport.core.sports import SportInfo, SportModule, register_sport


@register_sport
class TennisModule(SportModule):
    info = SportInfo(id="tennis", name="Ténis", icon="🎾", color="#C8E64B", order=10,
                     description="Marcador ATP/WTA/Grand Slam, estatísticas, base de jogadores, tracking")

    def create_workspace(self, engine):
        from .ui.workspace import TennisWorkspace

        return TennisWorkspace(engine, sport_id="tennis", default_preset="atp_bo3")


@register_sport
class PadelModule(SportModule):
    info = SportInfo(id="padel", name="Padel", icon="🏓", color="#4BC0E6", order=15,
                     description="Marcador de padel (vantagens ou ponto de ouro) com o motor do ténis")

    def create_workspace(self, engine):
        from .ui.workspace import TennisWorkspace

        return TennisWorkspace(engine, sport_id="padel", default_preset="padel_golden")
