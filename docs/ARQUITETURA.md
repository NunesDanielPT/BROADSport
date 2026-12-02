# Arquitetura

Python 3.12 + PySide6 (Qt). Tudo o que é "regra" (pontuação, estatísticas, base de dados,
tracking) não depende da interface — pode ser testado sozinho (`pytest`).

## Pastas

```
broadsport/
  app.py                 arranque (logs, estilo, motor de vídeo, janela)
  version.py             nome, versão, autor, repositório
  core/
    settings.py          definições (settings.json) — acrescente campos aqui
    paths.py             onde se guardam as coisas (%APPDATA%\BROADSport)
    sports.py            registo de desportos (@register_sport, "Em breve")
    database.py          base SQLite por desporto + exportar/importar
    updates.py           ver se há versão nova no GitHub
    i18n.py              traduções (broadsport/locales/*.json)
  video/
    base.py              VideoFrame, VideoInput, VideoOutput, formatos (1080i50, ...)
    ndi.py               NDI (biblioteca oficial via ctypes)
    decklink.py          Blackmagic DeckLink (COM via comtypes)
    sources.py           padrão de teste e ficheiro de vídeo (ensaios sem hardware)
    devices.py           listar placas de rede/som/DeckLink/fontes NDI
    engine.py            BroadcastEngine: entrada -> grafismo -> saídas
  overlays/
    base.py              Overlay (um grafismo) e OverlayManager (TAKE/CLEAR, animação, render com alfa)
    draw.py              funções de desenho (painéis, texto, fotos, barras)
    theme.py             temas (themes/*.json)
  tracking/
    court.py             medidas dos campos + calibração (homografia)
    detector.py          deteção de pessoas (YOLO ONNX na GPU, ou HOG)
    tracker.py           seguir jogadores, distância, mapa de calor
  sports/
    tennis/              scoring.py, stats.py, database.py, atp.py, overlays.py, presenter.py, ui/
    football/            clock.py, overlays.py, ui/   (futebol + futsal)
    cycling/             desportos "Em breve"
  ui/
    main_window.py       navegação: tutorial -> configuração -> menu -> desporto
    tutorial.py          tutorial (lista STEPS, vazia por agora)
    setup_wizard.py      configuração de hardware
    home.py              cartões dos desportos
    widgets.py           peças comuns (preview, botões TAKE, tarefas em segundo plano)
    style.py             cores da interface
themes/                  temas do grafismo (JSON)
config/atp.json          endereços do site da ATP (corrigir aqui se a ATP mudar)
tests/                   testes automáticos
tools/render_overlays.py gera PNGs dos grafismos
packaging/               PyInstaller + Inno Setup
```

## Caminho do vídeo

```
Entrada (NDI / DeckLink / ficheiro / teste)  -- thread própria --> último frame
        │                                   └──> tracking (thread própria, 1 em cada N frames)
        ▼
BroadcastEngine._output_loop  (relógio próprio, ex.: 25 fps)
        │  OverlayManager.render() -> imagem BGRA com alfa (só redesenha quando algo muda)
        ├──> saída "só grafismo": NDI com alfa / DeckLink fill+key
        └──> saída "programa": vídeo + grafismo compostos
```

O grafismo continua a sair mesmo que a entrada caia — a régie nunca fica sem key.

## Onde mudar o quê

| Quero… | Ficheiro |
|---|---|
| Mudar cores/letra/posições do grafismo | `themes/default.json` (ou criar outro tema) |
| Mudar o desenho de um grafismo de ténis | `broadsport/sports/tennis/overlays.py` |
| Acrescentar uma estatística | `broadsport/sports/tennis/stats.py` (`compute_stats` + `STAT_ROWS`) |
| Acrescentar um campo ao jogador | `broadsport/sports/tennis/database.py` (`SCHEMA`, `migrate`, `PLAYER_FIELDS`) |
| Mudar regras/formatos de ténis | `broadsport/sports/tennis/scoring.py` (`PRESETS`) |
| Novo desporto | ver `docs/ADICIONAR-DESPORTO.md` |
| Passos do tutorial | `broadsport/ui/tutorial.py` (`STEPS`) |
| Cores da interface | `broadsport/ui/style.py` |
| Nova definição global | `broadsport/core/settings.py` |

Depois de qualquer mudança: `pytest -q` e `python tools/render_overlays.py`.
