"""Grafismos personalizados por template (no estilo do GT Title do vMix).

Organização:
    model.py        Template e Layer (o que se guarda em template.json)
    fields.py       campos {…} ligados aos dados do jogo
    animation.py    curvas e efeitos de entrada/saída
    render.py       TemplateOverlay (no ar) e desenho de cada camada
    importers/      PSD (Photoshop) e GTZIP (vMix GT Designer)

O resto do programa importa daqui: `from broadsport.overlays.templates import ...`
"""

from .animation import (EASINGS, EFFECTS, KEY_PROPS, PRESETS, apply_effect, apply_preset, delete_keys_at, ease,
                        key_value, layer_keys_at, layer_state, set_key, timeline_time)
from .fields import FIELD_RE, fields_in, fill_fields, flatten
from .importers import GtzipReport, import_gtzip, import_psd
from .model import (DEFAULT_IN, DEFAULT_OUT, Layer, Template, delete_template, duplicate, ensure_examples,
                    list_templates, safe_name, sample_template, templates_dir)
from .render import TemplateOverlay, draw_layer

__all__ = [
    "EASINGS", "EFFECTS", "KEY_PROPS", "PRESETS", "apply_effect", "apply_preset", "delete_keys_at", "ease",
    "key_value", "layer_keys_at", "layer_state", "set_key", "timeline_time",
    "FIELD_RE", "fields_in", "fill_fields", "flatten",
    "GtzipReport", "import_gtzip", "import_psd",
    "DEFAULT_IN", "DEFAULT_OUT", "Layer", "Template", "delete_template", "duplicate", "ensure_examples",
    "list_templates", "safe_name", "sample_template", "templates_dir",
    "TemplateOverlay", "draw_layer",
]
