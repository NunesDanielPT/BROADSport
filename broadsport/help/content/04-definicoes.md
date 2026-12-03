# Definições em detalhe

**Definições ▸ Definições…** (`Ctrl+,`) ou **⚙ Definições** no menu inicial. A janela abre por cima do
que estiver aberto (o jogo continua no ar) e **só muda alguma coisa ao carregar em Guardar**.
**Procurar hardware outra vez** volta a ver placas DeckLink, fontes NDI e placas de som.

## Geral
- **Língua** da interface.
- **Tema do grafismo**: cores, letra e posições dos grafismos de origem (pasta `themes`; pode criar o seu
  copiando o `default.json`).

## Rede
- **Placa dos equipamentos**: a que está na rede do NDI, PTZ, mesas.
- **Placa da internet**: para importar jogadores da ATP e procurar atualizações.
- Podem estar em sub-redes diferentes. No NDI, escolha também a placa no *NDI Access Manager*.

## Áudio
- Placa de som usada para **ouvir o tom de teste** no PC (o áudio das saídas vai no próprio sinal NDI /
  SDI).

## Entrada de vídeo
- **NDI** (escolha a fonte), **DeckLink** (placa e formato), **ficheiro de vídeo** (para ensaiar sem
  hardware) ou **padrão de teste**.
- A entrada serve **só** para o preview do operador e para o tracking.

![Entrada](img/definicoes-entrada.png)

## Saídas — sempre e só o grafismo
- **NDI — Grafismo com ALFA**: um sinal com transparência (vMix, OBS, TriCaster leem o alfa).
  Também há *Só FILL* / *Só KEY* em dois sinais NDI.
- **DeckLink com keyer** (Duo 2, Quad 2, 4K Extreme, 8K Pro…): **FILL + KEY pelo keyer da placa** —
  o FILL sai numa SDI e o KEY na SDI do lado.
- **Placas sem keyer e UltraStudio (USB/Thunderbolt)**: duas saídas, **Só FILL** e **Só KEY**
  (botão *+ Par FILL + KEY*). Na mesa: key **linear**, **pré-multiplicado** ligado.
- **Formato** (resolução e imagens/s): tem de ser **igual ao da régie** (ex.: 1080i50).
- Pode ter várias saídas ao mesmo tempo (ex.: NDI para a régie e DeckLink para um mixer de recurso).

![Saídas](img/definicoes-saidas.png)

## Multiview
- Grelha nos **ecrãs secundários** (HDMI) — **nunca** no ecrã principal, onde está a interface.
- Mostra o **PREVIEW** (entrada + grafismo, só para ver), a **entrada** limpa e cada grafismo como fica
  no ar (moldura vermelha = no ar). Só aparecem grafismos ligados a botões do desporto aberto.
- **Saídas ▸ Escolher o que aparece no multiview…**: quadros e ordem; cada jogo pode ter a sua escolha.
- **Ctrl+Shift+M — ampliar para ler**: cada quadro de grafismo passa a mostrar só o grafismo, recortado e a
  ocupar o quadro todo (nomes e números legíveis). Só muda o multiview — o que vai para o ar fica igual.
  Carregue outra vez para voltar a ver a posição real no ecrã. Funciona em todos os desportos.
- **Um quadro em ecrã inteiro**: cada quadro tem um número no canto da etiqueta (1, 2, 3…).
  **Ctrl+Shift+1** a **9** põe esse quadro a ocupar o multiview todo; **Ctrl+Shift+0** é o 10.
  Do 11 para cima escreva os dois algarismos seguidos (Ctrl+Shift+1 e logo Ctrl+Shift+2 = quadro 12).
  **Ctrl+Shift+→ / ←** passa ao seguinte / anterior (serve para qualquer número de quadros).
  O mesmo número outra vez, ou **Ctrl+Shift+Backspace**, volta à grelha. Só muda o multiview.

## Desempenho
- **Prioridade do programa**: *Alta* em emissão.
- **Placa gráfica do programa**: *Alto desempenho* (placa dedicada, ex.: NVIDIA). Vale no próximo arranque.
- **Tracking**: usar a placa gráfica, qual placa, quantas imagens analisar; **Testar o detetor** diz se
  corre na GPU ou no CPU e quantas análises/s faz.

![Desempenho](img/definicoes-desempenho.png)

## Dados desportivos
De onde vêm as equipas e jogadores importados: a **API-Football** (api-sports.io), com a Liga Portugal,
Taças, UEFA e as principais ligas.
- É preciso **inscrição grátis** em *dashboard.api-football.com* (plano Free: 100 pedidos por dia, sem cartão).
- Cole a **API Key** no campo, use **Testar ligação** (mostra o plano e os pedidos gastos hoje — o teste não
  gasta pedidos) e **Guardar**.
- **Época**: automática (a partir de julho conta a nova) ou uma época fixa.
- A chave é pessoal e fica só neste computador. Não use sites como o Transfermarkt: os termos proíbem a
  recolha automática.

## Atalhos, Atualizações, Novidades, Sobre
- **Atualizações**: versão instalada, *Procurar agora*, procurar ao abrir (também de 6 em 6 horas).
- **Sobre**: criador, GitHub, pasta de dados e registos.
