# Grafismos personalizados (templates e PSD)

Funciona como o GT Title do vMix: desenha-se o grafismo (no Photoshop ou no editor do BROADSport),
liga-se o texto aos dados do jogo e o software anima as camadas à entrada e à saída.

Abrir: menu **Grafismo ▸ Editor de grafismos** (Ctrl+G) ou o botão *Editor…* no painel
*Grafismos personalizados* do desporto. No ar: escolher o grafismo e clicar em **TAKE / CLEAR**.

## 1. Preparar o PSD no Photoshop

- Tamanho do documento = resolução de saída (1920×1080).
- **Cada layer vira uma camada.** Grupos são abertos; layers ocultas são ignoradas.
- Layers de imagem/forma são guardadas como PNG (com transparência).
- **Layers de texto** ficam editáveis (tamanho, cor, letra e alinhamento lidos do PSD).
- **Ligar a dados:** dê à layer o nome do campo entre chavetas:
  - texto chamado `{player_a.last_name}` mostra o apelido do jogador A;
  - imagem chamada `{player_a.photo_path}` mostra a foto do jogador A;
  - qualquer outro nome entre chavetas (ex.: `{titulo}`) vira um *campo manual* que o operador escreve.
- **Animação no nome da layer** (opcional): `@in=efeito:atraso:duração` e `@out=...`
  - ex.: `Fundo @in=wipe_left:0:0.5 @out=wipe_right:0.2:0.3`
  - sem isto, entram em *fade* em cascata (cada layer 0,06 s depois da anterior).

Efeitos: `fade`, `slide_left`, `slide_right`, `slide_up`, `slide_down`, `wipe_left`, `wipe_right`,
`wipe_up`, `wipe_down`, `scale`, `pop`, `none`. Curvas: `out_cubic`, `in_out_cubic`, `out_back`, `linear`.

## 2. Afinar no editor

- Clique numa camada no ecrã e arraste para mover; propriedades à direita (posição, cor, letra,
  maiúsculas, encolher para caber, opacidade).
- Entrada e saída por camada: efeito, atraso, duração e curva.
- **▶ Testar animação** mostra entrada → no ar → saída; a linha de tempo permite parar num instante.
- *Sai sozinho após* (segundos) e *Grupo* (grafismos do mesmo grupo substituem-se).
- Tabela de campos: valores de teste para ver o resultado.

## 3. Campos disponíveis

**Ténis / Padel**

| Campo | Exemplo |
|---|---|
| `player_a.name`, `player_a.first_name`, `player_a.last_name`, `player_a.short` | João Silva / SILVA / J. SILVA |
| `player_a.country_code`, `player_a.ranking`, `player_a.age`, `player_a.height_cm`, `player_a.plays`, `player_a.titles`, `player_a.photo_path`, `player_a.seed` | |
| (igual para `player_b.…`) | |
| `score.points_a`, `score.points_b`, `score.games_a`, `score.sets_a`, `score.set1_a`, `score.set2_b`… | 40 / 5 / 1 |
| `score.line`, `score.server`, `score.highlight`, `score.winner` | 6-4 3-6 / BREAK POINT M. ROSSI |
| `event.tournament`, `event.round`, `event.court`, `duration` | |
| `stats.ases.a`, `stats.duplas_faltas.b`, `stats.1_o_servico.a`, `stats.bolas_fora.a`, `stats.distancia_percorrida.b`… | |
| `h2h.a`, `h2h.b` | |

**Futebol / Futsal**: `home.name`, `home.short`, `away.name`, `score.home`, `score.away`, `clock.time`,
`clock.extra`, `clock.period`, `fouls.home`, `last_goal.player`, `last_goal.minute`, `last_goal.team`.

A lista exata de um template aparece na tabela de campos do editor.

## 4. Por código

Cada template é uma pasta em `%APPDATA%\BROADSport\grafismos\<nome>\` com `template.json`,
as imagens em `camadas/` e o `original.psd`. O JSON pode ser editado à mão; o motor está em
`broadsport/overlays/templates.py`. Para grafismos com lógica (tabelas, gráficos), crie uma classe
`Overlay` em Python (ver `docs/OVERLAYS.md`).
