# Acrescentar um desporto

Exemplo: voleibol. Use o ténis (`broadsport/sports/tennis`) e o futebol (`broadsport/sports/football`)
como modelo — o futebol é o mais simples.

## 1. Criar a pasta

```
broadsport/sports/volleyball/
    __init__.py        registo no menu
    scoring.py         regras (sem Qt) — testável
    overlays.py        grafismos
    ui/__init__.py
    ui/workspace.py    ecrã de trabalho
```

## 2. Registar (`__init__.py`)

```python
from broadsport.core.sports import SportInfo, SportModule, register_sport

@register_sport
class VolleyballModule(SportModule):
    info = SportInfo(id="volleyball", name="Voleibol", icon="🏐", color="#4B7BE6", order=60,
                     description="Sets a 25, tie-break a 15")

    def create_workspace(self, engine):
        from .ui.workspace import VolleyWorkspace
        return VolleyWorkspace(engine)
```

A pasta `broadsport/sports/volleyball/` já existe com `coming_soon(...)`: substitua essa linha
pela classe acima. O cartão no menu aparece sozinho.

Medidas do campo (para o tracking), também no `__init__.py`:

```python
from broadsport.tracking.court import CourtSpec, register_court
register_court("volleyball", CourtSpec("Voleibol", 18.0, 9.0, 3.0, 2.0, ignore_net_x=0.0))
```

Se o desporto for parecido com outro (ex.: basquetebol/andebol com relógio), reutilize o motor em
`broadsport/sports/_shared/team/` passando as suas próprias regras — não copie código e não meta
regras de um desporto na pasta de outro.

## 3. Regras (`scoring.py`)

Classe Python normal, sem Qt. Guarde os eventos numa lista e recalcule o marcador a partir dela
(como o ténis) — assim "desfazer" e gravar na base de dados ficam fáceis.
Escreva testes em `tests/test_volleyball.py`.

## 4. Grafismos (`overlays.py`)

Subclasses de `Overlay` (ver `docs/OVERLAYS.md`). Exporte uma lista `ALL_OVERLAYS`.

## 5. Ecrã (`ui/workspace.py`)

```python
class VolleyWorkspace(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.mgr = engine.overlays
        for cls in ALL_OVERLAYS:
            self.mgr.add(cls())
        # ... botões que mudam o estado e chamam self.mgr.get("scorebug").update_data(...)
        # ... OverlayButton("Marcador", "scorebug", self.mgr) para TAKE/CLEAR
        # ... PreviewWidget(engine) para ver o programa

    def shutdown(self):
        ...  # parar timers, gravar
```

## 6. Base de dados (opcional)

Subclasse de `broadsport.core.database.SportDatabase` com `SPORT_ID`, `SCHEMA` e `TABLES`.
Exportar/importar JSON/CSV já vem incluído.

## 7. Tracking (opcional)

Acrescente as medidas do campo em `broadsport/tracking/court.py` (`COURTS`). Para desportos de rede
(1 jogador/equipa por meio-campo) pode reutilizar `NetSportTracker`.
