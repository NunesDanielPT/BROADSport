# Futebol — relógio externo

O relógio pode ser **manual** (o operador) ou vir de um **sistema externo**: o placar do estádio, um
sistema de cronometragem ou outro software. Preparação ▸ Jogo ▸ **Relógio**: *Sistema externo — UDP*
ou *TCP* e a **porta** (por defeito 5005). No Live aparece *● a receber* quando chegam dados.

O sistema envia **uma linha por atualização**:

```
23:15            tempo de jogo (MM:SS)
47:12 2          tempo e parte (1, 2, 3/4 = prolongamento)
{"time": "90:00", "period": 2, "running": false}
```

Placares com protocolo próprio (Daktronics, Swiss Timing, Genius Sports…) ligam-se com um pequeno
conversor que envie neste formato — ou acrescenta-se um leitor em
`broadsport/sports/football/engine/external.py` (função `parse_line`).
Se o sistema externo falhar, o relógio manual continua disponível.
