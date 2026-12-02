"""Verifica se há uma versão nova nas Releases do GitHub."""

from __future__ import annotations

import json
import ssl
import urllib.request

from broadsport.version import GITHUB_REPO, __version__


def _parse(v: str) -> tuple[int, ...]:
    v = v.strip().lstrip("vV")
    out = []
    for part in v.split("."):
        num = "".join(ch for ch in part if ch.isdigit())
        out.append(int(num or 0))
    return tuple(out)


def latest_release() -> dict | None:
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "BROADSport"})
    with urllib.request.urlopen(req, timeout=6, context=ssl.create_default_context()) as r:
        data = json.loads(r.read().decode("utf-8"))
    installer = next((a["browser_download_url"] for a in data.get("assets", []) if a["name"].lower().endswith(".exe")),
                     None)
    return {"tag": data.get("tag_name", ""), "url": data.get("html_url", ""), "installer": installer,
            "notes": data.get("body", "")}


def check() -> dict | None:
    """Devolve a release se for mais recente do que a versão instalada, senão None."""
    rel = latest_release()
    if rel and _parse(rel["tag"]) > _parse(__version__):
        return rel
    return None
