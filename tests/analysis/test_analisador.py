import chess
import pytest

from xadrez3d.analysis.analisador import (
    LIMITE_NOTA,
    Limiares,
    analisar_lances_ia,
    calcular_perda,
    tipo_do_erro,
)
from xadrez3d.analysis.avaliador import MATE_CP, Avaliacao

from .avaliador_falso import AvaliadorFalso

M = chess.Move.from_uci


@pytest.mark.parametrize(
    "perda,categoria",
    [
        (0, None),
        (49, None),
        (50, "imprecisao"),
        (99, "imprecisao"),
        (100, "erro"),
        (299, "erro"),
        (300, "erro_grave"),
        (5000, "erro_grave"),
    ],
)
def test_categorias(perda, categoria):
    assert Limiares().categoria(perda) == categoria


def test_perda_do_ponto_de_vista_da_ia():
    antes, depois = Avaliacao(-50, M("e7e5")), Avaliacao(300, None)  # notas das brancas
    assert calcular_perda(M("a7a6"), antes, depois, chess.BLACK) == 350
    assert calcular_perda(M("a7a6"), Avaliacao(50, None), Avaliacao(-300, None), chess.WHITE) == 350


def test_jogar_o_melhor_lance_nao_tem_perda():
    assert (
        calcular_perda(M("e2e4"), Avaliacao(80, M("e2e4")), Avaliacao(20, None), chess.WHITE) == 0
    )


def test_perda_nunca_negativa():
    assert calcular_perda(M("a2a3"), Avaliacao(0, M("e2e4")), Avaliacao(90, None), chess.WHITE) == 0


def test_notas_limitadas_em_posicao_ganha():
    # De +1500 para +900: continua ganho, perda limitada a 100.
    perda = calcular_perda(M("a2a3"), Avaliacao(1500, M("e2e4")), Avaliacao(900, None), chess.WHITE)
    assert perda == LIMITE_NOTA - 900


def test_mate_convertido_nao_quebra_a_conta():
    perda = calcular_perda(
        M("a2a3"), Avaliacao(MATE_CP - 3, M("d1h5")), Avaliacao(-(MATE_CP - 2), None), chess.WHITE
    )
    assert perda == 2 * LIMITE_NOTA


# ---------------------------------------------------------------------- tipos


def test_tipo_mate_nao_visto():
    b = chess.Board("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")
    t = tipo_do_erro(b, M("g1f1"), Avaliacao(MATE_CP - 1, M("d1d8")), Avaliacao(0, None))
    assert t == "mate_nao_visto"


def test_tipo_mate_permitido():
    b = chess.Board()
    t = tipo_do_erro(b, M("f2f3"), Avaliacao(30, M("e2e4")), Avaliacao(-(MATE_CP - 2), M("e7e5")))
    assert t == "mate_permitido"


def test_tipo_peca_pendurada():
    # Bc4-a6?? deixa o bispo onde o peão b7 captura e nada o defende.
    b = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/2B1P3/8/PPPP1PPP/RNBQK1NR w KQkq - 0 3")
    t = tipo_do_erro(b, M("c4a6"), Avaliacao(40, M("g1f3")), Avaliacao(-300, M("b7a6")))
    assert t == "peca_pendurada"


def test_tipo_troca_ruim():
    # Cavalo em d5 defendido pelo peão e4, mas o peão c6 o captura: perde peça por peão.
    b = chess.Board("4k3/8/2p5/8/4P3/2N5/8/4K3 w - - 0 1")
    t = tipo_do_erro(b, M("c3d5"), Avaliacao(100, M("e1d2")), Avaliacao(-150, M("c6d5")))
    assert t == "troca_ruim"


def test_tipo_garfo_de_cavalo_rei_e_dama():
    # Qc1?? deixa ...Nd3+ atacar o rei em e1 e a dama em c1 ao mesmo tempo.
    b = chess.Board("4k3/8/8/4n3/8/8/1Q6/4K3 w - - 0 1")
    t = tipo_do_erro(b, M("b2c1"), Avaliacao(800, M("b2e5")), Avaliacao(-100, M("e5d3")))
    assert t == "garfo_sofrido"


def test_tipo_garfo_de_peao():
    # Ke2?? deixa ...d4 atacar o cavalo em c3 e o bispo em e3.
    b = chess.Board("4k3/8/8/3p4/8/2N1B3/8/4K3 w - - 0 1")
    t = tipo_do_erro(b, M("e1e2"), Avaliacao(500, M("c3d5")), Avaliacao(150, M("d5d4")))
    assert t == "garfo_sofrido"


def test_resposta_ilegal_vira_posicional():
    b = chess.Board()
    assert tipo_do_erro(b, M("a2a3"), Avaliacao(30, M("e2e4")), Avaliacao(-80, M("e2e4"))) == (
        "posicional"
    )


# ---------------------------------------------------------------------- partida inteira


def partida(*sans: str) -> chess.Board:
    b = chess.Board()
    for s in sans:
        b.push_san(s)
    return b


def test_analisa_so_os_lances_da_ia():
    b = partida("e4", "e5", "Nf3", "Nc6")
    av = AvaliadorFalso()
    analisados = analisar_lances_ia(b, chess.BLACK, av)
    assert [a.lance for a in analisados] == [M("e7e5"), M("b8c6")]
    assert [a.meio_lance for a in analisados] == [1, 3]
    assert all(a.categoria is None for a in analisados)


def test_cada_posicao_avaliada_uma_vez():
    b = partida("e4", "e5", "Nf3", "Nc6", "Bb5", "a6")
    av = AvaliadorFalso()
    analisar_lances_ia(b, chess.WHITE, av)
    assert av.chamadas == 6  # posições antes dos 3 lances das brancas + depois de cada um


def test_acha_erro_grave_da_ia():
    # A IA (pretas) responde 1.e4 com 1...f6 e 2.d4 com 2...g5??, permitindo Qh5#.
    b = partida("e4", "f6", "d4", "g5")
    av = AvaliadorFalso()
    antes = partida("e4", "f6", "d4")
    av.definir(antes, 150, "e7e6")
    av.definir(partida("e4", "f6", "d4", "g5"), MATE_CP - 1, "d1h5")
    [primeiro, segundo] = analisar_lances_ia(b, chess.BLACK, av)
    assert primeiro.categoria is None
    assert segundo.lance == M("g7g5")
    assert segundo.categoria == "erro_grave"
    assert segundo.tipo == "mate_permitido"
    assert segundo.melhor_lance == M("e7e6")
    assert segundo.fen == antes.fen()


def test_partida_que_comeca_de_fen():
    b = chess.Board("4k3/8/4p3/3p4/8/8/8/3QK3 w - - 0 1")
    b.push_uci("d1d5")
    b.push_uci("e6d5")
    av = AvaliadorFalso()
    av.definir(chess.Board("4k3/8/4p3/3p4/8/8/8/3QK3 w - - 0 1"), 200, "e1e2")
    b2 = chess.Board("4k3/8/4p3/3Q4/8/8/8/4K3 b - - 0 1")
    av.definir(b2, -900, "e6d5")
    [a] = analisar_lances_ia(b, chess.WHITE, av)
    assert a.categoria == "erro_grave"
    assert a.tipo == "peca_pendurada"


def test_analisar_partida_inclui_as_duas_cores_com_notas_e_resposta():
    from xadrez3d.analysis.analisador import analisar_partida

    # A IA (pretas) erra com 2...g5?? e o jogador (brancas) não vê o mate: 3.Nf3?.
    b = partida("e4", "f6", "d4", "g5", "Nf3")
    av = AvaliadorFalso()
    av.definir(partida("e4", "f6", "d4"), 150, "e7e6")
    av.definir(partida("e4", "f6", "d4", "g5"), MATE_CP - 1, "d1h5")
    av.definir(partida("e4", "f6", "d4", "g5", "Nf3"), 200, "e7e5")
    lances = analisar_partida(b, av)
    assert [a.cor for a in lances] == [chess.WHITE, chess.BLACK] * 2 + [chess.WHITE]
    g5, nf3 = lances[3], lances[4]
    assert (g5.nota_antes, g5.nota_depois) == (-150, -(MATE_CP - 1))
    assert g5.resposta == M("d1h5") and g5.categoria == "erro_grave"
    assert nf3.cor == chess.WHITE and nf3.tipo == "mate_nao_visto"
    assert nf3.melhor_lance == M("d1h5") and nf3.resposta == M("e7e5")
