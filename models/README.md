# Modelos de IA para o tracking

O BROADSport já traz o **`yolox_s.onnx`** (YOLOX da Megvii, licença **Apache-2.0** — pode ir dentro de
software vendido). Corre na placa gráfica (DirectML no Windows: NVIDIA, AMD ou Intel; CUDA se existir).
Escolha a placa em Definições ▸ Desempenho e use "Testar o detetor".

Para usar outro modelo, coloque o `.onnx` em `%APPDATA%\BROADSport\modelos\` e escreva o nome em
`settings.json` (`tracking.model_file`). Sem nenhum modelo, usa o detetor HOG do OpenCV (fraco).

## Como obter o `yolo11n.onnx`

Num PC com Python:

```
pip install ultralytics
yolo export model=yolo11n.pt format=onnx imgsz=640
```

Copie o `yolo11n.onnx` criado para a pasta acima. Modelos maiores (`yolo11s`, `yolo11m`) são mais
precisos e mais lentos; com a RTX 5060 Ti o `yolo11s` corre bem. Mude o nome em `settings.json`
(`tracking.model_file`).

## Licença (importante se for vender o software)

Os modelos YOLO da Ultralytics são **AGPL-3.0**. Para uso comercial fechado é preciso a licença
empresarial da Ultralytics ou trocar por um modelo com licença permissiva (ex.: YOLOX, RT-DETR — Apache 2.0).
O código do detetor (`broadsport/tracking/detector.py`) está separado para facilitar essa troca.
