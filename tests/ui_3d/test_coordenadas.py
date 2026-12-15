import chess
import pytest

from xadrez3d.ui_3d.coordenadas import casa_para_pos, movimentos_do_lance, pos_para_casa
from xadrez3d.ui_3d.orbita import Orbita

M = chess.Move.from_uci


def test_cantos():
    assert casa_para_pos(chess.A1) == (0.0, 0.0, 0.0)
    assert casa_para_pos(chess.H1) == (7.0, 0.0, 0.0)
    assert casa_para_pos(chess.A8) == (0.0, 0.0, 7.0)
    assert casa_para_pos(chess.H8) == (7.0, 0.0, 7.0)


def test_ida_e_volta_em_todas_as_casas():
    for casa in chess.SQUARES:
        x, _, z = casa_para_pos(casa)
        assert pos_para_casa(x, z) == casa
        assert pos_para_casa(x + 0.45, z - 0.45) == casa  # qualquer ponto dentro da casa


@pytest.mark.parametrize("x,z", [(-0.6, 0), (7.6, 3), (3, -0.6), (3, 7.6)])
def test_fora_do_tabuleiro(x, z):
    assert pos_para_casa(x, z) is None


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


def test_orbita_comeca_atras_de_cada_cor():
    x, y, z = Orbita.para_cor(chess.WHITE).posicao()
    assert z < 0 and y > 0 and x == pytest.approx(3.5)
    x, y, z = Orbita.para_cor(chess.BLACK).posicao()
    assert z > 7 and x == pytest.approx(3.5)


def test_orbita_respeita_os_limites():
    o = Orbita()
    o.girar(0, 10)  # puxar muito para baixo
    assert o.vertical == o.min_vertical
    o.girar(0, -10)
    assert o.vertical == o.max_vertical
    for _ in range(100):
        o.zoom(1)
    assert o.distancia == o.min_distancia
    for _ in range(100):
        o.zoom(-1)
    assert o.distancia == o.max_distancia
    assert o.posicao()[1] > 0  # nunca passa por baixo do tabuleiro


def test_orbita_virar():
    o = Orbita.para_cor(chess.WHITE)
    o.virar()
    assert o.horizontal == 180
    o.girar(1.8, 0)  # 360 graus com a sensibilidade padrão
    assert o.horizontal == pytest.approx(180)


@pytest.mark.parametrize("horizontal", [0, 45, 90, 180, 270])
@pytest.mark.parametrize("vertical", [20, 55, 85])
def test_rotacao_aponta_para_o_centro(horizontal, vertical):
    # A direção "para a frente" da câmera, com a rotação do Ursina (inclinação em x, giro
    # em y), tem de ir da posição da câmera até o centro do tabuleiro.
    import math

    o = Orbita(horizontal=horizontal, vertical=vertical)
    rx, ry, _ = (math.radians(a) for a in o.rotacao())
    frente = (math.cos(rx) * math.sin(ry), -math.sin(rx), math.cos(rx) * math.cos(ry))
    x, y, z = o.posicao()
    alvo = (3.5 - x, 0 - y, 3.5 - z)
    norma = math.dist(alvo, (0, 0, 0))
    for a, b in zip(frente, alvo, strict=True):
        assert a == pytest.approx(b / norma, abs=1e-9)
