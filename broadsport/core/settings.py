"""Definições globais do BROADSport (guardadas em settings.json na pasta de dados).

Cada campo tem um valor por defeito, por isso podem acrescentar-se campos novos
sem partir ficheiros antigos: os campos em falta ficam com o valor por defeito e
os campos desconhecidos são ignorados.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any

from .paths import data_dir

log = logging.getLogger(__name__)

# Tipos de dispositivo de vídeo suportados
VIDEO_NONE = "none"
VIDEO_NDI = "ndi"
VIDEO_DECKLINK = "decklink"
VIDEO_FILE = "file"          # ficheiro de vídeo (para testes / ensaios sem hardware)
VIDEO_TEST = "test"          # padrão de teste gerado

# Modos de saída — SÓ grafismo: o vídeo da entrada nunca volta à régie (é só para o operador ver).
OUT_KEY_ALPHA = "alpha"          # NDI: grafismo com canal alfa (fill+key no mesmo sinal)
OUT_DECKLINK_EXTERNAL_KEY = "external_key"  # DeckLink com keyer: FILL numa SDI e KEY na SDI do lado (par)
OUT_FILL = "fill"                # só o FILL (cores do grafismo sobre preto) — para usar com outra saída em KEY
OUT_KEY = "key"                  # só o KEY (alfa em tons de cinzento: branco = grafismo) — par da saída FILL
# antigos (0.1.10 e anteriores): convertidos ao ler as definições, nunca usados
OUT_PROGRAM = "program"
OUT_DECKLINK_INTERNAL_KEY = "internal_key"


@dataclass
class VideoInputSettings:
    kind: str = VIDEO_TEST
    ndi_source: str = ""             # nome NDI completo, ex.: "PC-REAL (ATEM)"
    decklink_device: int = 0         # índice da placa DeckLink
    decklink_mode: str = "1080i50"   # ver broadsport.video.formats
    file_path: str = ""
    loop_file: bool = True


@dataclass
class VideoOutputSettings:
    kind: str = VIDEO_NDI
    mode: str = OUT_KEY_ALPHA
    ndi_name: str = "BROADSport Overlay"
    decklink_device: int = 0
    decklink_mode: str = "1080i50"
    width: int = 1920
    height: int = 1080
    fps_num: int = 25
    fps_den: int = 1
    enabled: bool = True


@dataclass
class AudioSettings:
    device_name: str = ""            # nome do dispositivo de áudio (placa de som)
    host_api: str = ""               # WASAPI / ASIO / MME ...


@dataclass
class NetworkSettings:
    # Placa usada para NDI / comunicação com equipamentos (PTZ, mesas, ...)
    equipment_interface: str = ""
    # Placa com internet (pesquisa ATP, atualizações)
    internet_interface: str = ""


@dataclass
class TrackingSettings:
    enabled: bool = False
    model_file: str = ""             # vazio = YOLOX que vem com o programa; ou o nome de um .onnx em modelos/
    use_gpu: bool = True             # DirectML (Windows) ou CUDA, se disponível
    gpu_device: int = 0              # qual placa gráfica (0 = a primeira que o Windows lista)
    every_n_frames: int = 2          # analisar 1 em cada N frames (poupa CPU/GPU)
    confidence: float = 0.35


@dataclass
class PerformanceSettings:
    """Definições ▸ Desempenho."""
    priority: str = "high"           # normal | above_normal | high  (prioridade do processo no Windows)
    gpu_preference: str = "high_performance"   # auto | high_performance | power_saving (Windows: qual GPU usar)


@dataclass
class SportsDataSettings:
    """Definições ▸ Dados desportivos — de onde vêm as equipas e jogadores importados."""
    provider: str = "api-football"   # API-Football (api-sports.io), plano grátis 100 pedidos/dia
    api_key: str = ""                # chave pessoal (fica só neste PC, em settings.json)
    season: int = 0                  # 0 = época atual automática (a partir de julho conta a nova)
    download_photos: bool = True


@dataclass
class ProductionSettings:
    """Equipa e identificação da emissão (grafismos de produção e aba Testes)."""
    obvan: str = ""                  # identificação do veículo / régie
    ident_line: str = ""             # 2.ª linha da identificação (evento, local)
    ident_line3: str = ""            # 3.ª linha (contacto, notas)
    referee: str = ""
    referee_role: str = "Árbitro de cadeira"
    commentator1: str = ""
    commentator2: str = ""


@dataclass
class MultiviewSettings:
    enabled: bool = False
    # nomes dos ecrãs (Qt) onde abrir o multiview; o ecrã principal nunca é usado
    screens: list[str] = field(default_factory=list)
    columns: int = 0                 # 0 = automático
    show_input: bool = True          # mostrar o vídeo de entrada limpo
    over_video: bool = True          # desenhar cada grafismo por cima do vídeo de entrada
    fps: int = 10
    items: list[str] = field(default_factory=list)   # o que mostrar e por que ordem ("pgm", "input", ids); vazio = tudo
    zoom: bool = False               # Ctrl+Shift+M: grafismos ampliados para ler (só no multiview, não no ar)


@dataclass
class SessionSettings:
    """Onde o operador estava — para, se o software for abaixo, voltar direto ao jogo.

    mode "live": ao abrir, o BROADSport entra no desporto, carrega o jogo `match_uid`
    no modo LIVE e volta a pôr no ar os grafismos de `on_air` (marcador, torneio...).
    """
    sport: str = ""
    match_uid: str = ""
    mode: str = "prep"            # prep (preparação) | live
    on_air: list[str] = field(default_factory=list)


@dataclass
class AppSettings:
    first_run_done: bool = False
    tutorial_seen: bool = False
    language: str = "pt"
    theme: str = "default"
    video_input: VideoInputSettings = field(default_factory=VideoInputSettings)
    outputs: list[VideoOutputSettings] = field(default_factory=lambda: [VideoOutputSettings()])
    audio: AudioSettings = field(default_factory=AudioSettings)
    network: NetworkSettings = field(default_factory=NetworkSettings)
    tracking: TrackingSettings = field(default_factory=TrackingSettings)
    performance: PerformanceSettings = field(default_factory=PerformanceSettings)
    multiview: MultiviewSettings = field(default_factory=MultiviewSettings)
    production: ProductionSettings = field(default_factory=ProductionSettings)
    sports_data: SportsDataSettings = field(default_factory=SportsDataSettings)
    test_signal: dict = field(default_factory=dict)   # última configuração da aba Testes
    check_updates: bool = True
    last_sport: str = ""
    session: SessionSettings = field(default_factory=SessionSettings)
    # botões com o grafismo do utilizador: {"tennis:matchup": "PLAYER VS PLAYER"}
    graphics_overrides: dict = field(default_factory=dict)
    # conjuntos guardados dessas escolhas: {"tennis": {"OPEN BELÉM": {"pvp": "PLAYER VS PLAYER", ...}}}
    overlay_presets: dict = field(default_factory=dict)
    active_overlay_preset: dict = field(default_factory=dict)   # {"tennis": "OPEN BELÉM"}


# ---------------------------------------------------------------------------
# (De)serialização tolerante
# ---------------------------------------------------------------------------

def _from_dict(cls, data: Any):
    if not is_dataclass(cls) or not isinstance(data, dict):
        return cls()
    kwargs = {}
    hints = {f.name: f for f in fields(cls)}
    defaults = cls()
    for name, f in hints.items():
        if name not in data:
            continue
        value = data[name]
        current = getattr(defaults, name)
        if is_dataclass(current):
            kwargs[name] = _from_dict(type(current), value)
        elif name == "outputs" and isinstance(value, list):
            kwargs[name] = [_from_dict(VideoOutputSettings, v) for v in value]
        else:
            kwargs[name] = value
    return cls(**kwargs)


def settings_path() -> Path:
    return data_dir() / "settings.json"


def load_settings(path: Path | None = None) -> AppSettings:
    path = path or settings_path()
    if not path.exists():
        return AppSettings()
    try:
        s = _from_dict(AppSettings, json.loads(path.read_text(encoding="utf-8")))
        for o in s.outputs:   # nunca mandar o vídeo de entrada para a régie
            if o.mode in (OUT_PROGRAM, OUT_DECKLINK_INTERNAL_KEY) or o.mode not in (
                    OUT_KEY_ALPHA, OUT_DECKLINK_EXTERNAL_KEY, OUT_FILL, OUT_KEY):
                o.mode = OUT_DECKLINK_EXTERNAL_KEY if o.kind == VIDEO_DECKLINK else OUT_KEY_ALPHA
        return s
    except Exception:  # ficheiro estragado: não deixar o programa morrer por isso
        log.exception("Definições inválidas em %s — a usar valores por defeito", path)
        backup = path.with_suffix(".json.bak")
        try:
            path.replace(backup)
        except OSError:
            pass
        return AppSettings()


def save_settings(settings: AppSettings, path: Path | None = None) -> None:
    path = path or settings_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(settings), indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)  # escrita atómica
