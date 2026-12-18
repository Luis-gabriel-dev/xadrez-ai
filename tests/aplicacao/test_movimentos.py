import chess

from xadrez3d.aplicacao.movimentos import movimentos_do_lance

M = chess.Move.from_uci


def test_movimentos_de_lance_simples_e_captura():
    b = chess.Board()
    assert movimentos_do_lance(b, M("e2e4")) == ([(chess.E2, chess.E4)], None)
    b = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")
    assert movimentos_do_lance(b, M("e4d5")) == ([(chess.E4, chess.D5)], chess.D5)


def test_movimentos_do_roque():
    b = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert movimentos_do_lance(b, M("e1g1")) == ([(chess.E1, chess.G1), (chess.H1, chess.F1)], None)
    assert movimentos_do_lance(b, M("e1c1")) == ([(chess.E1, chess.C1), (chess.A1, chess.D1)], None)
    b.turn = chess.BLACK
    assert movimentos_do_lance(b, M("e8g8")) == ([(chess.E8, chess.G8), (chess.H8, chess.F8)], None)


def test_movimentos_do_en_passant():
    b = chess.Board("rnbqkbnr/1pp1pppp/p7/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3")
    assert movimentos_do_lance(b, M("e5d6")) == ([(chess.E5, chess.D6)], chess.D5)
