"""Compatibilidade: as janelas do ténis estão cada uma no seu ficheiro.

    player_dialog.py        ficha do jogador
    atp_search_dialog.py    pesquisa ATP sem browser interno
    calibration_dialog.py   calibrar o campo
"""

from .atp_search_dialog import AtpSearchDialog
from .calibration_dialog import CalibrationDialog, ClickImage
from .player_dialog import PlayerDialog

__all__ = ["AtpSearchDialog", "CalibrationDialog", "ClickImage", "PlayerDialog"]
