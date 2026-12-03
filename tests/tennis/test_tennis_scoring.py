import pytest

from broadsport.sports.tennis.engine.scoring import A, B, PRESETS, MatchFormat, PointKind, TennisMatch
from broadsport.sports.tennis.engine.stats import compute_stats, stat_table


def win_game(m: TennisMatch, side: int):
    for _ in range(4):
        m.add_point(side)


def win_games(m, side, n):
    for _ in range(n):
        win_game(m, side)


def test_point_labels_and_deuce():
    m = TennisMatch()
    assert m.point_labels() == ("0", "0")
    m.add_point(A)
    assert m.point_labels() == ("15", "0")
    m.add_point(A); m.add_point(A)
    assert m.point_labels() == ("40", "0")
    m.add_point(B); m.add_point(B); m.add_point(B)
    assert m.point_labels() == ("40", "40") and m.game_status() == "deuce"
    m.add_point(B)
    assert m.point_labels() == ("40", "AD") and m.game_status() == "advantage"
    m.add_point(A)
    assert m.game_status() == "deuce"
    m.add_point(A); m.add_point(A)
    assert m.current_set.games == [1, 0]
    assert m.point_labels() == ("0", "0")


def test_server_alternates_each_game():
    m = TennisMatch(first_server=A)
    assert m.server == A
    win_game(m, A)
    assert m.server == B
    win_game(m, A)
    assert m.server == A


def test_deciding_point_no_ad():
    m = TennisMatch(PRESETS["doubles_atp"])
    for _ in range(3):
        m.add_point(A); m.add_point(B)
    assert m.game_status() == "deciding_point"
    assert m.break_point_for() == B  # A serve, B tem ponto decisivo = break point
    m.add_point(B)
    assert m.current_set.games == [0, 1]


def test_set_6_4_and_ends_change():
    m = TennisMatch(a_on_near_side=True)
    assert m.player_on_near_side == A
    win_game(m, A)                     # 1-0 -> muda
    assert m.player_on_near_side == B
    win_game(m, B)                     # 1-1 -> não muda
    assert m.player_on_near_side == B
    win_game(m, A)                     # 2-1 -> muda
    assert m.player_on_near_side == A
    for _ in range(3):
        win_game(m, B); win_game(m, A)  # chega a 5-4
    assert m.current_set.games == [5, 4]
    win_game(m, A)
    assert m.sets[0].winner == A and m.sets[0].games == [6, 4]
    assert m.sets_won(A) == 1
    assert len(m.sets) == 2


def test_7_5_needs_two_games_margin():
    m = TennisMatch()
    for _ in range(5):
        win_game(m, A); win_game(m, B)
    assert m.current_set.games == [5, 5]
    win_game(m, A)
    assert m.current_set.games == [6, 5] and m.current_set.winner is None
    win_game(m, A)
    assert m.sets[0].games == [7, 5] and m.sets[0].winner == A


def reach_6_6(m):
    for _ in range(6):
        win_game(m, A); win_game(m, B)


def test_tiebreak_7_points_and_serving_order():
    m = TennisMatch(first_server=A)
    reach_6_6(m)
    assert m.in_tiebreak and m.game_status() == "tiebreak"
    # depois de 12 jogos o servidor volta a ser A
    first = m.server
    assert first == A
    m.add_point(A)            # 1 ponto do primeiro servidor
    assert m.server == B
    m.add_point(A)
    assert m.server == B      # B serve 2 pontos
    m.add_point(A)
    assert m.server == A
    for _ in range(4):
        m.add_point(A)
    assert m.sets[0].games == [7, 6] and m.sets[0].tiebreak == [7, 0]
    # quem recebeu primeiro no tie-break (B) serve o primeiro jogo do set seguinte
    assert m.server == B
    assert m.score_line() == "7-6(0)"


def test_tiebreak_needs_two_points():
    m = TennisMatch()
    reach_6_6(m)
    for _ in range(6):
        m.add_point(A); m.add_point(B)
    assert m.point_labels() == ("6", "6")
    m.add_point(A)
    assert m.in_tiebreak
    m.add_point(A)
    assert m.sets[0].tiebreak == [8, 6]


def test_tiebreak_end_change_every_6_points():
    m = TennisMatch(a_on_near_side=True)
    reach_6_6(m)
    near = m.player_on_near_side
    for i in range(6):
        m.add_point(A if i % 2 else B)
    assert m.player_on_near_side != near


def test_grand_slam_final_set_super_tiebreak():
    m = TennisMatch(PRESETS["slam_women"])
    win_games(m, A, 6)  # 6-0
    win_games(m, B, 6)  # 0-6
    assert m.is_final_set
    reach_6_6(m)
    assert m.in_tiebreak and m.tiebreak_target == 10
    for _ in range(7):
        m.add_point(A)
    assert not m.finished
    for _ in range(3):
        m.add_point(A)
    assert m.finished and m.winner == A
    assert m.score_line() == "6-0 0-6 7-6(0)"


def test_match_tiebreak_replaces_final_set():
    m = TennisMatch(PRESETS["doubles_atp"])
    win_games(m, A, 6)
    win_games(m, B, 6)
    assert m.in_tiebreak and m.current_set.match_tiebreak and m.tiebreak_target == 10
    for _ in range(9):
        m.add_point(B)
    assert m.highlight() == ("MATCH POINT", B)
    m.add_point(B)
    assert m.finished and m.winner == B
    assert m.score_line() == "6-0 0-6 [0-10]"


def test_final_set_advantage_no_tiebreak():
    fmt = MatchFormat(best_of=1, final_set="advantage")
    m = TennisMatch(fmt)
    reach_6_6(m)
    assert not m.in_tiebreak
    win_game(m, A); win_game(m, B); win_game(m, A); win_game(m, A)
    assert m.finished and m.sets[0].games == [9, 7]


def test_best_of_five():
    m = TennisMatch(PRESETS["slam_men"])
    for _ in range(2):
        win_games(m, A, 6)
    assert not m.finished
    win_games(m, A, 5)
    assert m.highlight() == ("MATCH POINT", A) or m.match_point_for() is None
    win_game(m, A)
    assert m.finished and m.sets_won(A) == 3


def test_break_set_match_point_highlights():
    m = TennisMatch(PRESETS["one_set"], first_server=A)
    for _ in range(3):
        m.add_point(B)
    assert m.highlight() == ("BREAK POINT", B)
    m.add_point(B)
    win_games(m, B, 4)   # B 5-0
    assert m.current_set.games == [0, 5]
    for _ in range(3):
        m.add_point(B)
    assert m.highlight() == ("MATCH POINT", B)


def test_undo_restores_everything():
    m = TennisMatch()
    win_games(m, A, 5)
    m.add_point(B)
    snapshot = m.to_dict()
    m.add_point(A)
    m.undo()
    active = [r for r in m.to_dict()["records"] if not r["deleted"]]
    assert active == snapshot["records"]
    assert m.to_dict()["records"][-1]["deleted"]          # o ponto desfeito fica nos LOGS
    assert m.current_set.games == [5, 0]
    assert m.point_labels() == ("0", "15")


def test_serialization_roundtrip():
    m = TennisMatch(PRESETS["slam_men"], first_server=B)
    win_games(m, A, 3)
    m.add_point(B, kind=PointKind.WINNER)
    m2 = TennisMatch.from_dict(m.to_dict())
    assert m2.score_line() == m.score_line()
    assert m2.point_labels() == m.point_labels()
    assert m2.server == m.server


def test_validation():
    m = TennisMatch(first_server=A)
    with pytest.raises(ValueError):
        m.add_point(B, kind=PointKind.ACE)
    with pytest.raises(ValueError):
        m.add_point(A, kind=PointKind.DOUBLE_FAULT)


def test_stats():
    m = TennisMatch(first_server=A)
    m.add_point(A, kind=PointKind.ACE)
    m.add_point(B, kind=PointKind.DOUBLE_FAULT)
    m.add_point(A, serve=2, kind=PointKind.WINNER)
    m.add_point(B, kind=PointKind.OUT)       # A pôs fora
    m.add_point(B)
    m.add_point(B)                           # 40-40... B: DF, out, normal, normal -> B ganha? conta: A 2, B 4
    a, b = compute_stats(m)
    assert a.aces == 1 and a.double_faults == 1 and a.winners == 1 and a.balls_out == 1
    assert a.service_points == 6
    assert a.first_serves_in == 4            # 6 pontos - DF - 1 de 2.º serviço
    assert b.break_point_chances >= 1 and b.break_points_converted == 1
    assert a.service_games_played == 1 and a.service_games_won == 0
    table = dict((r[0], (r[1], r[2])) for r in stat_table(m))
    assert table["Ases"] == ("1", "0")
    assert table["Bolas fora"] == ("1", "0")


def test_atp_profile_from_copied_text():
    from broadsport.sports.tennis.data.atp import parse_profile_text

    copied = ('{"LastName":"Borges","FirstName":"Nuno","BirthCity":"Maia, Portugal","Coach":"Hugo Anao, Rui Machado",'
              '"BirthDate":"1997-02-19T00:00:00","NatlId":"POR","HeightCm":185,"WeightKg":78,'
              '"PlayHand":{"Id":"R","Description":"Right-Handed"},"BackHand":{"Id":"2","Description":"Two-Handed"},'
              '"ProYear":2019,"SglRank":41,"SglHiRank":30,"SglCareerTitles":1,'
              '"ScRelativeUrlPlayerProfile":"/en/players/nuno-borges/bt72/overview"}')
    p = parse_profile_text("lixo antes " + copied + " lixo depois")
    assert p["atp_id"] == "bt72" and p["first_name"] == "Nuno" and p["last_name"] == "Borges"
    assert p["country_code"] == "POR" and p["birth_date"] == "1997-02-19" and p["height_cm"] == 185
    assert p["plays"] == "Destro" and p["backhand"] == "Duas mãos" and p["ranking"] == 41 and p["career_high"] == 30


def test_operator_corrections():
    from broadsport.sports.tennis.engine.scoring import PointKind
    from broadsport.sports.tennis.engine.stats import compute_stats

    m = TennisMatch()
    m.add_point(A)
    m.add_point(B)
    m.add_point(A)
    assert m.point_labels() == ("30", "15")
    assert m.remove_last_point_of(B)                 # o ponto do B foi engano
    assert m.point_labels() == ("30", "0")
    m.add_correction_point(B)
    assert m.point_labels() == ("30", "15")
    assert compute_stats(m)[1].total_points_won == 0   # correção não entra nas estatísticas
    m.add_game(B)
    assert m.current_set.games == [0, 1] and m.point_labels() == ("0", "0")
    for _ in range(3):
        m.add_game(A)
    assert m.current_set.games == [3, 1]
    assert m.remove_game(B)
    assert m.current_set.games == [3, 0]
    m.add_point(A, kind=PointKind.ACE) if m.server == A else m.add_point(B, kind=PointKind.ACE)
    i = len(m.records) - 1
    m.swap_record_winner(i)
    assert m.records[i].kind == "normal"
    h = m.history()
    assert len(h) == len(m.active_indexes()) and h[-1]["games"].startswith("3-0")
    m.delete_record(i)
    assert m.point_labels() == ("0", "0")


def test_logs_delete_and_restore_points_and_faults():
    m = TennisMatch()
    m.add_point(A, serve=2)        # houve falta no 1.º serviço
    m.add_point(B)
    m.add_point(A)
    m.delete_record(1)
    assert m.point_labels() == ("30", "0")
    m.restore_record(1)
    assert m.point_labels() == ("30", "15")
    m.delete_fault(0)
    assert m.records[0].serve == 1 and m.records[0].fault_deleted
    m.restore_fault(0)
    assert m.records[0].serve == 2
    back = TennisMatch.from_dict(m.to_dict())
    back.delete_record(2)
    assert TennisMatch.from_dict(back.to_dict()).point_labels() == ("15", "15")
