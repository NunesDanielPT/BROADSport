"""O motor em modo de teste envia barras + tom a todas as saídas, com o nº certo de amostras por imagem."""

import os
import time

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication  # noqa: E402

from broadsport.core.settings import AppSettings, VIDEO_NONE  # noqa: E402
from broadsport.video.base import VideoOutput  # noqa: E402
from broadsport.video.engine import BroadcastEngine  # noqa: E402
from broadsport.video.testsignal import SignalSettings  # noqa: E402

app = QGuiApplication.instance() or QGuiApplication([])


class FakeOutput(VideoOutput):
    def __init__(self):
        self.frames, self.audio = [], []

    def send(self, bgra, premultiplied=True):
        self.frames.append(bgra)

    def send_audio(self, planar, sample_rate=48000):
        self.audio.append(planar)


def test_engine_sends_bars_and_tone(tmp_path, monkeypatch):
    monkeypatch.setenv("BROADSPORT_DATA", str(tmp_path))
    s = AppSettings()
    s.video_input.kind = VIDEO_NONE
    s.outputs[0].enabled = False
    s.outputs[0].width, s.outputs[0].height = 640, 360
    eng = BroadcastEngine(s)
    eng.start()
    out = FakeOutput()
    eng.outputs.append((s.outputs[0], out))
    first = len(out.frames)
    eng.start_test(SignalSettings(obvan="OBVAN 3", channels=4, mode="left"))
    time.sleep(0.6)
    eng.stop_test()
    n_test = len(out.audio)
    time.sleep(0.2)
    eng.stop()
    assert n_test >= 8
    assert all(a.shape == (4, 1920) for a in out.audio)          # 25 fps -> 1920 amostras por imagem
    assert np.abs(out.audio[0][1]).max() == 0 and np.abs(out.audio[0][0]).max() > 0
    test_frame = out.frames[first + 1]
    assert test_frame.shape == (360, 640, 4) and test_frame[5, 5, 3] == 255        # opaco (barras)
    assert len(out.audio) == n_test                                 # depois de parar já não há áudio
