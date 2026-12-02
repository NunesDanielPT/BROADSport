# Modelos de IA para o tracking

O BROADSport deteta os jogadores com um modelo YOLO em formato **ONNX**.
Coloque o ficheiro em `%APPDATA%\BROADSport\modelos\` (o nome por defeito é `yolo11n.onnx`).

Sem modelo, o programa usa um detetor básico do OpenCV (HOG) — funciona, mas falha muito.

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
