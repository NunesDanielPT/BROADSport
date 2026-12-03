"""Modelo de um template: Template (o grafismo) e Layer (cada camada).

Um template é uma pasta em %APPDATA%\\BROADSport\\grafismos\\<nome>\\ com:
    template.json      camadas, posições, estilos, animações
    camadas/…          imagens usadas pelas camadas
    original.psd / original.gtzip   ficheiro de onde foi importado (se houver)
    thumbnail.png      miniatura (se houver)

As camadas estão por ordem: a primeira fica por baixo.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from broadsport.core.paths import data_dir

from .fields import fields_in

DEFAULT_IN = {"effect": "fade", "delay": 0.0, "duration": 0.35, "ease": "out_cubic"}
DEFAULT_OUT = {"effect": "fade", "delay": 0.0, "duration": 0.25, "ease": "out_cubic"}


def templates_dir() -> Path:
    p = data_dir() / "grafismos"
    p.mkdir(parents=True, exist_ok=True)
    return p


def safe_name(name: str) -> str:
    return re.sub(r"[^\w\- ]+", "_", name).strip() or "grafismo"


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
    rotation: float = 0.0            # graus, sentido dos ponteiros do relógio
    # texto
    text: str = ""                   # pode ter {campos}
    fallback: str | None = None      # texto mostrado quando nenhum {campo} tem valor
    font: str = ""                   # vazio = letra do tema
    size: float = 40
    weight: int = 700
    italic: bool = False
    color: str = "#FFFFFF"
    align: str = "left"              # left | center | right
    valign: str = "center"           # top | center | bottom
    uppercase: bool = False
    fit: bool = True                 # encolher a letra para caber
    # imagem
    src: str = ""                    # caminho relativo à pasta do template, ou {campo}
    keep_aspect: bool = True
    # retângulo / elipse
    shape: str = "rect"              # rect | ellipse
    fill: str = "#CC0B1F3A"
    gradient: list = field(default_factory=list)    # [[posição 0-1, "#AARRGGBB"], ...]
    grad_start: list = field(default_factory=lambda: [0.5, 0.0])
    grad_end: list = field(default_factory=lambda: [0.5, 1.0])
    radius: float = 0
    stroke: str = ""                 # cor do contorno ("" = sem contorno)
    stroke_width: float = 0
    # animação
    anim_in: dict = field(default_factory=lambda: dict(DEFAULT_IN))
    anim_out: dict = field(default_factory=lambda: dict(DEFAULT_OUT))
    auto_out: dict | None = None     # sai sozinho enquanto o grafismo está no ar (delay = segundos após o TAKE)
    # keyframes da linha de tempo (segundos após o TAKE): {"x": [[t, valor, curva], ...], "opacity": [...]}
    # propriedades: x, y, opacity, scale, rotation, reveal (0..1, revela da esquerda)
    keys: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = {k: copy.deepcopy(getattr(self, k)) for k in self.__dataclass_fields__}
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
    source: str = ""                 # "psd", "gtzip" ou "" (feito no editor)
    # zona de LOOP da linha de tempo (enquanto está no ar repete de loop_start a loop_end); 0/0 = sem loop
    loop_start: float = 0.0
    loop_end: float = 0.0

    def has_loop(self) -> bool:
        return self.loop_end > self.loop_start + 0.05

    def keys_end(self) -> float:
        return max([k[0] for ly in self.layers for track in ly.keys.values() for k in track] or [0])

    def fields(self) -> list[str]:
        found: list[str] = []
        for ly in self.layers:
            for value in (ly.text, ly.src):
                for f in fields_in(value):
                    if f not in found:
                        found.append(f)
        return found

    def in_duration(self) -> float:
        """Fim da ENTRADA: animações de entrada e keyframes (com loop: o início do loop)."""
        ends = [ly.anim_in.get("delay", 0) + ly.anim_in.get("duration", 0) for ly in self.layers] or [0]
        if self.has_loop():
            return max(max(ends), self.loop_start)
        return max(max(ends), self.keys_end())

    def out_duration(self) -> float:
        return max([ly.anim_out.get("delay", 0) + ly.anim_out.get("duration", 0) for ly in self.layers] or [0])

    def to_dict(self) -> dict:
        return {"name": self.name, "width": self.width, "height": self.height, "sport": self.sport,
                "auto_clear_s": self.auto_clear_s, "group": self.group, "source": self.source,
                "loop_start": self.loop_start, "loop_end": self.loop_end,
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
                        auto_clear_s=d.get("auto_clear_s", 0.0), group=d.get("group", ""),
                        source=d.get("source", ""), loop_start=d.get("loop_start", 0.0),
                        loop_end=d.get("loop_end", 0.0))

    def resolve(self, src: str) -> str:
        """Caminho absoluto de uma imagem (as imagens do template são relativas à pasta dele)."""
        if not src:
            return ""
        p = Path(src)
        if not p.is_absolute() and self.folder:
            p = self.folder / p
        return str(p)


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


def duplicate(tpl: Template, new_name: str) -> Template:
    folder = templates_dir() / safe_name(new_name)
    if tpl.folder and tpl.folder.exists():
        shutil.copytree(tpl.folder, folder, dirs_exist_ok=True)
    t2 = copy.deepcopy(tpl)
    t2.name, t2.folder = new_name, folder
    t2.save(folder)
    return t2


def new_import_folder(name: str) -> Path:
    """Pasta limpa para um template importado (apaga uma importação anterior com o mesmo nome)."""
    folder = templates_dir() / safe_name(name)
    if folder.exists():
        shutil.rmtree(folder)
    (folder / "camadas").mkdir(parents=True)
    return folder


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
