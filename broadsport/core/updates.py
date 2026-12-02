"""Atualizações a partir das Releases do GitHub.

Fluxo (igual às outras apps do ShowKit):
  1. ao abrir (e em Ajuda ▸ Procurar atualizações) vê a última release;
  2. se for mais recente, mostra as novidades e pergunta se quer atualizar;
  3. descarrega o BROADSport-Setup-x.y.z.exe para a pasta temporária;
  4. corre-o em silêncio com /UPDATE=1 e fecha o programa;
  5. o instalador substitui os ficheiros e volta a abrir o BROADSport.

As bases de dados, definições e grafismos ficam em %APPDATA%\\BROADSport,
por isso não são tocados pela atualização.
"""

from __future__ import annotations

import json
import os
import ssl
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Callable

from broadsport.version import GITHUB_REPO, __version__

SILENT_ARGS = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/UPDATE=1"]


def _parse(v: str) -> tuple[int, ...]:
    v = v.strip().lstrip("vV")
    out = []
    for part in v.split("."):
        num = "".join(ch for ch in part if ch.isdigit())
        out.append(int(num or 0))
    return tuple(out)


def is_newer(tag: str, current: str = __version__) -> bool:
    return _parse(tag) > _parse(current)


def _open(url: str, timeout: float):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "BROADSport"})
    return urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context())


def latest_release() -> dict | None:
    with _open(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest", 8) as r:
        data = json.loads(r.read().decode("utf-8"))
    asset = next((a for a in data.get("assets", []) if a["name"].lower().endswith(".exe")), None)
    return {"tag": data.get("tag_name", ""), "url": data.get("html_url", ""),
            "installer": asset["browser_download_url"] if asset else None,
            "installer_name": asset["name"] if asset else "", "size": asset["size"] if asset else 0,
            "notes": data.get("body", "") or ""}


def check() -> dict | None:
    """Devolve a release se for mais recente do que a versão instalada, senão None."""
    rel = latest_release()
    if rel and rel["installer"] and is_newer(rel["tag"]):
        return rel
    return None


def download(rel: dict, progress: Callable[[int, int], None] | None = None,
             cancelled: Callable[[], bool] | None = None) -> Path:
    """Descarrega o instalador para a pasta temporária. progress(bytes_lidos, total)."""
    folder = Path(tempfile.gettempdir()) / "BROADSport-update"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (rel.get("installer_name") or "BROADSport-Setup.exe")
    partial = target.with_suffix(".part")
    with _open(rel["installer"], 30) as r, open(partial, "wb") as fh:
        total = int(r.headers.get("Content-Length") or rel.get("size") or 0)
        done = 0
        while True:
            if cancelled and cancelled():
                raise InterruptedError("Atualização cancelada.")
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            fh.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    if total and partial.stat().st_size != total:
        raise IOError("O download ficou incompleto. Tente outra vez.")
    with open(partial, "rb") as fh:
        if fh.read(2) != b"MZ":
            raise IOError("O ficheiro descarregado não é um instalador válido.")
    partial.replace(target)
    return target


def can_self_update() -> bool:
    """Só o programa instalado (.exe) se pode atualizar sozinho; a partir do código usa-se git pull."""
    return sys.platform == "win32" and bool(getattr(sys, "frozen", False))


def run_installer(path: Path) -> None:
    """Arranca o instalador em silêncio, já separado deste processo (que a seguir fecha)."""
    flags = 0
    if sys.platform == "win32":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    subprocess.Popen([str(path), *SILENT_ARGS], creationflags=flags, close_fds=True,
                     cwd=os.path.dirname(str(path)))
