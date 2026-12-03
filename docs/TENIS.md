# Ténis

## Operação — dois modos

```
PREPARAÇÃO ──▶ IR PARA LIVE ──▶ LIVE ──▶ Terminar jogo ──▶ PREPARAÇÃO (próximo jogo já selecionado)
                                  └──▶ ◀ Preparação  (o jogo fica em pausa; "VOLTAR AO LIVE" retoma)
```

### Preparação (`ui/prep_view.py`, `ui/match_setup.py`)

À esquerda a **lista de jogos do dia** (pode preparar todos de manhã): *+ Novo jogo* (traz já o
torneio, campo, formato, árbitro e comentadores do jogo selecionado), *Duplicar*, ▲▼ para a ordem,
*Apagar*, *Mostrar terminados*. À direita, separadores:

- **Jogo** — jogadores (sugestões da base de dados; *ATP* importa ficha + foto; *✎* abre a ficha),
  cabeças de série, torneio, ronda, campo, hora, formato (ATP/WTA 3 sets, Grand Slam, pares, padel…),
  quem serve primeiro, quem começa do lado da câmara (tracking), **árbitro e comentadores deste jogo**,
  **logótipo do evento** (fica no torneio: todos os jogos do OPEN BELÉM usam-no) e preset de grafismo.
  Grava sozinho a cada alteração.
- **Base de dados** — jogadores, encontros, exportar/importar.
- **Grafismos** — que grafismo sai em cada botão (original ou seu), versões editáveis, presets e o
  editor de templates / PSD / GTZIP (ver docs/GRAFISMOS-PSD.md, secção 3b).
- **Tracking** — calibrar o campo (4 cantos). No LIVE só se liga/desliga, pausa e zera.
- **Testes** — barras + mil ciclos. **Só existe aqui**: no LIVE não há forma de mandar teste por engano.
  Ao ir para o LIVE com o teste no ar, o programa pergunta se o desliga.

*▶ IR PARA LIVE* (ou duplo clique na lista) passa o jogo para o ar.

### Live (`ui/live_view.py`)

Só o que se usa durante o jogo:

1. **Marcar pontos**: cada coluna é de um jogador e regista o que **esse** jogador fez:
   - *PONTO / Ás / Winner* → ganha o ponto;
   - *Dupla falta / Erro não forçado / Erro forçado / Bola fora / Rede* → o adversário ganha.
   - *Falta no 1.º serviço (F)* antes do ponto = o ponto é jogado com 2.º serviço.
   - *A/B subiu à rede* (opcional) para a estatística de pontos na rede.
   - Atalhos: **Q** ponto A, **P** ponto B, **F** falta 1.º serviço, **Ctrl+Z** desfazer, **S** marcador.
2. **Grafismo**: cada botão faz TAKE/CLEAR (vermelho = no ar). **Esc** tira tudo.
   *Break/Set/Match point* aparece sozinho por baixo do marcador.
3. **Produção** (árbitro, comentadores, OBVAN, drone) — vem preenchido com os nomes do jogo.
4. **✎ Corrigir marcador…** — marcou mal? Tirar/dar pontos ou jogos a cada jogador; no histórico, apagar
   um ponto, trocar quem ganhou ou mudar o tipo. Os acertos (“Correção”) não contam para as estatísticas.
   **LOGS** — lista de tudo o que se fez (pontos, faltas, TAKE/CLEAR). *Apagar* risca o ponto ou a falta e
   recalcula o marcador; *Repor* volta a pô-lo. Nada se perde (Ctrl+Z também vai para os LOGS).
5. **Ficha do jogador** — escolher Jogador A/B e esquerda/direita antes (ou durante) o TAKE.
6. *Terminar jogo e voltar à preparação* — tira o grafismo do ar e marca o jogo como terminado.

### Se o software ou o PC forem abaixo

Cada ponto é gravado logo na base de dados, e `settings.json` (`session`) guarda o desporto, o jogo
que está no LIVE e os grafismos que estão no ar (marcador, torneio…). Ao abrir o BROADSport outra vez,
ele entra **direto nesse jogo, no LIVE, com o marcador de volta no ar** — é só continuar a marcar.
(Tutorial e configuração inicial continuam a aparecer primeiro se ainda não foram feitos.)

Base de dados: a tabela `matches` tem `status` (`prepared` / `live` / `finished`), `setup` (JSON com a
preparação) e `sort_order` (ordem na lista). Bases antigas ganham estas colunas sozinhas.

## Regras implementadas (`scoring.py`)

- 0-15-30-40, iguais, vantagem; ou ponto decisivo (no-ad / ponto de ouro).
- Set a 6 com 2 de diferença; tie-break a 7 aos 6-6.
- Último set: tie-break a 7, **super tie-break a 10 aos 6-6** (Grand Slams desde 2022), sem tie-break
  (vantagem), ou **match tie-break a 10** em vez do set (pares).
- Serviço alterna por jogo; no tie-break 1 ponto e depois 2 cada; quem recebeu primeiro no tie-break
  serve o set seguinte.
- Mudança de campo nos jogos ímpares e a cada 6 pontos no tie-break (o tracking usa isto para saber
  quem é quem).

Novos formatos: acrescente em `PRESETS`.

## Estatísticas (`stats.py`)

Ases, duplas faltas, % 1.º serviço, pontos ganhos com 1.º e 2.º serviço, break points (ganhos/
oportunidades, salvos), jogos de serviço, winners, erros não forçados/forçados, **bolas fora**,
erros na rede, pontos na rede, pontos na resposta, total de pontos, maior série de pontos e
**distância percorrida** (tracking). Os conjuntos mostrados (Serviço, Resumo, Erros, Completo,
Movimento) estão em `STAT_SETS`.

## Base de dados

`%APPDATA%\BROADSport\bases-de-dados\tennis.sqlite` (padel: `padel.sqlite`).
- Jogadores: dados pessoais, ranking, títulos, foto, ID ATP e **skills** livres (JSON).
- Torneios e encontros (todos os pontos + tracking) → confrontos diretos (H2H) automáticos.
- *Exportar JSON* (tudo), *CSV* (abre no Excel, separador `;`), *cópia .sqlite*.
- *Importar JSON* funde sem duplicar (pelo ID ATP ou pelo nome).

## Site da ATP

O site da ATP só entrega os dados a browsers, por isso o BROADSport tem um **browser interno** (o mesmo
motor do Chrome) que abre a página da ATP como qualquer browser. Se o site mostrar uma verificação,
ela aparece na janela e completa-se como no Chrome; o programa continua sozinho.

- **Com link**: na ficha do jogador cole o link (ex.: `…/players/carlos-alcaraz/a0e2/overview`, serve qualquer
  página do jogador) e carregue em *Ler da ATP*; ou cole o link no campo do nome do jogador e carregue Enter.
- **Sem link**: *Procurar na ATP* abre o site; ao abrir a página do jogador a importação começa sozinha.
- Traz: ranking atual, melhor ranking, idade (data de nascimento), altura (cm), peso (kg), profissional desde,
  país + **bandeira**, treinador, mão, esquerda, títulos e **fotografia**.
- Fotos em `%APPDATA%\BROADSport\fotos\tennis\`, bandeiras em `%APPDATA%\BROADSport\bandeiras\` (usadas em
  todos os grafismos com esse país). Os endereços estão em `config/atp.json`.

## Tracking

1. Preparação ▸ Tracking ▸ *Calibrar campo*: clicar nos 4 cantos exteriores do campo (por qualquer
   ordem) e nas 2 pontas da rede; ajustar a área fora do campo (m) e conferir LADO 1 / LADO 2.
   No separador Jogo escolhe-se quem está no LADO 1 no início; troca sozinho nas mudanças de campo.
2. No LIVE, *Ativar tracking*. O preview mostra o contorno do campo e as caixas A/B.
3. *Mapa de calor / distância* mostra onde cada jogador andou e quantos metros fez.

Limitações atuais: precisa de câmara fixa (o plano geral da câmara principal); ignora o árbitro
de cadeira e pessoas fora da zona do campo; a deteção da bola (para bolas fora automáticas) ainda não
existe — as bolas fora são marcadas pelo operador.
