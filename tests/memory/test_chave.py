import chess

from xadrez3d.memory.chave import chave_posicao


def depois_de(*sans: str) -> chess.Board:
    b = chess.Board()
    for s in sans:
        b.push_san(s)
    return b


def test_ordens_diferentes_mesma_chave():
    a = depois_de("Nf3", "Nf6", "g3", "g6")
    b = depois_de("g3", "g6", "Nf3", "Nf6")
    assert a.fen() != b.fen() or True  # FENs podem até coincidir; a chave tem que coincidir
    assert chave_posicao(a) == chave_posicao(b)


def test_ignora_contadores_de_lance():
    a = chess.Board("4k3/8/8/8/8/8/8/R3K3 w Q - 0 1")
    b = chess.Board("4k3/8/8/8/8/8/8/R3K3 w Q - 37 80")
    assert chave_posicao(a) == chave_posicao(b)


def test_vez_e_roque_diferenciam():
    brancas = chess.Board("4k3/8/8/8/8/8/8/R3K3 w Q - 0 1")
    pretas = chess.Board("4k3/8/8/8/8/8/8/R3K3 b Q - 0 1")
    sem_roque = chess.Board("4k3/8/8/8/8/8/8/R3K3 w - - 0 1")
    assert len({chave_posicao(brancas), chave_posicao(pretas), chave_posicao(sem_roque)}) == 3


def test_en_passant_so_conta_quando_possivel():
    # Depois de 1.e4 não há peão preto para capturar en passant: mesma chave que sem a casa.
    a = depois_de("e4")
    b = chess.Board("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")
    assert chave_posicao(a) == chave_posicao(b)
    assert chave_posicao(a).split()[3] == "-"
