"""Motor de pontuação do ténis: pontos, jogos, sets, tie-breaks, serviço e mudanças de campo.

(O padel reutiliza este motor com as suas próprias regras, definidas em broadsport/sports/padel.)

Não depende de Qt nem de vídeo: só regras. Por isso é fácil de testar
(tests/test_tennis_scoring.py) e de alterar.

Ideia principal: o jogo é uma lista de pontos (PointRecord). O marcador é
sempre recalculado a partir dessa lista. Assim:
  - "Desfazer" = tirar o último ponto e recalcular;
  - a base de dados guarda só a lista de pontos e consegue reconstruir tudo;
  - as estatísticas saem da mesma lista.

Regras implementadas
--------------------
- Jogo: 0, 15, 30, 40, Iguais (deuce), Vantagem. Opção "ponto decisivo"
  (no-ad): aos 40-40 o ponto seguinte ganha o jogo.
- Set: primeiro a 6 jogos com 2 de diferença; aos 6-6 tie-break a 7 pontos
  (2 de diferença).
- Último set configurável:
    "tiebreak"        -> igual aos outros sets (tie-break a 7);
    "super_tiebreak"  -> aos 6-6 tie-break a 10 (regra dos Grand Slams desde 2022);
    "advantage"       -> sem tie-break, joga-se até haver 2 jogos de diferença;
    "match_tiebreak"  -> o set decisivo é substituído por um tie-break a 10 (pares ATP/WTA).
- Serviço: alterna em cada jogo. No tie-break o primeiro servidor serve 1 ponto,
  depois 2 pontos cada. Quem recebeu primeiro no tie-break serve o 1.º jogo do set seguinte.
- Mudança de campo: depois de cada jogo ímpar do set (1.º, 3.º, ...) e no
  tie-break a cada 6 pontos. Um set acabado com número ímpar de jogos (ex.: 6-3, 7-6)
  provoca mudança logo; com número par a mudança é depois do 1.º jogo do set seguinte.
"""

from __future__ import annotations

import copy
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Iterable

A, B = 0, 1


def other(side: int) -> int:
    return 1 - side


# ---------------------------------------------------------------------------
# Formatos de jogo
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MatchFormat:
    name: str = "ATP/WTA — 3 sets"
    best_of: int = 3
    games_per_set: int = 6
    advantage: bool = True                 # False = ponto decisivo aos 40-40
    tiebreak_at: int | None = 6            # None = sets sem tie-break
    tiebreak_points: int = 7
    final_set: str = "tiebreak"            # tiebreak | super_tiebreak | advantage | match_tiebreak
    final_set_tiebreak_points: int = 10
    doubles: bool = False

    @property
    def sets_to_win(self) -> int:
        return self.best_of // 2 + 1

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "MatchFormat":
        allowed = MatchFormat.__dataclass_fields__.keys()
        return MatchFormat(**{k: v for k, v in d.items() if k in allowed})


PRESETS: dict[str, MatchFormat] = {
    "atp_bo3": MatchFormat("ATP/WTA — melhor de 3 sets"),
    "slam_men": MatchFormat("Grand Slam masculino — 5 sets (super tie-break no 5.º)", best_of=5,
                            final_set="super_tiebreak"),
    "slam_women": MatchFormat("Grand Slam feminino — 3 sets (super tie-break no 3.º)", best_of=3,
                              final_set="super_tiebreak"),
    "doubles_atp": MatchFormat("Pares ATP/WTA — ponto decisivo + match tie-break", advantage=False,
                               final_set="match_tiebreak", doubles=True),
    "one_set": MatchFormat("1 set (treino/exibição)", best_of=1),
}


# ---------------------------------------------------------------------------
# Pontos
# ---------------------------------------------------------------------------

class PointKind(str, Enum):
    NORMAL = "normal"
    ACE = "ace"
    DOUBLE_FAULT = "double_fault"
    WINNER = "winner"                  # ponto ganho com winner
    UNFORCED_ERROR = "unforced_error"  # erro não forçado de quem perdeu
    FORCED_ERROR = "forced_error"      # erro forçado de quem perdeu
    OUT = "out"                        # quem perdeu pôs a bola fora
    NET = "net"                        # quem perdeu pôs a bola na rede
    CORRECTION = "correction"          # ponto acrescentado à mão para acertar o marcador (fora das estatísticas)

    @property
    def is_error_by_loser(self) -> bool:
        return self in (PointKind.UNFORCED_ERROR, PointKind.FORCED_ERROR, PointKind.OUT, PointKind.NET,
                        PointKind.DOUBLE_FAULT)


@dataclass
class PointRecord:
    winner: int
    serve: int = 1                     # 1 = primeiro serviço entrou, 2 = foi ao segundo
    kind: str = PointKind.NORMAL.value
    at_net: int | None = None          # quem subiu à rede neste ponto (opcional)
    t: float = field(default_factory=time.time)
    deleted: bool = False              # apagado nos LOGS (fica guardado para se poder repor)
    fault_deleted: bool = False        # a falta do 1.º serviço deste ponto foi apagada nos LOGS

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "PointRecord":
        allowed = PointRecord.__dataclass_fields__.keys()
        return PointRecord(**{k: v for k, v in d.items() if k in allowed})


# ---------------------------------------------------------------------------
# Estado do encontro
# ---------------------------------------------------------------------------

@dataclass
class SetScore:
    games: list[int] = field(default_factory=lambda: [0, 0])
    tiebreak: list[int] | None = None   # pontos do tie-break, se houve
    winner: int | None = None
    match_tiebreak: bool = False        # set decidido só por match tie-break


@dataclass
class PointContext:
    """O que se sabia ANTES do ponto + o que aconteceu. Usado pelas estatísticas."""
    record: PointRecord
    server: int
    set_index: int
    in_tiebreak: bool
    break_point_for: int | None         # recetor tinha break point?
    game_won_by: int | None             # o ponto fechou um jogo?
    set_won_by: int | None
    service_game: bool                  # ponto num jogo de serviço normal (não tie-break)


class TennisMatch:
    """Estado + regras. Use add_point(), undo(), e leia as propriedades para o marcador."""

    def __init__(self, fmt: MatchFormat | None = None, first_server: int = A, a_on_near_side: bool = True):
        self.format = fmt or PRESETS["atp_bo3"]
        self.first_server = first_server
        self.a_starts_near = a_on_near_side
        self.records: list[PointRecord] = []
        self.contexts: list[PointContext] = []
        self._reset()

    # -- estado interno -------------------------------------------------------
    def _reset(self) -> None:
        self.sets: list[SetScore] = [SetScore()]
        self.points = [0, 0]
        self.server = self.first_server
        self.in_tiebreak = False
        self.tb_first_server: int | None = None
        self.a_near = self.a_starts_near
        self.winner: int | None = None
        self.contexts = []
        self._maybe_start_match_tiebreak()

    @property
    def current_set(self) -> SetScore:
        return self.sets[-1]

    @property
    def set_index(self) -> int:
        return len(self.sets) - 1

    def sets_won(self, side: int) -> int:
        return sum(1 for s in self.sets if s.winner == side)

    @property
    def is_final_set(self) -> bool:
        f = self.format
        return self.sets_won(A) == f.sets_to_win - 1 and self.sets_won(B) == f.sets_to_win - 1

    @property
    def finished(self) -> bool:
        return self.winner is not None

    @property
    def tiebreak_target(self) -> int:
        f = self.format
        if self.is_final_set and f.final_set in ("super_tiebreak", "match_tiebreak"):
            return f.final_set_tiebreak_points
        return f.tiebreak_points

    def _tiebreak_applies(self) -> bool:
        f = self.format
        if self.is_final_set and f.final_set == "advantage":
            return False
        return f.tiebreak_at is not None

    def _maybe_start_match_tiebreak(self) -> None:
        if self.format.final_set == "match_tiebreak" and self.is_final_set and not self.finished:
            cs = self.current_set
            if cs.games == [0, 0] and not self.in_tiebreak:
                cs.match_tiebreak = True
                self._start_tiebreak()

    def _start_tiebreak(self) -> None:
        self.in_tiebreak = True
        self.points = [0, 0]
        self.tb_first_server = self.server

    # -- aplicar pontos ---------------------------------------------------------
    def add_point(self, winner: int, serve: int = 1, kind: str | PointKind = PointKind.NORMAL,
                  at_net: int | None = None) -> PointRecord:
        if self.finished:
            raise ValueError("O encontro já terminou.")
        kind = PointKind(kind)
        if kind == PointKind.ACE and winner != self.server:
            raise ValueError("Um ás só pode ser ganho por quem serve.")
        if kind == PointKind.DOUBLE_FAULT:
            if winner == self.server:
                raise ValueError("Dupla falta dá o ponto ao recetor.")
            serve = 2
        rec = PointRecord(winner=winner, serve=serve, kind=kind.value, at_net=at_net)
        self.records.append(rec)
        self._apply(rec)
        return rec

    def active_indexes(self) -> list[int]:
        return [i for i, r in enumerate(self.records) if not r.deleted]

    @property
    def has_points(self) -> bool:
        return any(not r.deleted for r in self.records)

    def undo(self) -> PointRecord | None:
        """Apaga o último ponto (fica nos LOGS e pode ser reposto)."""
        act = self.active_indexes()
        if not act:
            return None
        rec = self.records[act[-1]]
        rec.deleted = True
        self.replay()
        return rec

    # -- correções do operador (marcação errada) — nada se perde: apagado = marcado como apagado --
    def remove_last_point_of(self, side: int) -> bool:
        """Apaga o último ponto dado a `side` (onde quer que esteja) e recalcula tudo."""
        for i in reversed(self.active_indexes()):
            if self.records[i].winner == side:
                self.records[i].deleted = True
                self.replay()
                return True
        return False

    def add_correction_point(self, side: int) -> None:
        """Dá um ponto a `side` sem contar para as estatísticas."""
        if self.finished:
            raise ValueError("O encontro já terminou.")
        rec = PointRecord(winner=side, kind=PointKind.CORRECTION.value)
        self.records.append(rec)
        self._apply(rec)

    def add_game(self, side: int) -> None:
        """Dá o jogo atual a `side` (pontos de correção até fechar o jogo). Serve para entrar a meio do jogo."""
        before = (len(self.sets), sum(self.current_set.games))
        for _ in range(60):
            if self.finished or (len(self.sets), sum(self.current_set.games)) != before:
                return
            self.add_correction_point(side)

    def remove_game(self, side: int) -> bool:
        """Apaga o último jogo ganho por `side` (todos os pontos desse jogo, dos dois jogadores)."""
        end = next((i for i in range(len(self.contexts) - 1, -1, -1) if self.contexts[i].game_won_by == side), None)
        if end is None:
            return False
        start = next((i + 1 for i in range(end - 1, -1, -1) if self.contexts[i].game_won_by is not None), 0)
        act = self.active_indexes()
        for k in range(start, end + 1):
            self.records[act[k]].deleted = True
        self.replay()
        return True

    def delete_record(self, index: int) -> None:
        self.records[index].deleted = True
        self.replay()

    def restore_record(self, index: int) -> None:
        self.records[index].deleted = False
        self.replay()

    def delete_fault(self, index: int) -> None:
        r = self.records[index]
        if r.serve == 2 and r.kind != PointKind.DOUBLE_FAULT.value:
            r.serve, r.fault_deleted = 1, True
            self.replay()

    def restore_fault(self, index: int) -> None:
        r = self.records[index]
        if r.fault_deleted:
            r.serve, r.fault_deleted = 2, False
            self.replay()

    def swap_record_winner(self, index: int) -> None:
        r = self.records[index]
        r.winner = other(r.winner)
        if r.kind in (PointKind.ACE.value, PointKind.DOUBLE_FAULT.value):
            r.kind = PointKind.NORMAL.value      # ás/dupla falta já não batem certo com quem serve
        self.replay()

    def set_record_kind(self, index: int, kind: str) -> None:
        self.records[index].kind = PointKind(kind).value
        self.replay()

    def history(self) -> list[dict]:
        """Cada ponto com o marcador DEPOIS dele (para a janela de correções)."""
        sim = TennisMatch(self.format, self.first_server, self.a_starts_near)
        out = []
        for i, r in enumerate(self.records):
            if r.deleted:
                continue
            srv = sim.server
            sim.records.append(r)
            sim._apply(r)
            out.append({"index": i, "winner": r.winner, "kind": r.kind, "serve": r.serve, "server": srv,
                        "set": len([x for x in sim.sets if x.winner is not None]) + (0 if sim.finished else 1),
                        "games": "  ".join(f"{x.games[0]}-{x.games[1]}" for x in sim.sets),
                        "points": "-".join(sim.point_labels())})
        return out

    def replay(self, records: Iterable[PointRecord] | None = None) -> None:
        if records is not None:
            self.records = list(records)
        self._reset()
        for r in self.records:
            if not r.deleted:
                self._apply(r)

    def _apply(self, rec: PointRecord) -> None:
        w = rec.winner
        bp_for = self.break_point_for() if not self.in_tiebreak else None
        ctx = PointContext(record=rec, server=self.server, set_index=self.set_index,
                           in_tiebreak=self.in_tiebreak, break_point_for=bp_for, game_won_by=None,
                           set_won_by=None, service_game=not self.in_tiebreak)
        sets_before = len([s for s in self.sets if s.winner is not None])
        if self.in_tiebreak:
            self.points[w] += 1
            total = sum(self.points)
            target = self.tiebreak_target
            if self.points[w] >= target and self.points[w] - self.points[other(w)] >= 2:
                ctx.game_won_by = w
                self._win_game(w)
            else:
                if total % 2 == 1:
                    self.server = other(self.server)
                if total % 6 == 0:
                    self.a_near = not self.a_near
        else:
            self.points[w] += 1
            pw, po = self.points[w], self.points[other(w)]
            won = (pw >= 4 and pw - po >= 2) if self.format.advantage else (pw >= 4)
            if won:
                ctx.game_won_by = w
                self._win_game(w)
            elif self.format.advantage and pw >= 4 and po >= 4:
                # manter os números pequenos: 4-4 == 3-3 (iguais)
                self.points = [3, 3]
        sets_after = len([s for s in self.sets if s.winner is not None])
        if sets_after > sets_before:
            ctx.set_won_by = w
        self.contexts.append(ctx)

    def _win_game(self, w: int) -> None:
        cs = self.current_set
        was_tiebreak = self.in_tiebreak
        if was_tiebreak:
            cs.tiebreak = list(self.points)
            if cs.match_tiebreak:
                cs.games = [1 if w == A else 0, 1 if w == B else 0]
            else:
                cs.games[w] += 1
            self.in_tiebreak = False
            next_server = other(self.tb_first_server if self.tb_first_server is not None else self.server)
        else:
            cs.games[w] += 1
            next_server = other(self.server)
        self.points = [0, 0]
        self.server = next_server

        gw, go = cs.games[w], cs.games[other(w)]
        gps = self.format.games_per_set
        set_won = was_tiebreak or (gw >= gps and gw - go >= 2)
        games_in_set = sum(cs.games) if not cs.match_tiebreak else 1

        if games_in_set % 2 == 1:
            self.a_near = not self.a_near

        if set_won:
            cs.winner = w
            if self.sets_won(w) >= self.format.sets_to_win:
                self.winner = w
                return
            self.sets.append(SetScore())
            self._maybe_start_match_tiebreak()
            return

        tb_at = self.format.tiebreak_at
        if self._tiebreak_applies() and tb_at is not None and cs.games[A] == tb_at and cs.games[B] == tb_at:
            self._start_tiebreak()

    # -- leitura para o marcador --------------------------------------------------
    def point_labels(self) -> tuple[str, str]:
        """Texto dos pontos do jogo atual: ('40', 'AD'), ('15', '0'), tie-break ('5', '3')."""
        if self.in_tiebreak:
            return str(self.points[A]), str(self.points[B])
        a, b = self.points
        names = ["0", "15", "30", "40"]
        if a >= 3 and b >= 3:
            if a == b:
                return "40", "40"
            if not self.format.advantage:
                return "40", "40"
            return ("AD", "40") if a > b else ("40", "AD")
        return names[min(a, 3)], names[min(b, 3)]

    def game_status(self) -> str:
        """'' | 'deuce' | 'advantage' | 'deciding_point' | 'tiebreak' | 'match_tiebreak'."""
        if self.in_tiebreak:
            return "match_tiebreak" if self.current_set.match_tiebreak else "tiebreak"
        a, b = self.points
        if a >= 3 and b >= 3:
            if a == b:
                return "deuce" if self.format.advantage else "deciding_point"
            return "advantage"
        return ""

    def _simulate(self, side: int) -> "TennisMatch":
        sim = copy.copy(self)
        sim.sets = copy.deepcopy(self.sets)
        sim.points = list(self.points)
        sim.contexts = []
        sim.records = []
        if self.in_tiebreak:
            sim.points[side] += 1
            if sim.points[side] >= sim.tiebreak_target and sim.points[side] - sim.points[other(side)] >= 2:
                sim._win_game(side)
        else:
            sim.points[side] += 1
            pw, po = sim.points[side], sim.points[other(side)]
            if (pw >= 4 and pw - po >= 2) if sim.format.advantage else pw >= 4:
                sim._win_game(side)
        return sim

    def has_game_point(self, side: int) -> bool:
        if self.finished:
            return False
        sim = self._simulate(side)
        return (sum(sim.current_set.games) != sum(self.current_set.games) or len(sim.sets) != len(self.sets)
                or sim.finished)

    def game_point_for(self) -> int | None:
        for side in (A, B):
            if self.has_game_point(side):
                return side
        return None

    def break_point_for(self) -> int | None:
        """Devolve o recetor se tiver break point (ponto para ganhar o jogo de serviço do adversário)."""
        if self.in_tiebreak or self.finished:
            return None
        receiver = other(self.server)
        return receiver if self.has_game_point(receiver) else None

    def set_point_for(self) -> int | None:
        if self.finished:
            return None
        for side in (A, B):
            sim = self._simulate(side)
            if sim.sets_won(side) > self.sets_won(side):
                return side
        return None

    def match_point_for(self) -> int | None:
        if self.finished:
            return None
        for side in (A, B):
            if self._simulate(side).winner == side:
                return side
        return None

    def highlight(self) -> tuple[str, int] | None:
        """Mensagem especial para o grafismo: ('MATCH POINT', lado), ('SET POINT', lado), ('BREAK POINT', lado)."""
        mp = self.match_point_for()
        if mp is not None:
            return "MATCH POINT", mp
        sp = self.set_point_for()
        if sp is not None:
            return "SET POINT", sp
        bp = self.break_point_for()
        if bp is not None:
            return "BREAK POINT", bp
        return None

    def score_line(self) -> str:
        """Resultado em texto: '6-4 3-6 7-6(5)'."""
        parts = []
        for s in self.sets:
            if s.winner is None and s.games == [0, 0] and not self.in_tiebreak:
                continue
            if s.match_tiebreak and s.tiebreak:
                parts.append(f"[{s.tiebreak[A]}-{s.tiebreak[B]}]")
                continue
            txt = f"{s.games[A]}-{s.games[B]}"
            if s.tiebreak:
                txt += f"({min(s.tiebreak)})"
            parts.append(txt)
        return " ".join(parts)

    @property
    def player_on_near_side(self) -> int:
        """Lado do campo mais perto da câmara principal: útil para o tracking saber quem é quem."""
        return A if self.a_near else B

    # -- guardar / carregar -------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "format": self.format.to_dict(),
            "first_server": self.first_server,
            "a_starts_near": self.a_starts_near,
            "records": [r.to_dict() for r in self.records],
        }

    @staticmethod
    def from_dict(d: dict) -> "TennisMatch":
        m = TennisMatch(MatchFormat.from_dict(d.get("format", {})), d.get("first_server", A),
                        d.get("a_starts_near", True))
        m.replay([PointRecord.from_dict(r) for r in d.get("records", [])])
        return m
