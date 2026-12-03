"""A saída desenha cada frame com a hora do frame (passos iguais de 1/fps) — animações fluidas."""

import threading
import time

import pytest

pytest.importorskip("PySide6.QtWidgets")


def test_frames_use_even_frame_times():
    from broadsport.core.settings import AppSettings
    from broadsport.video.engine import BroadcastEngine

    e = BroadcastEngine(AppSettings())
    e.outputs = []
    times = []
    real = e.overlays.render

    def rec(now=None):
        times.append(now)
        if len(times) % 3 == 0:
            time.sleep(0.03)          # um frame lento de vez em quando
        return real(now)

    e.overlays.render = rec
    e._stop.clear()
    th = threading.Thread(target=e._output_loop, daemon=True)
    e._thread = th
    th.start()
    time.sleep(0.6)
    e._stop.set()
    th.join(1)
    period = e.fps_den / e.fps_num
    steps = [b - a for a, b in zip(times, times[1:])]
    assert len(steps) > 5
    assert all(abs(s - period) < 1e-6 for s in steps)      # cada frame avança exatamente 1/fps
    assert e._last_out is not None                          # o preview reaproveita o frame da saída
