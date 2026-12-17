import random
import time

import chess

from xadrez3d.engine.motor import escolher_lance
from xadrez3d.engine.niveis import NIVEIS
from xadrez3d.engine.tempo import MINIMO_S, com_relogio, limite_pelo_relogio


def test_limite_e_uma_fatia_do_que_sobra_mais_o_incremento():
    assert limite_pelo_relogio(600, 0) == 20
    assert limite_pelo_relogio(600, 5) == 24
    assert limite_pelo_relogio(4, 10) == 2  # nunca mais que a metade do que sobra
    assert limite_pelo_relogio(0.01) == MINIMO_S


def test_com_relogio_respeita_o_limite_menor():
    assert com_relogio(NIVEIS[4], 600).limite_tempo_s == 20
    assert com_relogio(NIVEIS[5], 600).limite_tempo_s == 5.0  # o nível 5 já para em 5 s
    assert com_relogio(NIVEIS[5], 30).limite_tempo_s == 1.0
    assert com_relogio(NIVEIS[4], 600).profundidade == NIVEIS[4].profundidade


def test_ia_com_pouco_tempo_joga_rapido():
    b = chess.Board("r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R1BQ1RK1 w - - 0 8")
    params = com_relogio(NIVEIS[5], restante_s=3)
    inicio = time.monotonic()
    lance = escolher_lance(b, params, random.Random(0))
    assert lance in b.legal_moves
    assert time.monotonic() - inicio < 1.5
