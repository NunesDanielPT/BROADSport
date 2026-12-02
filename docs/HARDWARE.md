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
