"""Importar jogadores da ATP com um browser verdadeiro dentro do programa.

Porquê: o site da ATP recusa pedidos que não venham de um browser. Aqui é um
browser a sério (Chromium, o mesmo motor do Chrome) que abre as páginas da ATP
como o operador as abriria. Se o site mostrar alguma verificação, ela aparece
na janela e é o operador que a responde — o programa espera e continua sozinho.

O que traz (tudo do site oficial):
  nome, país, data de nascimento (idade), altura (cm), peso (kg), mão, esquerda,
  profissional desde, ranking atual, melhor ranking, títulos, treinador,
  FOTOGRAFIA e BANDEIRA do país.

Dois modos:
  - com ID (ex.: a0e2): vai direto aos dados desse jogador;
  - sem ID: abre a pesquisa da ATP; quando o operador abre a página de um
    jogador, o programa reconhece o link e importa-o.
"""

from __future__ import annotations

import base64
import json
import logging
import time
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout

from broadsport.core.paths import data_dir
from broadsport.ui.widgets import button, label

from ..data import atp

log = logging.getLogger(__name__)

TIMEOUT_S = 90

_JS_FETCH = """
(function(){
  window.__bs = {};
  function get(key, url){
    url = new URL(url, location.href).href;
    fetch(url, {credentials: 'include'}).then(function(r){
      if (!r.ok) { window.__bs[key] = 'ERR ' + r.status; return; }
      return r.blob().then(function(b){
        var fr = new FileReader();
        fr.onload = function(){ window.__bs[key] = fr.result; };
        fr.readAsDataURL(b);
      });
    }).catch(function(e){ window.__bs[key] = 'ERR ' + e; });
  }
  %s
  return true;
})();
"""


_JS_IMG_TO_DATA = """
(function(){
  var i = document.images && document.images[0];
  if (!i || !i.complete || !i.naturalWidth) return '';
  var c = document.createElement('canvas');
  c.width = i.naturalWidth; c.height = i.naturalHeight;
  c.getContext('2d').drawImage(i, 0, 0);
  try { return c.toDataURL('image/png'); } catch (e) { return ''; }
})();
"""


def _profile():
    """Perfil persistente: cookies/verificações ficam guardados entre utilizações."""
    from PySide6.QtWebEngineCore import QWebEngineProfile

    global _PROFILE
    try:
        return _PROFILE
    except NameError:
        pass
    folder = data_dir() / "browser"
    folder.mkdir(parents=True, exist_ok=True)
    prof = QWebEngineProfile("broadsport-atp")
    prof.setPersistentStoragePath(str(folder))
    prof.setCachePath(str(folder / "cache"))
    _PROFILE = prof
    return prof


def save_data_url(data_url: str, folder: Path, stem: str) -> str | None:
    if not data_url or not data_url.startswith("data:"):
        return None
    head, _, payload = data_url.partition(",")
    mime = head[5:].split(";")[0]
    raw = base64.b64decode(payload)
    if not raw or raw[:1] == b"<" and "svg" not in mime:
        return None
    ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/svg+xml": ".svg",
           "image/gif": ".gif"}.get(mime)
    if ext is None:
        ext = ".png" if raw[:4] == b"\x89PNG" else ".jpg"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{stem}{ext}"
    path.write_bytes(raw)
    return str(path)


def flags_dir() -> Path:
    p = data_dir() / "bandeiras"
    p.mkdir(parents=True, exist_ok=True)
    return p


class AtpBrowserDialog(QDialog):
    """Abre a ATP num browser interno e devolve em self.data a ficha do jogador (com foto e bandeira)."""

    def __init__(self, parent=None, atp_id: str | None = None, query: str = ""):
        super().__init__(parent)
        from PySide6.QtWebEngineCore import QWebEnginePage
        from PySide6.QtWebEngineWidgets import QWebEngineView

        self.setWindowTitle("ATP — importar jogador")
        self.resize(1100, 760)
        self.data: dict | None = None
        self.atp_id = atp_id
        self.stage = "idle"            # search | json | assets | done
        self._t0 = time.monotonic()

        lay = QVBoxLayout(self)
        self.msg = label("", "Status")
        self.msg.setWordWrap(True)
        lay.addWidget(self.msg)
        self.view = QWebEngineView(self)
        self.page = QWebEnginePage(_profile(), self.view)
        self.view.setPage(self.page)
        lay.addWidget(self.view, 1)
        row = QHBoxLayout()
        row.addWidget(label("Se aparecer uma verificação do site, complete-a: o programa continua sozinho.",
                            "Muted", wrap=True), 1)
        row.addWidget(button("Cancelar", self.reject))
        lay.addLayout(row)

        self.page.loadFinished.connect(self._loaded)
        self.page.urlChanged.connect(self._url_changed)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self._poll)
        self.poll.start(1200)

        if atp_id:
            self._go_json(atp_id)
        else:
            self.stage = "search"
            self.msg.setText("Procure o jogador e abra a página dele — a importação começa sozinha.")
            self.page.load(QUrl(atp.browser_search_url(query) if query else "https://www.atptour.com/en/players"))

    # -- passos ------------------------------------------------------------------
    def _url_changed(self, url: QUrl):
        if self.stage != "search":
            return
        pid = atp.id_from_url(url.toString())
        if pid:
            self._go_json(pid)

    def _go_json(self, pid: str):
        self.atp_id = pid
        self.stage = "json"
        self._t0 = time.monotonic()
        self.msg.setText(f"A ler os dados do jogador {pid} no site da ATP…")
        self.page.load(QUrl(atp.profile_url(pid)))

    def _loaded(self, ok: bool):
        if self.stage == "json":
            self._read_json()

    def _poll(self):
        if self.stage == "json":
            if time.monotonic() - self._t0 > TIMEOUT_S:
                self.msg.setText("⚠ A ATP não entregou os dados. Verifique a internet ou tente outra vez.")
                return
            self._read_json()
        elif self.stage == "assets":
            self.page.runJavaScript("JSON.stringify(window.__bs || {})", 0, self._assets_state)
        elif self.stage == "photo_page":
            self.page.runJavaScript(_JS_IMG_TO_DATA, 0, self._photo_page_state)

    def _read_json(self):
        self.page.runJavaScript("document.body ? document.body.innerText : ''", 0, self._got_text)

    def _got_text(self, text):
        if self.stage != "json" or not text:
            return
        try:
            data = atp.parse_profile_text(str(text), self.atp_id or "")
        except Exception:
            return  # ainda é a página de verificação, ou não carregou: tenta no próximo ciclo
        self.data = data
        self.stage = "assets"
        self._t_assets = time.monotonic()
        try:
            raw = json.loads(str(text)[str(text).find("{"):str(text).rfind("}") + 1])
        except ValueError:
            raw = {}
        self._flag_rel = raw.get("ScRelativeUrlPlayerCountryFlag") or ""
        name = f"{data.get('first_name', '')} {data.get('last_name', '')}".strip()
        self.msg.setText(f"✔ {name}: dados lidos. A trazer a fotografia e a bandeira…")
        calls = [f"get('photo', {json.dumps(atp.headshot_url(self.atp_id))});"]
        if self._flag_rel:
            calls.append(f"get('flag', {json.dumps(self._flag_rel)});")
        self.page.runJavaScript(_JS_FETCH % "\n".join(calls), 0)

    def _assets_state(self, state):
        try:
            st = json.loads(state or "{}")
        except ValueError:
            st = {}
        want = {"photo"} | ({"flag"} if self._flag_rel else set())
        timed_out = time.monotonic() - self._t_assets > 20
        if not want.issubset(st) and not timed_out:
            return
        self._missing = []
        code = (self.data.get("country_code") or "").lower()
        if self._flag_rel and code:
            if not save_data_url(st.get("flag", ""), flags_dir(), code):
                self._missing.append("bandeira")
        photo = save_data_url(st.get("photo", ""), data_dir() / "fotos" / "tennis", self.atp_id)
        if photo:
            self.data["photo_path"] = photo
            self._finish()
            return
        # plano B: abrir a foto como página e copiá-la (mesma origem, por isso é permitido)
        self.stage = "photo_page"
        self._t_assets = time.monotonic()
        self.msg.setText("A abrir a fotografia…")
        self.page.load(QUrl(atp.headshot_url(self.atp_id)))

    def _photo_page_state(self, data_url):
        photo = save_data_url(data_url or "", data_dir() / "fotos" / "tennis", self.atp_id)
        if photo:
            self.data["photo_path"] = photo
        elif time.monotonic() - self._t_assets < 15:
            return
        else:
            self._missing.append("fotografia")
        self._finish()

    def _finish(self):
        if self.stage == "done":
            return
        self.data["_missing"] = self._missing
        self.stage = "done"
        self.poll.stop()
        self.accept()

    def reject(self):
        self.poll.stop()
        super().reject()


def import_with_browser(parent, atp_id: str | None = None, query: str = "") -> dict | None:
    """Abre o browser da ATP e devolve a ficha (ou None se cancelado)."""
    dlg = AtpBrowserDialog(parent, atp_id, query)
    dlg.setWindowModality(Qt.WindowModality.ApplicationModal)
    return dlg.data if dlg.exec() else None


def webengine_available() -> bool:
    try:
        import PySide6.QtWebEngineWidgets  # noqa: F401
        return True
    except Exception:
        return False
