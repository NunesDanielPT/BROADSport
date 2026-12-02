# Grafismos (overlays) e temas

## Temas

`themes/default.json` define cores, letra, posições e duração da animação. Para criar um tema:
copie o ficheiro (ex.: `themes/estoril.json`), mude as cores e escolha-o em
*Definições ▸ Hardware e definições ▸ Geral*. Temas pessoais também podem ir para
`%APPDATA%\BROADSport\temas\`.

- Cores: `#RRGGBB` ou `#AARRGGBB` (AA = opacidade, ex.: `#E60B1F3A` = 90 %).
- Posições: percentagem do ecrã (`"x": 5, "y": 6` = 5 % da esquerda, 6 % do topo).
- `scale`: aumenta/diminui todo o grafismo.

## Como funciona um grafismo

```python
from broadsport.overlays.base import Overlay
from broadsport.overlays.draw import panel, text, ALIGN_C

class MeuGrafismo(Overlay):
    id = "meu"            # único dentro do desporto
    name = "O meu"
    layer = 30            # maior = por cima
    group = "center"      # grafismos do mesmo grupo substituem-se (só um ao centro)
    auto_clear_s = 0      # >0: sai sozinho

    def draw(self, p, w, h, t, s):
        # p = QPainter, w/h = resolução, t = tema, s = escala (1.0 em 1080p)
        r = QRectF(100 * s, 100 * s, 400 * s, 80 * s)
        panel(p, r, t.color("panel"), 6 * s)
        text(p, r, self.data.get("titulo", ""), t.font(30 * s), t.color("text"), ALIGN_C)
```

- Os dados chegam com `overlay.update_data(titulo="...")`. Se o grafismo estiver no ar,
  atualiza logo.
- Desenhe sempre em medidas de 1080p multiplicadas por `s`: funciona em 720p e 4K.
- A animação de entrada/saída (fade + deslize) é automática.
- Se `draw()` der erro, aparece uma mensagem vermelha no lugar do grafismo, mas a emissão continua.

## Ver o resultado sem placa de vídeo

```
python tools/render_overlays.py overlay-previews [tema]
```

## Saída com alfa

O `OverlayManager.render()` devolve BGRA com alfa pré-multiplicado. O motor converte para alfa
"direto" nas saídas NDI (o que o NDI espera). Nas DeckLink em fill+key a placa gera o key a partir
do alfa.
