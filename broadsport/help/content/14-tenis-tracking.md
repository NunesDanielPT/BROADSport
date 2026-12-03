# Tracking dos jogadores

O tracking deteta os dois jogadores na imagem da entrada e calcula **onde andaram** (mapa de calor) e
**quantos metros** fizeram. Usa o detetor **YOLOX** que vem com o programa e corre na **placa gráfica**.

## 1. Calibrar (na Preparação)
**Preparação ▸ Tracking ▸ Calibrar campo…**, com a câmara já no plano do jogo (de frente, de lado ou em
diagonal — tanto faz):
1. clique nos **4 cantos exteriores** do campo (linhas de pares), **por qualquer ordem**, à volta;
2. clique nas **2 pontas da rede** (onde a rede toca nas linhas laterais) — é assim que o programa sabe
   quais são as linhas de fundo;
3. arraste qualquer ponto para afinar; o desenho mostra o **campo** (amarelo), a **rede calculada**
   (branco — tem de cair em cima da rede verdadeira), a **área fora do campo** (laranja tracejado) e o
   **LADO 1** (azul) e **LADO 2** (laranja);
4. ajuste a **área fora do campo** em metros (atrás das linhas de fundo e dos lados): é onde o tracking
   ainda conta os jogadores (ex.: a correr atrás da linha de fundo) — fora dela ignora (apanha-bolas,
   público, árbitro de cadeira);
5. **Trocar Lado 1 ↔ Lado 2** se quiser os nomes ao contrário; **Guardar calibração**.

![Calibrar](img/calibrar.png)

Fica guardada para os jogos seguintes (só se repete se a câmara mudar).

## Quem está em que lado
- No separador **Jogo** de cada jogo: *No LADO 1 no início* — **A** ou **B**.
- O separador **Tracking** mostra a imagem com os nomes em cada lado, para confirmar.
- Nas **mudanças de campo** (jogos ímpares e de 6 em 6 pontos no tie-break) o programa troca sozinho.
- No Live, se estiverem trocados: **Trocar lados** corrige desde o início do jogo e passa para o jogador
  certo os metros e o mapa de calor já contados — assim as estatísticas no fim saem certas.

![Tracking](img/prep-tracking.png)

## 2. Ligar (no Live)
Painel **Tracking dos jogadores**: **Ativar tracking**. *Mostrar deteções no preview* desenha o campo,
a rede, a área fora, os lados com os nomes e as caixas A/B. **Pausar** (ex.: intervalos), **Zerar** e
**Trocar lados**. Por baixo aparece sempre *LADO 1: … · LADO 2: …*.

## 3. Ler o estado
A linha por baixo diz sempre o que se passa:
- *A carregar o detetor…* — só nos primeiros segundos;
- *⚠ sem imagem da entrada* — verifique Definições ▸ Entrada de vídeo;
- *⚠ Campo por calibrar* — volte à Preparação ▸ Tracking;
- *YOLOX (GPU 0 DirectML) · 12 análises/s · 2 pessoas* — está a funcionar.

Se aparecer **CPU** em vez de GPU: Definições ▸ Desempenho ▸ *Placa para o tracking* e **Testar o detetor**.

## 4. No ar
Botão **Mapa de calor / distância**, e as linhas de distância nas **Estatísticas** (conjunto "Movimento").
