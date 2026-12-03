"""Multiview nos ecrãs secundários (saídas HDMI da placa gráfica).

Mostra numa grelha:
  - PREVIEW: a entrada com o grafismo por cima, só para ver (as saídas levam SÓ o grafismo: fill + key);
  - ENTRADA: o vídeo limpo;
  - cada grafismo do desporto aberto como fica no ar, MESMO QUE NÃO ESTEJA —
    para o operador/realizador ver se os dados estão certos antes do TAKE.
Só aparecem grafismos ligados a um botão do ecrã aberto (ou que estejam no ar).
O que aparece (e a ordem) escolhe-se em Saídas ▸ "Escolher o que aparece no multiview…" ou por jogo
(settings.multiview.items; vazio = tudo).
Os que estão no ar têm moldura vermelha e "NO AR".

Regra: o ecrã principal (onde está a interface) nunca é usado para o multiview.
"""

from __future__ import annotations

import math
import time

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPen, QScreen
from PySide6.QtWidgets import QWidget

from .style import ACCENT, ON_AIR
from .widgets import bgra_to_qimage

TALLY = QColor(ON_AIR)


def secondary_screens() -> list[QScreen]:
    primary = QGuiApplication.primaryScreen()
    return [s for s in QGuiApplication.screens() if s is not primary]


def screen_label(s: QScreen) -> str:
    g = s.geometry()
    return f"{s.name()}  —  {s.manufacturer()} {s.model()}  ({g.width()}x{g.height()})".replace("  ", " ")


class MultiviewWindow(QWidget):
    def __init__(self, engine, cfg, screen: QScreen | None = None):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.engine, self.cfg = engine, cfg
        self.setWindowTitle("BROADSport — Multiview")
        self.setStyleSheet("background:#000;")
        self.setCursor(Qt.CursorShape.BlankCursor)
        self._input_img: QImage | None = None
        self._pgm_img: QImage | None = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(int(1000 / max(1, cfg.fps)))
        if screen is not None:
            self.setScreen(screen)
            self.setGeometry(screen.geometry())
            self.showFullScreen()
        else:  # sem ecrã secundário: janela normal (para testar)
            self.setWindowFlags(Qt.WindowType.Window)
            self.resize(1280, 720)
            self.show()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Escape and not self.isFullScreen():
            self.close()

    # -- dados ---------------------------------------------------------------------
    def _tick(self):
        try:
            frame = self.engine.latest_input()
            self._input_img = bgra_to_qimage(frame.bgra) if frame is not None else None
            self._pgm_img = bgra_to_qimage(self.engine.preview(max_width=960))
        except Exception:
            pass
        self.update()

    def tiles(self) -> list[tuple[str, object]]:
        items = list(getattr(self.engine.settings.multiview, "items", []) or [])
        # só grafismos ligados a um botão (ou no ar): o que não se usa nunca aparece
        ovs = {o.id: o for o in self.engine.overlays.in_use()}
        if items:      # o operador escolheu o que quer ver (e a ordem)
            out = []
            for tid in items:
                if tid == "pgm":
                    out.append(("PREVIEW", "pgm"))
                elif tid == "input":
                    out.append(("ENTRADA", "input"))
                elif tid in ovs:
                    out.append((ovs[tid].name, ovs[tid]))
            return out or [("PREVIEW", "pgm")]
        out: list[tuple[str, object]] = [("PREVIEW", "pgm")]
        if self.cfg.show_input:
            out.append(("ENTRADA", "input"))
        out += [(o.name, o) for o in sorted(ovs.values(), key=lambda o: (-o.layer, o.name))]
        return out

    # -- desenho --------------------------------------------------------------------
    def paintEvent(self, ev):
        tiles = self.tiles()
        n = len(tiles)
        cols = self.cfg.columns or max(2, math.ceil(math.sqrt(n)))
        rows = math.ceil(n / cols)
        W, H = self.width(), self.height()
        gap = 6
        label_h = max(18, int(H / rows * 0.09))
        cell_w = (W - gap * (cols + 1)) / cols
        cell_h = (H - gap * (rows + 1)) / rows
        vid_h = min(cell_h - label_h, cell_w * 9 / 16)
        vid_w = vid_h * 16 / 9
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#000"))
        mgr = self.engine.overlays
        f = QFont("Segoe UI")
        f.setPixelSize(int(label_h * 0.62))
        f.setBold(True)
        for i, (name, kind) in enumerate(tiles):
            r, c = divmod(i, cols)
            x = gap + c * (cell_w + gap) + (cell_w - vid_w) / 2
            y = gap + r * (cell_h + gap)
            area = QRectF(x, y, vid_w, vid_h)
            on_air = False
            p.save()
            p.setClipRect(area)
            if kind == "pgm":
                self._draw_img(p, self._pgm_img, area)
                on_air = True
            elif kind == "input":
                self._draw_img(p, self._input_img, area)
            else:
                ov = kind
                on_air = ov.is_on
                if self.cfg.over_video and self._input_img is not None:
                    self._draw_img(p, self._input_img, area)
                    p.fillRect(area, QColor(0, 0, 0, 70))
                else:
                    self._checker(p, area)
                p.translate(area.topLeft())
                try:
                    ov.draw_preview(p, int(vid_w), int(vid_h), mgr.theme, vid_h / 1080.0 * mgr.theme.scale)
                except Exception as exc:
                    p.setPen(QColor("red"))
                    p.drawText(QRectF(0, 0, vid_w, vid_h), Qt.AlignmentFlag.AlignCenter, f"erro: {exc}")
            p.restore()
            # moldura + etiqueta
            p.setPen(QPen(TALLY if on_air else QColor("#2A3342"), 4 if on_air else 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(area)
            lab = QRectF(x, y + vid_h, vid_w, label_h)
            p.fillRect(lab, TALLY if on_air else QColor("#1A202B"))
            p.setFont(f)
            p.setPen(QColor("#FFFFFF"))
            text = name.upper() + ("   ● NO AR" if on_air and kind != "pgm" else "")
            p.drawText(lab.adjusted(8, 0, -8, 0), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
        # relógio no canto
        p.setPen(QColor(ACCENT))
        f.setPixelSize(int(label_h * 0.8))
        p.setFont(f)
        p.drawText(QRectF(0, H - label_h * 1.3, W - 12, label_h * 1.2),
                   int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), time.strftime("%H:%M:%S"))
        p.end()

    @staticmethod
    def _draw_img(p: QPainter, img: QImage | None, area: QRectF):
        if img is None or img.isNull():
            p.fillRect(area, QColor("#0A0D12"))
            p.setPen(QColor("#556070"))
            p.drawText(area, Qt.AlignmentFlag.AlignCenter, "sem sinal")
            return
        p.drawImage(area, img)

    @staticmethod
    def _checker(p: QPainter, area: QRectF):
        p.fillRect(area, QColor("#1b2028"))
        cell = max(8.0, area.width() / 40)
        y = area.top()
        k = 0
        while y < area.bottom():
            x = area.left() + (cell if k % 2 else 0)
            while x < area.right():
                p.fillRect(QRectF(x, y, cell, cell), QColor("#232a34"))
                x += cell * 2
            y += cell
            k += 1


class MultiviewController:
    """Abre/fecha as janelas de multiview conforme as definições."""

    def __init__(self, engine):
        self.engine = engine
        self.windows: list[MultiviewWindow] = []

    def apply(self, cfg) -> str:
        self.close()
        if not cfg.enabled:
            return "Multiview desligado."
        screens = {s.name(): s for s in secondary_screens()}
        chosen = [screens[n] for n in cfg.screens if n in screens] or list(screens.values())[:1]
        if not chosen:
            return "Não há ecrãs secundários ligados (o principal não é usado para o multiview)."
        for s in chosen:
            self.windows.append(MultiviewWindow(self.engine, cfg, s))
        return f"Multiview em {len(chosen)} ecrã(s)."

    def open_test_window(self, cfg):
        self.windows.append(MultiviewWindow(self.engine, cfg, None))

    def close(self):
        for w in self.windows:
            w.timer.stop()
            w.close()
            w.deleteLater()
        self.windows = []
