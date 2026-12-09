import chess
import pytest

from xadrez3d.tutor.glossario import VERBETES, buscar, linhas_verbete, lista_de_termos


@pytest.mark.parametrize("verbete", VERBETES, ids=lambda v: v.chave)
def test_exemplo_valido_e_lance_legal(verbete):
    b = chess.Board(verbete.fen)
    assert b.is_valid(), verbete.chave
    assert chess.Move.from_uci(verbete.lance) in b.legal_moves


def test_exemplos_mostram_a_jogada_certa():
    def depois(chave):
        v = buscar(chave)
        b = chess.Board(v.fen)
        lance = chess.Move.from_uci(v.lance)
        return b, lance

    b, lance = depois("roque")
    assert b.is_castling(lance)
    b, lance = depois("en passant")
    assert b.is_en_passant(lance)
    b, lance = depois("promocao")
    assert lance.promotion == chess.QUEEN
    b, lance = depois("xeque")
    assert b.gives_check(lance)
    b, lance = depois("xeque-mate")
    b.push(lance)
    assert b.is_checkmate()
    b, lance = depois("afogamento")
    b.push(lance)
    assert b.is_stalemate()


@pytest.mark.parametrize("termo", ["roque", "Roque", "en passant", "en-passant", "promoção"])
def test_busca_sem_ligar_para_acento_e_caixa(termo):
    assert buscar(termo) is not None


def test_termo_desconhecido():
    assert buscar("gambito do rei") is None


def test_linhas_do_verbete():
    linhas = linhas_verbete(buscar("roque"))
    assert linhas[0].startswith("Roque: ")
    assert linhas[1] == "Exemplo: brancas jogam O-O."
    assert linhas[-1] == "Para praticar: xadrez --exemplo roque"


def test_lista_de_termos_tem_todos():
    lista = lista_de_termos()
    for v in VERBETES:
        assert v.nome in lista
