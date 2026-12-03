"""Importar um PSD do Photoshop como template: cada layer visível vira uma camada.

Convenções nos nomes das layers do Photoshop:
  - texto chamado "{campo}" (ex.: "{player.last_name}") fica ligado a esse campo;
  - imagem chamada "{campo}" (ex.: "{player.photo_path}") troca a imagem pela do campo;
  - nomes conhecidos (NOME, PAÍS, IDADE, ALTURA, PESO, RANKING, TREINADOR, FOTO, …)
    ligam-se sozinhos aos dados do jogador (ver bindings.py);
  - "@in=efeito:atraso:duração" e "@out=..." no nome definem a animação.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from ..animation import EFFECTS
from ..fields import FIELD_RE
from ..model import DEFAULT_IN, DEFAULT_OUT, Layer, Template, new_import_folder
from .bindings import auto_binding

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
    folder = new_import_folder(name)
    tpl = Template(name=name, width=psd.width, height=psd.height, sport=sport, folder=folder, source="psd")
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
        auto = auto_binding(label, sport) if not bound else None
        ly = Layer(id=lid, x=left, y=top, w=right - left, h=bottom - top,
                   opacity=round(layer.opacity / 255, 3))
        ly.anim_in = {**DEFAULT_IN, "delay": round(order * stagger, 3), **a_in}
        ly.anim_out = {**DEFAULT_OUT, **a_out}
        if layer.kind == "type":
            ly.type = "text"
            original = (layer.text or "").replace("\r", " ").strip()
            if bound:
                ly.text = label.strip()
            elif auto and auto[0] == "text":
                ly.text, ly.fallback = auto[1], original
            else:
                ly.text = original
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
            ly.src = rel
            if bound or (auto and auto[0] == "image"):
                ly.src = label.strip() if bound else auto[1]
                ly.fallback = rel          # a imagem do PSD aparece enquanto o campo estiver vazio
                ly.keep_aspect = True
        tpl.layers.append(ly)
        order += 1
    tpl.save(folder)
    shutil.copyfile(psd_path, folder / "original.psd")
    return tpl


