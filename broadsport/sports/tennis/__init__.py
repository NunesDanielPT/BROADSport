"""Desporto: Ténis (registo no menu e medidas do campo). Código em engine/, data/, graphics/ e ui/."""

from broadsport.core.sports import SportInfo, SportModule, register_sport
from broadsport.tracking.court import CourtSpec, register_court

# Medidas oficiais: 23,77 m x 10,97 m (pares). Margens = zona atrás/ao lado das linhas seguida no tracking.
register_court("tennis", CourtSpec("Ténis", 23.77, 10.97, 5.0, 3.0))


@register_sport
class TennisModule(SportModule):
    info = SportInfo(id="tennis", name="Ténis", icon="🎾", color="#C8E64B", order=10,
                     description="Marcador ATP/WTA/Grand Slam, estatísticas, base de jogadores, tracking")

    def create_workspace(self, engine):
        from .engine.scoring import PRESETS
        from .ui.workspace import TennisWorkspace

        return TennisWorkspace(engine, sport_id="tennis", presets=PRESETS, default_preset="atp_bo3")
