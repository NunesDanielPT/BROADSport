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

Ampliar para ler (Ctrl+Shift+M, ou a tecla Z com o multiview em janela): cada quadro de grafismo
mostra só o grafismo, recortado e esticado até ocupar o quadro todo — para se ler bem nomes e
números. É só no multiview: o que vai para o ar (fill + key) não muda. Carregar outra vez volta a
mostrar a posição real no ecrã.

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
        self.zoom = bool(getattr(cfg, "zoom", False))
        self.controller = None
        self.solo = 0                            # 0 = grelha; N = quadro N em ecrã inteiro
        self._crops: dict[str, tuple] = {}       # id -> (chave, imagem recortada)
        self._tiles: dict[str, tuple] = {}       # id -> (chave, imagem do quadro)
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
        elif ev.key() == Qt.Key.Key_Z:
            self.set_zoom(not self.zoom)
        elif (act := solo_key(ev)) and self.controller is not None:
            self.controller.handle(act)

    def set_zoom(self, on: bool) -> None:
        self.zoom = on
        self.update()

    def set_solo(self, n: int) -> None:
        self.solo = n if 0 < n <= len(self.tiles()) else 0
        self.update()

    # -- dados ---------------------------------------------------------------------
    def _tick(self):
        try:
            frame = self.engine.latest_input()
            if frame is not None:   # reduzir já: desenhar 1080p em cada quadro, 10x/s, gasta muito CPU
                import cv2
                b = frame.bgra
                if b.shape[1] > 960:
                    b = cv2.resize(b, (960, int(b.shape[0] * 960 / b.shape[1])), interpolation=cv2.INTER_AREA)
                self._input_img = bgra_to_qimage(b)
            else:
                self._input_img = None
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
        tiles = [(f"{i + 1}  {name}", kind) for i, (name, kind) in enumerate(self.tiles())]
        if self.solo and 1 <= self.solo <= len(tiles):      # um quadro em ecrã inteiro
            tiles = [tiles[self.solo - 1]]
        n = len(tiles)
        cols = 1 if n == 1 else (self.cfg.columns or max(2, math.ceil(math.sqrt(n))))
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
                if self.zoom:
                    p.fillRect(area, QColor("#10141B"))
                    crop = self._crop(ov, mgr)
                    if crop is not None:
                        k = min(vid_w / crop.width(), vid_h / crop.height())
                        cw, ch = crop.width() * k, crop.height() * k
                        p.drawImage(QRectF(x + (vid_w - cw) / 2, y + (vid_h - ch) / 2, cw, ch), crop)
                    else:
                        p.setPen(QColor("#556070"))
                        p.drawText(area, Qt.AlignmentFlag.AlignCenter, "sem dados")
                elif self.cfg.over_video and self._input_img is not None:
                    self._draw_img(p, self._input_img, area)
                    p.fillRect(area, QColor(0, 0, 0, 70))
                else:
                    self._checker(p, area)
                p.drawImage(area.topLeft(), self._tile(ov, mgr, int(vid_w), int(vid_h)))
            p.restore()
            # moldura + etiqueta
            p.setPen(QPen(TALLY if on_air else QColor("#2A3342"), 4 if on_air else 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(area)
            lab = QRectF(x, y + vid_h, vid_w, label_h)
            p.fillRect(lab, TALLY if on_air else QColor("#1A202B"))
            p.setFont(f)
            p.setPen(QColor("#FFFFFF"))
            text = name.upper() + ("   ● NO AR" if on_air and kind != "pgm" else "") \
                + ("   🔍" if self.zoom and kind not in ("pgm", "input") else "")
            p.drawText(lab.adjusted(8, 0, -8, 0), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
        # relógio no canto
        p.setPen(QColor(ACCENT))
        f.setPixelSize(int(label_h * 0.8))
        p.setFont(f)
        p.drawText(QRectF(0, H - label_h * 1.3, W - 12, label_h * 1.2),
                   int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), time.strftime("%H:%M:%S"))
        p.end()

    @staticmethod
    def _key(ov, mgr, *extra):
        try:
            anim = ov.anim_key(time.monotonic(), mgr.duration)
        except Exception:
            anim = None
        return (ov._data_version, anim, id(mgr.theme), getattr(mgr.theme, "scale", 1)) + extra

    def _tile(self, ov, mgr, w: int, h: int) -> QImage:
        """O grafismo no tamanho do quadro; só se redesenha quando os dados mudam."""
        key = self._key(ov, mgr, w, h)
        hit = self._tiles.get(ov.id)
        if hit and hit[0] == key:
            return hit[1]
        img = QImage(max(1, w), max(1, h), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        try:
            ov.draw_preview(p, w, h, mgr.theme, h / 1080.0 * mgr.theme.scale)
        except Exception as exc:
            p.setPen(QColor("red"))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, f"erro: {exc}")
        p.end()
        self._tiles[ov.id] = (key, img)
        return img

    def _crop(self, ov, mgr) -> QImage | None:
        """O grafismo desenhado sozinho e recortado à volta do que tem (só para o multiview)."""
        key = self._key(ov, mgr)
        hit = self._crops.get(ov.id)
        if hit and hit[0] == key:
            return hit[1]
        crop = render_crop(ov, mgr)
        self._crops[ov.id] = (key, crop)
        return crop

    @staticmethod
    def _draw_img(p: QPainter, img: QImage | None, area: QRectF):
        if img is None or img.isNull():
            p.fillRect(area, QColor("#0A0D12"))
            p.setPen(QColor("#556070"))
            p.drawText(area, Qt.AlignmentFlag.AlignCenter, "sem sinal")
            return
        p.drawImage(area, img)

    _checker_brush = None

    @classmethod
    def _checker(cls, p: QPainter, area: QRectF):
        """Xadrez de "transparente" — um padrão feito uma vez (antes eram milhares de retângulos)."""
        if cls._checker_brush is None:
            from PySide6.QtGui import QBrush, QPixmap
            pm = QPixmap(32, 32)
            pm.fill(QColor("#1b2028"))
            q = QPainter(pm)
            q.fillRect(0, 0, 16, 16, QColor("#232a34"))
            q.fillRect(16, 16, 16, 16, QColor("#232a34"))
            q.end()
            cls._checker_brush = QBrush(pm)
        p.fillRect(area, cls._checker_brush)


def render_crop(ov, mgr, w: int = 1280, h: int = 720) -> QImage | None:
    """Desenha o grafismo num fundo transparente e devolve só a zona onde há desenho (com margem)."""
    import numpy as np

    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                     | QPainter.RenderHint.SmoothPixmapTransform)
    try:
        ov.draw_preview(p, w, h, mgr.theme, h / 1080.0 * mgr.theme.scale)
    except Exception:
        p.end()
        return None
    p.end()
    ptr = img.constBits()
    a = np.frombuffer(ptr, np.uint8, count=img.sizeInBytes()).reshape(h, img.bytesPerLine() // 4, 4)[:, :w, 3]
    ys, xs = np.nonzero(a > 8)
    if len(xs) == 0:
        return None
    m = int(h * 0.015)
    x0, x1 = max(0, xs.min() - m), min(w, xs.max() + 1 + m)
    y0, y1 = max(0, ys.min() - m), min(h, ys.max() + 1 + m)
    return img.copy(int(x0), int(y0), int(x1 - x0), int(y1 - y0))


def solo_key(ev) -> tuple[str, int] | None:
    """Ctrl+Shift+número / ← / → / Backspace (funciona com teclado PT: Shift+1 é "!" mas a tecla é o 1)."""
    mods = ev.modifiers()
    if not (mods & Qt.KeyboardModifier.ControlModifier and mods & Qt.KeyboardModifier.ShiftModifier):
        return None
    k = ev.key()
    if k == Qt.Key.Key_Right:
        return ("step", 1)
    if k == Qt.Key.Key_Left:
        return ("step", -1)
    if k in (Qt.Key.Key_Backspace, Qt.Key.Key_Escape):
        return ("grid", 0)
    vk = ev.nativeVirtualKey()
    if 0x30 <= vk <= 0x39:            # Windows: teclas 0-9 da fila de cima
        return ("digit", vk - 0x30)
    if 0x60 <= vk <= 0x69:            # teclado numérico
        return ("digit", vk - 0x60)
    if Qt.Key.Key_0 <= k <= Qt.Key.Key_9:
        return ("digit", int(k) - int(Qt.Key.Key_0))
    return None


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
            w = MultiviewWindow(self.engine, cfg, s)
            w.controller = self
            self.windows.append(w)
        return f"Multiview em {len(chosen)} ecrã(s)."

    def set_zoom(self, on: bool) -> None:
        for w in self.windows:
            w.set_zoom(on)

    # -- um quadro em ecrã inteiro: Ctrl+Shift+número ------------------------------------
    solo = 0
    _last_digit = (0, 0.0)          # (número escrito, quando) — para 2 algarismos (10, 11, 12…)

    def count(self) -> int:
        return max((len(w.tiles()) for w in self.windows), default=0)

    def show_solo(self, n: int) -> None:
        self.solo = n if 0 < n <= self.count() else 0
        for w in self.windows:
            w.set_solo(self.solo)

    def digit(self, d: int) -> None:
        """Ctrl+Shift+1…9 mostra esse quadro em grande; outra vez o mesmo volta à grelha.
        Ctrl+Shift+0 = quadro 10. Dois algarismos seguidos (menos de 0,8 s) = 11, 12, 13…"""
        now = time.monotonic()
        prev, t = self._last_digit
        if prev and now - t < 0.8 and prev * 10 + d <= self.count():
            n = prev * 10 + d
            self._last_digit = (0, 0.0)
        else:
            n = 10 if d == 0 else d
            self._last_digit = (d, now)
            if n == self.solo:
                n = 0
        self.show_solo(n)

    def handle(self, act: tuple[str, int]) -> None:
        kind, v = act
        if kind == "digit":
            self.digit(v)
        elif kind == "step":
            self.step(v)
        else:
            self.show_solo(0)

    def step(self, delta: int) -> None:
        """Ctrl+Shift+→ / ← : quadro seguinte / anterior (dá para qualquer número de quadros)."""
        c = self.count()
        if c:
            self.show_solo(((self.solo or (0 if delta > 0 else 1)) - 1 + delta) % c + 1)

    def open_test_window(self, cfg):
        w = MultiviewWindow(self.engine, cfg, None)
        w.controller = self
        self.windows.append(w)

    def close(self):
        for w in self.windows:
            w.timer.stop()
            w.close()
            w.deleteLater()
        self.windows = []
