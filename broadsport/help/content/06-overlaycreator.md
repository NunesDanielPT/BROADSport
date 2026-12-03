# OVERLAYCREATOR — criar os seus grafismos

O OVERLAYCREATOR é o editor de grafismos do BROADSport, pensado à maneira do **GT Title do vMix**:
tela no meio, camadas e propriedades à direita, e cada texto ou imagem ligado aos dados do jogo.
É o mesmo editor para todos os desportos.

**Abrir:** `Ctrl+G`, menu Grafismo ▸ OVERLAYCREATOR, ou **Abrir o OVERLAYCREATOR…** na Preparação
(separador Grafismos). Abre numa **janela própria**: pode minimizá-la, maximizá-la e usar o resto do PC
(procurar imagens, abrir o Photoshop…) sem fechar nada. O jogo continua no ar.

## 1. Escolher o desporto
![Escolher o desporto](img/overlaycreator-desporto.png)

Ao abrir pelo menu, pergunta primeiro **para que desporto** é o grafismo. Daí em diante só aparecem os
grafismos desse desporto — nunca se misturam. Aberto a partir de um desporto, entra logo nele.
**Mudar de desporto** (canto superior direito) volta a esta escolha.

Grafismos de versões antigas, guardados para "todos os desportos", aparecem num botão
**Trazer … grafismo(s) antigo(s) sem desporto…**: escolha quais passam a ser deste desporto.

## 2. Criar ou importar
![OVERLAYCREATOR](img/overlaycreator.png)

- **+ Novo** — começa com um fundo e um texto.
- **Importar PSD…** — cada layer do Photoshop vira uma camada (camadas com nomes como NOME, FOTO,
  LOGO, ALTURA ligam-se sozinhas aos dados).
- **Importar GTZIP (vMix)…** — os seus títulos do vMix.
- **Importar imagens (PNG/JPG)…** — escolha uma ou várias imagens; cada uma vira uma camada.
  Uma imagem do tamanho do ecrã (1920×1080) fica no sítio certo; as mais pequenas ficam ao centro.
- **+ Texto / + Imagem / + Retângulo** acrescentam camadas ao grafismo aberto.

## 3. Ligar a dados
![Ligar a dados](img/overlaycreator-dados.png)

Escolha uma camada de texto ou imagem e carregue em **🔗 Ligar a dados…**. Aparece a lista do
desporto — no futebol: Equipa A e B (nome, sigla, logótipo, treinador), resultado e relógio, competição,
o jogador do botão (golo, cartão, falta, ficha), substituição, estatísticas, arbitragem e produção.
Pode procurar por palavras ("logótipo", "golos").

- Num **texto**: se estava vazio fica só o dado; se já tinha texto, o dado é acrescentado.
  Pode juntar vários: `{home.short} {score.home}-{score.away} {away.short}`.
- Numa **imagem**: só aparecem os dados que são imagens (logótipos, fotos, bandeiras).

Enquanto desenha vê **valores de exemplo**. A tabela **Dados ligados** mostra cada campo, o que é e o
valor de teste (pode mudá-lo para experimentar textos compridos). **No ar o valor vem sozinho do jogo.**

## 4. Usar no ar
Guarde e, na Preparação ▸ **Grafismos**, escolha o seu grafismo para o botão que quer (ex.: o seu
"Apresentação do jogo" no lugar do original). Ao fazer TAKE já leva os dados do jogo.

## Em breve
Linha de tempo com keyframes por camada, Play/Pausa, zonas de entrada/loop/saída e exportar/importar
grafismos para levar para outro PC.
