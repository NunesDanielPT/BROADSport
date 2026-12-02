"""Ciclismo e outros desportos ainda por fazer: aparecem no menu como 'Em breve'.

Para começar um destes a sério: crie a pasta broadsport/sports/<nome>/ com um
SportModule (ver o ténis como exemplo) e apague a linha correspondente aqui.
"""

from broadsport.core.sports import coming_soon

coming_soon("cycling", "Ciclismo", "🚴", "#E6C84B", 40,
            "Tempos, diferenças, gráfico de etapa e altimetria")
coming_soon("basketball", "Basquetebol", "🏀", "#E67E4B", 50, "Relógio de 24 s, faltas por período")
coming_soon("volleyball", "Voleibol", "🏐", "#4B7BE6", 60, "Sets a 25, tie-break a 15")
coming_soon("handball", "Andebol", "🤾", "#9B4BE6", 70, "Exclusões de 2 minutos")
coming_soon("rink_hockey", "Hóquei em patins", "🏑", "#E64B8B", 80, "Faltas de equipa, livres diretos")
