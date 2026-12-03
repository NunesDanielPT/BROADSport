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
    draw.py              funções de desenho (painéis, texto, fotos, bandeiras, barras)
    theme.py             temas (themes/*.json)
    templates/           grafismos personalizados (tipo GT Title)
      model.py           Template e Layer (template.json)
      fields.py          campos {…} ligados aos dados
      animation.py       efeitos e curvas de entrada/saída
      render.py          desenhar no ar
      importers/         psd.py (Photoshop), gtzip.py (vMix), bindings.py (ligação automática por nome)
  tracking/
    court.py             medidas dos campos + calibração (homografia)
    detector.py          deteção de pessoas (YOLO ONNX na GPU, ou HOG)
    tracker.py           seguir jogadores, distância, mapa de calor
  sports/                UMA PASTA POR DESPORTO — o código de um desporto só vive na pasta dele
    tennis/
      engine/            regras: scoring.py (pontuação), stats.py (estatísticas) — sem interface
      data/              database.py (base local), atp.py (site da ATP), countries.py (nomes dos países)
      graphics/          overlays.py (grafismos), presenter.py (jogo -> grafismos)
      ui/                workspace.py (ecrã), database_tab.py, player_picker.py, player_dialog.py,
                         atp_browser.py, atp_search_dialog.py, calibration_dialog.py
    padel/               regras (formatos), campo e registo; reutiliza o motor do ténis
    football/            regras do futebol + campo (usa _shared/team)
    futsal/              regras do futsal + campo (usa _shared/team)
    cycling/ basketball/ volleyball/ handball/ rink_hockey/   "Em breve"
    _shared/             motores PARTILHADOS sem regras de nenhum desporto
      team/              relógio, golos/cartões/faltas, grafismos e ecrã dos desportos de equipa
  ui/
    main_window.py       navegação: tutorial -> configuração -> menu -> desporto
    tutorial.py          tutorial (lista STEPS, vazia por agora)
    setup_wizard.py      configuração de hardware
    home.py              cartões dos desportos
    widgets.py           peças comuns (preview, botões TAKE, tarefas em segundo plano)
    custom_graphics.py   painel dos grafismos personalizados (escolha, campos, TAKE)
    template_editor.py   OVERLAYCREATOR (editor de grafismos) (importar PSD/GTZIP, camadas, animações)
    multiview.py         multiview nos ecrãs secundários
    update_dialog.py     atualização dentro da app
    style.py             cores da interface
themes/                  temas do grafismo (JSON)
config/atp.json          endereços do site da ATP (corrigir aqui se a ATP mudar)
tests/                   testes automáticos
tools/render_overlays.py gera PNGs dos grafismos
packaging/               PyInstaller + Inno Setup
```

Lista completa, ficheiro a ficheiro: [MAPA-DO-CODIGO.md](MAPA-DO-CODIGO.md)
(gerada por `python tools/mapa_do_codigo.py`).

## Regra de organização

- Cada desporto tem a sua pasta em `broadsport/sports/<desporto>/` com as suas regras, medidas do
  campo (`register_court`), base de dados, grafismos e ecrã.
- Nada fora dessa pasta conhece o desporto: o menu, o editor de grafismos e a ajuda de atalhos
  leem o que cada desporto regista.
- Código igual em vários desportos vai para `broadsport/sports/_shared/` (sem regras próprias);
  cada desporto passa-lhe as suas regras. Pastas que começam por `_` não aparecem no menu.
- Os testes seguem a mesma divisão: `tests/<desporto>/`, `tests/core/`, `tests/tracking/`.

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
| Mudar o desenho de um grafismo de ténis | `broadsport/sports/tennis/graphics/overlays.py` |
| Acrescentar uma estatística | `broadsport/sports/tennis/engine/stats.py` (`compute_stats` + `STAT_ROWS`) |
| Acrescentar um campo ao jogador | `broadsport/sports/tennis/data/database.py` (`SCHEMA`, `migrate`, `PLAYER_FIELDS`) |
| Mudar regras/formatos de ténis | `broadsport/sports/tennis/engine/scoring.py` (`PRESETS`) |
| O que vem do site da ATP | `broadsport/sports/tennis/data/atp.py` (`parse_profile`) e `config/atp.json` |
| Nomes de camadas ligados sozinhos (NOME, PAÍS…) | `broadsport/overlays/templates/importers/bindings.py` |
| Efeitos de animação dos templates | `broadsport/overlays/templates/animation.py` |
| Mudar regras/formatos de padel | `broadsport/sports/padel/__init__.py` (`presets`) |
| Mudar regras de futebol / futsal | `broadsport/sports/football/__init__.py` / `futsal/__init__.py` (`RULES`) |
| Novo desporto | ver `docs/ADICIONAR-DESPORTO.md` |
| Passos do tutorial | `broadsport/ui/tutorial.py` (`STEPS`) |
| Cores da interface | `broadsport/ui/style.py` |
| Nova definição global | `broadsport/core/settings.py` |

Depois de qualquer mudança: `pytest -q` e `python tools/render_overlays.py`.
