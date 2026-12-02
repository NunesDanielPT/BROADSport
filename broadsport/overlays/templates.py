"""Grafismos personalizados por template (no estilo do GT Title do vMix).

Um template é uma pasta com um `template.json` e as imagens que usa:

    %APPDATA%\\BROADSport\\grafismos\\<nome>\\template.json
                                           \\fundo.png ...

O template tem camadas (por ordem: a primeira fica por baixo). Cada camada é
"image", "text" ou "rect", com posição, tamanho, opacidade e animação de
entrada ("in") e de saída ("out"), cada uma com efeito, atraso e duração.

Lettering ligado aos dados: em qualquer texto (ou no "src" de uma imagem) use
{campo}, ex.: "{player_a.last_name}" ou "{score.sets_a}". Os campos vêm do
desporto aberto; os que não existirem aparecem no ecrã como "campos manuais"
para o operador escrever.

Pode criar-se um template importando um PSD (cada layer do Photoshop vira uma
camada; ver docs/GRAFISMOS-PSD.md) ou escrevendo o JSON à mão.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter

from broadsport.core.paths import data_dir

from .base import Overlay
from .draw import _load_image, fit_font, panel, text

EFFECTS = ["none", "fade", "slide_left", "slide_right", "slide_up", "slide_down", "wipe_left", "wipe_right",
           "wipe_up", "wipe_down", "scale", "pop"]
EASINGS = ["linear", "out_cubic", "in_out_cubic", "out_back"]
FIELD_RE = re.compile(r"\{([a-zA-Z0-9_.]+)\}")


def templates_dir() -> Path:
    p = data_dir() / "grafismos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def ease(name: str, t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    if name == "linear":
        return t
    if name == "in_out_cubic":
        return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2
    if name == "out_back":
        c1, c3 = 1.70158, 2.70158
        return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
    return 1 - (1 - t) ** 3


def fill_fields(value: str, ctx: dict[str, Any]) -> str:
    return FIELD_RE.sub(lambda m: str(ctx.get(m.group(1), "")), value or "")


def flatten(d: dict, prefix: str = "") -> dict[str, Any]:
    """{'player_a': {'last_name': 'Silva'}} -> {'player_a.last_name': 'Silva'}"""
    out: dict[str, Any] = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        elif v is not None:
            out[key] = v
    return out


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------

DEFAULT_IN = {"effect": "fade", "delay": 0.0, "duration": 0.35, "ease": "out_cubic"}
DEFAULT_OUT = {"effect": "fade", "delay": 0.0, "duration": 0.25, "ease": "out_cubic"}


@dataclass
class Layer:
    id: str
    type: str = "text"               # text | image | rect
    x: float = 0
    y: float = 0
    w: float = 400
    h: float = 80
    opacity: float = 1.0
    visible: bool = True
    # texto
    text: str = ""
    font: str = ""                   # vazio = letra do tema
    size: float = 40
    weight: int = 700
    color: str = "#FFFFFF"
    align: str = "left"              # left | center | right
    uppercase: bool = False
    fit: bool = True                 # encolher a letra para caber
    # imagem / retângulo
    src: str = ""
    fill: str = "#CC0B1F3A"
    radius: float = 0
    keep_aspect: bool = True
    # animação
    anim_in: dict = field(default_factory=lambda: dict(DEFAULT_IN))
    anim_out: dict = field(default_factory=lambda: dict(DEFAULT_OUT))

    def to_dict(self) -> dict:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__}
        d["in"], d["out"] = d.pop("anim_in"), d.pop("anim_out")
        return d

    @staticmethod
    def from_dict(d: dict) -> "Layer":
        d = dict(d)
        d["anim_in"] = {**DEFAULT_IN, **d.pop("in", {})}
        d["anim_out"] = {**DEFAULT_OUT, **d.pop("out", {})}
        allowed = Layer.__dataclass_fields__.keys()
        return Layer(**{k: v for k, v in d.items() if k in allowed})


@dataclass
class Template:
    name: str
    width: int = 1920
    height: int = 1080
    sport: str = "any"
    layers: list[Layer] = field(default_factory=list)
    folder: Path | None = None
    auto_clear_s: float = 0.0
    group: str = ""

    def fields(self) -> list[str]:
        found: list[str] = []
        for ly in self.layers:
            for value in (ly.text, ly.src):
                for f in FIELD_RE.findall(value or ""):
                    if f not in found:
                        found.append(f)
        return found

    def in_duration(self) -> float:
        return max([ly.anim_in.get("delay", 0) + ly.anim_in.get("duration", 0) for ly in self.layers] or [0])

    def out_duration(self) -> float:
        return max([ly.anim_out.get("delay", 0) + ly.anim_out.get("duration", 0) for ly in self.layers] or [0])

    def to_dict(self) -> dict:
        return {"name": self.name, "width": self.width, "height": self.height, "sport": self.sport,
                "auto_clear_s": self.auto_clear_s, "group": self.group,
                "layers": [ly.to_dict() for ly in self.layers]}

    def save(self, folder: Path | None = None) -> Path:
        folder = folder or self.folder or templates_dir() / safe_name(self.name)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "template.json").write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False),
                                              encoding="utf-8")
        self.folder = folder
        return folder

    @staticmethod
    def load(folder: Path) -> "Template":
        d = json.loads((Path(folder) / "template.json").read_text(encoding="utf-8"))
        return Template(name=d.get("name", Path(folder).name), width=d.get("width", 1920),
                        height=d.get("height", 1080), sport=d.get("sport", "any"),
                        layers=[Layer.from_dict(x) for x in d.get("layers", [])], folder=Path(folder),
                        auto_clear_s=d.get("auto_clear_s", 0.0), group=d.get("group", ""))

    def resolve(self, src: str) -> str:
        if not src:
            return ""
        p = Path(src)
        if not p.is_absolute() and self.folder:
            p = self.folder / p
        return str(p)


def safe_name(name: str) -> str:
    return re.sub(r"[^\w\- ]+", "_", name).strip() or "grafismo"


def list_templates(sport: str | None = None) -> list[Template]:
    out = []
    for f in sorted(templates_dir().glob("*/template.json")):
        try:
            t = Template.load(f.parent)
        except Exception:
            continue
        if sport is None or t.sport in ("any", sport):
            out.append(t)
    return out


def delete_template(t: Template) -> None:
    if t.folder and t.folder.exists() and templates_dir() in t.folder.parents:
        shutil.rmtree(t.folder)


# ---------------------------------------------------------------------------
# Animação de uma camada
# ---------------------------------------------------------------------------

def layer_state(ly: Layer, t_in: float | None, t_out: float | None) -> float:
    """Progresso 0..1 da camada. t_in = segundos desde o TAKE; t_out = desde o CLEAR (ou None)."""
    if t_out is not None:
        a = ly.anim_out
        if a.get("effect", "fade") == "none" or a.get("duration", 0) <= 0:
            return 0.0 if t_out >= a.get("delay", 0) else 1.0
        k = (t_out - a.get("delay", 0)) / a["duration"]
        return 1.0 - ease(a.get("ease", "out_cubic"), k)
    if t_in is None:
        return 0.0
    a = ly.anim_in
    if a.get("effect", "fade") == "none" or a.get("duration", 0) <= 0:
        return 1.0 if t_in >= a.get("delay", 0) else 0.0
    return ease(a.get("ease", "out_cubic"), (t_in - a.get("delay", 0)) / a["duration"])


def apply_effect(p: QPainter, effect: str, prog: float, rect: QRectF, s: float) -> None:
    """Prepara o painter para desenhar a camada a meio da animação."""
    dist = 120 * s
    if effect == "fade":
        p.setOpacity(p.opacity() * prog)
    elif effect.startswith("slide_"):
        p.setOpacity(p.opacity() * min(1.0, prog * 1.6))
        off = (1 - prog) * dist
        dx, dy = {"slide_left": (-off, 0), "slide_right": (off, 0), "slide_up": (0, -off),
                  "slide_down": (0, off)}[effect]
        p.translate(dx, dy)
    elif effect.startswith("wipe_"):
        r = QRectF(rect)
        if effect == "wipe_left":      # revela da esquerda para a direita
            r.setWidth(rect.width() * prog)
        elif effect == "wipe_right":
            r.setLeft(rect.right() - rect.width() * prog)
        elif effect == "wipe_up":
            r.setTop(rect.bottom() - rect.height() * prog)
        else:
            r.setHeight(rect.height() * prog)
        p.setClipRect(r, Qt.ClipOperation.IntersectClip)
    elif effect in ("scale", "pop"):
        k = prog if effect == "scale" else ease("out_back", prog)
        c = rect.center()
        p.translate(c)
        p.scale(max(k, 0.001), max(k, 0.001))
        p.translate(-c)
        p.setOpacity(p.opacity() * min(1.0, prog * 2))


# ---------------------------------------------------------------------------
# Overlay que desenha um template
# ---------------------------------------------------------------------------

class TemplateOverlay(Overlay):
    """Overlay com linha de tempo própria: cada camada anima-se sozinha."""

    slide_px = 0
    layer = 35

    def __init__(self, template: Template):
        super().__init__()
        self.template = template
        self.id = f"tpl:{template.name}"
        self.name = template.name
        self.group = template.group or None
        self.auto_clear_s = template.auto_clear_s
        self.manual: dict[str, str] = {}
        self._take_t: float | None = None
        self._clear_t: float | None = None

    def set_manual(self, key: str, value: str) -> None:
        self.manual[key] = value
        self._data_version += 1

    def set_template(self, template: Template) -> None:
        self.template = template
        self._data_version += 1

    # linha de tempo --------------------------------------------------------
    def set_on(self, on: bool, now: float, duration: float) -> None:
        super().set_on(on, now, duration)
        if on:
            self._take_t, self._clear_t = now, None
        elif self._take_t is not None:
            self._clear_t = now

    def progress(self, now, duration) -> float:
        return 1.0 if self.visible(now, duration) else 0.0

    def visible(self, now, duration) -> bool:
        if self.anim.target_on:
            return True
        return self._clear_t is not None and now - self._clear_t < self.template.out_duration() + 0.05

    def animating(self, now, duration) -> bool:
        if self.anim.target_on and self._take_t is not None:
            return now - self._take_t < self.template.in_duration() + 0.05
        return self.visible(now, duration)

    def anim_key(self, now, duration):
        if not self.animating(now, duration):
            return ("on" if self.anim.target_on else "off")
        return round(now, 3)

    def context(self) -> dict[str, Any]:
        ctx = dict(self.data)
        ctx.update({k: v for k, v in self.manual.items() if v != ""})
        return ctx

    # desenho -----------------------------------------------------------------
    def draw(self, p, w, h, theme, s):
        now = time.monotonic()
        t_in = now - self._take_t if self._take_t is not None else None
        t_out = now - self._clear_t if self._clear_t is not None else None
        self.draw_at(p, w, h, theme, t_in, t_out)

    def draw_preview(self, p, w, h, theme, s):
        self.draw_at(p, w, h, theme, 999.0, None)

    def draw_at(self, p: QPainter, w: int, h: int, theme, t_in: float | None, t_out: float | None) -> None:
        tpl = self.template
        sx, sy = w / tpl.width, h / tpl.height
        s = min(sx, sy)
        ctx = self.context()
        for ly in tpl.layers:
            if not ly.visible:
                continue
            prog = layer_state(ly, t_in, t_out)
            if prog <= 0.001:
                continue
            rect = QRectF(ly.x * sx, ly.y * sy, ly.w * sx, ly.h * sy)
            effect = (ly.anim_out if t_out is not None else ly.anim_in).get("effect", "fade")
            p.save()
            p.setOpacity(p.opacity() * ly.opacity)
            if prog < 0.999:
                apply_effect(p, effect, max(0.0, prog), rect, s)
            try:
                draw_layer(p, ly, rect, ctx, theme, s, tpl)
            finally:
                p.restore()


def draw_layer(p: QPainter, ly: Layer, rect: QRectF, ctx: dict, theme, s: float, tpl: Template) -> None:
    if ly.type == "rect":
        panel(p, rect, QColor(ly.fill), ly.radius * s)
    elif ly.type == "image":
        src = tpl.resolve(fill_fields(ly.src, ctx))
        img = _load_image(src) if src else None
        if img is None:
            return
        target = rect
        if ly.keep_aspect and img.width() and img.height():
            k = min(rect.width() / img.width(), rect.height() / img.height())
            tw, th = img.width() * k, img.height() * k
            target = QRectF(rect.center().x() - tw / 2, rect.center().y() - th / 2, tw, th)
        p.drawImage(target, img)
    else:
        value = fill_fields(ly.text, ctx)
        if ly.uppercase:
            value = value.upper()
        weight = QFont.Weight(int(ly.weight))
        px = ly.size * s
        if ly.font:
            f = QFont(ly.font)
            f.setPixelSize(max(1, int(px)))
            f.setWeight(weight)
        else:
            f = fit_font(theme, value, rect.width(), px, weight) if ly.fit else theme.font(px, weight)
        if ly.font and ly.fit:
            from .draw import text_width
            while px > 8 and text_width(value, f) > rect.width():
                px -= 1
                f.setPixelSize(int(px))
        align = {"center": Qt.AlignmentFlag.AlignCenter,
                 "right": Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter}.get(
            ly.align, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        text(p, rect, value, f, QColor(ly.color), align, elide=not ly.fit)


# ---------------------------------------------------------------------------
# Importar PSD
# ---------------------------------------------------------------------------

HINT_RE = re.compile(r"@(in|out)=([a-z_]+)(?::([\d.]+))?(?::([\d.]+))?")


def _parse_hints(name: str) -> tuple[str, dict, dict]:
    """'Nome A @in=slide_left:0.2:0.5 @out=fade' -> ('Nome A', {...}, {...})  (efeito:atraso:duração)"""
    a_in, a_out = {}, {}
    for kind, eff, delay, dur in HINT_RE.findall(name):
        target = a_in if kind == "in" else a_out
        if eff in EFFECTS:
            target["effect"] = eff
        if delay:
            target["delay"] = float(delay)
        if dur:
            target["duration"] = float(dur)
    return HINT_RE.sub("", name).strip(), a_in, a_out


def _text_style(layer) -> dict:
    style = {}
    try:
        run = layer.engine_dict["StyleRun"]["RunArray"][0]["StyleSheet"]["StyleSheetData"]
        size = float(run.get("FontSize", 40))
        try:
            scale = float(layer.transform[3])   # escala vertical aplicada ao texto
            size *= scale if scale > 0 else 1
        except Exception:
            pass
        style["size"] = size
        fill = run.get("FillColor", {}).get("Values")
        if fill and len(fill) == 4:
            a, r, g, b = (int(round(float(v) * 255)) for v in fill)
            style["color"] = f"#{a:02X}{r:02X}{g:02X}{b:02X}" if a < 255 else f"#{r:02X}{g:02X}{b:02X}"
        fonts = layer.resource_dict["FontSet"]
        idx = int(run.get("Font", 0))
        name = str(fonts[idx]["Name"]).strip("'\"")
        if name and not name.startswith("Adobe"):
            style["font"] = name.split("-")[0]
            if "Bold" in name:
                style["weight"] = 700
        just = layer.engine_dict["ParagraphRun"]["RunArray"][0]["ParagraphSheet"]["Properties"].get("Justification", 0)
        style["align"] = {0: "left", 1: "right", 2: "center"}.get(int(just), "left")
    except Exception:
        pass
    return style


def import_psd(psd_path: str | Path, name: str | None = None, sport: str = "any", stagger: float = 0.06) -> Template:
    """Converte um PSD num template: cada layer visível vira uma camada.

    Convenções nos nomes das layers do Photoshop:
      - texto cujo nome é "{campo}" (ex.: "{player_a.last_name}") fica ligado a esse campo;
      - imagem cujo nome é "{campo}" (ex.: "{player_a.photo_path}") troca a imagem pela do campo;
      - "@in=efeito:atraso:duração" e "@out=..." no nome definem a animação.
    """
    from psd_tools import PSDImage

    psd = PSDImage.open(str(psd_path))
    name = name or Path(psd_path).stem
    folder = templates_dir() / safe_name(name)
    if folder.exists():
        shutil.rmtree(folder)
    (folder / "camadas").mkdir(parents=True)
    tpl = Template(name=name, width=psd.width, height=psd.height, sport=sport, folder=folder)
    used: set[str] = set()
    order = 0
    for layer in psd.descendants():
        if layer.is_group() or not layer.is_visible():
            continue
        left, top, right, bottom = layer.bbox
        if right <= left or bottom <= top:
            continue
        label, a_in, a_out = _parse_hints(layer.name or f"camada{order}")
        lid = re.sub(r"[^\w]+", "_", label).strip("_").lower() or f"camada{order}"
        base, n = lid, 2
        while lid in used:
            lid, n = f"{base}_{n}", n + 1
        used.add(lid)
        bound = FIELD_RE.fullmatch(label.strip())
        ly = Layer(id=lid, x=left, y=top, w=right - left, h=bottom - top,
                   opacity=round(layer.opacity / 255, 3))
        ly.anim_in = {**DEFAULT_IN, "delay": round(order * stagger, 3), **a_in}
        ly.anim_out = {**DEFAULT_OUT, **a_out}
        if layer.kind == "type":
            ly.type = "text"
            ly.text = label.strip() if bound else (layer.text or "").replace("\r", " ").strip()
            ly.fit = True
            for k, v in _text_style(layer).items():
                setattr(ly, k, v)
            # a caixa do texto no PSD é justa ao texto; dar margem para nomes maiores
            if ly.align == "left":
                ly.w = max(ly.w * 1.6, ly.w + 200)
            pad = ly.h * 0.25
            ly.y -= pad
            ly.h += 2 * pad
        else:
            img = layer.composite()
            if img is None:
                continue
            rel = f"camadas/{lid}.png"
            img.save(folder / rel)
            ly.type = "image"
            ly.keep_aspect = False
            ly.src = label.strip() if bound else rel
            if bound:  # guardar a imagem do PSD como recurso quando o campo estiver vazio
                ly.keep_aspect = True
        tpl.layers.append(ly)
        order += 1
    tpl.save(folder)
    shutil.copyfile(psd_path, folder / "original.psd")
    return tpl


def duplicate(tpl: Template, new_name: str) -> Template:
    folder = templates_dir() / safe_name(new_name)
    if tpl.folder and tpl.folder.exists():
        shutil.copytree(tpl.folder, folder, dirs_exist_ok=True)
    t2 = copy.deepcopy(tpl)
    t2.name, t2.folder = new_name, folder
    t2.save(folder)
    return t2


def sample_template() -> Template:
    """Template de exemplo criado na primeira utilização (para ver como se faz)."""
    t = Template(name="Exemplo - Apresentação", sport="any")
    t.layers = [
        Layer(id="fundo", type="rect", x=140, y=800, w=900, h=150, fill="#E60B1F3A", radius=10,
              anim_in={"effect": "wipe_left", "delay": 0, "duration": 0.45, "ease": "out_cubic"},
              anim_out={"effect": "wipe_right", "delay": 0.15, "duration": 0.35, "ease": "out_cubic"}),
        Layer(id="barra", type="rect", x=140, y=800, w=12, h=150, fill="#D4FF3A",
              anim_in={"effect": "slide_up", "delay": 0.1, "duration": 0.3, "ease": "out_back"}),
        Layer(id="titulo", type="text", text="{titulo}", x=180, y=812, w=820, h=70, size=54, weight=700,
              uppercase=True, anim_in={"effect": "slide_left", "delay": 0.2, "duration": 0.4, "ease": "out_cubic"},
              anim_out={"effect": "fade", "delay": 0, "duration": 0.2, "ease": "out_cubic"}),
        Layer(id="subtitulo", type="text", text="{subtitulo}", x=182, y=880, w=820, h=50, size=30, weight=400,
              color="#A9B8CC", anim_in={"effect": "fade", "delay": 0.35, "duration": 0.4, "ease": "out_cubic"},
              anim_out={"effect": "fade", "delay": 0, "duration": 0.2, "ease": "out_cubic"}),
    ]
    return t


def ensure_examples() -> None:
    if not any(templates_dir().glob("*/template.json")):
        sample_template().save()
