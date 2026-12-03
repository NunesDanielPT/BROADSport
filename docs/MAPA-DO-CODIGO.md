# Mapa do código

Gerado por `python tools/mapa_do_codigo.py` a partir do comentário no topo de cada ficheiro.
Para saber onde mexer numa coisa concreta, veja também a tabela "Onde mudar o quê" em [ARQUITETURA.md](ARQUITETURA.md).

## `broadsport/`

BROADSport — grafismo de broadcast desportivo (overlays, estatísticas e tracking).

| Ficheiro | Para que serve |
|---|---|
| `__main__.py` | Ponto de entrada: `python -m broadsport`. |
| `app.py` | Arranque da aplicação. |
| `version.py` | Nome, versão e autor. Para publicar uma versão nova, suba __version__ (ver README). |

## `broadsport/core/`

Núcleo comum a todo o programa: definições, pastas, base de dados genérica, registo de desportos, atualizações.

| Ficheiro | Para que serve |
|---|---|
| `database.py` | Base de dados por desporto (SQLite) com exportar/importar. |
| `i18n.py` | Traduções simples. Os textos estão em broadsport/locales/<lingua>.json. |
| `paths.py` | Onde o BROADSport guarda as coisas. |
| `performance.py` | Desempenho no Windows: prioridade do processo e que placa gráfica o BROADSport usa. |
| `settings.py` | Definições globais do BROADSport (guardadas em settings.json na pasta de dados). |
| `sports.py` | Registo de desportos. |
| `updates.py` | Atualizações a partir das Releases do GitHub. |

## `broadsport/help/`

Ajuda ▸ Tutorial: conteúdo em Markdown (content/*.md) e imagens (img/*.png).

| Ficheiro | Para que serve |
|---|---|

## `broadsport/overlays/`

Grafismo: sistema de overlays (base.py), desenho (draw.py), temas (theme.py) e templates personalizados (templates/).

| Ficheiro | Para que serve |
|---|---|
| `base.py` | Sistema de overlays: Overlay (um grafismo) e OverlayManager (TAKE/CLEAR, animação, imagem com alfa). |
| `draw.py` | Funções de desenho reutilizáveis pelos overlays de todos os desportos. |
| `production.py` | Grafismos de produção comuns a todos os desportos: árbitro, comentadores, identificação do veículo, drone. |
| `theme.py` | Temas do grafismo (cores, letra, posições) lidos de themes/*.json. |

## `broadsport/overlays/templates/`

Grafismos personalizados por template (no estilo do GT Title do vMix).

| Ficheiro | Para que serve |
|---|---|
| `animation.py` | Animações das camadas: curvas (ease), progresso no tempo e efeitos. |
| `fields.py` | Campos {…} dos templates: ligar texto e imagens aos dados do jogo. |
| `model.py` | Modelo de um template: Template (o grafismo) e Layer (cada camada). |
| `override.py` | Trocar o grafismo de um botão pelo grafismo do utilizador. |
| `render.py` | Desenhar um template no ar: TemplateOverlay (linha de tempo do TAKE/CLEAR) e draw_layer (cada camada). |

## `broadsport/overlays/templates/importers/`

Importar grafismos feitos noutros programas: PSD (Photoshop) e GTZIP (vMix GT Designer).

| Ficheiro | Para que serve |
|---|---|
| `bindings.py` | Ligação automática pelo NOME da camada (PSD ou GTZIP) aos dados do jogo. |
| `gtzip.py` | Importar títulos do vMix GT Designer (.gtzip) como templates do BROADSport. |
| `psd.py` | Importar um PSD do Photoshop como template: cada layer visível vira uma camada. |

## `broadsport/sports/`

Desportos: uma pasta por desporto. Pastas começadas por "_" têm código partilhado (não aparecem no menu).

| Ficheiro | Para que serve |
|---|---|

## `broadsport/sports/_shared/`

Motores partilhados entre desportos (sem regras de nenhum desporto em particular).

| Ficheiro | Para que serve |
|---|---|

## `broadsport/sports/_shared/team/`

Desportos de equipa com relógio: relógio/marcador (clock.py), grafismos (overlays.py) e ecrã (workspace.py).

| Ficheiro | Para que serve |
|---|---|
| `clock.py` | Motor PARTILHADO para desportos de equipa com relógio (relógio, golos, cartões, faltas). |
| `overlays.py` | Grafismos PARTILHADOS dos desportos de equipa: marcador com relógio, golo, cartão, faltas acumuladas, mensagem. |
| `workspace.py` | Ecrã de trabalho PARTILHADO dos desportos de equipa (equipas, relógio, golos, cartões, faltas). |

## `broadsport/sports/basketball/`

Desporto: Basquetebol — ainda por fazer (aparece no menu como "Em breve").

| Ficheiro | Para que serve |
|---|---|

## `broadsport/sports/cycling/`

Desporto: Ciclismo — ainda por fazer (aparece no menu como "Em breve").

| Ficheiro | Para que serve |
|---|---|

## `broadsport/sports/football/`

Desporto: Futebol (regras IFAB, como na UEFA e na Liga Portugal).

| Ficheiro | Para que serve |
|---|---|
| `report.py` | Relatório do jogo de futebol em PDF: resultado, marcadores, onzes, substituições, cartões, |

## `broadsport/sports/football/data/`

| Ficheiro | Para que serve |
|---|---|
| `database.py` | Base de dados do futebol: competições, equipas, jogadores e jogos. |
| `apifootball.py` | Cliente da **API-Football** (chave em Definições ▸ Dados desportivos): procurar equipas, plantel, fichas, treinador; `import_team()` cria/atualiza a equipa e o plantel (os que saíram ficam `active=0`). |
| `samples.py` | Equipas de EXEMPLO (inventadas) com logótipos gerados — para experimentar o programa sem dados. |

## `broadsport/sports/football/engine/`

Motor do futebol: regras (rules.py), relógio (clock.py, external.py) e o jogo (match.py).

| Ficheiro | Para que serve |
|---|---|
| `clock.py` | Relógio do jogo: manual (Iniciar / Parar / acertar) ou alimentado por um sistema externo. |
| `external.py` | Relógio ligado a um sistema externo (placar do estádio, sistema de cronometragem, outro software). |
| `match.py` | O jogo de futebol: equipas, onzes, eventos e tudo o que se calcula a partir deles. |
| `rules.py` | Regras do futebol (Leis do Jogo IFAB, como na UEFA e na Liga Portugal). |

## `broadsport/sports/football/graphics/`

| Ficheiro | Para que serve |
|---|---|
| `formations.py` | Esquemas táticos: posição de cada um dos 11 no campo (para o grafismo do onze). |
| `overlays.py` | Grafismos do futebol — cada um em dois estilos: DETALHADO e SIMPLES. |
| `presenter.py` | Liga o jogo (engine) aos grafismos: põe os dados certos em cada overlay. |

## `broadsport/sports/football/ui/`

| Ficheiro | Para que serve |
|---|---|
| `live_view.py` | Futebol — modo LIVE: relógio, eventos por equipa/jogador e os grafismos. |
| `match_setup.py` | Preparação de UM jogo de futebol: equipas, onzes e esquemas, competição, árbitros, comentadores, |
| `prep_view.py` | Futebol — modo PREPARAÇÃO: lista de jogos + separadores Jogo · Equipas · Grafismos · Testes. |
| `api_import.py` | Janela "Importar equipa…" e "Atualizar plantel" (numa thread, com relatório no fim). |
| `production_box.py` | Live ▸ Produção do futebol (árbitro, comentadores, identificação, drone) — dados do jogo, gravados no setup. |
| `teams_tab.py` | Preparação ▸ Equipas: criar equipas (logótipo, cores, treinador) e os jogadores de cada uma. |
| `workspace.py` | Ecrã do futebol: PREPARAÇÃO (prep_view.py) e LIVE (live_view.py), como no ténis. |

## `broadsport/sports/futsal/`

Desporto: Futsal (relógio parado, faltas acumuladas). Usa o motor partilhado de equipa.

| Ficheiro | Para que serve |
|---|---|

## `broadsport/sports/handball/`

Desporto: Andebol — ainda por fazer (aparece no menu como "Em breve").

| Ficheiro | Para que serve |
|---|---|

## `broadsport/sports/padel/`

Desporto: Padel (regras, campo e registo; reutiliza o motor do ténis).

| Ficheiro | Para que serve |
|---|---|

## `broadsport/sports/rink_hockey/`

Desporto: Hóquei em patins — ainda por fazer (aparece no menu como "Em breve").

| Ficheiro | Para que serve |
|---|---|

## `broadsport/sports/tennis/`

Desporto: Ténis (registo no menu e medidas do campo). Código em engine/, data/, graphics/ e ui/.

| Ficheiro | Para que serve |
|---|---|
| `report.py` | Relatório do jogo em PDF (Preparação ▸ jogo terminado ▸ Exportar relatório PDF). |

## `broadsport/sports/tennis/data/`

Dados do ténis: base de dados local (database.py) e site da ATP (atp.py).

| Ficheiro | Para que serve |
|---|---|
| `atp.py` | Pesquisa de jogadores no site oficial da ATP. |
| `countries.py` | Nomes dos países em português a partir do código de 3 letras usado pela ATP/COI. |
| `database.py` | Base de dados do ténis: jogadores (com skills), torneios e encontros. |

## `broadsport/sports/tennis/engine/`

Regras do ténis: pontuação (scoring.py) e estatísticas (stats.py). Sem interface nem vídeo.

| Ficheiro | Para que serve |
|---|---|
| `scoring.py` | Motor de pontuação do ténis: pontos, jogos, sets, tie-breaks, serviço e mudanças de campo. |
| `stats.py` | Estatísticas de ténis calculadas a partir dos pontos do encontro. |

## `broadsport/sports/tennis/graphics/`

Grafismos do ténis (overlays.py) e a ponte entre o jogo e os grafismos (presenter.py).

| Ficheiro | Para que serve |
|---|---|
| `buttons.py` | Botões do ténis/padel cujo grafismo pode ser trocado por um grafismo do utilizador. |
| `overlays.py` | Grafismos do ténis: marcador, apresentações, estatísticas, mapa de calor, resultado, mensagens. |
| `presenter.py` | Ponte entre o jogo e os grafismos: transforma o estado do encontro nos dados de cada overlay. |
| `starters.py` | Versões EDITÁVEIS dos grafismos do ténis/padel. |

## `broadsport/sports/tennis/ui/`

Interface do ténis: ecrã de trabalho, base de dados, fichas, ATP e calibração (um ficheiro por janela).

| Ficheiro | Para que serve |
|---|---|
| `atp_browser.py` | Importar jogadores da ATP com um browser verdadeiro dentro do programa. |
| `atp_search_dialog.py` | Pesquisa de jogadores na ATP sem browser interno (plano B quando o QtWebEngine não existe). |
| `calibration_dialog.py` | Calibrar o campo para o tracking (Preparação ▸ Tracking). |
| `correction_dialog.py` | Janela "Corrigir marcador" (LIVE): acertar pontos marcados por engano. |
| `database_tab.py` | Separador "Base de dados" do ténis/padel: jogadores, encontros, exportar e importar. |
| `dialogs.py` | Compatibilidade: as janelas do ténis estão cada uma no seu ficheiro. |
| `live_view.py` | Modo LIVE (ténis/padel): só o que se usa durante o jogo. |
| `logs_dialog.py` | Janela LOGS (Live): tudo o que se fez durante o jogo, do mais recente para o mais antigo. |
| `match_setup.py` | Formulário de preparação de UM jogo (ténis/padel). |
| `player_dialog.py` | Ficha do jogador: todos os campos, skills, foto e importação a partir da ATP. |
| `player_picker.py` | Escolher um jogador: campo de nome com sugestões da base de dados, importação da ATP e ficha. |
| `prep_view.py` | Modo PREPARAÇÃO (ténis/padel): preparar os jogos antes de irem para o ar. |
| `workspace.py` | Ecrã do ténis (o padel também o usa, com as regras dele) — dois modos: |

## `broadsport/sports/volleyball/`

Desporto: Voleibol — ainda por fazer (aparece no menu como "Em breve").

| Ficheiro | Para que serve |
|---|---|

## `broadsport/tracking/`

Tracking de jogadores: medidas do campo e calibração (court.py), deteção (detector.py), seguimento (tracker.py).

| Ficheiro | Para que serve |
|---|---|
| `court.py` | Campos (medidas oficiais) e calibração câmara -> campo. |
| `detector.py` | Deteção de pessoas na imagem. |
| `tracker.py` | Seguimento de jogadores em desportos de rede (ténis/padel): uma pessoa por meio-campo. |

## `broadsport/ui/`

Interface comum: janela principal, configuração, menu, multiview, OVERLAYCREATOR (editor de grafismos), atualizações.

| Ficheiro | Para que serve |
|---|---|
| `custom_graphics.py` | Painel do operador para os grafismos personalizados (templates, PSD e GTZIP do vMix). |
| `home.py` | Menu inicial: um cartão por desporto registado (broadsport/sports/*). |
| `main_window.py` | Janela principal: tutorial ▸ configuração ▸ menu de desportos ▸ ecrã do desporto. |
| `multiview.py` | Multiview nos ecrãs secundários (saídas HDMI da placa gráfica). |
| `multiview_choose.py` | Escolher o que aparece no multiview (e por que ordem). |
| `production_panel.py` | Painel "Produção": árbitro, comentadores, identificação do veículo e drone (TAKE/CLEAR). |
| `settings_dialog.py` | Janela "Definições" (Ctrl+,) — menu lateral com as secções, como no MapSim. |
| `setup_wizard.py` | Assistente da configuração inicial (os mesmos formulários aparecem como separadores em settings_dialog.py). |
| `style.py` | Aspeto da interface (tema escuro). Mude as cores aqui. |
| `template_editor.py` | Editor de grafismos personalizados (tipo GT Title Designer do vMix). |
| `tests_page.py` | Aba "Testes": barras + identificação do veículo + tom de 1 kHz ("mil ciclos") para a continuidade. |
| `tutorial.py` | Tutorial (Ajuda ▸ Tutorial e primeira utilização). |
| `update_dialog.py` | Janela de atualização: novidades, download com progresso e instalação. |
| `widgets.py` | Peças de interface partilhadas por todos os ecrãs. |

## `broadsport/video/`

Vídeo: tipos comuns (base.py), NDI, DeckLink, fontes de teste e o motor que liga entrada, grafismo e saídas.

| Ficheiro | Para que serve |
|---|---|
| `base.py` | Tipos comuns de vídeo: frame, formatos, entrada e saída. |
| `decklink.py` | Placas Blackmagic DeckLink (entrada, saída e keyer) através do driver Desktop Video. |
| `devices.py` | Lista o hardware para o ecrã de configuração: placas de rede, de som, DeckLink e fontes NDI. |
| `engine.py` | Motor de emissão: liga a entrada, o grafismo e as saídas. |
| `ndi.py` | NDI (entrada e saída) através da biblioteca oficial NDI, sem dependências Python. |
| `sources.py` | Entradas sem hardware: padrão de teste e ficheiro de vídeo (ensaios, testar o tracking). |
| `testsignal.py` | Sinais de teste para a continuidade/realização: barras de cor com identificação e tom de 1 kHz ("mil ciclos"). |

## Outras pastas

| Pasta | Conteúdo |
|---|---|
| `tests/` | Testes automáticos, uma pasta por área (`core`, `tennis`, `team`, `tracking`). Correr: `pytest -q` |
| `tools/` | Ferramentas: pré-visualizar grafismos, gerar o ícone, gerar este mapa |
| `themes/` | Temas do grafismo (cores, letra, posições) em JSON |
| `config/` | Configuração editável sem mexer no código (ex.: endereços da ATP) |
| `packaging/` | Criar o .exe (PyInstaller) e o instalador (Inno Setup) |
| `docs/` | Documentação |
| `.github/workflows/` | Testes e publicação automática das versões |

## OVERLAYCREATOR

| Ficheiro | Para que serve |
|---|---|
| `broadsport/ui/template_editor.py` | A janela OVERLAYCREATOR (escolha do desporto, grafismos, camadas, propriedades, testar animação); `open_overlay_creator()` abre-a sem bloquear o programa. |
| `broadsport/ui/timeline_view.py` | A linha de tempo do OVERLAYCREATOR: régua, cabeça de leitura, barras de entrada/saída, ◆ keyframes, zona de loop. |
| `broadsport/ui/data_picker.py` | "Ligar a dados…": lista de dados do desporto por grupos, com exemplos e pesquisa. |
| `broadsport/overlays/templates/animation.py` | Efeitos de entrada/saída e os **keyframes** (`set_key`, `key_value`, `timeline_time` para o loop, `apply_preset`). |
| `broadsport/overlays/templates/catalog.py` | O catálogo de dados de cada desporto (chave, rótulo, exemplo, texto/imagem). Um dado novo vai para o contexto do desporto E para aqui. |
