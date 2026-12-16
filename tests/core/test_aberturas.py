import chess
import pytest

from xadrez3d.core.aberturas import Livro, carregar_livro, ler_linhas, livro_padrao
from xadrez3d.core.partida import Partida


def _tabuleiro(sans: str, fen: str | None = None) -> chess.Board:
    b = chess.Board(fen) if fen else chess.Board()
    for san in sans.split():
        b.push_san(san)
    return b


def test_livro_do_projeto_carrega_e_todas_as_linhas_sao_legais():
    livro = carregar_livro()  # levanta ValueError se algum lance for ilegal
    assert len(livro) >= 100
    assert all(linha.nome and linha.lances for linha in livro.linhas)


def test_linha_com_lance_ilegal_aponta_o_numero_da_linha():
    with pytest.raises(ValueError, match="linha 3"):
        ler_linhas("# comentário\nBoa\te4 e5\nRuim\te4 e4\n")


def test_linha_sem_tab_e_recusada():
    with pytest.raises(ValueError, match="linha 1"):
        ler_linhas("Sem tab e4 e5\n")


def test_comentarios_e_linhas_vazias_sao_ignorados():
    linhas = ler_linhas("# a\n\nItaliana\te4 e5 Nf3 Nc6 Bc4\n")
    assert [linha.nome for linha in linhas] == ["Italiana"]


def test_lances_da_posicao_inicial_tem_pesos():
    lances = livro_padrao().lances(chess.Board())
    sans = {chess.Board().san(m): n for m, n in lances.items()}
    assert {"e4", "d4", "c4", "Nf3"} <= set(sans)
    assert sans["e4"] > sans["c4"]


def test_posicao_fora_do_livro_nao_tem_lances():
    assert livro_padrao().lances(_tabuleiro("a3 h6 h3 a6")) == {}


@pytest.mark.parametrize(
    "sans,nome",
    [
        ("e4 c5", "Defesa Siciliana"),
        ("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6", "Defesa Siciliana, Variante Najdorf"),
        ("e4 e5 Nf3 Nc6 Bb5 a6", "Abertura Espanhola, Defesa Morphy"),
        ("d4 d5 c4 e6", "Gambito da Dama Recusado"),
        ("d4 Nf6 c4 e6 Nc3 Bb4", "Defesa Nimzo-Índia"),
        ("c4", "Abertura Inglesa"),
    ],
)
def test_nome_da_abertura(sans, nome):
    assert livro_padrao().nome(_tabuleiro(sans)) == nome


def test_nome_continua_depois_de_sair_do_livro():
    b = _tabuleiro("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 h3 h6 a3")
    assert livro_padrao().nome(b) == "Defesa Siciliana, Variante Najdorf"


def test_transposicao_tem_o_mesmo_nome():
    # Duas ordens diferentes chegam ao mesmo Sistema Londres.
    a = _tabuleiro("d4 d5 Bf4 Nf6 e3 e6 Nf3 c5 c3 Nc6 Nbd2")
    b = _tabuleiro("d4 Nf6 Bf4 d5 e3 e6 Nf3 c5 c3 Nc6 Nbd2")
    assert a.board_fen() == b.board_fen()
    assert livro_padrao().nome(a) == livro_padrao().nome(b) == "Sistema Londres"


def test_sem_lances_ou_fora_do_livro_nao_tem_nome():
    assert livro_padrao().nome(chess.Board()) is None
    assert livro_padrao().nome(_tabuleiro("a3")) is None
    assert livro_padrao().nome(chess.Board("8/8/8/4k3/8/8/8/3QK3 w - - 0 1")) is None


def test_nome_vale_a_primeira_linha_que_da_nome_a_posicao():
    livro = Livro(ler_linhas("Primeiro\te4 e5\nSegundo\te4 e5\n"))
    assert livro.nome(_tabuleiro("e4 e5")) == "Primeiro"
    assert livro.lances(_tabuleiro("e4")) == {chess.Move.from_uci("e7e5"): 2}


def test_pgn_tem_o_nome_da_abertura():
    p = Partida()
    for san in "e4 c5 Nf3".split():
        p.fazer_lance(p.tabuleiro.parse_san(san))
    assert '[Opening "Defesa Siciliana"]' in p.pgn()


def test_pgn_sem_abertura_conhecida_nao_tem_o_cabecalho():
    p = Partida()
    p.fazer_lance(chess.Move.from_uci("a2a3"))
    assert "Opening" not in p.pgn()
