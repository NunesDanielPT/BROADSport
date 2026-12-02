# PyInstaller: pyinstaller packaging/broadsport.spec --noconfirm
# Gera dist/BROADSport/BROADSport.exe (pasta com tudo o que é preciso).

from pathlib import Path

ROOT = Path(SPECPATH).parent

datas = [
    (str(ROOT / "themes"), "themes"),
    (str(ROOT / "config"), "config"),
    (str(ROOT / "models" / "README.md"), "models"),
    (str(ROOT / "broadsport" / "locales"), "broadsport/locales"),
    (str(ROOT / "packaging" / "icon.png"), "assets"),
]

hidden = [
    "broadsport.sports.tennis", "broadsport.sports.tennis.ui.workspace",
    "broadsport.sports.football", "broadsport.sports.football.ui.workspace",
    "broadsport.sports.cycling",
    "comtypes", "comtypes.client", "sounddevice", "psd_tools",
]

a = Analysis(
    [str(ROOT / "packaging" / "run_broadsport.py")],
    pathex=[str(ROOT)],
    datas=datas,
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
