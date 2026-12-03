"""Relógio ligado a um sistema externo (placar do estádio, sistema de cronometragem, outro software).

O BROADSport fica à escuta numa porta UDP ou TCP (Preparação ▸ Jogo ▸ Relógio) e aceita, por linha:
    12:34                     tempo de jogo (MM:SS) — a parte é a que está no programa
    12:34 2                   tempo + parte
    {"time": "47:12", "period": 2, "running": true}     JSON
Os sistemas de placar (Daktronics, Swiss Timing, Genius Sports…) podem enviar assim com um conversor;
para um protocolo próprio basta acrescentar um parser em parse_line().
"""

from __future__ import annotations

import json
import logging
import re
import socket
import threading
import time
from typing import Callable

log = logging.getLogger(__name__)
TIME_RE = re.compile(r"(\d{1,3}):(\d{2})(?:\s+(\d))?")


def parse_line(line: str) -> dict | None:
    """-> {"seconds": float, "period": int|None, "running": bool|None} ou None."""
    line = line.strip()
    if not line:
        return None
    if line.startswith("{"):
        try:
            d = json.loads(line)
        except ValueError:
            return None
        t = d.get("time") or d.get("clock")
        m = TIME_RE.match(str(t or ""))
        if not m:
            return None
        return {"seconds": int(m.group(1)) * 60 + int(m.group(2)), "period": d.get("period"),
                "running": d.get("running")}
    m = TIME_RE.match(line)
    if not m:
        return None
    return {"seconds": int(m.group(1)) * 60 + int(m.group(2)),
            "period": int(m.group(3)) if m.group(3) else None, "running": None}


class ExternalClockListener:
    def __init__(self, on_update: Callable[[dict], None], port: int = 5005, protocol: str = "udp"):
        self.on_update, self.port, self.protocol = on_update, int(port), protocol.lower()
        self.last_update = 0.0
        self.error = ""
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="relogio-externo", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    @property
    def alive(self) -> bool:
        return time.time() - self.last_update < 3.0

    def _emit(self, line: str) -> None:
        upd = parse_line(line)
        if upd:
            self.last_update = time.time()
            try:
                self.on_update(upd)
            except Exception:
                log.exception("relógio externo")

    def _run(self) -> None:
        try:
            if self.protocol == "tcp":
                self._run_tcp()
            else:
                self._run_udp()
        except OSError as exc:
            self.error = str(exc)
            log.warning("Relógio externo: %s", exc)

    def _run_udp(self) -> None:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", self.port))
        s.settimeout(0.5)
        while not self._stop.is_set():
            try:
                data, _ = s.recvfrom(2048)
            except socket.timeout:
                continue
            for line in data.decode("utf-8", "ignore").splitlines():
                self._emit(line)
        s.close()

    def _run_tcp(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", self.port))
        srv.listen(1)
        srv.settimeout(0.5)
        while not self._stop.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            conn.settimeout(0.5)
            buf = ""
            while not self._stop.is_set():
                try:
                    chunk = conn.recv(2048)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                buf += chunk.decode("utf-8", "ignore")
                *lines, buf = buf.split("\n")
                for line in lines:
                    self._emit(line)
            conn.close()
        srv.close()
