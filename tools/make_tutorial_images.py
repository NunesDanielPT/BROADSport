"""Gera as imagens do tutorial (Ajuda ▸ Tutorial) a partir do próprio programa.

    python tools/make_tutorial_images.py

Cria broadsport/help/img/*.png: ecrãs (preparação, live, LOGS, definições, editor...) e
exemplos de cada grafismo por cima de um campo desenhado. Usa jogadores e torneio FICTÍCIOS
(sem marcas nem locais reais). Correr de novo sempre que a interface mudar.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["BROADSPORT_DATA"] = tempfile.mkdtemp(prefix="bs-tutorial-")

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

OUT = ROOT / "broadsport" / "help" / "img"


def court_background(w=1920, h=1080) -> np.ndarray:
    """Plano geral de um campo de ténis (desenhado), para os exemplos de grafismo."""
    img = np.zeros((h, w, 3), np.uint8)
    img[:] = (58, 52, 44)
    pts = np.array([[520, 300], [1400, 300], [1720, 980], [200, 980]], np.int32)
    cv2.fillPoly(img, [pts], (150, 96, 46))
    inner = np.array([[600, 330], [1320, 330], [1590, 930], [330, 930]], np.int32)
    cv2.fillPoly(img, [inner], (170, 110, 52))
    cv2.polylines(img, [inner], True, (235, 235, 235), 4)
    for a, b in net_line(extend=0.9):                    # rede no meio verdadeiro (perspetiva)
        cv2.line(img, a, b, (220, 220, 220), 6)
    cv2.line(img, (960, 330), (960, 930), (235, 235, 235), 3)
    return img


INNER = [[600, 330], [1320, 330], [1590, 930], [330, 930]]


def net_line(extend: float = 0.0):
    """Pontas da rede na imagem (meio do campo em perspetiva). extend = metros para fora das laterais."""
    L, W = 23.77, 10.97
    H = cv2.getPerspectiveTransform(np.array([[0, W], [0, 0], [L, 0], [L, W]], np.float32),
                                    np.array([INNER[2], INNER[3], INNER[0], INNER[1]], np.float32))
    pts = cv2.perspectiveTransform(np.array([[[L / 2, -extend]], [[L / 2, W + extend]]], np.float32), H)
    a, b = pts.reshape(-1, 2)
    return [(tuple(int(v) for v in a), tuple(int(v) for v in b))]


def logo_png(path: Path) -> None:
    """Logótipo genérico de exemplo (sem marca)."""
    img = QImage(700, 420, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor("#D4FF3A"), 16))
    p.drawEllipse(QRectF(250, 20, 200, 200))
    p.setPen(QPen(QColor("#FFFFFF"), 8))
    p.drawArc(QRectF(200, 20, 200, 200), -60 * 16, 120 * 16)
    p.drawArc(QRectF(300, 20, 200, 200), 120 * 16, 120 * 16)
    p.setPen(QColor("#FFFFFF"))
    p.setFont(QFont("DejaVu Sans", 64, QFont.Weight.Black))
    p.drawText(QRectF(0, 240, 700, 170), Qt.AlignmentFlag.AlignCenter, "TORNEIO\nEXEMPLO")
    p.end()
    img.save(str(path))


def composite(arr: np.ndarray, bg: np.ndarray) -> np.ndarray:
    a = arr[..., 3:4] / 255.0
    return (arr[..., :3] * 1.0 + bg * (1 - a)).clip(0, 255).astype(np.uint8)


def save(img: np.ndarray, name: str, width: int = 900) -> None:
    h, w = img.shape[:2]
    cv2.imwrite(str(OUT / name), cv2.resize(img, (width, int(h * width / w)), interpolation=cv2.INTER_AREA))


def grab(widget, name: str, app, size=(1600, 900)) -> None:
    widget.resize(*size)
    widget.show()
    for _ in range(6):
        app.processEvents()
        time.sleep(0.02)
    pix = widget.grab()
    if pix.width() > 900:     # cabe na janela do tutorial sem scroll horizontal
        pix = pix.scaledToWidth(900, Qt.TransformationMode.SmoothTransformation)
    pix.save(str(OUT / name))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    from broadsport.ui.style import QSS

    app.setStyleSheet(QSS)
    from broadsport.core.settings import AppSettings, save_settings
    from broadsport.core.sports import discover_sports
    from broadsport.sports.tennis.engine.scoring import A, B, PointKind
    from broadsport.sports.tennis.ui.workspace import TennisWorkspace
    from broadsport.video.engine import BroadcastEngine

    discover_sports()
    settings = AppSettings(first_run_done=True, tutorial_seen=True, check_updates=False)
    save_settings(settings)
    engine = BroadcastEngine(settings)
    logo = Path(os.environ["BROADSPORT_DATA"]) / "logo-exemplo.png"
    logo_png(logo)

    # -- menu inicial -----------------------------------------------------------------
    from broadsport.ui.main_window import MainWindow

    win = MainWindow(settings, engine)
    grab(win, "inicio-menu.png", app)

    # -- definições --------------------------------------------------------------------
    from broadsport.ui.settings_dialog import SettingsDialog

    for tab, name in (("Saídas", "definicoes-saidas.png"), ("Desempenho", "definicoes-desempenho.png"),
                      ("Entrada de vídeo", "definicoes-entrada.png")):
        d = SettingsDialog(settings, None, check_updates=lambda m: None, shortcuts_text="", tab=tab)
        grab(d, name, app, (1180, 780))
        d.close()

    # imagem de "câmara" (campo desenhado) como entrada, e o campo calibrado em cima dela
    from broadsport.tracking.court import Calibration
    from broadsport.video.base import VideoFrame

    cam = cv2.cvtColor(court_background(), cv2.COLOR_BGR2BGRA)
    engine.latest_input = lambda: VideoFrame(cam)
    corners = INNER
    net = [list(pt) for pt in net_line()[0]]
    norm = lambda pts: [[x / 1920, y / 1080] for x, y in pts]  # noqa: E731
    import broadsport.sports.tennis  # noqa: F401  (regista o campo)
    Calibration("tennis", Calibration.order_corners(norm(corners), norm(net)), norm(net), 4.0, 2.5).save()

    # -- ténis: preparação -----------------------------------------------------------------
    ws = TennisWorkspace(engine)
    ws.setObjectName("Page")
    db = ws.db
    pa = db.save_player({"first_name": "João", "last_name": "Silva", "short_name": "J. SILVA",
                         "country_code": "POR", "birth_date": "1998-04-12", "height_cm": 186, "weight_kg": 80,
                         "ranking": 42, "career_high": 30, "turned_pro": 2017, "coach": "Rui Matos",
                         "plays": "Destro"})
    pb = db.save_player({"first_name": "Lucas", "last_name": "Moreau", "short_name": "L. MOREAU",
                         "country_code": "FRA", "birth_date": "2001-09-03", "height_cm": 181, "weight_kg": 75,
                         "ranking": 57, "career_high": 51, "turned_pro": 2019, "coach": "Paul Durand",
                         "plays": "Canhoto"})
    pc = db.save_player({"first_name": "Mateo", "last_name": "Ruiz", "short_name": "M. RUIZ", "country_code": "ESP"})
    for a_, b_, hour, rnd in ((pa, pb, "15:00", "Final"), (pc, pa, "11:00", "Meias-finais")):
        ws.prep._new()
        f = ws.prep.form
        f.pick[0].set_player(db.get_player(a_))
        f.pick[1].set_player(db.get_player(b_))
        f.tournament.setCurrentText("TORNEIO EXEMPLO")
        f.round.setCurrentText(rnd)
        f.court.setText("Campo Central")
        f.scheduled.setText(hour)
        f.referee.setText("Ana Costa")
        f.c1.setText("Pedro Alves")
        ws.prep._flush()
    db.set_tournament_logo("TORNEIO EXEMPLO", str(logo))
    first = db.plans()[0]["uid"]
    ws.prep.refresh_list(first)
    tabs = ws.prep.tabs
    ws.prep._refresh_cal_preview()
    for i, name in ((0, "prep-jogo.png"), (1, "prep-base-de-dados.png"), (2, "prep-grafismos.png"),
                    (3, "prep-tracking.png"), (4, "prep-testes.png")):
        tabs.setCurrentIndex(i)
        grab(ws, name, app)
    tabs.setCurrentIndex(0)

    # -- live ---------------------------------------------------------------------------------
    ws.prep._go_live()
    live = ws.live
    live._action(A, PointKind.ACE, True)
    for side in (A, A, B, A, B, B, A, A):
        live._point(side)
    engine.overlays.take("scorebug")
    live.track_on.setChecked(True)            # mostra campo, rede, área e lados no preview
    live._tick()
    time.sleep(0.5)
    grab(ws, "live.png", app)
    live.track_on.setChecked(False)

    from broadsport.sports.tennis.ui.calibration_dialog import CalibrationDialog as _Cal

    cd = _Cal(engine, "tennis")
    grab(cd, "calibrar.png", app, (1320, 940))
    cd.close()

    from broadsport.sports.tennis.ui.correction_dialog import CorrectionDialog
    from broadsport.sports.tennis.ui.logs_dialog import LogsDialog

    live._undo()
    grab(LogsDialog(lambda: live.match, live.pres.names(), live.ops, live._after_change), "logs.png", app, (900, 600))
    grab(CorrectionDialog(lambda: live.match, live.pres.names(), live._after_change), "corrigir.png", app,
         (820, 600))

    # -- exemplos de grafismo -------------------------------------------------------------------
    bg = court_background()
    mgr = engine.overlays
    mgr.clear_all()
    time.sleep(0.6)

    def shot(oids, name, before=None):
        if before:
            before()
        for oid in oids:
            mgr.take(oid)
        time.sleep(1.6)
        arr, _ = mgr.render()
        save(composite(arr, bg), name)
        mgr.clear_all()
        time.sleep(0.7)

    live.pres.push_all(live.match)
    shot(["scorebug", "tournament_bug"], "gfx-marcador.png")
    shot(["pvp"], "gfx-pvp.png")
    shot(["player_card"], "gfx-ficha.png", lambda: live.pres.push_player_card(A, "left"))
    shot(["player_card"], "gfx-ficha-direita.png", lambda: live.pres.push_player_card(B, "right"))
    shot(["player_intro"], "gfx-apresentacao.png", lambda: live.pres.push_player_intro(A))
    shot(["matchup"], "gfx-encontro.png")
    shot(["stats"], "gfx-estatisticas.png", lambda: live.pres.push_stats(live.match))
    shot(["result"], "gfx-resultado.png")
    shot(["referee"], "gfx-arbitro.png")

    # -- editor de grafismos ------------------------------------------------------------------------
    from broadsport.sports.tennis.graphics import buttons as gbtn
    from broadsport.sports.tennis.graphics.starters import create_editable
    from broadsport.ui.template_editor import TemplateEditor

    tpl = create_editable("pvp", "tennis")
    gbtn.assign(settings, "tennis", "pvp", tpl.name)
    ed = TemplateEditor(None, sport="tennis", context=ws.prep.preview_context(), select=tpl.name)
    grab(ed, "editor.png", app, (1500, 900))
    ed.close()
    ws.shutdown()
    football_images(engine, app)
    print("Imagens em", OUT)
    for f in sorted(OUT.glob("*.png")):
        print(" ", f.name)


def football_images(engine, app) -> None:
    """Ecrãs e grafismos do futebol (equipas de exemplo, inventadas)."""
    from broadsport.sports.football.engine.match import AWAY, HOME
    from broadsport.sports.football.ui.workspace import FootballWorkspace

    engine.overlays.overlays.clear()
    ws = FootballWorkspace(engine)
    ws.setObjectName("Page")
    ws.prep.teams._examples()
    teams = ws.db.teams()
    ws.prep._new()
    f = ws.prep.form
    f.competition.setCurrentText("Liga Exemplo")
    f.round.setCurrentText("Jornada 12")
    f.date.setText("03/12/2026 20:15")
    f.lineups[0].team.setCurrentIndex(f.lineups[0].team.findData(teams[0]["id"]))
    f.lineups[1].team.setCurrentIndex(f.lineups[1].team.findData(teams[1]["id"]))
    f.lineups[1].formation.setCurrentText("4-2-3-1")
    f.lineups[1]._auto()
    for k, v in (("referee", "Artur Soares"), ("assistant1", "Paulo Reis"), ("assistant2", "Vítor Costa"),
                 ("fourth", "Hélder Malheiro"), ("var", "Tiago Martins")):
        f.off[k].setText(v)
    ws.prep._flush()
    grab(ws, "fb-preparacao.png", app)
    ws.prep.tabs.setCurrentIndex(1)
    grab(ws, "fb-equipas.png", app)
    ws.prep.tabs.setCurrentIndex(0)
    ws.prep._go_live()
    live = ws.live
    m = live.match
    live._toggle_clock()
    m.clock.set_elapsed(60 * 23 + 12)
    live.panels[HOME].players.setCurrentRow(9)
    live.mark(HOME, "goal")
    m.clock.set_elapsed(60 * 31)
    live.panels[AWAY].players.setCurrentRow(4)
    live.mark(AWAY, "yellow")
    live.mark(AWAY, "foul")
    ev = m.add("sub", AWAY, m.on_pitch(AWAY)[10], m.bench_available(AWAY)[2])
    live.pres.push_event(m, ev)
    for k in (HOME, AWAY, HOME, HOME):
        m.add("corner", k)
        m.add("shot_on" if k == HOME else "shot", k)
    m.set_possession(HOME)
    m.clock.set_elapsed(60 * 40)
    m.set_possession(AWAY)
    m.clock.set_elapsed(60 * 46 + 20)
    m.set_possession(HOME)
    live._after_change()
    engine.overlays.take("scorebug")
    time.sleep(0.4)
    grab(ws, "fb-live.png", app)

    bg = np.zeros((1080, 1920, 3), np.uint8)           # relvado (plano geral de futebol)
    for k in range(12):
        bg[k * 90:(k + 1) * 90] = (58, 128, 52) if k % 2 else (52, 116, 46)
    cv2.line(bg, (0, 640), (1920, 520), (220, 230, 220), 4)
    mgr = engine.overlays
    mgr.clear_all()
    time.sleep(0.5)

    def shot(oids, name, before=None, style="detalhado"):
        live.pres.style = style
        live.pres.push_all(m)
        if before:
            before()
        for oid in oids:
            mgr.take(oid)
        time.sleep(1.4)
        arr, _ = mgr.render()
        save(composite(arr, bg), name)
        mgr.clear_all()
        time.sleep(0.6)

    shot(["match_intro"], "fb-gfx-apresentacao.png")
    shot(["lineup"], "fb-gfx-onze.png", lambda: live.pres.push_lineup(m, AWAY))
    shot(["lineup"], "fb-gfx-onze-simples.png", lambda: live.pres.push_lineup(m, HOME), "simples")
    full = ws.db.get_player(m.lineups[HOME]["starting"][9]["id"])
    shot(["player"], "fb-gfx-jogador.png", lambda: live.pres.push_player(m, HOME, m.lineups[HOME]["starting"][9],
                                                                         full))
    shot(["player"], "fb-gfx-jogador-simples.png",
         lambda: live.pres.push_player(m, HOME, m.lineups[HOME]["starting"][9], full), "simples")
    goal = next(e for e in m.events if e.kind == "goal")
    card = next(e for e in m.events if e.kind == "yellow")
    shot(["scorebug", "goal"], "fb-gfx-golo.png", lambda: live.pres.push_event(m, goal))
    shot(["scorebug", "card"], "fb-gfx-cartao.png", lambda: live.pres.push_event(m, card))
    shot(["substitution"], "fb-gfx-substituicao.png", lambda: live.pres.push_event(m, ev))
    shot(["result"], "fb-gfx-resultado.png")
    shot(["stats"], "fb-gfx-estatisticas.png")
    shot(["officials"], "fb-gfx-arbitragem.png")
    shot(["scorebug", "var"], "fb-gfx-var.png", lambda: mgr.get("var").update_data(check="Possível penálti"))
    for k, ok in ((HOME, True), (AWAY, True), (HOME, True), (AWAY, False), (HOME, False)):
        m.add("shootout_goal" if ok else "shootout_miss", k)
    shot(["shootout"], "fb-gfx-penaltis.png")
    ws.shutdown()


if __name__ == "__main__":
    main()
