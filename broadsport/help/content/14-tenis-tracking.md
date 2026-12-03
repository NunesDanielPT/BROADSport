# Tracking dos jogadores

O tracking deteta os dois jogadores na imagem da entrada e calcula **onde andaram** (mapa de calor) e
**quantos metros** fizeram. Usa o detetor **YOLOX** que vem com o programa e corre na **placa gráfica**.

## 1. Calibrar (na Preparação)
**Preparação ▸ Tracking ▸ Calibrar campo**: com a câmara já no plano do jogo, clique nos **4 cantos
exteriores** do campo pela ordem pedida. Fica guardado — só se repete se a câmara mudar.

![Tracking](img/prep-tracking.png)

## 2. Ligar (no Live)
Painel **Tracking dos jogadores**: **Ativar tracking**. *Mostrar deteções no preview* desenha o campo
e as caixas A/B por cima da imagem. **Pausar** (ex.: intervalos) e **Zerar**.

## 3. Ler o estado
A linha por baixo diz sempre o que se passa:
- *A carregar o detetor…* — só nos primeiros segundos;
- *⚠ sem imagem da entrada* — verifique Definições ▸ Entrada de vídeo;
- *⚠ Campo por calibrar* — volte à Preparação ▸ Tracking;
- *YOLOX (GPU 0 DirectML) · 12 análises/s · 2 pessoas* — está a funcionar.

Se aparecer **CPU** em vez de GPU: Definições ▸ Desempenho ▸ *Placa para o tracking* e **Testar o detetor**.

## 4. No ar
Botão **Mapa de calor / distância**, e as linhas de distância nas **Estatísticas** (conjunto "Movimento").
