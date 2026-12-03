"""Importar equipas e plantéis da API-Football (api-sports.io).

Porque esta e não sites como o Transfermarkt: a API-Football é um serviço feito para isto, com
plano GRÁTIS (100 pedidos por dia, sem cartão). Os sites de estatísticas proíbem a recolha
automática dos dados nos termos de uso.

Como se usa (Definições ▸ Dados desportivos):
  1. criar conta grátis em https://dashboard.api-football.com/register
  2. copiar a "API Key" do painel e colá-la nas Definições
  3. Preparação ▸ Equipas ▸ "Importar equipa…" (ou "Atualizar plantel")

Pedidos gastos por equipa: ~5 (equipa, plantel, fichas dos jogadores — 1 por cada 20 —, treinador).
O pedido /status (testar a chave) não conta. As imagens (logótipos, fotos) também não.

Atualizar plantel: jogadores novos entram, os que já existem atualizam número/posição/foto/dados,
os que saíram ficam "fora do plantel" (não se apagam, para os jogos antigos continuarem certos).
O que o operador mudou à mão no "nome na camisola" não é substituído.
"""

from __future__ import annotations

import json
import logging
import tempfile
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

BASE = "https://v3.football.api-sports.io"
SIGNUP_URL = "https://dashboard.api-football.com/register"
DASHBOARD_URL = "https://dashboard.api-football.com"
DOCS_URL = "https://www.api-football.com/documentation-v3"
POSITIONS = {"Goalkeeper": "GR", "Defender": "DEF", "Midfielder": "MED", "Attacker": "AVA"}
ROLES = {"GR": "Guarda-redes", "DEF": "Defesa", "MED": "Médio", "AVA": "Avançado"}


class ApiError(Exception):
    pass


def current_season(today: date | None = None) -> int:
    """Época que começou no verão: dezembro de 2026 -> 2026; março de 2027 -> 2026."""
    d = today or date.today()
    return d.year if d.month >= 7 else d.year - 1


class ApiFootball:
    def __init__(self, key: str, timeout: float = 20.0):
        self.key = (key or "").strip()
        self.timeout = timeout
        self.used = 0                      # pedidos gastos nesta sessão (para o relatório)

    # -- base --------------------------------------------------------------------------
    def get(self, endpoint: str, **params) -> dict:
        if not self.key:
            raise ApiError("Falta a chave da API-Football (Definições ▸ Dados desportivos).")
        url = f"{BASE}/{endpoint}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
        req = urllib.request.Request(url, headers={"x-apisports-key": self.key})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.loads(r.read().decode("utf-8"))
        except OSError as exc:
            raise ApiError(f"Sem ligação à API-Football: {exc}") from exc
        if endpoint != "status":
            self.used += 1
        errs = data.get("errors")
        errs = list(errs.values()) if isinstance(errs, dict) else (errs or [])
        if errs:
            msg = "; ".join(str(e) for e in errs)
            low = msg.lower()
            if "token" in low or "key" in low:
                raise ApiError("A chave da API-Football não é válida. Confirme-a em Definições ▸ Dados desportivos.")
            if "limit" in low or "request" in low:
                raise ApiError("Acabaram os pedidos de hoje do plano da API-Football (renova à meia-noite UTC).")
            raise ApiError(msg)
        return data

    def status(self) -> dict:
        """Conta, plano e pedidos usados hoje (não gasta pedidos)."""
        r = self.get("status").get("response") or {}
        if isinstance(r, list):
            r = r[0] if r else {}
        acc, sub, req = r.get("account") or {}, r.get("subscription") or {}, r.get("requests") or {}
        return {"name": f"{acc.get('firstname', '')} {acc.get('lastname', '')}".strip(), "email": acc.get("email", ""),
                "plan": sub.get("plan", ""), "active": sub.get("active"), "end": (sub.get("end") or "")[:10],
                "used": req.get("current", 0), "limit": req.get("limit_day", 0)}

    def search_teams(self, text: str) -> list[dict]:
        text = text.strip()
        if len(text) < 3:
            raise ApiError("Escreva pelo menos 3 letras do nome da equipa.")
        out = []
        for row in self.get("teams", search=text).get("response") or []:
            t, v = row.get("team") or {}, row.get("venue") or {}
            out.append({"id": t.get("id"), "name": t.get("name", ""), "code": t.get("code") or "",
                        "country": t.get("country") or "", "founded": t.get("founded"), "logo": t.get("logo") or "",
                        "national": bool(t.get("national")), "stadium": v.get("name") or "", "city": v.get("city") or ""})
        return out

    def team(self, team_id: int) -> dict:
        rows = self.get("teams", id=team_id).get("response") or []
        if not rows:
            raise ApiError("Equipa não encontrada na API-Football.")
        t, v = rows[0].get("team") or {}, rows[0].get("venue") or {}
        return {"id": t.get("id"), "name": t.get("name", ""), "code": t.get("code") or "", "country": t.get("country"),
                "founded": t.get("founded"), "logo": t.get("logo") or "", "stadium": v.get("name") or "",
                "city": v.get("city") or ""}

    def squad(self, team_id: int) -> list[dict]:
        rows = self.get("players/squads", team=team_id).get("response") or []
        return (rows[0].get("players") if rows else []) or []

    def player_details(self, team_id: int, season: int) -> dict[int, dict]:
        """Fichas (nome completo, nascimento, nacionalidade, altura, peso) — 1 pedido por cada 20 jogadores."""
        out: dict[int, dict] = {}
        page, total = 1, 1
        while page <= total and page <= 6:
            data = self.get("players", team=team_id, season=season, page=page)
            total = int((data.get("paging") or {}).get("total") or 1)
            for row in data.get("response") or []:
                p = row.get("player") or {}
                if p.get("id"):
                    out[p["id"]] = p
            page += 1
        return out

    def coach(self, team_id: int) -> dict | None:
        rows = self.get("coachs", team=team_id).get("response") or []
        for c in rows:            # o treinador atual: carreira nesta equipa ainda sem fim
            for job in c.get("career") or []:
                if (job.get("team") or {}).get("id") == team_id and not job.get("end"):
                    return c
        return rows[0] if rows else None


# ---------------------------------------------------------------------------
# Importar / atualizar na base de dados
# ---------------------------------------------------------------------------

def _download(url: str, timeout: float = 20.0) -> str:
    """Descarrega uma imagem para um ficheiro temporário (as imagens não gastam pedidos)."""
    if not url:
        return ""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "BROADSport"}),
                                    timeout=timeout) as r:
            data = r.read()
    except OSError as exc:
        log.warning("imagem %s: %s", url, exc)
        return ""
    suffix = Path(urllib.parse.urlparse(url).path).suffix or ".png"
    f = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    f.write(data)
    f.close()
    return f.name


def _cm(v) -> int | None:
    digits = "".join(ch for ch in str(v or "") if ch.isdigit())
    return int(digits) if digits else None


def import_team(db, api: ApiFootball, api_team_id: int, season: int | None = None,
                progress: Callable[[str], None] | None = None, download=_download) -> dict:
    """Cria ou atualiza a equipa `api_team_id` e o plantel. Devolve um relatório."""
    say = progress or (lambda _m: None)
    season = season or current_season()
    report = {"team_id": None, "added": 0, "updated": 0, "left": 0, "notes": [], "requests": 0}

    say("A ler a equipa…")
    t = api.team(api_team_id)
    existing = next((x for x in db.teams() if x.get("api_id") == api_team_id), None) \
        or next((x for x in db.teams() if x["name"] == t["name"]), None)
    data = {"name": t["name"], "api_id": api_team_id, "city": t.get("city") or "", "stadium": t.get("stadium") or "",
            "founded": t.get("founded")}
    if not existing or not existing.get("short_name"):
        data["short_name"] = (t.get("code") or t["name"][:3]).upper()
    if existing:
        data["id"] = existing["id"]
    tid = db.save_team(data)
    report["team_id"] = tid
    logo = download(t.get("logo"))
    if logo:
        db.save_team({"id": tid, "logo": db.store_image(logo, "logos", f"{t['name']}-logo")})

    say("A ler o treinador…")
    try:
        c = api.coach(api_team_id)
    except ApiError as exc:
        c = None
        report["notes"].append(f"Treinador: {exc}")
    if c:
        name = f"{c.get('firstname') or ''} {c.get('lastname') or ''}".strip() or c.get("name", "")
        db.save_team({"id": tid, "coach": name})
        ph = download(c.get("photo"))
        if ph:
            db.save_team({"id": tid, "coach_photo": db.store_image(ph, "fotos", f"{t['name']}-treinador")})

    say("A ler o plantel…")
    squad = api.squad(api_team_id)
    if not squad:
        report["notes"].append("A API não devolveu plantel para esta equipa.")
    say("A ler as fichas dos jogadores…")
    details: dict[int, dict] = {}
    for s in (season, season - 1):
        try:
            details = api.player_details(api_team_id, s)
            if details:
                break
        except ApiError as exc:
            if s == season - 1:
                report["notes"].append(f"Fichas detalhadas indisponíveis no seu plano ({exc}); "
                                       "ficaram número, posição, idade e foto.")
    current = {p.get("api_id"): p for p in db.players(tid) if p.get("api_id")}
    by_name = {(p.get("number"), (p.get("last_name") or "").lower()): p for p in db.players(tid)}
    seen = set()
    for i, sp in enumerate(squad, 1):
        say(f"Jogador {i} de {len(squad)}…")
        pid_api = sp.get("id")
        seen.add(pid_api)
        det = details.get(pid_api) or {}
        first = det.get("firstname") or ""
        last = det.get("lastname") or ""
        if not last:
            parts = (sp.get("name") or "").split()
            last = parts[-1] if parts else ""
            first = first or " ".join(parts[:-1]).rstrip(".")
        pos = POSITIONS.get(sp.get("position") or "", "MED")
        row = {"team_id": tid, "api_id": pid_api, "number": sp.get("number"), "first_name": first, "last_name": last,
               "position": pos, "active": 1}
        birth = (det.get("birth") or {}).get("date")
        if birth:
            row["birth_date"] = birth
        if det.get("nationality"):
            row["nationality"] = det["nationality"]
        if _cm(det.get("height")):
            row["height_cm"] = _cm(det.get("height"))
        if _cm(det.get("weight")):
            row["weight_kg"] = _cm(det.get("weight"))
        old = current.get(pid_api) or by_name.get((sp.get("number"), last.lower()))
        if old:
            row["id"] = old["id"]
            if not old.get("short_name"):
                row["short_name"] = (sp.get("name") or last).split()[-1] if sp.get("name") else last
            if not old.get("role"):
                row["role"] = ROLES[pos]
            report["updated"] += 1
        else:
            row["short_name"] = last or sp.get("name", "")
            row["role"] = ROLES[pos]
            report["added"] += 1
        pid = db.save_player(row)
        ph = download(sp.get("photo"))
        if ph:
            db.save_player({"id": pid, "photo_path": db.store_image(ph, "fotos", f"{tid}-{pid_api}")})
    for api_id, p in current.items():
        if api_id not in seen and p.get("active"):
            db.save_player({"id": p["id"], "active": 0})       # saiu do plantel: fica guardado, mas fora
            report["left"] += 1
    report["requests"] = api.used
    say("Concluído.")
    return report
