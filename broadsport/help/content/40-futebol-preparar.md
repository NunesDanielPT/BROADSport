# Futebol — equipas e preparação do jogo

O futebol segue as Leis do Jogo (IFAB), como na UEFA e na Liga Portugal. Trabalha-se como no ténis:
**Preparação** (antes do jogo) e **Live** (durante o jogo).

## 1. Equipas e jogadores (separador Equipas)
- **+ Nova equipa**: nome, **nome curto** (as 3 letras do marcador, ex.: AEX), cidade, estádio,
  **treinador**, **cores** (principal e secundária — usadas nos grafismos), **logótipo** e foto do treinador.
- **Jogadores**: a tabela edita-se diretamente — número, nome, apelido, **nome na camisola**, posição
  (**GR / DEF / MED / AVA**), posição detalhada, país (3 letras), nacionalidade, nascimento, altura, pé,
  capitão (1/0) e *no plantel* (1/0). **Foto do jogador…** para a fotografia.
- **Criar equipas de exemplo**: duas equipas inventadas, com plantel e logótipo, para experimentar.

![Equipas](img/fb-equipas.png)

### Importar equipas automaticamente (API-Football)
Em vez de escrever o plantel à mão:
1. **Uma vez só**: crie conta grátis em *dashboard.api-football.com* (plano Free, sem cartão), copie a
   **API Key** e cole-a em **Definições ▸ Dados desportivos** ▸ *Testar ligação* ▸ *Guardar*.
2. **Importar equipa…** ▸ escreva o nome (ex.: "Benfica") ▸ *Procurar* ▸ escolha a equipa ▸
   **Importar equipa e plantel**. Entram o logótipo, estádio, treinador (com foto) e todos os jogadores com
   número, nome, posição, nacionalidade, nascimento, altura e foto.
3. Quando houver mudanças no plantel: selecione a equipa ▸ **Atualizar plantel**. Os novos entram, os que
   ficam são atualizados (número, posição, foto) e os que saíram ficam *fora do plantel* — não se apagam, para
   os jogos antigos continuarem certos. O que mudou à mão (nome na camisola, cores, nome curto) fica.

Cada importação gasta ~5 dos 100 pedidos grátis por dia. Faça-a na véspera: no dia do jogo está tudo
guardado no PC e não é preciso internet. Confirme que tem direito a usar fotos e logótipos na emissão.

## 2. O jogo (separador Jogo)
- **Competição** (com o seu **logótipo**), jornada/fase, estádio, data/hora e **Regras**:
  Campeonato (9 suplentes), UEFA fase de liga (12 suplentes), UEFA eliminatória e Taças (prolongamento
  2×15 e penáltis), Particular, Formação (2×40). Até 5 substituições em 3 paragens (o intervalo não conta;
  +1 no prolongamento).
- **Equipa da casa / visitante**: escolha a equipa e o **esquema** (4-3-3, 4-4-2, 4-2-3-1, 3-5-2…).
  **Onze automático** escolhe GR + defesas + médios + avançados pelas posições; acerte arrastando entre
  **Onze**, **Suplentes** e **Resto do plantel** (ou com os botões). No onze a ordem conta para o
  desenho do esquema: GR, defesas (da direita para a esquerda), médios, avançados.
- **Equipa de arbitragem** (árbitro, assistentes, 4.º árbitro, VAR, AVAR) e **comentadores**.
- **Estilo dos grafismos**: *Detalhado* (logótipos, fotos, cores, mais informação) ou *Simples*
  (número e nome).
- **Patrocinadores**: logótipos que vão rodando no canto (segundos por logótipo).
- **Relógio**: manual ou ligado a um sistema externo (ver *Futebol — relógio externo*).

![Preparação](img/fb-preparacao.png)
