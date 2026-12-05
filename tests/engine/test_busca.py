import chess
import pytest

from xadrez3d.engine.busca import MATE, buscar, e_mate

# Posições de mate verificadas com o Stockfish 19 (profundidade 22).
MATE_EM_1 = [
    ("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", "h5f7"),
    ("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "d1d8"),
    ("k7/pp6/8/8/8/8/8/K2Q4 w - - 0 1", "d1d8"),
]
# Mate em 2 com solução única.
MATE_EM_2 = [
    ("7k/8/5K2/8/8/8/8/6R1 w - - 0 1", "f6f7"),  # lance quieto do rei
    ("6r1/8/8/8/8/5k2/8/7K b - - 0 1", "f3f2"),  # o mesmo, com as pretas
    ("r1bk3r/ppp2Qpp/2n5/3p4/8/8/PPP2PPP/R1B1K2R w KQ - 0 1", "c1g5"),  # Bg5+
]


@pytest.mark.parametrize("fen,lance", MATE_EM_1)
def test_acha_mate_em_1(fen, lance):
    r = buscar(chess.Board(fen), 2)
    assert r.melhor.uci() == lance
    assert r.nota == MATE - 1


@pytest.mark.parametrize("fen,lance", MATE_EM_2)
def test_acha_mate_em_2(fen, lance):
    r = buscar(chess.Board(fen), 4)
    assert r.melhor.uci() == lance
    assert r.nota == MATE - 3  # mate no 3º meio-lance


def test_ve_que_vai_levar_mate():
    # As pretas só têm Kg8, e depois vem Ra8#.
    b = chess.Board("7k/8/6K1/8/8/8/8/R7 b - - 0 1")
    r = buscar(b, 3)
    assert e_mate(r.nota) and r.nota < 0


def test_afogamento_vale_zero_e_evitado_quando_ganhando():
    # Brancas com dama a mais: Qg6?? afoga; o motor não deve escolher isso.
    b = chess.Board("7k/8/5K2/8/8/8/8/6Q1 w - - 0 1")
    r = buscar(b, 3)
    b.push(r.melhor)
    assert not b.is_stalemate()


def test_captura_peca_pendurada():
    # Dama preta pendurada em d5; o cavalo de c3 pode capturá-la.
    b = chess.Board("rnb1kbnr/pppp1ppp/8/3qp3/8/2N5/PPPP1PPP/R1BQKBNR w KQkq - 0 3")
    assert buscar(b, 2).melhor.uci() == "c3d5"


def test_quiescencia_evita_captura_envenenada():
    # Dxd5?? perde a dama para o peão de e6. Com profundidade 1, só a quiescência vê isso.
    b = chess.Board("4k3/8/4p3/3p4/8/8/8/3QK3 w - - 0 1")
    assert buscar(b, 1).melhor.uci() != "d1d5"


def test_nao_altera_o_tabuleiro():
    b = chess.Board()
    b.push_san("e4")
    antes = (b.fen(), list(b.move_stack))
    buscar(b, 3)
    assert (b.fen(), list(b.move_stack)) == antes


def test_restringe_lances_da_raiz():
    b = chess.Board()
    r = buscar(b, 2, lances=[chess.Move.from_uci("a2a3")])
    assert r.melhor.uci() == "a2a3"


def test_limite_de_tempo_devolve_lance_valido():
    b = chess.Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1")
    r = buscar(b, 20, limite_tempo_s=0.3)
    assert r.melhor in b.legal_moves
    assert 1 <= r.profundidade < 20
    assert r.tempo_s < 3


def test_margem_da_nota_exata_aos_lances_proximos():
    b = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
    exata = {m: buscar(b, 2, lances=[m]).nota for m in b.legal_moves}
    com = buscar(b, 2, margem_cp=10_000)
    sem = buscar(b, 2)
    # Com margem enorme, todas as notas são exatas.
    assert com.notas == exata
    # Sem margem, a do melhor é exata e as outras são limites superiores.
    assert sem.nota == max(exata.values())
    assert all(sem.notas[m] >= exata[m] for m in exata)


def test_sem_lances_levanta_erro():
    with pytest.raises(ValueError):
        buscar(chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"), 2)


# Casos achados na revisão: empates na última camada da busca.


def test_profundidade_1_ve_afogamento():
    # Kd5?? afoga o rei preto em a8. Antes, a quiescência contava a dama a mais.
    b = chess.Board("k7/2Q5/8/8/4K3/8/8/8 w - - 0 1")
    r = buscar(b, 1)
    b.push(r.melhor)
    assert not b.is_stalemate()
    assert r.notas[chess.Move.from_uci("e4d5")] == 0


def test_profundidade_1_ve_repeticao():
    # Com dama e torre a mais, Kf3 repetiria a posição pela 3ª vez e empataria.
    b = chess.Board("4R3/8/7Q/8/8/k4K2/8/8 b - - 1 1")
    for u in ("a3b4", "f3g4", "b4a3", "g4f3", "a3b4", "f3g4", "b4a3"):
        b.push_uci(u)
    r = buscar(b, 1)
    assert r.melhor != chess.Move.from_uci("g4f3")
    assert r.notas[chess.Move.from_uci("g4f3")] == 0


def test_mate_vale_mais_que_regra_dos_50_lances():
    # O lance que dá mate também completa os 100 meios-lances: vale o mate.
    b = chess.Board("7k/8/6K1/8/8/8/8/R7 w - - 99 80")
    r = buscar(b, 2)
    assert r.melhor == chess.Move.from_uci("a1a8")
    assert e_mate(r.nota) and r.nota > 0
