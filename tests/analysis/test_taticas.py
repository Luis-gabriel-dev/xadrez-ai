import chess
import pytest

from xadrez3d.analysis.taticas import taticas_do_lance
from xadrez3d.tutor.glossario import VERBETES

M = chess.Move.from_uci


def tipos(fen: str, uci: str) -> list[str]:
    return [t.tipo for t in taticas_do_lance(chess.Board(fen), M(uci))]


def test_garfo_de_cavalo():
    b = chess.Board("r3k3/8/8/1N6/8/8/8/4K3 w - - 0 1")
    [t] = taticas_do_lance(b, M("b5c7"))
    assert t.tipo == "garfo" and t.cor == chess.WHITE
    assert t.atacante == chess.C7
    assert set(t.alvos) == {chess.E8, chess.A8}


def test_cravada_absoluta():
    b = chess.Board("4k3/8/2n5/8/8/8/8/4KB2 w - - 0 1")
    [t] = taticas_do_lance(b, M("f1b5"))
    assert t.tipo == "cravada"
    assert t.alvos == (chess.C6, chess.E8)


def test_espeto_rei_e_dama():
    b = chess.Board("4q3/8/8/4k3/8/8/8/R5K1 w - - 0 1")
    [t] = taticas_do_lance(b, M("a1e1"))
    assert t.tipo == "espeto"
    assert t.alvos == (chess.E5, chess.E8)


def test_ataque_descoberto():
    b = chess.Board("4k3/4q3/8/8/4N3/8/8/4R1K1 w - - 0 1")
    ts = taticas_do_lance(b, M("e4c5"))
    descoberto = [t for t in ts if t.tipo == "ataque_descoberto"]
    assert descoberto and descoberto[0].atacante == chess.E1
    assert chess.E7 in descoberto[0].alvos


def test_lances_calmos_sem_tatica():
    b = chess.Board()
    for uci in ("e2e4", "g1f3", "d2d4"):
        assert taticas_do_lance(b, M(uci)) == []


def test_garfo_numa_casa_onde_o_cavalo_morre_de_graca_nao_conta():
    # O cavalo em c7 ataca rei e torre, mas a dama de d8 o captura sem perder nada.
    assert tipos("r2qk3/8/8/1N6/8/8/8/4K3 w - - 0 1", "b5c7") == []


def test_lance_que_da_mate_nao_aponta_tatica():
    b = chess.Board()
    for san in ("e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6"):
        b.push_san(san)
    assert taticas_do_lance(b, M("h5f7")) == []


def test_tatica_das_pretas_tem_a_cor_certa():
    b = chess.Board("4k3/8/8/8/1n6/8/8/R3K3 b - - 0 1")
    [t] = taticas_do_lance(b, M("b4c2"))
    assert t.tipo == "garfo" and t.cor == chess.BLACK


@pytest.mark.parametrize(
    "verbete",
    [v for v in VERBETES if v.chave in ("garfo", "cravada", "espeto", "ataque_descoberto")],
)
def test_exemplos_do_glossario_mostram_a_propria_tatica(verbete):
    assert verbete.chave in tipos(verbete.fen, verbete.lance)
