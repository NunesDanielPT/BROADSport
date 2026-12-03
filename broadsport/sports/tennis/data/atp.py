"""Pesquisa de jogadores no site oficial da ATP.

Os endereços estão em config/atp.json para se poderem corrigir sem mexer no código.
O site da ATP tem proteção anti-robôs (Cloudflare) e pode recusar pedidos de vez
em quando; nesse caso é lançado AtpUnavailable e a interface deixa preencher à mão
ou colar o link do perfil do jogador.

Tudo o que vem da ATP é guardado na base de dados local, por isso num evento sem
internet os jogadores já pesquisados continuam disponíveis.
"""

from __future__ import annotations

import json
import re
import ssl
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from broadsport.core.paths import config_dir, data_dir


class AtpUnavailable(RuntimeError):
    """O site da ATP não respondeu como esperado (sem internet, bloqueio ou mudança no site)."""


@dataclass
class AtpSearchHit:
    name: str
    atp_id: str
    url: str


def _config() -> dict[str, Any]:
    return json.loads((config_dir() / "atp.json").read_text(encoding="utf-8"))


def _get(url: str, cfg: dict, binary: bool = False):
    req = urllib.request.Request(url, headers={
        "User-Agent": cfg.get("user_agent", "Mozilla/5.0"),
        "Accept": "application/json, text/plain, */*" if not binary else "image/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.atptour.com/",
    })
    try:
        with urllib.request.urlopen(req, timeout=cfg.get("timeout_seconds", 8),
                                    context=ssl.create_default_context()) as resp:
            data = resp.read()
    except Exception as exc:  # rede, 403 do Cloudflare, etc.
        raise AtpUnavailable(f"Não foi possível contactar a ATP ({exc}).") from exc
    if binary:
        if data[:1] == b"<":   # página HTML em vez de imagem
            raise AtpUnavailable("A ATP devolveu uma página em vez da foto.")
        return data
    try:
        return json.loads(data.decode("utf-8"))
    except ValueError as exc:
        raise AtpUnavailable("A ATP respondeu com uma página em vez de dados (provável bloqueio anti-robô).") from exc


ID_IN_URL = re.compile(r"/players/(?P<slug>[^/]+)/(?P<id>[a-z0-9]{4})(?:/|$)", re.I)


def id_from_url(url: str) -> str | None:
    """Extrai o ID de qualquer link de jogador da ATP:
    .../players/nuno-borges/bt72/overview, .../bt72/player-stats?year=all, .../bt72/bio -> bt72"""
    m = ID_IN_URL.search((url or "").split("?")[0].split("#")[0] + "/")
    return m.group("id").lower() if m else None


def looks_like_atp_link(text: str) -> bool:
    return "atptour.com" in (text or "") and id_from_url(text) is not None


def import_player(atp_id: str) -> dict:
    """Ficha + foto, prontas para gravar na base de dados."""
    data = fetch_profile(atp_id)
    photo = download_headshot(atp_id)
    if photo:
        data["photo_path"] = photo
    return data


def search(query: str) -> list[AtpSearchHit]:
    cfg = _config()
    url = cfg["search_url"].format(query=urllib.parse.quote(query.strip()))
    data = _get(url, cfg)
    items = data.get("items") or data.get("Items") or data.get("players") or []
    hits = []
    for it in items:
        name = it.get("Key") or it.get("name") or it.get("Name") or ""
        link = it.get("Value") or it.get("url") or it.get("Url") or ""
        pid = id_from_url(link) or it.get("PlayerId") or it.get("id")
        if name and pid:
            hits.append(AtpSearchHit(name=name, atp_id=str(pid).lower(), url=link))
    return hits


def _pick(d: dict, *keys, default=None):
    for k in keys:
        cur: Any = d
        for part in k.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur not in (None, "", 0):
            return cur
    return default


def profile_url(atp_id: str) -> str:
    """Endereço dos dados do jogador (JSON). Pode abrir-se no browser se a ATP recusar o programa."""
    return _config()["profile_url"].format(id=atp_id)


def headshot_url(atp_id: str) -> str:
    return _config()["headshot_url"].format(id=atp_id)


def fetch_profile(atp_id: str) -> dict[str, Any]:
    """Devolve um dicionário com as colunas da tabela players (ver database.py)."""
    cfg = _config()
    return parse_profile(_get(cfg["profile_url"].format(id=atp_id), cfg), atp_id)


def parse_profile_text(text: str, atp_id: str = "") -> dict[str, Any]:
    """Lê os dados que o operador copiou do browser (Ctrl+A, Ctrl+C na página dos dados)."""
    text = (text or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("O texto copiado não tem os dados do jogador. Abra a página dos dados e copie tudo.")
    d = json.loads(text[start:end + 1])
    if not (d.get("LastName") or d.get("FirstName")):
        raise ValueError("Os dados copiados não parecem ser de um jogador da ATP.")
    if not atp_id:
        atp_id = id_from_url(str(d.get("ScRelativeUrlPlayerProfile", ""))) or ""
    return parse_profile(d, atp_id)


def parse_profile(d: dict, atp_id: str) -> dict[str, Any]:
    birth = _pick(d, "BirthDate", "DateOfBirth") or ""
    plays = _pick(d, "PlayHand.Description", "PlayHand", "Plays") or ""
    backhand = _pick(d, "BackHand.Description", "BackHand") or ""
    return {
        "atp_id": (atp_id or "").lower(),
        "first_name": _pick(d, "FirstName", "PlayerFirstName", default=""),
        "last_name": _pick(d, "LastName", "PlayerLastName", default=""),
        "country_code": _pick(d, "NatlId", "Nationality.Id", "PlayerCountryCode", default=""),
        "nationality": _pick(d, "Nationality", default="") if isinstance(d.get("Nationality"), str) else "",
        "birth_date": str(birth)[:10],
        "birth_place": _pick(d, "BirthCity", "BirthPlace", default=""),
        "height_cm": _pick(d, "HeightCm"),
        "weight_kg": _pick(d, "WeightKg"),
        "plays": {"Right-Handed": "Destro", "Left-Handed": "Canhoto"}.get(plays, plays),
        "backhand": {"Two-Handed": "Duas mãos", "One-Handed": "Uma mão"}.get(backhand, backhand),
        "turned_pro": _pick(d, "ProYear"),
        "ranking": _pick(d, "SglRank", "SinglesRanking", "Rank"),
        "career_high": _pick(d, "SglHiRank", "CareerHigh"),
        "ranking_points": _pick(d, "SglRankPts", "Points"),
        "titles": _pick(d, "SglCareerTitles", "CareerTitles"),
        "coach": _pick(d, "Coach", default=""),
        "tour": "ATP",
    }


def download_headshot(atp_id: str) -> str | None:
    cfg = _config()
    try:
        img = _get(cfg["headshot_url"].format(id=atp_id), cfg, binary=True)
    except AtpUnavailable:
        return None
    folder = data_dir() / "fotos" / "tennis"
    folder.mkdir(parents=True, exist_ok=True)
    ext = ".png" if img[:4] == b"\x89PNG" else (".webp" if img[8:12] == b"WEBP" else ".jpg")
    path = folder / f"{atp_id}{ext}"
    Path(path).write_bytes(img)
    return str(path)


def browser_search_url(query: str) -> str:
    return _config()["browser_search_page"].format(query=urllib.parse.quote(query))
