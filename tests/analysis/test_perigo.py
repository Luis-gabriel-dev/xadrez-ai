import chess

from xadrez3d.analysis.avaliador import MATE_CP
from xadrez3d.analysis.perigo import perigo_do_lance, perigo_por_regras

from .avaliador_falso import AvaliadorFalso

M = chess.Move.from_uci


def tabuleiro_com(*sans: str, fen: str | None = None) -> chess.Board:
    b = chess.Board(fen) if fen else chess.Board()
    for san in sans:
        b.push_san(san)
    return b


def test_dama_pendurada_em_f7():
    b = tabuleiro_com("e4", "e5", "Qh5", "Nc6")
    perigo = perigo_por_regras(b, M("h5f7"))
    assert perigo is not None
    assert perigo.tipo == "peca_pendurada"
    assert perigo.casa == chess.F7 and perigo.peca == chess.QUEEN
    assert perigo.resposta == M("e8f7")


def test_mate_do_louco_e_avisado():
    b = tabuleiro_com("f3", "e5")
    perigo = perigo_por_regras(b, M("g2g4"))
    assert perigo is not None
    assert perigo.tipo == "mate_permitido"
    assert perigo.resposta == M("d8h4")


def test_lances_normais_nao_avisam():
    b = chess.Board()
    for uci in ("e2e4", "g1f3", "d2d4", "b1c3"):
        assert perigo_por_regras(b, M(uci)) is None


def test_troca_ruim_torre_por_peao():
    b = chess.Board("7k/8/3p4/8/5P2/8/8/4RK2 w - - 0 1")
    perigo = perigo_por_regras(b, M("e1e5"))
    assert perigo is not None
    assert perigo.tipo == "troca_ruim"
    assert perigo.casa == chess.E5 and perigo.resposta == M("d6e5")


def test_troca_equilibrada_nao_avisa():
    # Cavalo captura cavalo defendido: perde o cavalo, mas ganhou outro.
    b = chess.Board("4k3/8/2p5/3n4/8/4N3/8/4K3 w - - 0 1")
    assert perigo_por_regras(b, M("e3d5")) is None


def test_lance_que_da_mate_nao_avisa():
    b = tabuleiro_com("e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6")
    assert perigo_por_regras(b, M("h5f7")) is None


def test_avaliador_desfaz_falso_alarme():
    # As regras veem a dama pendurada, mas se a análise diz que o lance não perde nada,
    # não há aviso (um sacrifício que funciona).
    b = tabuleiro_com("e4", "e5", "Qh5", "Nc6")
    av = AvaliadorFalso()
    av.definir(b, 0, "h5f7")
    assert perigo_do_lance(b, M("h5f7"), av) is None


def test_avaliador_confirma_e_mede_a_perda():
    b = tabuleiro_com("e4", "e5", "Qh5", "Nc6")
    depois = b.copy()
    depois.push(M("h5f7"))
    av = AvaliadorFalso()
    av.definir(b, 0, "f1c4")
    av.definir(depois, -800, "e8f7")
    perigo = perigo_do_lance(b, M("h5f7"), av, limiar_cp=200)
    assert perigo is not None
    assert perigo.tipo == "peca_pendurada"
    assert perigo.casa == chess.F7 and perigo.perda_cp == 800


def test_perda_abaixo_do_limiar_nao_avisa():
    b = chess.Board()
    depois = b.copy()
    depois.push(M("a2a4"))
    av = AvaliadorFalso()
    av.definir(b, 30, "e2e4")
    av.definir(depois, -20, None)
    assert perigo_do_lance(b, M("a2a4"), av, limiar_cp=200) is None


def test_perda_posicional_grande_avisa_sem_peca():
    b = chess.Board()
    depois = b.copy()
    depois.push(M("a2a4"))
    av = AvaliadorFalso()
    av.definir(b, 30, "e2e4")
    av.definir(depois, -300, None)
    perigo = perigo_do_lance(b, M("a2a4"), av, limiar_cp=200)
    assert perigo is not None
    assert perigo.tipo == "posicional" and perigo.casa is None and perigo.perda_cp == 330


def test_mate_nao_visto_nao_vira_aviso():
    # Deixar passar o mate não é perigo: avisar seria dar a dica sem o jogador pedir.
    b = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    depois = b.copy()
    depois.push(M("g1f1"))
    av = AvaliadorFalso()
    av.definir(b, MATE_CP - 1, "a1a8")
    av.definir(depois, 500, None)
    assert perigo_do_lance(b, M("g1f1"), av) is None


def test_mate_permitido_pelo_avaliador():
    b = tabuleiro_com("f3", "e5")
    depois = b.copy()
    depois.push(M("g2g4"))
    av = AvaliadorFalso()
    av.definir(b, -50, "e2e4")
    av.definir(depois, -(MATE_CP - 1), "d8h4")
    perigo = perigo_do_lance(b, M("g2g4"), av)
    assert perigo is not None
    assert perigo.tipo == "mate_permitido" and perigo.resposta == M("d8h4")
