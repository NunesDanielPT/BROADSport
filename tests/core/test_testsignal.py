import os

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication  # noqa: E402

from broadsport.video.testsignal import FrameAudioClock, SignalSettings, ToneGenerator, render_picture  # noqa: E402

app = QGuiApplication.instance() or QGuiApplication([])


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12)


def test_tone_level_and_frequency():
    g = ToneGenerator(SignalSettings(channels=2, level_dbfs=-18))
    a = g.next(48000)
    assert a.shape == (2, 48000)
    # pico a -18 dBFS -> RMS de um seno = pico - 3,01 dB
    assert abs(rms_db(a[0]) - (-18 - 3.01)) < 0.05
    spec = np.abs(np.fft.rfft(a[0]))
    assert np.argmax(spec) == 1000            # 1 Hz por bin com 48000 amostras


def test_continuous_phase_between_blocks():
    g = ToneGenerator(SignalSettings())
    one = np.concatenate([g.next(1920) for _ in range(25)], axis=1)
    g2 = ToneGenerator(SignalSettings())
    assert np.allclose(one, g2.next(48000), atol=1e-6)


def test_left_right_single_modes():
    for mode, live in (("left", [0, 2]), ("right", [1, 3]), ("single", [2])):
        g = ToneGenerator(SignalSettings(channels=4, mode=mode, channel=3))
        a = g.next(4800)
        on = [i for i in range(4) if np.abs(a[i]).max() > 0]
        assert on == live, mode


def test_ebu_left_interrupted():
    g = ToneGenerator(SignalSettings(channels=2, mode="ebu"))
    a = g.next(48000 * 3)
    assert np.abs(a[0, :48000 // 4 - 10]).max() == 0          # esquerdo cortado nos primeiros 250 ms
    assert np.abs(a[0, 48000:48100]).max() > 0
    assert np.abs(a[1, :1000]).max() > 0                       # direito sempre com tom


def test_samples_per_frame():
    c = FrameAudioClock(25, 1)
    assert [c.samples_for_next_frame() for _ in range(3)] == [1920, 1920, 1920]
    c = FrameAudioClock(30000, 1001)
    total = sum(c.samples_for_next_frame() for _ in range(5))
    assert total == 8008                                       # 5 frames a 29,97 = 8008 amostras


def test_picture():
    img = render_picture(SignalSettings(obvan="OBVAN 3", line2="Estoril Open"), 1280, 720)
    assert img.shape == (720, 1280, 4)
    assert tuple(img[10, 10, :3]) == (191, 191, 191)            # 1.ª barra (BGR) a 75 %
    assert img[:, :, 3].min() == 255
