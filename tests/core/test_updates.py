import pytest

from broadsport.core import updates


def test_version_compare():
    assert updates.is_newer("v0.1.10", "0.1.9")
    assert updates.is_newer("v0.2.0", "0.1.3")
    assert not updates.is_newer("v0.1.3", "0.1.3")
    assert not updates.is_newer("v0.1.2", "0.1.3")


def test_download_checks_installer(tmp_path, monkeypatch):
    monkeypatch.setattr(updates.tempfile, "gettempdir", lambda: str(tmp_path))
    good = tmp_path / "src.exe"
    good.write_bytes(b"MZ" + b"\0" * 1000)
    seen = []
    path = updates.download({"installer": good.as_uri(), "installer_name": "BROADSport-Setup-9.9.9.exe"},
                            lambda d, t: seen.append((d, t)))
    assert path.name == "BROADSport-Setup-9.9.9.exe" and path.read_bytes()[:2] == b"MZ"
    assert seen[-1][0] == 1002
    bad = tmp_path / "bad.exe"
    bad.write_bytes(b"<html>")
    with pytest.raises(IOError):
        updates.download({"installer": bad.as_uri(), "installer_name": "x.exe"})
