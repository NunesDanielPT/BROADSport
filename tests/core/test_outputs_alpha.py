"""Saídas: só grafismo. Programa/keyer interno antigos passam a alfa/fill+key; FILL e KEY separados."""

import json

import numpy as np


def test_old_program_outputs_become_graphics_only(tmp_path):
    from broadsport.core.settings import load_settings

    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"outputs": [{"kind": "ndi", "mode": "program"},
                                            {"kind": "decklink", "mode": "internal_key"},
                                            {"kind": "decklink", "mode": "key"}]}), encoding="utf-8")
    s = load_settings(path)
    assert [o.mode for o in s.outputs] == ["alpha", "external_key", "key"]


def test_fill_and_key_split():
    from broadsport.video.engine import fill_and_key

    pm = np.zeros((2, 2, 4), np.uint8)
    pm[0, 0] = (50, 100, 150, 200)          # pré-multiplicado
    fill, key = fill_and_key(pm)
    assert tuple(fill[0, 0]) == (50, 100, 150, 255) and tuple(fill[1, 1]) == (0, 0, 0, 255)
    assert tuple(key[0, 0]) == (200, 200, 200, 255) and tuple(key[1, 1]) == (0, 0, 0, 255)


def test_tracker_explains_why_it_is_not_analysing(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    from broadsport.tracking.court import Calibration
    from broadsport.tracking.tracker import NetSportTracker

    t = NetSportTracker(Calibration.load("tennis"), lambda: 0)
    assert "calibrar" in t.status_text().lower()
