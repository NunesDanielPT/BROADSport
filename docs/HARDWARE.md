# Hardware: NDI, DeckLink, key e tracking

**Regra: sai SEMPRE só o grafismo, com transparência.** O vídeo da entrada serve só para o operador ver
o jogo no preview (e para o tracking) — nunca volta para a mesa de realização.

## NDI

- Instalar **NDI Tools** ou **NDI Runtime** (ndi.video). O BROADSport encontra a biblioteca pela
  variável `NDI_RUNTIME_DIR_V6`/`V5` que o instalador cria.
- **Grafismo com ALFA**: o sinal NDI leva o canal alfa. No vMix/OBS/TriCaster usa-se como fonte com key.
- Também há *Só FILL* / *Só KEY* (dois sinais NDI) para recetores que querem fill e key separados.
- Com duas placas de rede: definir no *NDI Access Manager* qual a placa usada para NDI.

## Blackmagic DeckLink / UltraStudio

- Instalar **Blackmagic Desktop Video**.
- **FILL + KEY pelo keyer da placa**: placas com keyer (ex.: DeckLink Duo 2, Quad 2, 4K Extreme, 8K Pro).
  O fill sai num SDI e o key no SDI do lado; ligar à mesa como key linear (DSK).
- **Placas / UltraStudio (USB, Thunderbolt) sem keyer**: duas saídas — uma em *Só FILL*, outra em *Só KEY*
  (botão *Par FILL + KEY* em Definições ▸ Saídas). O FILL vai pré-multiplicado sobre preto e o KEY é o alfa
  em tons de cinzento: na mesa, key linear com "pré-multiplicado" ligado.
- O formato da saída (ex.: 1080i50) tem de ser igual ao da régie.

## Lista de testes com hardware (por fazer)

- [ ] Entrada NDI: ver o vídeo no preview
- [ ] Saída NDI com alfa num recetor (vMix/OBS/Studio Monitor) — verificar transparência
- [ ] Entrada DeckLink 1080i50 e deteção automática de formato
- [ ] DeckLink fill+key pelo keyer numa ATEM — bordas sem halo
- [ ] Par Só FILL + Só KEY numa UltraStudio / DeckLink sem keyer
- [ ] Tracking com o plano geral de um jogo real (`Ficheiro de vídeo` serve para ensaiar)

Se algo falhar, o log está em `%APPDATA%\BROADSport\logs\broadsport.log`.

## Desempenho e placa gráfica

Definições ▸ **Desempenho**:
- *Prioridade do programa*: Alta (recomendado em emissão).
- *Placa gráfica do programa*: Alto desempenho = placa dedicada (NVIDIA). Grava a mesma preferência que
  Definições do Windows ▸ Ecrã ▸ Gráficos; vale no próximo arranque.
- *Placa para o tracking* e **Testar o detetor**: mostra se está a correr na GPU (DirectML) ou no CPU e
  quantas análises por segundo consegue.

## Tracking (IA)

- Vem com o modelo **YOLOX-S** (Apache-2.0) — não é preciso instalar nada. Outros modelos: `models/README.md`.
- No Windows corre na placa gráfica via DirectML (NVIDIA/AMD/Intel). A RTX 5060 Ti ou a RTX 4060
  chegam bem para analisar 12–25 imagens/s.
- O painel de tracking no LIVE diz o que se passa: a carregar, sem imagem da entrada, campo por calibrar,
  erro, ou quantas análises/s e quantas pessoas vê.
- Calibração: Preparação ▸ Tracking.

## Testes de sinal (barras + mil ciclos)

Aba **Testes** (dentro de cada desporto, ou no menu inicial ▸ *Testes de sinal*):

- Imagem: barras EBU 75 % com o nome do veículo (OBVAN), 2 linhas de texto, o resumo do áudio e o relógio;
  ou só a identificação; ou preto.
- Áudio a 48 kHz: 2/4/8/16 canais, 1 kHz (ou outra frequência), -18 dBFS (EBU) / -20 dBFS (SMPTE) ou outro nível.
  Modos: todos os canais, só esquerdo (ímpares), só direito (pares), identificação EBU (esquerdo com corte de
  250 ms a cada 3 s) e só um canal.
- **Enviar sinal de teste** substitui o grafismo em TODAS as saídas. NDI leva o áudio no stream; DeckLink
  embebe-o no SDI (a placa usa 2, 8 ou 16 canais — o resto vai em silêncio).
- *Ouvir na placa de som* toca os canais 1 e 2 na placa escolhida na configuração.
- O nome do veículo é o mesmo do painel **Produção** (identificação para a continuidade).

A testar em hardware: áudio DeckLink embebido e receção do áudio NDI num recetor (Studio Monitor / vMix).
