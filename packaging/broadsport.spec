# PyInstaller: pyinstaller packaging/broadsport.spec --noconfirm
# Gera dist/BROADSport/BROADSport.exe (pasta com tudo o que é preciso).

from pathlib import Path

ROOT = Path(SPECPATH).parent

datas = [
    (str(ROOT / "themes"), "themes"),
    (str(ROOT / "config"), "config"),
    (str(ROOT / "models" / "README.md"), "models"),
    (str(ROOT / "models" / "yolox_s.onnx"), "models"),     # detetor de jogadores (YOLOX, Apache-2.0)
    (str(ROOT / "models" / "YOLOX-LICENSE.txt"), "models"),
    (str(ROOT / "broadsport" / "locales"), "broadsport/locales"),
    (str(ROOT / "packaging" / "icon.png"), "assets"),
    (str(ROOT / "CHANGELOG.md"), "."),
    (str(ROOT / "broadsport" / "help" / "content"), "broadsport/help/content"),   # Ajuda ▸ Tutorial
    (str(ROOT / "broadsport" / "help" / "img"), "broadsport/help/img"),          # separador "Novidades" nas Definições
]

import sys
sys.path.insert(0, str(ROOT))
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules

# todos os módulos do BROADSport (os desportos são descobertos em tempo de execução, por isso
# o PyInstaller não os veria sozinho)
hidden = collect_submodules("broadsport") + [
    "comtypes", "comtypes.client", "sounddevice", "psd_tools", "onnxruntime",
    "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineCore", "PySide6.QtSvg",
]

a = Analysis(
    [str(ROOT / "packaging" / "run_broadsport.py")],
    pathex=[str(ROOT)],
    datas=datas,
    binaries=collect_dynamic_libs("onnxruntime"),   # onnxruntime + DirectML.dll (tracking na placa gráfica)
    hiddenimports=hidden,
    excludes=["tkinter", "matplotlib"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="BROADSport",
    console=False,
    icon=str(ROOT / "packaging" / "icon.ico") if (ROOT / "packaging" / "icon.ico").exists() else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="BROADSport")
