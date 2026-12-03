# BROADSport

Grafismo de broadcast para desporto, para Windows. Recebe o jogo por **NDI** ou **Blackmagic DeckLink**,
o operador marca o que acontece e o BROADSport gera os grafismos (marcador, apresentações, fichas,
estatísticas, onzes, mapa de calor…) e envia **só o grafismo** para a régie: **fill + key**
(NDI com alfa ou duas saídas DeckLink / USB). O vídeo de entrada serve apenas para o operador ver o jogo
e nunca volta para a mesa.

Software **open source**, criado por **Daniel Nunes**.

![Ténis — Live](broadsport/help/img/live.png)

| Ténis — jogador vs jogador | Futebol — onze no campo | Futebol — apresentação |
|---|---|---|
| ![](broadsport/help/img/gfx-pvp.png) | ![](broadsport/help/img/fb-gfx-onze.png) | ![](broadsport/help/img/fb-gfx-apresentacao.png) |

## Como se trabalha

1. **Preparação** — antes do jogo (pode preparar vários jogos com antecedência): jogadores/equipas da base de
   dados, torneio ou competição, logótipos, grafismos e presets, calibração do tracking e a aba **Testes**.
2. **Live** — só os botões de operação: pontos/lances, TAKE/CLEAR dos grafismos, correções e **LOGS**
   (apagar e repor qualquer ação).
3. **Fim do jogo** — o jogo fica guardado como terminado: **relatório PDF**, reiniciar, jogar outro igual ou apagar.

Se o computador ou o programa forem abaixo, ao abrir volta direto ao jogo no LIVE, com o resultado e os
grafismos que estavam no ar.

## O que já faz

| Área | Estado |
|---|---|
| Arranque com tutorial, configuração inicial e menu de desportos; **Ajuda (F1)** com tutorial por desporto e com imagens | ✅ |
| **Definições** (Ctrl+,): rede (2 placas), áudio, entrada, saídas, multiview, desempenho (prioridade, placa gráfica), dados desportivos, atualizações | ✅ |
| **Saídas só com o grafismo**: NDI com alfa, NDI fill / key, DeckLink fill + key externo (pares de saídas) | ✅ NDI · ⚠️ DeckLink falta testar com placa |
| **Multiview** nos ecrãs secundários: PREVIEW, entrada e cada grafismo em uso, à escolha por jogo; **Ctrl+Shift+M amplia os grafismos para ler** (só no multiview) | ✅ |
| **Ténis**: regras completas (vantagens, ponto decisivo, tie-breaks, super tie-break, 3/5 sets), estatísticas, base de dados de jogadores, H2H, correções e LOGS, PDF | ✅ |
| Ténis: **tracking por IA** (YOLOX incluído, GPU NVIDIA/AMD via DirectML/CUDA), calibração do campo e da rede, lados trocam nas mudanças de campo, distância e mapa de calor | ✅ falta afinar com vídeo real |
| **Padel** (motor do ténis, ponto de ouro) | ✅ |
| **Futebol** (Leis do Jogo IFAB, UEFA e Liga Portugal): regras por competição, relógio manual ou externo (UDP/TCP), lances por jogador, substituições, VAR, penáltis, PDF | ✅ |
| Futebol: base de dados de equipas e jogadores; **importar equipas e plantéis da API-Football** (grátis, 100 pedidos/dia) e **Atualizar plantel** | ✅ |
| Futebol: grafismos em dois estilos (**Detalhado** e **Simples**): marcador, apresentação, onze com esquema, jogador, treinador, cartão, falta, substituição, golo, arbitragem, patrocinadores, replay, VAR, resultado, estatísticas, penáltis | ✅ |
| **OVERLAYCREATOR** (editor ao estilo GT Title do vMix, janela própria, separado por desporto): importar PSD, GTZIP e imagens, **Ligar a dados…** com a lista de cada desporto, linha de tempo com keyframes, Play/Pausa e zona de loop, trocar o grafismo de qualquer botão pelo seu, presets | ✅ com linha de tempo, keyframes e loop |
| Futsal | ✅ básico (vai passar para o motor novo do futebol) |
| Ciclismo, Basquetebol, Voleibol, Andebol, Hóquei em patins | 🕒 "Em breve" |
| Interface em inglês | 🕒 opção existe, textos ainda em português |

## Instalar

**Instalador:** cada versão em [Releases](https://github.com/NunesDanielPT/BROADSport/releases) tem um
`BROADSport-Setup-x.y.z.exe`. O programa avisa e instala sozinho as versões novas (também no **ShowKit**).

Precisa também de:
- **NDI Runtime** ou **NDI Tools** (ndi.video) para NDI;
- **Blackmagic Desktop Video** para placas DeckLink;
- para importar equipas de futebol: uma chave grátis da **API-Football** (Definições ▸ Dados desportivos).

**A partir do código:**

```
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m broadsport
```

## Atalhos

| Tecla | O quê |
|---|---|
| Esc | tirar todo o grafismo do ar |
| Ctrl+H | menu de desportos |
| Ctrl+, | definições |
| Ctrl+G | OVERLAYCREATOR (criar e editar grafismos) |
| Ctrl+M | ligar/desligar o multiview |
| Ctrl+Shift+M | multiview: ampliar os grafismos para ler (o ar não muda) |
| Ctrl+Shift+1…9, 0 | multiview: esse quadro em ecrã inteiro (0 = 10; dois algarismos seguidos = 11, 12…) |
| Ctrl+Shift+← / → | multiview: quadro anterior / seguinte em ecrã inteiro |
| Ctrl+Shift+Backspace | multiview: voltar à grelha |
| F1 | ajuda e tutorial |

## Testes

```
pip install -r requirements-dev.txt
pytest -q
python tools/make_tutorial_images.py      # volta a gerar as imagens do tutorial
```

## Publicar uma versão nova

Suba `__version__` em `broadsport/version.py`, escreva as novidades no `CHANGELOG.md` (secção `## x.y.z`)
e faça push para `main`. O GitHub Actions corre os testes, cria o `.exe` e o instalador e publica a release
`vX.Y.Z` sozinho.

## Documentação (para alterar sem precisar do Claude)

- [CHANGELOG.md](CHANGELOG.md) — o que mudou em cada versão
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md) — mapa das pastas e por onde passa o vídeo
- [docs/MAPA-DO-CODIGO.md](docs/MAPA-DO-CODIGO.md) — cada ficheiro do código e para que serve
- [docs/ADICIONAR-DESPORTO.md](docs/ADICIONAR-DESPORTO.md) — passo a passo para um desporto novo
- [docs/GRAFISMOS-PSD.md](docs/GRAFISMOS-PSD.md) — grafismos a partir de GTZIP (vMix) e PSD, campos e animações
- [docs/OVERLAYS.md](docs/OVERLAYS.md) — criar/alterar grafismos por código e temas
- [docs/TENIS.md](docs/TENIS.md) — regras, operação, estatísticas, base de dados
- [docs/HARDWARE.md](docs/HARDWARE.md) — NDI, DeckLink, key, tracking e lista de testes
- Tutorial completo dentro do programa (F1) — `broadsport/help/content/`
