# BROADSport — novidades

## 0.1.29

- **OVERLAYCREATOR — linha de tempo (fase B)**, ao estilo After Effects / Loopic:
  - uma linha por camada por baixo do ecrã, com régua em segundos e **cabeça de leitura** arrastável
  - **▶ Play, ⏸ Pausa, ■ Stop** (Espaço) e **Testar saída (CLEAR)**
  - barra da **entrada** de cada camada arrastável (quando começa e quanto dura); barra da **saída**
  - **keyframes ◆** de posição, opacidade, escala, rotação e revelar, com curvas suaves; arrastar a camada no ecrã cria o keyframe; arrastar o ◆ muda o instante
  - **animações prontas** (deslizar, aparecer, desaparecer, revelar, crescer, pulsar) aplicadas a partir do instante atual
  - **zona de LOOP**: a entrada toca uma vez e depois repete o loop enquanto está no ar
- No ar, as animações dos grafismos do utilizador usam a hora do frame (fluidas na saída NDI/DeckLink)

## 0.1.28

- Futebol ▸ Live: **Onze / esquema** (o campo com o esquema, números e nomes) também na coluna Grafismo, um botão por equipa com o nome dela — antes só estava no fundo do painel de cada equipa e em ecrãs mais pequenos ficava escondido
- O centro do Live passa a ter barra de deslocamento: em ecrãs pequenos nada fica cortado em baixo

## 0.1.27

- **OVERLAYCREATOR** — o editor de grafismos foi refeito com base no GT Title do vMix (fase A):
  - abre numa **janela própria** (minimizar, maximizar, usar o resto do PC; o programa não fica bloqueado)
  - ao abrir pergunta **o desporto** e só mostra os grafismos dele — nunca se misturam; grafismos antigos "para todos" podem ser trazidos para um desporto
  - **Importar imagens (PNG/JPG)**: uma ou várias imagens, cada uma vira uma camada (além de PSD e GTZIP)
  - **🔗 Ligar a dados…** em cada texto e imagem: a lista de dados do desporto (no futebol: equipas A e B, resultado, relógio, competição, jogador do botão, substituição, estatísticas, arbitragem, produção; no ténis: jogadores A/B, resultado, torneio, estatísticas, H2H), com exemplos e pesquisa
  - os valores de teste já são exemplos do desporto e a tabela mostra o que é cada dado
  - tutorial novo: Início ▸ OVERLAYCREATOR
- Próximas fases: linha de tempo com keyframes por camada e Play/Pausa (B), exportar/importar grafismos (C)

## 0.1.26

- **Animações fluidas na saída**: cada frame é desenhado com a hora do frame (avança sempre exatamente 1/fps, mesmo que um frame demore mais), e a saída NDI passa a ser cadenciada pelo próprio NDI — no OBS/vMix as entradas e saídas dos grafismos deixam de dar saltos
- O preview reaproveita o frame que foi para a saída em vez de desenhar outro (antes os dois "lutavam" pela cache e a saída tinha de redesenhar tudo a meio das animações)
- Alfa do NDI calculado pelo Qt em C++ (~13x mais rápido) e caixa do grafismo calculada pelo OpenCV — um frame de animação de ecrã inteiro passou de ~40 ms para ~9 ms

## 0.1.25

- **Multiview: um quadro em ecrã inteiro** — os quadros estão numerados; **Ctrl+Shift+1…9** mostra esse quadro em grande, **Ctrl+Shift+0** é o 10, dois algarismos seguidos dão 11, 12…; **Ctrl+Shift+←/→** anterior/seguinte; o mesmo número outra vez ou Ctrl+Shift+Backspace volta à grelha. Junta-se com o Ctrl+Shift+M (ampliado para ler). O ar não muda

## 0.1.24

- **Mais leve**: o multiview já não redesenha todos os grafismos 10 vezes por segundo (só quando os dados mudam), o vídeo de entrada é reduzido uma vez para os quadros e o fundo xadrez é um padrão — cerca de 4x menos trabalho por atualização
- Saídas: FILL + KEY e o alfa do NDI só se calculam quando o grafismo muda, e só na zona com grafismo
- Os grafismos só se redesenham quando os dados mudam mesmo (antes o relógio do futebol obrigava a redesenhar todos a cada segundo)
- Futebol: **Logótipo da competição** com a competição vazia agora pede o nome (antes não fazia nada)

## 0.1.23

- **Multiview ampliado para ler (Ctrl+Shift+M)**, em todos os desportos: cada grafismo ocupa o quadro todo para se lerem bem os nomes e números; só no multiview — o ar não muda. Carregar outra vez volta à posição real (no multiview em janela também com a tecla Z)
- README atualizado

## 0.1.22

- **Futebol ▸ Live ▸ Produção** agora é do futebol: árbitro e comentadores vêm do jogo preparado, a identificação traz a competição, jornada e estádio, e o que se muda fica gravado nesse jogo (acabou o "Árbitro de cadeira" e os textos do ténis)

## 0.1.21

- **Futebol: importar equipas automaticamente** da **API-Football** (plano grátis, 100 pedidos por dia): Equipas ▸ **Importar equipa…** procura pelo nome e traz logótipo, estádio, treinador com foto e o plantel completo (número, nome, posição, nacionalidade, nascimento, altura, peso, foto)
- **Atualizar plantel**: entram os novos, atualizam-se os que ficam, os que saíram ficam fora do plantel (não se apagam); o que mudou à mão não é substituído
- **Definições ▸ Dados desportivos**: de onde vêm os dados, como fazer a inscrição grátis, onde colar a chave, **Testar ligação** (plano e pedidos de hoje), época e limites

## 0.1.20

- **Tutorial de início novo**: boas-vindas e para que serve o programa (open source, criado por Daniel Nunes), os desportos por alto, primeiros passos, **definições em detalhe** e **cuidados a ter** (formatos, fill + key, rede/NDI, computador, dados e direitos)
- Cada desporto com o seu tutorial: Ténis, Padel, Futebol, Futsal e Em breve; as categorias abrem com um clique

## 0.1.19

- **Futebol refeito de raiz** (Leis do Jogo IFAB, como na UEFA e na Liga Portugal), com Preparação e Live como o ténis
- **Base de dados**: equipas (nome curto do marcador, cores, logótipo, treinador e foto, estádio), jogadores (número, nome na camisola, posição, nacionalidade, nascimento, altura, pé, foto, capitão) e competições com logótipo; equipas de exemplo inventadas
- **Preparação do jogo**: competição, jornada, estádio, data, regras (Campeonato, UEFA fase de liga, UEFA eliminatória e Taças com prolongamento e penáltis, Particular, Formação), equipas, **esquema tático** e **onze + suplentes** (onze automático pelas posições), equipa de arbitragem (árbitro, assistentes, 4.º árbitro, VAR, AVAR), comentadores, patrocinadores
- **Live**: relógio manual ou **ligado a um sistema externo** (UDP/TCP), compensação com placa, posse de bola; lances por jogador (golo, penálti, autogolo, cartões, faltas, cantos, foras de jogo, remates, defesas), substituições com limites e paragens, 2.º amarelo = vermelho, penáltis de desempate; LOGS para apagar e repor
- **Grafismos em dois estilos — Detalhado e Simples**: marcador, apresentação do jogo, onze com o campo e o esquema (número e nome por baixo de cada jogador), jogador, treinador, cartão, falta, substituição, golo, equipa de arbitragem, patrocinadores, compensação, replay, VAR, resultado com marcadores, estatísticas e penáltis; podem ser trocados por grafismos seus
- Relatório PDF do jogo, recuperação depois de falha (o relógio continua certo) e tutorial do futebol com imagens
- No multiview, o quadro da entrada com o grafismo chama-se agora **PREVIEW** (as saídas levam sempre só o grafismo: fill + key)

## 0.1.18

- **Multiview só com o que se usa**: só aparecem (e só se podem escolher) os grafismos ligados a um botão do desporto aberto — templates soltos e grafismos sem botão ficam de fora; um grafismo que esteja no ar aparece sempre

## 0.1.17

- **Jogos terminados ficam guardados** na lista (com ✓): resultado à vista e botões **Exportar relatório PDF**, **Reiniciar o jogo**, **Jogar outro igual** e **Apagar**
- **Relatório PDF do jogo**: torneio, árbitro, resultado por sets e duração, fichas dos jogadores, estatísticas completas, tracking (distâncias e mapa de calor), todos os pontos pela ordem (incluindo os apagados) e o registo de grafismo
- **Multiview à escolha**: Saídas ▸ "Escolher o que aparece no multiview…" (quadros e ordem); cada jogo pode ter o seu (Preparação ▸ Jogo ▸ Multiview deste jogo)

## 0.1.16

- **Calibração do tracking nova**: clicar nos 4 cantos por qualquer ordem e nas 2 pontas da **rede** — funciona com a câmara de frente, de lado ou em diagonal (a rede já não sai ao contrário); pontos arrastáveis para afinar
- **Área fora do campo** ajustável (metros atrás das linhas de fundo e dos lados), desenhada a tracejado
- **LADO 1 / LADO 2** desenhados na imagem com o nome do jogador; no jogo escolhe-se quem começa no Lado 1 e nas mudanças de campo troca sozinho
- Botão **Trocar lados** no Live: corrige desde o início e passa os metros e o mapa de calor para o jogador certo
- A travessia na mudança de campo já não conta como distância percorrida

## 0.1.15

- **Tutorial completo** em Ajuda ▸ Tutorial (F1), por categorias: Início (bem-vindo, definições e hardware) e Ténis (preparar jogos, base de dados, testes, tracking, grafismo com exemplos em imagem, operação no Live, correções e LOGS, recuperação); também na primeira utilização
- **Definições** com menu lateral (sem setas), janela que se pode aumentar, páginas com títulos; nas Saídas só aparecem os campos do tipo escolhido
- Grafismos de origem **neutros**: cores do tema, sem marcas nem logótipos (o Player vs Player e a Ficha do jogador deixaram de ter cores próprias); os originais ficam sempre disponíveis e podem ser editados ou substituídos
- Barras de scroll mais discretas em todo o programa

## 0.1.14

- Botão **LOGS** no Live: tudo o que se fez no jogo (pontos, faltas no 1.º serviço, TAKE/CLEAR de grafismo), do mais recente para o mais antigo
- **Apagar e repor**: um ponto ou uma falta marcados por engano apagam-se nos LOGS e o marcador é recalculado; se apagar por engano, "Repor" volta a pô-lo no sítio
- Desfazer (Ctrl+Z) e as correções também ficam nos LOGS e podem ser repostos; tudo fica gravado com o jogo

## 0.1.13

- **Corrigir marcador** (Live): tirar ou dar pontos e jogos a cada jogador, e no histórico apagar um ponto, trocar quem o ganhou ou mudar o tipo; os acertos não entram nas estatísticas e servem também para começar um jogo a meio
- **Ficha do jogador**: escolher o jogador (A ou B) e o lado do ecrã (esquerda ou direita); muda logo se estiver no ar — também nas versões editáveis e nos seus grafismos

## 0.1.12

- **Saídas só com grafismo**: o vídeo da entrada nunca sai para a régie (fica só no preview). Os modos "Programa" e "keyer interno" foram retirados (definições antigas passam sozinhas para alfa / fill+key)
- Novos modos **Só FILL** e **Só KEY** para placas e UltraStudio (USB/Thunderbolt) sem keyer, e botão "Par FILL + KEY" nas Saídas
- **Tracking**: detetor YOLOX incluído no programa (licença Apache-2.0), na placa gráfica (DirectML/CUDA); o painel diz porque não está a analisar (sem imagem, por calibrar, erro…)
- Nova aba **Desempenho** nas Definições: prioridade do programa, placa gráfica (alto desempenho/NVIDIA), placa para o tracking e "Testar o detetor"
- **Player vs Player** novo: logótipo do evento grande ao centro e, por baixo, as caixas dos dois jogadores com país e "VS"
- Nova **Ficha do jogador** (A e B): país, idade, ano de nascimento, altura, peso, ranking, profissional desde e treinador — com versão editável (logótipos, rodapé, cores)

## 0.1.11

- Novo grafismo **Player vs Player**: jogador A à esquerda, logótipo do evento ao meio (ou "VS"), jogador B à direita, com bandeiras e nacionalidades
- **Logótipo do evento** (ex.: OPEN BELÉM) na preparação do jogo; aparece no Player vs Player, na apresentação do encontro, no torneio/ronda e nos seus grafismos (camada LOGO)
- **Trocar o grafismo de qualquer botão** pelo seu (GTZIP, PSD ou feito no editor): na Preparação ▸ Grafismos ou com o botão direito no Live; os nomes, fotos, bandeiras, rankings, logótipo… continuam a vir da base de dados pelo nome das camadas (NOME A, FOTO B, LOGO, RONDA…)
- **Editar** os grafismos do BROADSport: cria uma versão editável (cores, letra, posições, animações) e abre no editor
- **Presets de grafismo**: guardar e carregar conjuntos de escolhas (um por evento); cada jogo pode ter o seu
- Calibração do tracking passou para a Preparação (separador Tracking)

## 0.1.10

- Corrigido o erro "Internal C++ object (QTimer) already deleted" que aparecia ao guardar as definições depois de abrir a aba Testes ou um desporto
- Nova janela **Definições** (Ctrl+,) com separadores, como no MapSim: Geral, Rede, Áudio, Entrada de vídeo, Saídas, Multiview, Atalhos, Atualizações, Novidades e Sobre
- Abre por cima do ecrã atual: o jogo continua no ar enquanto se mexe nas definições
- **Atualizações**: versão instalada, procurar agora, procurar ao abrir; **Novidades**: lista de alterações de cada versão; **Sobre**: criador, GitHub, pasta de dados e registos
- O assistente de configuração inicial continua disponível em Definições ▸ Assistente

## 0.1.9

- Ténis e padel com dois modos: **Preparação** (jogadores, torneio, formato, árbitro, comentadores, base de dados, grafismos e Testes) e **Live** (só os botões de operação)
- Lista de **jogos preparados com antecedência**: novo, duplicar, ordenar, apagar; o próximo jogo herda torneio, campo, formato, árbitro e comentadores
- Ao terminar o jogo volta à preparação com o jogo seguinte já selecionado; "◀ Preparação" deixa o jogo em pausa e "VOLTAR AO LIVE" retoma-o
- **Recuperação depois de falha**: cada ponto fica gravado e, ao abrir o programa, entra direto no jogo que estava no ar, no Live, com o marcador e restantes grafismos de volta no ar
- A aba Testes (barras e mil ciclos) passa a existir só na preparação; ao ir para o Live com o teste no ar, pergunta se o desliga
- O árbitro e os comentadores de cada jogo vão sozinhos para os grafismos de produção quando o jogo entra no Live

## 0.1.8

- Nova aba **Testes** (em cada desporto e no menu inicial): barras EBU com identificação do veículo (OBVAN), evento e relógio, e tom de 1 kHz ("mil ciclos")
- Áudio de teste: 2, 4, 8 ou 16 canais; tom em todos, só esquerdo (1, 3, 5…), só direito (2, 4, 6…), identificação EBU (esquerdo com cortes) ou só um canal; nível -18/-20 dBFS ou à escolha; ouvir na placa de som
- O sinal de teste sai em todas as saídas: NDI com áudio e DeckLink com áudio embebido no SDI; aviso vermelho na barra de estado enquanto está no ar
- Novo painel **Produção** (todos os desportos): árbitro, comentadores, identificação do veículo e imagem de drone, com TAKE/CLEAR; os nomes ficam guardados

## 0.1.7

- Importar títulos do vMix (.gtzip): camadas, textos, imagens, formas, gradientes e as animações de entrada e saída (Fade, Fly, Reveal, Expand, Zoom, ZoomFade, Rotate…)
- Camadas com nomes como NOME, PAÍS, IDADE, NASCIDO EM, ALTURA, PESO, RANKING, PROF. DESDE, TREINADOR ligam-se sozinhas aos dados do jogador; escolha do Jogador A/B no painel
- Nome do país em português, ano de nascimento e bandeira disponíveis nos grafismos
- Editor: novos efeitos (voar de fora do ecrã, revelar do centro, zoom com fade, rodar), efeitos combinados, alinhamento vertical, texto por defeito, contornos, elipses, rotação
- Código reorganizado: ténis em engine/data/graphics/ui, templates num pacote próprio, uma janela por ficheiro; novo docs/MAPA-DO-CODIGO.md

## 0.1.6

- ATP: importação com browser interno (o mesmo motor do Chrome). Abre a página da ATP como um browser normal e traz ranking atual, melhor ranking, idade, altura (cm), peso (kg), profissional desde, país com BANDEIRA, treinador, mão, esquerda, títulos e FOTOGRAFIA
- Funciona com link (ex.: …/players/carlos-alcaraz/a0e2/overview), colando o link no nome do jogador, ou procurando no site da ATP dentro do programa (ao abrir a página do jogador, importa sozinho)
- Bandeiras nos grafismos (marcador, apresentações, resultado) em vez do código do país
- Apresentações mostram peso, profissional desde, melhor ranking e treinador
- Instalador inclui todos os desportos (padel, futsal e os 'Em breve' faltavam na versão anterior)

## 0.1.5

- Multiview nos ecrãs secundários (saídas HDMI da gráfica): PGM, entrada limpa e todos os grafismos como ficam no ar, mesmo os que não estão, com moldura vermelha nos que estão no ar. Nunca usa o ecrã principal. Saídas ▸ Multiview (Ctrl+M) e passo "Multiview" na configuração
- ATP: quando o site recusa o programa, há um plano B — abrir os dados no browser, copiar (Ctrl+A, Ctrl+C) e "Colar dados copiados"; a foto continua a ser tentada sozinha
- Resultado: título certo antes de acabar o 1.º set

## 0.1.4

- Atualização dentro da app: ao abrir (e de 6 em 6 horas) verifica se há versão nova, mostra as novidades, descarrega com barra de progresso, instala e volta a abrir o programa sozinho
- Ajuda ▸ Procurar atualizações faz o mesmo a pedido
- Bases de dados, definições e grafismos ficam intactos nas atualizações

## 0.1.3

- Ténis: importar jogador colando qualquer link da ATP (perfil, estatísticas, bio), na ficha ou no campo do nome
- Ficha do jogador com scroll, em duas colunas e a caber no ecrã

## 0.1.2

- Cada desporto na sua pasta; código comum em sports/_shared

## 0.1.1

- Primeira versão com instalador
