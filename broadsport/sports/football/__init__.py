"""Desporto: Futebol (regras IFAB, como na UEFA e na Liga Portugal).

  engine/    regras, relógio (manual ou externo), jogo (eventos, cartões, substituições, penáltis)
  data/      base de dados: competições, equipas, jogadores, jogos; equipas de exemplo
  graphics/  grafismos (Detalhado e Simples), esquemas táticos, presenter
  ui/        Preparação (jogos, equipas, onzes, grafismos, testes) e Live
  report.py  relatório PDF do jogo
"""

from broadsport.core.sports import SportInfo, SportModule, register_sport
from broadsport.tracking.court import CourtSpec, register_court

register_court("football", CourtSpec("Futebol", 105.0, 68.0, 2.0, 2.0, grid=(34, 52), ignore_net_x=0.0))


@register_sport
class FootballModule(SportModule):
    info = SportInfo(id="football", name="Futebol", icon="⚽", color="#3BB273", order=20,
                     description="Equipas e plantéis, onzes e esquemas, relógio, golos, cartões, substituições, "
                                 "VAR e penáltis")

    def create_workspace(self, engine):
        from .ui.workspace import FootballWorkspace

        return FootballWorkspace(engine, "football")
