# BROADSport

Grafismo de broadcast para desporto: recebe o vídeo por **NDI** ou **Blackmagic DeckLink**, gera
overlays (marcador, apresentações, estatísticas, mapa de calor) e envia-os por **NDI** ou **DeckLink**
— em fill+key para a mesa fazer o key, ou já compostos sobre o vídeo (programa).

Feito por **Daniel Nunes**.

![Operação do ténis](docs/img/tenis-operacao.png)

| Marcador | Estatísticas | Mapa de calor |
|---|---|---|
| ![](docs/img/marcador.png) | ![](docs/img/estatisticas.png) | ![](docs/img/mapa-calor.png) |

![Editor de grafismos](docs/img/editor-grafismos.png)

## O que já faz (v0.1)

| Área | Estado |
|---|---|
| Arranque: tutorial (estrutura vazia) → configuração inicial → menu de desportos | ✅ |
| Configuração: placas de rede (equipamentos/internet), placa de som, entrada e saídas de vídeo | ✅ |
| Saída NDI com alfa (fill+key num só stream) e NDI programa | ✅ |
| DeckLink: entrada, saída programa, fill+key externo, keyer interno | ⚠️ escrito, falta testar com placa |
| **Ténis**: pontuação completa (vantagens, ponto decisivo, tie-break, super tie-break dos Grand Slams, match tie-break, 3/5 sets, serviço e mudanças de campo) | ✅ testado |
| Ténis: estatísticas (ases, duplas faltas, % 1.º serviço, break points, winners, erros, bolas fora, rede…) | ✅ |
| Ténis: base de dados de jogadores com skills, encontros, H2H, exportar/importar (JSON, CSV, SQLite) | ✅ |
| Ténis: pesquisa no site da ATP (ficha + foto) | ⚠️ depende do site da ATP (proteção anti-robô) |
| Ténis: tracking dos jogadores (IA), distância percorrida e mapa de calor | ✅ lógica testada, falta afinar com vídeo real |
| Padel (motor do ténis, ponto de ouro) | ✅ |
| Futebol e Futsal: relógio, golos, cartões, faltas acumuladas | ✅ básico |
| **Grafismos personalizados** (tipo GT Title do vMix): importar **GTZIP do vMix** e PSD, camadas, lettering ligado aos dados, animações de entrada/saída por camada, editor visual | ✅ (texto de PSD testado só com layers de imagem) |
| Ciclismo, Basquetebol, Voleibol, Andebol, Hóquei em patins | 🕒 "Em breve" no menu |
| Interface em inglês | 🕒 opção existe, textos ainda em português |

## Instalar e correr (Windows)

**Instalador:** cada versão publicada em *Releases* tem um `BROADSport-Setup-x.y.z.exe`.

**A partir do código:**

```
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m broadsport
```

Precisa também de:
- **NDI Runtime** ou **NDI Tools** (ndi.video) para NDI;
- **Blackmagic Desktop Video** para placas DeckLink;
- um modelo ONNX para o tracking (ver `models/README.md`).

## Testes e pré-visualizações

```
pip install -r requirements-dev.txt
pytest -q
python tools/render_overlays.py overlay-previews     # gera PNGs de todos os grafismos de ténis
```

## Publicar uma versão nova

Suba `__version__` em `broadsport/version.py`, escreva as novidades no `CHANGELOG.md` (secção `## x.y.z`) e faça push para `main`. O GitHub Actions corre os
testes, cria o `.exe`, o instalador (com escolha PT/EN) e publica a release `vX.Y.Z` sozinho.
A app verifica ao abrir (e de 6 em 6 horas): mostra as novidades do `CHANGELOG.md`, descarrega, instala e volta a abrir sozinha. Também em Ajuda ▸ Procurar atualizações. Também está no catálogo do **ShowKit** (instala e atualiza a partir das Releases).

## Documentação (para alterar sem precisar do Claude)

- [docs/ARQUITETURA.md](docs/ARQUITETURA.md) — mapa das pastas e por onde passa o vídeo
- [docs/MAPA-DO-CODIGO.md](docs/MAPA-DO-CODIGO.md) — cada ficheiro do código e para que serve
- [docs/ADICIONAR-DESPORTO.md](docs/ADICIONAR-DESPORTO.md) — passo a passo para um desporto novo
- [docs/GRAFISMOS-PSD.md](docs/GRAFISMOS-PSD.md) — grafismos a partir de GTZIP (vMix) e PSD, campos e animações
- [docs/OVERLAYS.md](docs/OVERLAYS.md) — criar/alterar grafismos por código e temas
- [docs/TENIS.md](docs/TENIS.md) — regras, operação, estatísticas, base de dados, ATP
- [docs/HARDWARE.md](docs/HARDWARE.md) — NDI, DeckLink, key, tracking e lista de testes
