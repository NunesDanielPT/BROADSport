# Grafismo — mudar o que sai em cada botão

**Preparação ▸ Grafismos ▸ Que grafismo sai em cada botão.** Para cada botão do Live escolha:
- **Original do BROADSport**, ou
- **★ um grafismo seu** (importado de GTZIP/PSD ou feito no editor).

No Live também se troca com o **botão direito** em cima do botão. Botões com grafismo seu mostram **★**.

![Grafismos](img/prep-grafismos.png)

## Os dados vêm sozinhos da base de dados
Ao escolher o seu grafismo, as camadas são ligadas **pelo nome**. Dê às camadas (no Photoshop, no GT
Designer do vMix ou no editor) nomes como:

| Nome da camada | Mostra |
|---|---|
| `NOME A`, `NOME B` (ou `NOME 1`, `NOME 2`) | nome do jogador A / B |
| `FOTO A`, `BANDEIRA B`, `PAÍS A`, `IDADE B`, `ALTURA A`, `PESO B` | dados da ficha |
| `RANKING A`, `MELHOR RANKING B`, `PROF DESDE A`, `TREINADOR B`, `TÍTULOS A` | idem |
| `NOME`, `FOTO`, `PAÍS`… (sem A/B) | o jogador escolhido no botão (Ficha / Apresentação) |
| `CABEÇA DE SÉRIE A`, `H2H A`, `H2H B` | preparação / confrontos diretos |
| `LOGO` (ou `LOGOTIPO`) | logótipo do evento |
| `TORNEIO`, `RONDA`, `CAMPO` | preparação do jogo |
| `RESULTADO`, `DURAÇÃO` | marcador |
| `ÁRBITRO`, `COMENTADOR 1`, `COMENTADOR 2`, `OBVAN` | produção |
| `MENSAGEM`, `VELOCIDADE` | o que se escreve no Live |

O texto que estava na camada fica como *fallback* (aparece se o dado não existir). Também pode
escrever campos à mão no editor, por exemplo `{player_a.last_name}` ou `{score.set1_a}`.

## Editar os grafismos do BROADSport
**Editar…** ao lado de um botão que está no *Original* cria uma **versão editável** (com o mesmo
desenho) e abre-a no editor: cores, letra, posições, animações, imagens de fundo, logótipos, rodapé.
O original continua disponível.

## Presets (um por evento, por exemplo)
- **Guardar como novo…** grava as escolhas de todos os botões com um nome.
- **Carregar** põe-nas de volta; **Atualizar** grava as escolhas atuais no preset; **Apagar**.
- Cada jogo pode ter o seu preset (separador Jogo ▸ *Preset de grafismo*): aplica-se ao ir para o Live.
