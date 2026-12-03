# Definições e hardware

Menu **Definições ▸ Definições…** (`Ctrl+,`) ou o botão **⚙ Definições** no menu inicial.
A janela abre por cima do que estiver aberto: o jogo continua no ar enquanto se mexe.
Nada muda até carregar em **Guardar**. **Procurar hardware outra vez** volta a ver placas e fontes NDI.

## Entrada de vídeo
O sinal que o operador vê no preview (e que o tracking analisa): **NDI**, **DeckLink**, um **ficheiro**
de vídeo (para ensaiar sem hardware) ou o padrão de teste.

![Entrada](img/definicoes-entrada.png)

## Saídas — sempre só o grafismo
- **NDI**: *Grafismo com ALFA* — o vMix, OBS, TriCaster… leem a transparência do próprio sinal.
- **DeckLink com keyer** (Duo, Quad, 4K Extreme…): *FILL + KEY pelo keyer da placa* — o FILL sai numa
  SDI e o KEY na SDI do lado. Na mesa: key linear (DSK).
- **Placas sem keyer e UltraStudio (USB / Thunderbolt)**: duas saídas, uma **Só FILL** e outra **Só KEY**.
  O botão **+ Par FILL + KEY** cria as duas de uma vez. Na mesa: key linear com *pré-multiplicado* ligado.
- O **formato** (ex.: 1080i50) tem de ser igual ao da régie.

![Saídas](img/definicoes-saidas.png)

## Rede, áudio e multiview
- **Rede**: a placa ligada aos equipamentos (NDI) e a placa com internet (ATP, atualizações).
- **Áudio**: placa de som para ouvir o tom de teste.
- **Multiview**: grelha com o PREVIEW (entrada + grafismo, só para ver), a entrada e os grafismos nos **ecrãs secundários** (HDMI) —
  nunca no ecrã principal. Liga/desliga com `Ctrl+M`. **Saídas ▸ Escolher o que aparece no multiview…**
  marca só os quadros que quer e a ordem; cada jogo pode ter a sua escolha (Preparação ▸ Jogo).
  Só entram grafismos **ligados a um botão** do desporto aberto (os outros nem aparecem na lista).

## Desempenho
- **Prioridade do programa**: *Alta* em emissão.
- **Placa gráfica do programa**: *Alto desempenho* usa a placa dedicada (NVIDIA). Vale no próximo arranque.
- **Placa para o tracking** e **Testar o detetor**: diz se a IA corre na GPU ou no CPU e quantas análises
  por segundo faz.

![Desempenho](img/definicoes-desempenho.png)

## Atualizações, Novidades e Sobre
Versão instalada e *Procurar agora*; a lista do que mudou em cada versão; criador, pasta de dados e registos.
