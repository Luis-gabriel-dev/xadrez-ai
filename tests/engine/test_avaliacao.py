import chess

from xadrez3d.engine.avaliacao import FASE_MAXIMA, avaliar, avaliar_brancas, fase


def test_posicao_inicial_e_equilibrada():
    assert avaliar_brancas(chess.Board()) == 0


def test_sinal_segue_quem_joga():
    b = chess.Board("4k3/8/8/8/8/8/8/3QK3 w - - 0 1")  # brancas com dama a mais
    assert avaliar(b) > 800
    b.turn = chess.BLACK
    assert avaliar(b) < -800


def test_espelhar_inverte_a_nota():
    fen = "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"
    b = chess.Board(fen)
    assert avaliar_brancas(b) == -avaliar_brancas(b.mirror())


def test_cavalo_no_centro_vale_mais_que_no_canto():
    centro = chess.Board("4k3/8/8/8/3N4/8/8/4K3 w - - 0 1")
    canto = chess.Board("4k3/8/8/8/8/8/8/N3K3 w - - 0 1")
    assert avaliar_brancas(centro) > avaliar_brancas(canto)


def test_fase_do_jogo():
    assert fase(chess.Board()) == FASE_MAXIMA
    assert fase(chess.Board("4k3/pppp4/8/8/8/8/PPPP4/4K3 w - - 0 1")) == 0


def test_rei_centralizado_e_bom_no_final_e_ruim_no_meio_jogo():
    final_centro = chess.Board("8/8/8/3K4/8/8/8/7k w - - 0 1")
    final_canto = chess.Board("8/8/8/8/8/8/8/K6k w - - 0 1")
    assert avaliar_brancas(final_centro) > avaliar_brancas(final_canto)

    meio_rocado = chess.Board("rnbq1rk1/pppppppp/8/8/8/8/PPPPPPPP/RNBQ1RK1 w - - 0 1")
    meio_exposto = chess.Board("rnbq1rk1/pppppppp/8/8/3K4/8/PPPPPPPP/RNBQ1R2 w - - 0 1")
    assert avaliar_brancas(meio_rocado) > avaliar_brancas(meio_exposto)


def test_mopup_prefere_rei_adversario_na_borda():
    # Dama contra rei sozinho: rei preto encurralado no canto vale mais para as brancas.
    no_canto = chess.Board("k7/8/2K5/8/8/8/8/3Q4 w - - 0 1")
    no_centro = chess.Board("8/8/2K5/4k3/8/8/8/3Q4 w - - 0 1")
    assert avaliar_brancas(no_canto) > avaliar_brancas(no_centro)
