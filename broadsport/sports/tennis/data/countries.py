"""Nomes dos países em português a partir do código de 3 letras usado pela ATP/COI.

Se faltar um país, acrescente uma linha. Sem tradução usa-se o nome em inglês que vem da ATP.
"""

PT_NAMES = {
    "ARG": "Argentina", "AUS": "Austrália", "AUT": "Áustria", "BEL": "Bélgica", "BIH": "Bósnia e Herzegovina",
    "BLR": "Bielorrússia", "BOL": "Bolívia", "BRA": "Brasil", "BUL": "Bulgária", "CAN": "Canadá", "CHI": "Chile",
    "CHN": "China", "COL": "Colômbia", "CRO": "Croácia", "CYP": "Chipre", "CZE": "Chéquia", "DEN": "Dinamarca",
    "ECU": "Equador", "EGY": "Egito", "ESP": "Espanha", "EST": "Estónia", "FIN": "Finlândia", "FRA": "França",
    "GBR": "Grã-Bretanha", "GEO": "Geórgia", "GER": "Alemanha", "GRE": "Grécia", "HKG": "Hong Kong",
    "HUN": "Hungria", "IND": "Índia", "IRL": "Irlanda", "ISR": "Israel", "ITA": "Itália", "JPN": "Japão",
    "KAZ": "Cazaquistão", "KOR": "Coreia do Sul", "LAT": "Letónia", "LTU": "Lituânia", "LUX": "Luxemburgo",
    "MAR": "Marrocos", "MDA": "Moldávia", "MEX": "México", "MON": "Mónaco", "NED": "Países Baixos",
    "NOR": "Noruega", "NZL": "Nova Zelândia", "PAR": "Paraguai", "PER": "Peru", "POL": "Polónia",
    "POR": "Portugal", "ROU": "Roménia", "RSA": "África do Sul", "RUS": "Rússia", "SLO": "Eslovénia",
    "SRB": "Sérvia", "SUI": "Suíça", "SVK": "Eslováquia", "SWE": "Suécia", "TPE": "Taipé Chinesa",
    "TUN": "Tunísia", "TUR": "Turquia", "UKR": "Ucrânia", "URU": "Uruguai", "USA": "Estados Unidos",
    "UZB": "Usbequistão", "VEN": "Venezuela", "ANG": "Angola", "CPV": "Cabo Verde", "MOZ": "Moçambique",
}


def country_name(code: str | None, fallback: str | None = None) -> str:
    return PT_NAMES.get((code or "").upper(), fallback or (code or ""))
