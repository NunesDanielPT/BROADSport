"""Relógio do jogo: manual (Iniciar / Parar / acertar) ou alimentado por um sistema externo.

Partes: 1 = 1.ª parte, 2 = 2.ª parte, 3/4 = prolongamento, 5 = penáltis.
O relógio do futebol sobe e continua depois do fim regulamentar: 45:00 +2:13.
"""

from __future__ import annotations

import time

from .rules import FootballRules

PHASES = {0: "Antes do jogo", 1: "1.ª parte", 2: "2.ª parte", 3: "1.ª parte do prolongamento",
          4: "2.ª parte do prolongamento", 5: "Penáltis"}


class MatchClock:
    def __init__(self, rules: FootballRules):
        self.rules = rules
        self.period = 0                  # 0 = ainda não começou
        self.in_break = False            # intervalo / fim de parte
        self._elapsed = 0.0              # segundos jogados na parte atual
        self._running_since: float | None = None
        self.stoppage = 0                # minutos de compensação anunciados (placa do 4.º árbitro)
        self.external = False            # True = os segundos vêm de fora (external.py)

    # -- estado ---------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self._running_since is not None

    def start(self) -> None:
        if self.period == 0:
            self.period = 1
        self.in_break = False
        if not self.running:
            self._running_since = time.monotonic()

    def stop(self) -> None:
        if self.running:
            self._elapsed += time.monotonic() - self._running_since
            self._running_since = None

    def toggle(self) -> None:
        self.stop() if self.running else self.start()

    def elapsed(self) -> float:
        extra = time.monotonic() - self._running_since if self.running else 0.0
        return self._elapsed + extra

    def set_elapsed(self, seconds: float) -> None:
        was = self.running
        self.stop()
        self._elapsed = max(0.0, float(seconds))
        if was:
            self.start()

    def set_match_time(self, seconds: float) -> None:
        """Acertar pelo tempo de jogo (ex.: 47:30 na 2.ª parte -> 2:30 desta parte)."""
        self.set_elapsed(max(0.0, seconds - self.period_offset()))

    def end_period(self) -> None:
        self.stop()
        self.in_break = True

    def next_period(self) -> None:
        self.stop()
        self.period += 1
        self._elapsed = 0.0
        self.stoppage = 0
        self.in_break = False

    # -- contas ------------------------------------------------------------------------
    @property
    def period_length(self) -> float:
        if self.period > self.rules.periods:
            return self.rules.extra_minutes * 60
        return self.rules.period_minutes * 60

    def period_offset(self) -> float:
        r = self.rules
        if self.period <= 1:
            return 0.0
        if self.period <= r.periods:
            return (self.period - 1) * r.period_minutes * 60
        return r.periods * r.period_minutes * 60 + (self.period - r.periods - 1) * r.extra_minutes * 60

    def match_seconds(self) -> float:
        return self.period_offset() + self.elapsed()

    def display(self) -> tuple[str, str]:
        """(relógio, tempo para lá do regulamentar) — ex.: ('45:00', '+2:13')."""
        if self.period == 0:
            return "00:00", ""
        if self.period >= 5:
            return "PEN", ""
        e, length = self.elapsed(), self.period_length
        if self.rules.count_down:
            rem = max(0.0, length - e)
            return f"{int(rem // 60):02d}:{int(rem % 60):02d}", ""
        main = min(e, length) + self.period_offset()
        over = e - length
        return f"{int(main // 60):02d}:{int(main % 60):02d}", (f"+{int(over // 60)}:{int(over % 60):02d}"
                                                                if over > 0 else "")

    def minute_label(self) -> str:
        """Minuto oficial do lance: 23', 45+2', 90+4', 105+1'."""
        if self.period == 0:
            return "0'"
        e, length = self.elapsed(), self.period_length
        if e > length:
            limit = int((length + self.period_offset()) // 60)
            return f"{limit}+{int((e - length) // 60) + 1}'"
        return f"{int((e + self.period_offset()) // 60) + 1}'"

    def phase(self) -> str:
        if self.in_break:
            return {1: "INTERVALO", 2: "FIM DO TEMPO REGULAMENTAR", 3: "INTERVALO DO PROLONGAMENTO",
                    4: "FIM DO PROLONGAMENTO"}.get(self.period, "FIM")
        return PHASES.get(self.period, "")

    # -- gravar / recuperar -----------------------------------------------------------------
    def to_dict(self) -> dict:
        return {"period": self.period, "in_break": self.in_break, "elapsed": self.elapsed(),
                "running": self.running, "stoppage": self.stoppage, "saved_at": time.time()}

    def load_dict(self, d: dict) -> None:
        """Depois de uma falha: se o relógio estava a andar, o jogo continuou — soma o tempo que passou."""
        if not d:
            return
        self.period = int(d.get("period", 0))
        self.in_break = bool(d.get("in_break", False))
        self.stoppage = int(d.get("stoppage", 0))
        e = float(d.get("elapsed", 0.0))
        if d.get("running"):
            e += max(0.0, time.time() - float(d.get("saved_at", time.time())))
        self._elapsed, self._running_since = e, None
        if d.get("running"):
            self.start()
