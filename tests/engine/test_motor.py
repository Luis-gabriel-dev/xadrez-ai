import random
from dataclasses import replace

import chess
import pytest

from xadrez3d.engine.motor import escolher_lance
from xadrez3d.engine.niveis import NIVEIS, ParametrosForca, parametros_do_nivel

MATE_EM_1 = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
MATE_EM_2 = [
    ("7k/8/5K2/8/8/8/8/6R1 w - - 0 1", "f6f7"),
    ("6r1/8/8/8/8/5k2/8/7K b - - 0 1", "f3f2"),
    ("r1bk3r/ppp2Qpp/2n5/3p4/8/8/PPP2PPP/R1B1K2R w KQ - 0 1", "c1g5"),
]


@pytest.mark.parametrize("fen,lance", MATE_EM_2)
def test_nivel_4_acha_mate_em_2(fen, lance):
    assert escolher_lance(chess.Board(fen), 4).uci() == lance


@pytest.mark.parametrize("seed", range(30))
def test_nivel_1_nunca_perde_mate_em_1(seed):
    lance = escolher_lance(chess.Board(MATE_EM_1), 1, random.Random(seed))
    assert lance.uci() == "h5f7"


@pytest.mark.parametrize("nivel", sorted(NIVEIS))
def test_todos_os_niveis_jogam_lance_legal(nivel):
    b = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
    params = parametros_do_nivel(nivel)
    if params.limite_tempo_s:  # não precisa esperar 5 s no teste
        params = ParametrosForca(params.profundidade, limite_tempo_s=0.5)
    assert escolher_lance(b, params, random.Random(0)) in b.legal_moves


def test_mesma_seed_mesmo_lance():
    b = chess.Board()
    a = [escolher_lance(b, 2, random.Random(7)) for _ in range(3)]
    assert len(set(a)) == 1


def test_nivel_1_varia_com_seeds_diferentes():
    b = chess.Board()
    lances = {escolher_lance(b, 1, random.Random(s)) for s in range(20)}
    assert len(lances) > 2


def test_nivel_4_e_deterministico():
    # A busca do nível 4 não tem sorteio (o livro de aberturas, que tem, fica desligado).
    b = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
    params = replace(NIVEIS[4], lances_livro=0)
    assert escolher_lance(b, params, random.Random(1)) == escolher_lance(
        b, params, random.Random(2)
    )


def test_nivel_4_nao_entrega_a_dama():
    # Dama branca atacada pelo cavalo de f6; o motor precisa tirá-la de lá.
    b = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR w KQkq - 2 3")
    b.push(escolher_lance(b, 4))
    assert b.pieces(chess.QUEEN, chess.WHITE)
    assert not b.is_attacked_by(chess.BLACK, next(iter(b.pieces(chess.QUEEN, chess.WHITE))))


def test_lance_unico_e_jogado_direto():
    b = chess.Board("7k/8/8/8/8/8/6q1/7K w - - 0 1")  # só Kxg2
    assert escolher_lance(b, 4).uci() == "h1g2"


def test_nao_altera_o_tabuleiro():
    b = chess.Board()
    escolher_lance(b, 3, random.Random(0))
    assert b == chess.Board() and not b.move_stack


def test_nivel_invalido():
    with pytest.raises(ValueError):
        escolher_lance(chess.Board(), 9)


def test_niveis_ficam_mais_fortes():
    ps = [NIVEIS[n] for n in sorted(NIVEIS)]
    assert [p.chance_aleatorio for p in ps] == sorted(
        (p.chance_aleatorio for p in ps), reverse=True
    )
    assert [p.ruido_cp for p in ps] == sorted((p.ruido_cp for p in ps), reverse=True)
    assert [p.profundidade for p in ps] == sorted(p.profundidade for p in ps)


@pytest.mark.parametrize(
    "fen", ["8/8/8/4k3/8/8/8/3QK3 w - - 0 1", "8/8/8/4k3/8/8/8/R3K3 w - - 0 1"]
)
def test_nivel_4_converte_final_ganho_contra_defesa_forte(fen):
    # Sem o termo de mop-up, o motor empatava esses finais pela regra dos 50 lances.
    b = chess.Board(fen)
    while not b.is_game_over(claim_draw=True) and len(b.move_stack) < 100:
        b.push(escolher_lance(b, 4))
    assert b.is_checkmate()


def test_ruido_nunca_escolhe_lance_fora_da_margem():
    # Dama branca atacada: h2h4 entrega a dama (-910), mas a busca só sabe que é <= -55.
    # O ruído não pode sortear um lance cuja nota é só um limite superior.
    b = chess.Board("rnbqkb1r/pppp1ppp/5n2/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR w KQkq - 2 3")
    params = ParametrosForca(1, ruido_cp=150, profundidade_quiescencia=2)
    for seed in range(200):
        lance = escolher_lance(b, params, random.Random(seed))
        b.push(lance)
        dama_viva = bool(b.pieces(chess.QUEEN, chess.WHITE))
        perde_dama = dama_viva and any(
            b.is_capture(m) and m.to_square in b.pieces(chess.QUEEN, chess.WHITE)
            for m in b.legal_moves
        )
        b.pop()
        assert not perde_dama, f"seed {seed}: {lance.uci()} deixa a dama ser capturada"
