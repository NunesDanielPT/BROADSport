# Grafismo — o OVERLAYCREATOR

**Grafismo ▸ OVERLAYCREATOR** (`Ctrl+G`) ou **Abrir o OVERLAYCREATOR…** na Preparação. Abre numa janela
própria, já no ténis e com os dados do jogo selecionado (nomes, bandeiras, fotos e logótipo verdadeiros).
O guia completo (escolher o desporto, importar imagens, **Ligar a dados…**) está em
Início ▸ OVERLAYCREATOR.

![Editor](img/editor.png)

## As partes do editor
- **Esquerda — Grafismos**: *+ Novo*, *Importar PSD…*, *Importar GTZIP (vMix)…*, *Importar imagens (PNG/JPG)…*, *Duplicar*, *Abrir pasta*, *Apagar*.
- **Centro — ecrã**: clique numa camada para a escolher e arraste para a mover.
  **▶ Testar animação** e a **linha de tempo** mostram as entradas e saídas.
- **Campos {…}**: valores de teste para os campos que não vêm do jogo.
- **Direita — propriedades**: nome, *sai sozinho após* (segundos), *grupo* (grafismos do mesmo
  grupo substituem-se), lista de **camadas** (a de baixo fica por cima) e as propriedades da camada.

## Camadas
- **Texto**: texto com `{campos}`, letra, tamanho, peso, cor, alinhamento, maiúsculas, *encolher para
  caber*, contorno, texto por defeito (fallback).
- **Imagem**: ficheiro ou `{campo}` (foto, bandeira, logótipo), manter proporção.
- **Retângulo / elipse**: cor, **gradiente**, cantos redondos, contorno.
- Todas: posição, tamanho, opacidade, rotação, visível.

## Animações
Cada camada tem **entrada**, **saída** e (opcional) **saída automática**: efeito, atraso, duração e
suavização. Efeitos: Fade, desliza, **voa de fora do ecrã**, **revela** (esquerda/direita/centro…),
Zoom, Zoom com ressalto, Zoom com fade, Roda — e podem combinar-se (ex.: `fade+slide_left`).
Dica: atrasos diferentes por camada (fundo 0 s, nomes 0,2 s, dados 0,3 s…) dão o efeito "profissional".
