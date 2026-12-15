import chess

from xadrez3d.analysis.perigo import Perigo
from xadrez3d.analysis.taticas import taticas_do_lance
from xadrez3d.tutor.iniciante import (
    destinos,
    dica_nivel_1,
    dica_nivel_2,
    dica_nivel_3,
    texto_aviso,
    texto_destinos,
    texto_tatica,
)

M = chess.Move.from_uci
FEN_ROQUE = "r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"
FEN_EN_PASSANT = "rnbqkbnr/1pp1pppp/p7/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3"


def test_destinos_do_rei_mostram_o_roque():
    b = chess.Board(FEN_ROQUE)
    textos = [d.texto for d in destinos(b, chess.E1)]
    assert "g1: roque pequeno (o rei vai para g1 e a torre de h1 para f1)" in textos
    assert "f1" in textos and "e2" in textos


def test_destinos_do_peao_mostram_en_passant():
    b = chess.Board(FEN_EN_PASSANT)
    textos = [d.texto for d in destinos(b, chess.E5)]
    assert "d6: en passant: captura o peão de d5" in textos
    assert "e6" in textos


def test_promocao_aparece_uma_vez_como_dama():
    b = chess.Board("8/4P1k1/8/8/8/8/6K1/8 w - - 0 1")
    [d] = destinos(b, chess.E7)
    assert d.lance == M("e7e8q")
    assert "o peão vira dama" in d.texto and "e8=N" in d.texto


def test_destino_com_captura_e_xeque():
    b = chess.Board("4k3/8/8/1N6/8/8/8/4K3 w - - 0 1")
    b.set_piece_at(chess.C7, chess.Piece(chess.PAWN, chess.BLACK))
    textos = [d.texto for d in destinos(b, chess.B5)]
    assert "c7: captura o peão, xeque" in textos


def test_texto_destinos_tem_cabecalho_e_instrucao():
    linhas = texto_destinos(chess.Board(), chess.G1)
    assert linhas[0] == "O cavalo em g1 pode ir para:"
    assert linhas[1:3] == ["  f3", "  h3"]
    assert linhas[-1].startswith("Digite a casa de destino")


def test_peca_cravada_explica_por_que_nao_mexe():
    b = chess.Board("4k3/8/2n5/1B6/8/8/8/4K3 b - - 0 1")
    [linha] = texto_destinos(b, chess.C6)
    assert linha.startswith("O cavalo em c6 não tem lances agora.")
    assert "cravada" in linha


def test_aviso_de_dama_pendurada():
    b = chess.Board()
    for san in ("e4", "e5", "Qh5", "Nc6"):
        b.push_san(san)
    perigo = Perigo("peca_pendurada", M("e8f7"), chess.F7, chess.QUEEN)
    texto = texto_aviso(b, M("h5f7"), perigo)
    assert texto == (
        "Tem certeza? Esse lance deixa sua dama em f7 sem defesa: "
        "o adversário pode capturá-la com Kxf7."
    )


def test_aviso_de_mate():
    b = chess.Board()
    for san in ("f3", "e5"):
        b.push_san(san)
    texto = texto_aviso(b, M("g2g4"), Perigo("mate_permitido", M("d8h4")))
    assert texto == "Tem certeza? Depois desse lance o adversário consegue dar xeque-mate com Qh4#."


def test_aviso_posicional_com_a_perda():
    b = chess.Board()
    texto = texto_aviso(b, M("a2a4"), Perigo("posicional", None, perda_cp=250))
    assert texto == "Tem certeza? A análise acha esse lance ruim: ele perde cerca de 2,5 peões."


def test_dicas_em_tres_niveis():
    b = chess.Board("r3k3/8/8/1N6/8/8/8/4K3 w - - 0 1")
    melhor = M("b5c7")
    assert dica_nivel_1(b, melhor) == "Olhe para o seu cavalo em b5."
    nivel_2 = dica_nivel_2(b, melhor, taticas_do_lance(b, melhor))
    assert "garfo" in nivel_2 and "Nc7" not in nivel_2
    assert dica_nivel_3(b, melhor).startswith("Jogue Nc7+")


def test_dica_nivel_2_por_tipo_de_ideia():
    assert "xeque-mate" in dica_nivel_2(chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"), M("a1a8"))
    assert "roque" in dica_nivel_2(chess.Board(FEN_ROQUE), M("e1g1"))
    captura = chess.Board("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1")
    assert "ganhar material" in dica_nivel_2(captura, M("d1d5"))
    assert "melhore a posição" in dica_nivel_2(chess.Board(), M("g1f3"))


def test_texto_tatica_seu_e_do_adversario():
    antes = chess.Board("r3k3/8/8/1N6/8/8/8/4K3 w - - 0 1")
    [t] = taticas_do_lance(antes, M("b5c7"))
    depois = antes.copy()
    depois.push(M("b5c7"))
    assert texto_tatica(depois, t, sua=True).startswith("Boa: garfo! O cavalo em c7 ataca")
    assert texto_tatica(depois, t, sua=False).startswith("Cuidado: garfo!")


def test_texto_da_cravada_concorda_no_genero():
    antes = chess.Board("4k3/8/2n5/8/8/8/8/4KB2 w - - 0 1")
    [t] = taticas_do_lance(antes, M("f1b5"))
    depois = antes.copy()
    depois.push(M("f1b5"))
    assert texto_tatica(depois, t, sua=True) == (
        "Boa: cravada! O bispo em b5 crava o cavalo em c6: ele não pode sair, "
        "porque deixaria o rei em e8 em xeque."
    )


def test_destinos_para_quem_clica():
    linhas = texto_destinos(
        chess.Board("8/4P1k1/8/8/8/8/6K1/8 w - - 0 1"), chess.E7, digitando=False
    )
    assert linhas[1] == "  e8: promoção: o peão vira dama, torre, bispo ou cavalo (você escolhe)"
    assert linhas[-1] == "Clique no destino (ou em outra peça sua)."
    assert not any("digite" in linha.lower() for linha in linhas)
