# Grafismos personalizados (templates, PSD e GTZIP do vMix)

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

## 1b. Importar um título do vMix (.gtzip)

No editor: **Importar GTZIP (vMix)…** e escolher o ficheiro feito no GT Designer.

- Camadas, textos (letra, tamanho, peso, cor, alinhamentos, maiúsculas), imagens, retângulos/elipses
  (cor, gradiente, contorno) e rotação vêm como estão.
- Animações do **TransitionIn** e **TransitionOut**: Fade, Fly, Bounce, Reveal, Expand, Zoom, ZoomFade e
  Rotate, com direção, atraso, duração e curva. Uma animação aplicada à camada (ex.: `Layer1`) vale para
  tudo o que está dentro dela. Animações com *Reverse* no TransitionIn fazem a camada sair sozinha.
- **Campos:** cada texto/imagem com nome fica editável como no vMix. Os nomes conhecidos ligam-se
  sozinhos aos dados do jogador — `NOME`, `PAÍS`, `IDADE`, `NASCIDO EM`, `ALTURA`, `PESO`, `RANKING`,
  `PROF. DESDE`, `TREINADOR`, `FOTO`, `BANDEIRA`… (lista em `importers/bindings.py`). O texto que estava no
  vMix fica como valor por defeito enquanto não houver jogador.
- No painel do desporto escolhe-se **Jogador A/B** para os títulos de um só jogador.
- Ainda não vêm: storyboards DataChange/Page/Continuous, sequências de imagens (fica a 1.ª), máscaras,
  recortes (Crop), sombras e tickers em movimento. No fim da importação aparece a lista do que ficou de fora.
- As letras (ex.: Agency FB) têm de estar instaladas no PC, como no vMix.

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
| `player.…` (qualquer campo abaixo) | o jogador escolhido no painel (A ou B) |
| `player_a.name`, `player_a.first_name`, `player_a.last_name`, `player_a.short` | João Silva / SILVA / J. SILVA |
| `player_a.country_code`, `player_a.country_name`, `player_a.flag_path`, `player_a.ranking`, `player_a.career_high`, `player_a.age`, `player_a.birth_year`, `player_a.height_cm`, `player_a.weight_kg`, `player_a.turned_pro`, `player_a.coach`, `player_a.plays`, `player_a.titles`, `player_a.photo_path`, `player_a.seed` | POR / Portugal / 185 / 78 / 2019 |
| (igual para `player_b.…`) | |
| `score.points_a`, `score.points_b`, `score.games_a`, `score.sets_a`, `score.set1_a`, `score.set2_b`… | 40 / 5 / 1 |
| `score.line`, `score.server`, `score.highlight`, `score.winner` | 6-4 3-6 / BREAK POINT M. ROSSI |
| `event.tournament`, `event.round`, `event.court`, `duration` | |
| `stats.ases.a`, `stats.duplas_faltas.b`, `stats.1_o_servico.a`, `stats.bolas_fora.a`, `stats.distancia_percorrida.b`… | |
| `h2h.a`, `h2h.b` | |

**Futebol / Futsal**: `home.name`, `home.short`, `away.name`, `score.home`, `score.away`, `clock.time`,
`clock.extra`, `clock.period`, `fouls.home`, `last_goal.player`, `last_goal.minute`, `last_goal.team`.

A lista exata de um template aparece na tabela de campos do editor.

## 3b. Pôr o SEU grafismo num botão (ténis / padel)

Preparação ▸ separador **Grafismos** ▸ *Que grafismo sai em cada botão*: para cada botão do LIVE
(Marcador, Torneio, Apresentação do jogador, **Player vs Player**, Apresentação do encontro, Resultado,
Mensagem, Árbitro, Comentadores, OBVAN, Drone…) escolha *Original do BROADSport* ou um grafismo seu.
No LIVE também dá: **botão direito** em cima do botão. Botões com grafismo seu aparecem com ★.

Ao escolher, as camadas são ligadas à base de dados **pelo nome** (o texto original fica como fallback):

| Nome da camada | Vem de |
|---|---|
| NOME A / NOME B (ou NOME 1 / 2) | nome do jogador A / B |
| FOTO A, BANDEIRA B, PAÍS A, IDADE B, ALTURA A, PESO B, RANKING A, TREINADOR B… | ficha do jogador |
| CABEÇA DE SÉRIE A, H2H A / H2H B | preparação do jogo / confrontos diretos |
| LOGO (LOGOTIPO, LOGO EVENTO) | logótipo do evento (Preparação ▸ Jogo ▸ Logótipo do evento) |
| TORNEIO, RONDA, CAMPO | preparação do jogo |
| RESULTADO, DURAÇÃO | marcador |
| ÁRBITRO, FUNÇÃO ÁRBITRO, COMENTADOR 1 / 2, OBVAN | produção |
| MENSAGEM, SUBTEXTO, VELOCIDADE | o que o operador escreve no botão |

**Editar…** ao lado de cada botão: se estiver no original, cria uma *versão editável* (template com as
mesmas informações: `sports/tennis/graphics/starters.py`) e abre-a no editor — cores, letra, posições,
animações, imagens de fundo. Estatísticas e mapa de calor são tabelas do programa: podem ser trocadas
por um grafismo seu (campos `stats.*`), mas não têm versão editável automática.

**Presets**: *Guardar como novo…* grava as escolhas de todos os botões com um nome (ex.: OPEN BELÉM);
*Carregar* volta a pô-las. Cada jogo pode ter o seu preset (Preparação ▸ Jogo ▸ Preset de grafismo),
aplicado sozinho ao ir para o LIVE. Guardado em `settings.json` (`overlay_presets`).

## 4. Por código

Cada template é uma pasta em `%APPDATA%\BROADSport\grafismos\<nome>\` com `template.json`,
as imagens em `camadas/` e o `original.psd`. O JSON pode ser editado à mão; o motor está em
`broadsport/overlays/templates.py`. Para grafismos com lógica (tabelas, gráficos), crie uma classe
`Overlay` em Python (ver `docs/OVERLAYS.md`).
