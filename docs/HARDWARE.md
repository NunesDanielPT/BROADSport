# Hardware: NDI, DeckLink, key e tracking

## NDI

- Instalar **NDI Tools** ou **NDI Runtime** (ndi.video). O BROADSport encontra a biblioteca pela
  variável `NDI_RUNTIME_DIR_V6`/`V5` que o instalador cria.
- **Saída "só grafismo com alfa"**: o stream NDI leva o canal alfa. No vMix/OBS/Tricaster/ATEM (com
  conversor NDI) usa-se como fonte com key/alfa.
- **Saída "programa"**: vídeo de entrada + grafismo.
- Com duas placas de rede: definir no *NDI Access Manager* qual a placa usada para NDI.

## Blackmagic DeckLink

- Instalar **Blackmagic Desktop Video**.
- **Fill + Key externo**: placas com keyer externo (ex.: DeckLink Duo 2, 4K Extreme, 8K Pro).
  O fill sai num SDI e o key no seguinte; ligar à mesa como key (linear/DSK).
- **Keyer interno**: a placa mistura o grafismo sobre o vídeo que entra nela e envia o resultado.
- O formato da saída (ex.: 1080i50) tem de ser igual ao da régie.

## Lista de testes com hardware (por fazer)

- [ ] Entrada NDI: ver o vídeo no preview
- [ ] Saída NDI com alfa num recetor (vMix/OBS/Studio Monitor) — verificar transparência
- [ ] Entrada DeckLink 1080i50 e deteção automática de formato
- [ ] Saída DeckLink programa
- [ ] DeckLink fill+key externo numa ATEM — verificar se o fill deve ser pré-multiplicado
      (se as bordas aparecerem escuras ou claras, trocar `premultiplied` em `engine.py`)
- [ ] Keyer interno
- [ ] Tracking com o plano geral de um jogo real (`Ficheiro de vídeo` serve para ensaiar)

Se algo falhar, o log está em `%APPDATA%\BROADSport\logs\broadsport.log`.

## Tracking (IA)

- Modelo YOLO ONNX em `%APPDATA%\BROADSport\modelos\` (ver `models/README.md`).
- No Windows corre na placa gráfica via DirectML (NVIDIA/AMD/Intel). A RTX 5060 Ti ou a RTX 4060
  chegam bem para analisar 12–25 imagens/s.
- Definições em `settings.json` → `tracking` (modelo, GPU, analisar 1 em cada N frames, confiança).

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
