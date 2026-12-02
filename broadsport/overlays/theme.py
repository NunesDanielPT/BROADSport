"""Temas do grafismo (cores, letra, posições) lidos de themes/*.json."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase

from broadsport.core.paths import themes_dir, user_themes_dir


@dataclass
class Theme:
    name: str = "Default"
    font_family: str = "Bahnschrift"
    font_fallbacks: list[str] = field(default_factory=lambda: ["Segoe UI", "Arial", "DejaVu Sans"])
    colors: dict[str, str] = field(default_factory=dict)
    safe_area: dict[str, float] = field(default_factory=lambda: {"x": 5, "y": 5})
    animation_ms: int = 350
    positions: dict[str, dict[str, float]] = field(default_factory=dict)
    scale: float = 1.0
    _resolved_family: str | None = None

    def color(self, key: str, fallback: str = "#FFFFFF") -> QColor:
        return QColor(self.colors.get(key, fallback))

    def family(self) -> str:
        if self._resolved_family is None:
            available = set(QFontDatabase.families())
            for fam in [self.font_family, *self.font_fallbacks]:
                if fam in available:
                    self._resolved_family = fam
                    break
            else:
                self._resolved_family = self.font_family
        return self._resolved_family

    def font(self, px: float, weight: int = QFont.Weight.DemiBold, condensed: bool = False) -> QFont:
        f = QFont(self.family())
        f.setPixelSize(max(1, int(px)))
        f.setWeight(QFont.Weight(weight))
        if condensed:
            f.setStretch(QFont.Stretch.SemiCondensed)
        f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        return f

    def pos(self, key: str, w: int, h: int, default=(5, 5)) -> tuple[float, float]:
        p = self.positions.get(key, {"x": default[0], "y": default[1]})
        return w * p["x"] / 100.0, h * p["y"] / 100.0


def available_themes() -> dict[str, Path]:
    found = {}
    for folder in (themes_dir(), user_themes_dir()):
        if folder.exists():
            for f in sorted(folder.glob("*.json")):
                found[f.stem] = f
    return found


def load_theme(name: str = "default") -> Theme:
    path = available_themes().get(name) or available_themes().get("default")
    if not path:
        return Theme()
    data = json.loads(path.read_text(encoding="utf-8"))
    allowed = {k for k in Theme.__dataclass_fields__ if not k.startswith("_")}
    return Theme(**{k: v for k, v in data.items() if k in allowed})
