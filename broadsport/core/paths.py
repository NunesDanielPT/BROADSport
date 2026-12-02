"""Onde o BROADSport guarda as coisas.

- Pasta da aplicação (só leitura quando instalado): temas, config por defeito, modelos.
- Pasta do utilizador (%APPDATA%\\BROADSport no Windows): definições, bases de dados, logs.

Para mudar a pasta de dados, defina a variável de ambiente BROADSPORT_DATA.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def app_dir() -> Path:
    """Pasta onde estão os ficheiros que vêm com o programa."""
    if getattr(sys, "frozen", False):  # executável PyInstaller
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


def data_dir() -> Path:
    """Pasta de dados do utilizador (definições, bases de dados, exports)."""
    custom = os.environ.get("BROADSPORT_DATA")
    if custom:
        base = Path(custom)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home())) / "BROADSport"
    else:
        base = Path.home() / ".broadsport"
    base.mkdir(parents=True, exist_ok=True)
    return base


def databases_dir() -> Path:
    p = data_dir() / "bases-de-dados"
    p.mkdir(parents=True, exist_ok=True)
    return p


def exports_dir() -> Path:
    p = data_dir() / "exports"
    p.mkdir(parents=True, exist_ok=True)
    return p


def logs_dir() -> Path:
    p = data_dir() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def themes_dir() -> Path:
    return app_dir() / "themes"


def user_themes_dir() -> Path:
    p = data_dir() / "temas"
    p.mkdir(parents=True, exist_ok=True)
    return p


def config_dir() -> Path:
    return app_dir() / "config"


def models_dir() -> Path:
    """Modelos de IA (ex.: yolo11n.onnx). Procura primeiro na pasta do utilizador."""
    user = data_dir() / "modelos"
    user.mkdir(parents=True, exist_ok=True)
    return user


def bundled_models_dir() -> Path:
    return app_dir() / "models"
