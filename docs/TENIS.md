# Ténis

## Operação

1. **Jogadores**: escreva o nome — aparecem sugestões da base de dados. Se não existir, *ATP*
   pesquisa no site oficial e importa ficha + foto. *✎* abre/cria a ficha (com skills).
2. **Torneio, ronda, campo**.
3. **Formato** (ATP/WTA 3 sets, Grand Slam, pares, padel…), quem serve primeiro e quem está do lado
   da câmara (para o tracking) ▸ *Novo encontro*.
4. **Marcar pontos**: cada coluna é de um jogador e regista o que **esse** jogador fez:
   - *PONTO / Ás / Winner* → ganha o ponto;
   - *Dupla falta / Erro não forçado / Erro forçado / Bola fora / Rede* → o adversário ganha.
   - *Falta no 1.º serviço (F)* antes do ponto = o ponto é jogado com 2.º serviço.
   - *A/B subiu à rede* (opcional) para a estatística de pontos na rede.
   - Atalhos: **Q** ponto A, **P** ponto B, **F** falta 1.º serviço, **Ctrl+Z** desfazer, **S** marcador.
5. **Grafismo**: cada botão faz TAKE/CLEAR (vermelho = no ar). **Esc** tira tudo.
   *Break/Set/Match point* aparece sozinho por baixo do marcador.

Tudo é gravado a cada ponto. Se o programa fechar a meio, ao voltar oferece-se para continuar.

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

1. *Calibrar campo*: clicar nos 4 cantos exteriores do campo (linhas de pares) na imagem da câmara
   principal, pela ordem pedida.
2. *Ativar tracking*. O preview mostra o contorno do campo e as caixas A/B.
3. *Mapa de calor / distância* mostra onde cada jogador andou e quantos metros fez.

Limitações atuais: precisa de câmara fixa (o plano geral da câmara principal); ignora o árbitro
de cadeira e pessoas fora da zona do campo; a deteção da bola (para bolas fora automáticas) ainda não
existe — as bolas fora são marcadas pelo operador.
