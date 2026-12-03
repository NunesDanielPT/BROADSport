"""Importar títulos do vMix GT Designer (.gtzip) como templates do BROADSport.

O .gtzip é um ZIP com:
    document.xml     a composição (camadas, textos, imagens, formas, animações), em UTF-16
    resources.xml    tabela "caminho da imagem" -> ficheiro dentro do ZIP
    thumbnail.png    miniatura
    {guid}           as imagens (sem extensão)

O que é importado
-----------------
- Camadas (Layer) com a sua posição e escala, incluindo camadas dentro de camadas.
- TextBlock: texto, letra, tamanho, peso, cor (cor sólida ou 1.ª cor do gradiente), alinhamento
  horizontal e vertical, MAIÚSCULAS, opacidade, rotação.
- Image: a imagem (extraída do ZIP), modo de encaixe (esticar / caber).
- Rectangle / Ellipse: cor, gradiente linear, contorno, cantos; preenchimento com imagem.
- Animações dos storyboards TransitionIn e TransitionOut:
    Fade, Fly, Bounce, Reveal, Expand, Zoom, ZoomFade, Rotate (com direção, atraso, duração e curva).
  Animações com Reverse dentro do TransitionIn viram "saída automática" da camada.
  Sem TransitionOut, a saída é a entrada ao contrário (como no vMix).
- Campos: cada texto/imagem com nome (ex.: NOME, PAÍS, ALTURA) fica editável; os nomes conhecidos
  ligam-se sozinhos aos dados do jogador (ver bindings.py). O texto original fica como valor por defeito.

O que (ainda) não é importado: storyboards DataChange/Page/Continuous, sequências de imagens
(fica a 1.ª imagem), máscaras, recortes (Crop), sombras/brilho, Ticker em movimento (fica texto fixo).
Os nomes do que foi ignorado ficam em `GtzipReport.skipped` e aparecem ao operador.

Formato documentado publicamente pelo projeto GT Plus (github.com/Coow/GT-Plus, GTZIP-Format.md).
"""

from __future__ import annotations

import math
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ..model import Layer, Template, new_import_folder
from .bindings import auto_binding

DEFAULT_NAME = re.compile(r"^(TextBlock|Image|Rectangle|Ellipse|Ticker|Layer)\d*$", re.I)

WEIGHTS = {"thin": 100, "extralight": 200, "light": 300, "book": 350, "semilight": 350, "regular": 400,
           "normal": 400, "medium": 500, "demibold": 600, "semibold": 600, "bold": 700, "extrabold": 800,
           "black": 900, "extrablack": 900}
EASE = {"Linear": "linear", "CubicEasingIn": "out_cubic", "CubicEasingOut": "in_cubic",
        "CubicEasingInOut": "in_out_cubic", "BounceIn": "out_bounce", "BounceOut": "out_bounce"}
ANCHOR = {"TopLeft": (0, 0), "TopCenter": (.5, 0), "TopRight": (1, 0), "MiddleLeft": (0, .5),
          "MiddleCenter": (.5, .5), "MiddleRight": (1, .5), "BottomLeft": (0, 1), "BottomCenter": (.5, 1),
          "BottomRight": (1, 1)}


@dataclass
class GtzipReport:
    template: Template
    fields: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Leitura do ZIP
# ---------------------------------------------------------------------------

def _decode_xml(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16")
    elif len(raw) > 1 and raw[1:2] == b"\x00":
        text = raw.decode("utf-16-le")
    else:
        text = raw.decode("utf-8-sig")
    return re.sub(r"^\s*<\?xml[^>]*\?>", "", text)   # o ElementTree não aceita a declaração de encoding


def _resources(z: zipfile.ZipFile) -> dict[str, str]:
    """caminho lógico (minúsculas, com '\\') -> nome da entrada no ZIP."""
    if "resources.xml" not in z.namelist():
        return {}
    root = ET.fromstring(_decode_xml(z.read("resources.xml")))
    out = {}
    for res in root.iter("resource"):
        src = res.find("source")
        if src is not None and src.get("guid"):
            out[res.get("filename", "").replace("/", "\\").lower()] = src.get("guid")
    return out


def _nums(value: str | None, n: int = 2) -> list[float]:
    parts = [float(x) for x in (value or "").split(",") if x.strip() != ""]
    return (parts + [0.0] * n)[:n]


def _bool(value: str | None, default: bool = True) -> bool:
    return default if value is None else value.strip().lower() == "true"


# ---------------------------------------------------------------------------
# Importação
# ---------------------------------------------------------------------------

class _Importer:
    def __init__(self, path: Path, name: str, sport: str):
        self.path, self.sport = path, sport
        self.z = zipfile.ZipFile(path)
        self.res = _resources(self.z)
        self.folder = new_import_folder(name)
        self.report = GtzipReport(Template(name=name, sport=sport, folder=self.folder, source="gtzip"))
        self.by_object: dict[str, list[Layer]] = {}      # nome GT -> camadas BROADSport
        self._ids: set[str] = set()
        self._saved_images: dict[str, str] = {}

    # -- utilitários -----------------------------------------------------------
    def _uid(self, name: str) -> str:
        import unicodedata

        ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
        base = re.sub(r"[^A-Za-z0-9]+", "_", ascii_name).strip("_").lower() or "camada"
        uid, n = base, 2
        while uid in self._ids:
            uid, n = f"{base}_{n}", n + 1
        self._ids.add(uid)
        return uid

    def _image(self, logical: str) -> str | None:
        """Extrai uma imagem do ZIP para camadas/ e devolve o caminho relativo."""
        key = (logical or "").replace("/", "\\").lower()
        if key in self._saved_images:
            return self._saved_images[key]
        entry = self.res.get(key)
        if not entry or entry not in self.z.namelist():
            return None
        fname = re.sub(r"[^\w.\- ]+", "_", logical.replace("\\", "/").split("/")[-1]) or f"{entry}.png"
        if "." not in fname:
            fname += ".png"
        rel = f"camadas/{fname}"
        n = 2
        while (self.folder / rel).exists():
            stem, dot, ext = fname.rpartition(".")
            rel = f"camadas/{stem}_{n}.{ext}"
            n += 1
        (self.folder / rel).write_bytes(self.z.read(entry))
        self._saved_images[key] = rel
        return rel

    @staticmethod
    def _child(el: ET.Element, prop: str) -> ET.Element | None:
        """<TextBlock.Fill><Brush/></TextBlock.Fill> -> o <Brush>"""
        holder = el.find(f"{el.tag}.{prop}")
        return holder[0] if holder is not None and len(holder) else None

    def _brush(self, brush: ET.Element | None) -> dict:
        if brush is None:
            return {}
        stops = [(float(s.get("Position", "0")), s.get("Color", "#FFFFFFFF"))
                 for s in brush.iter("GradientStop")]
        kind = brush.get("Type", "Solid")
        out = {"color": brush.get("Color", "#FFFFFFFF"), "type": kind}
        if kind in ("LinearGradient", "RadialGradient") and len(stops) >= 2:
            out["stops"] = sorted(stops)
            out["start"] = _nums(brush.get("StartPoint", "0.5,0"))
            out["end"] = _nums(brush.get("EndPoint", "0.5,1"))
        if kind == "Bitmap":
            bmp = brush.find(".//Bitmap")
            if bmp is not None:
                out["bitmap"] = self._image(bmp.get("Source", ""))
        return out

    # -- percorrer a composição --------------------------------------------------
    def run(self) -> GtzipReport:
        root = ET.fromstring(_decode_xml(self.z.read("document.xml")))
        tpl = self.report.template
        tpl.width = int(float(root.get("Width", "1920")))
        tpl.height = int(float(root.get("Height", "1080")))
        self._walk(root, (0.0, 0.0), (1.0, 1.0), 1.0, True, [])
        storyboards = [sb for sb in root if sb.tag == "Storyboard"]
        self._animations(storyboards)
        if "thumbnail.png" in self.z.namelist():
            (self.folder / "thumbnail.png").write_bytes(self.z.read("thumbnail.png"))
        tpl.save(self.folder)
        shutil.copyfile(self.path, self.folder / "original.gtzip")
        self.report.fields = tpl.fields()
        return self.report

    def _walk(self, comp: ET.Element, offset, scale, opacity: float, visible: bool, groups: list[str]):
        for el in comp:
            tag = el.tag
            if tag == "Storyboard" or "." in tag:
                continue
            name = el.get("Name", tag)
            w, h = _nums(el.get("Dimensions"))
            x, y = _nums(el.get("Location"))
            fx, fy = ANCHOR.get(el.get("Anchor", "TopLeft"), (0, 0))
            x, y = x - fx * w, y - fy * h
            ax, ay = offset[0] + x * scale[0], offset[1] + y * scale[1]
            aw, ah = w * scale[0], h * scale[1]
            op = opacity * float(el.get("Opacity", "1"))
            vis = visible and _bool(el.get("Visible"))
            if tag == "Layer":
                inner = el.find("Layer.Composition/Composition")
                if inner is None:
                    continue
                cw = float(inner.get("Width", w or 1)) or 1
                ch = float(inner.get("Height", h or 1)) or 1
                sub_scale = (aw / cw if w else scale[0], ah / ch if h else scale[1])
                self._walk(inner, (ax, ay), sub_scale, op, vis, groups + [name])
                continue
            layer = self._element(el, tag, name, ax, ay, aw, ah, min(scale))
            if layer is None:
                self.report.skipped.append(f"{tag} '{name}'")
                continue
            layer.opacity, layer.visible = op, vis
            rot = el.find(f"{tag}.Transform/Transform")
            if rot is not None:
                layer.rotation = math.degrees(_nums(rot.get("Rotate"), 3)[2])
            self.report.template.layers.append(layer)
            for key in [name, *groups]:
                self.by_object.setdefault(key, []).append(layer)

    def _element(self, el, tag, name, x, y, w, h, k) -> Layer | None:
        sport = self.sport
        exposed = not DEFAULT_NAME.match(name) and "Hidden" not in (el.get("DataFlags") or "")
        if tag in ("TextBlock", "Ticker"):
            src_el = el.find("Ticker.Template/TextBlock") if tag == "Ticker" else el
            original = (src_el.get("Text") if src_el is not None else el.get("Text")) or ""
            original = original.replace("\r\n", " ").replace("\n", " ")
            fill = self._brush(self._child(el, "Fill"))
            color = fill.get("stops", [(0, fill.get("color", "#FFFFFFFF"))])[0][1] if fill else "#FFFFFFFF"
            ly = Layer(id=self._uid(name), type="text", x=x, y=y, w=w, h=h,
                       font=el.get("FontFamily", ""), size=float(el.get("FontSize", "40")) * k,
                       weight=min(900, WEIGHTS.get((el.get("FontWeight") or "Regular").lower(), 400)),
                       italic=(el.get("FontStyle") or "").lower() == "italic",
                       color=color, align=(el.get("TextAlign") or "Left").lower(),
                       valign={"Top": "top", "Bottom": "bottom"}.get(el.get("VerticalAlign") or "Top", "center"),
                       uppercase="Uppercase" in (el.get("TextEffect") or ""))
            auto = (el.get("AutoSize") or "Fixed")
            if auto in ("Width", "WidthAndHeight"):   # cresce para a direita: não encolher
                ly.fit, ly.align = False, "left"
                ly.w = max(w, self.report.template.width - x)
            binding = auto_binding(name, sport) if exposed else None
            if binding and binding[0] == "text":
                ly.text, ly.fallback = binding[1], original
            elif exposed:
                ly.text, ly.fallback = "{" + name + "}", original
            else:
                ly.text = original
            return ly
        if tag == "Image":
            bmp = el.find("Image.Bitmap/Bitmap")
            rel = self._image(bmp.get("Source", "")) if bmp is not None else None
            ly = Layer(id=self._uid(name), type="image", x=x, y=y, w=w, h=h, src=rel or "",
                       keep_aspect=(el.get("SizeMode") or "Centered") != "Stretch")
            binding = auto_binding(name, sport) if exposed else None
            if binding and binding[0] == "image":
                ly.src, ly.fallback = binding[1], rel
            elif exposed:
                ly.src, ly.fallback = "{" + name + "}", rel
            return ly
        if tag in ("Rectangle", "Ellipse"):
            fill = self._brush(self._child(el, "Fill"))
            if fill.get("bitmap"):
                return Layer(id=self._uid(name), type="image", x=x, y=y, w=w, h=h, src=fill["bitmap"],
                             keep_aspect=False)
            stroke = self._brush(self._child(el, "Stroke"))
            ly = Layer(id=self._uid(name), type="rect", x=x, y=y, w=w, h=h,
                       shape="ellipse" if tag == "Ellipse" else "rect",
                       fill=fill.get("color", "#00000000") if fill else "#00000000",
                       stroke=stroke.get("color", "") if float(el.get("StrokeThickness", "0")) > 0 else "",
                       stroke_width=float(el.get("StrokeThickness", "0")) * k)
            if fill.get("stops"):
                ly.gradient = [[p, c] for p, c in fill["stops"]]
                ly.grad_start, ly.grad_end = fill["start"], fill["end"]
            return ly
        return None

    # -- animações -------------------------------------------------------------------
    @staticmethod
    def _effect(anim: ET.Element) -> str:
        kind = anim.tag
        default_dir = "Bottom" if kind == "Scroll" else "Left"
        d = anim.get("Direction", default_dir)
        sides = [s for s in ("left", "right", "top", "bottom") if s in d.lower()]
        if kind == "Fade":
            return "fade"
        if kind in ("Fly", "Bounce", "Scroll"):
            if kind == "Scroll":    # o Scroll indica para onde vai: entra pelo lado oposto
                opp = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}
                sides = [opp[s] for s in sides]
            return "fly_" + "_".join(sides) if sides else "none"
        if kind in ("Reveal", "Expand"):
            if d == "Center" or d == "None" and kind == "Expand":
                axis = anim.get("CenterAxis", "Both")
                return {"X": "wipe_center_x", "Y": "wipe_center_y"}.get(axis, "wipe_center")
            parts = []
            for s in sides or ["left"]:
                parts.append({"left": "wipe_left", "right": "wipe_right", "top": "wipe_down",
                              "bottom": "wipe_up"}[s])
            return "+".join(parts)
        if kind == "Zoom":
            return "scale"
        if kind == "ZoomFade":
            return "zoomfade"
        if kind in ("Rotate",):
            return "rotate"
        return ""

    def _collect(self, sb: ET.Element) -> dict[int, list[dict]]:
        """Animações do storyboard agrupadas por camada (id(Layer) -> [anim])."""
        out: dict[int, list[dict]] = {}
        anims = sb.find("Storyboard.Animations")
        for a in (list(anims) if anims is not None else []):
            if a.tag == "None":
                continue
            effect = self._effect(a)
            if not effect:
                self.report.skipped.append(f"animação {a.tag} em '{a.get('Object')}'")
                continue
            info = {"effect": effect, "delay": float(a.get("Delay", "0")), "duration": float(a.get("Duration", "1")),
                    "ease": EASE.get(a.get("Interpolation", "Linear"), "linear"),
                    "reverse": _bool(a.get("Reverse"), False)}
            if a.tag == "Bounce":
                info["ease"] = "out_back"
            for ly in self.by_object.get(a.get("Object", ""), []):
                out.setdefault(id(ly), []).append(info)
        return out

    @staticmethod
    def _merge(anims: list[dict]) -> dict:
        start = min(a["delay"] for a in anims)
        end = max(a["delay"] + a["duration"] for a in anims)
        effects = []
        for a in anims:
            for e in a["effect"].split("+"):
                if e not in effects and e != "none":
                    effects.append(e)
        return {"effect": "+".join(effects) or "none", "delay": round(start, 3),
                "duration": round(max(0.01, end - start), 3), "ease": anims[0]["ease"]}

    def _animations(self, storyboards: list[ET.Element]) -> None:
        layers = self.report.template.layers
        sb_in = next((s for s in storyboards if s.get("Type", "TransitionIn") == "TransitionIn"), None)
        sb_out = next((s for s in storyboards if s.get("Type") == "TransitionOut"), None)
        for s in storyboards:
            if s not in (sb_in, sb_out):
                self.report.skipped.append(f"storyboard {s.get('Type')}")
        if sb_in is None and sb_out is None:   # sem animações: fade simples
            for ly in layers:
                ly.anim_in = {"effect": "fade", "delay": 0.0, "duration": 0.3, "ease": "out_cubic"}
                ly.anim_out = {"effect": "fade", "delay": 0.0, "duration": 0.3, "ease": "out_cubic"}
            return
        ins = self._collect(sb_in) if sb_in is not None else {}
        for ly in layers:
            mine = ins.get(id(ly), [])
            fwd = [a for a in mine if not a["reverse"]]
            rev = [a for a in mine if a["reverse"]]
            ly.anim_in = self._merge(fwd) if fwd else {"effect": "none", "delay": 0.0, "duration": 0.0,
                                                       "ease": "linear"}
            ly.auto_out = self._merge(rev) if rev else None
        t_in = max([a["delay"] + a["duration"] for v in ins.values() for a in v] or [0.0])
        if sb_out is not None:
            outs = self._collect(sb_out)
            t_out = max([a["delay"] + a["duration"] for v in outs.values() for a in v] or [0.0])
            for ly in layers:
                mine = outs.get(id(ly), [])
                if mine:
                    # no TransitionOut cada animação corre ao contrário (desfaz-se), mas pela ordem
                    # e com os atrasos escritos: o que tem Delay 0 é o primeiro a sair
                    ly.anim_out = self._merge(mine)
                else:   # sem animação de saída: desaparece no fim da saída das outras
                    ly.anim_out = {"effect": "none", "delay": round(t_out, 3), "duration": 0.0, "ease": "linear"}
        else:      # como no vMix: a saída é a entrada ao contrário
            for ly in layers:
                a = ly.anim_in
                if a["effect"] == "none":
                    ly.anim_out = {"effect": "none", "delay": round(t_in, 3), "duration": 0.0, "ease": "linear"}
                else:
                    ly.anim_out = {**a, "delay": round(t_in - (a["delay"] + a["duration"]), 3)}


def import_gtzip(path: str | Path, name: str | None = None, sport: str = "any") -> GtzipReport:
    path = Path(path)
    with zipfile.ZipFile(path) as test:
        if "document.xml" not in test.namelist():
            raise ValueError("Este ficheiro não é um título do GT Designer (falta o document.xml).")
    imp = _Importer(path, name or path.stem, sport)
    try:
        return imp.run()
    finally:
        imp.z.close()
