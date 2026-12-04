import chess

from xadrez3d.ui_terminal.desenho import desenhar_tabuleiro


def test_inicial_do_lado_das_brancas():
    linhas = desenhar_tabuleiro(chess.Board()).splitlines()
    assert linhas[0].split() == list("abcdefgh")
    assert linhas[1] == " 8 ♜ ♞ ♝ ♛ ♚ ♝ ♞ ♜ 8"
    assert linhas[8] == " 1 ♖ ♘ ♗ ♕ ♔ ♗ ♘ ♖ 1"


def test_do_lado_das_pretas_inverte():
    linhas = desenhar_tabuleiro(chess.Board(), chess.BLACK).splitlines()
    assert linhas[0].split() == list("hgfedcba")
    assert linhas[1] == " 1 ♖ ♘ ♗ ♔ ♕ ♗ ♘ ♖ 1"


def test_ascii():
    linhas = desenhar_tabuleiro(chess.Board(), ascii=True).splitlines()
    assert linhas[1] == " 8 r n b q k b n r 8"
    assert linhas[4] == " 5 . . . . . . . . 5"
