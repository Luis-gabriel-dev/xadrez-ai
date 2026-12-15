import chess
import pytest

from xadrez3d.analysis.avaliador import MATE_CP
from xadrez3d.aplicacao.assistente import Assistente, AvaliadorDoMotor
from xadrez3d.config import ConfigIniciante
from xadrez3d.memory.banco import Memoria
from xadrez3d.tutor.tutor import Tutor

from ..analysis.avaliador_falso import AvaliadorFalso
from ..tutor.cliente_falso import ClienteFalso

M = chess.Move.from_uci
FEN_GARFO = "r3k3/8/8/1N6/8/8/8/4K3 w - - 0 1"


@pytest.fixture
def mem():
    with Memoria(":memory:") as m:
        yield m


def criar(avaliador=None, *respostas, memoria=None, **config):
    tutor = Tutor(ClienteFalso(*respostas) if respostas else None)
    return Assistente(
        avaliador or AvaliadorFalso(), tutor, ConfigIniciante(**config), memoria, timeout_llm_s=1
    )


def test_avaliador_do_motor():
    av = AvaliadorDoMotor(profundidade=2, limite_tempo_s=5)
    r = av.avaliar(chess.Board(FEN_GARFO))
    assert r.melhor_lance == M("b5c7")  # o garfo (depois, K+N contra K é empate: nota 0)
    mate = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    r = av.avaliar(mate)
    assert r.melhor_lance == M("a1a8") and r.nota_brancas >= MATE_CP - 1000
    mate.push(M("a1a8"))
    assert av.avaliar(mate).nota_brancas == MATE_CP


def test_dica_sobe_de_nivel_e_fica_na_memoria(mem):
    b = chess.Board()
    av = AvaliadorFalso()
    av.definir(b, 30, "g1f3")
    a = criar(av, memoria=mem)
    d1, d2, d3, d4 = (a.dica(b) for _ in range(4))
    assert d1[0] == "Dica 1 de 3: Olhe para o seu cavalo em g1."
    assert d2[0].startswith("Dica 2 de 3:")
    assert d3[0] == "Dica 3 de 3: Jogue Nf3 (cavalo de g1 para f3)."
    assert d4[0] == d3[0]  # não passa do nível 3
    assert mem.dicas_por_nivel() == {1: 1, 2: 1, 3: 2}

    pid = mem.registrar_partida(pgn="", resultado="*", nivel=1, modo="fixo", cor_ia=chess.BLACK)
    a.ligar_dicas(pid)
    assert mem.dicas_por_nivel(pid) == {1: 1, 2: 1, 3: 2}
    assert a.dica_ids == []


def test_dica_conta_por_posicao():
    b = chess.Board()
    av = AvaliadorFalso()
    av.definir(b, 30, "g1f3")
    a = criar(av)
    a.dica(b)
    outra = chess.Board(FEN_GARFO)
    av.definir(outra, 500, "b5c7")
    assert a.dica(outra)[0].startswith("Dica 1 de 3")


def test_dica_3_com_frase_do_llm():
    b = chess.Board()
    av = AvaliadorFalso()
    av.definir(b, 30, "g1f3")
    a = criar(av, "O cavalo sai para f3 e ajuda a controlar o centro.")
    a.dica(b)
    a.dica(b)
    linhas = a.dica(b)
    assert linhas[-1] == "  O cavalo sai para f3 e ajuda a controlar o centro."


def test_dica_3_descarta_lance_inventado_pelo_llm():
    b = chess.Board()
    av = AvaliadorFalso()
    av.definir(b, 30, "g1f3")
    a = criar(av, "Melhor ainda seria jogar e4 e depois d4.")
    a.dica(b)
    a.dica(b)
    assert a.dica(b) == ["Dica 3 de 3: Jogue Nf3 (cavalo de g1 para f3)."]


def test_sem_melhor_lance_nao_ha_dica():
    assert criar().dica(chess.Board()) == ["Não há dica para esta posição."]


def test_aviso_respeita_a_configuracao():
    b = chess.Board()
    for san in ("e4", "e5", "Qh5", "Nc6"):
        b.push_san(san)
    depois = b.copy()
    depois.push(M("h5f7"))
    av = AvaliadorFalso()
    av.definir(b, 0, "f1c4")
    av.definir(depois, -800, "e8f7")
    assert criar(av).aviso(b, M("h5f7")).startswith("Tem certeza? Esse lance deixa sua dama")
    assert criar(av, avisos=False).aviso(b, M("h5f7")) is None
    assert criar(av).aviso(b, M("f1c4")) is None


def test_taticas_com_e_sem_llm():
    b = chess.Board(FEN_GARFO)
    sem_llm = criar().taticas(b, M("b5c7"), chess.WHITE)
    assert len(sem_llm) == 1 and sem_llm[0].startswith("Boa: garfo!")
    com_llm = criar(None, "Quem sofre o garfo só consegue salvar uma das peças.").taticas(
        b, M("b5c7"), chess.WHITE
    )
    assert com_llm[1] == "  Quem sofre o garfo só consegue salvar uma das peças."
    assert criar().taticas(b, M("b5c7"), chess.BLACK)[0].startswith("Cuidado: garfo!")
    assert criar(taticas=False).taticas(b, M("b5c7"), chess.WHITE) == []


def test_lance_escolhido():
    a = criar()
    b = chess.Board("8/4P1k1/8/8/8/8/6K1/8 w - - 0 1")
    assert a.lance_escolhido(b, chess.E7, chess.E8) == M("e7e8q")
    assert a.lance_escolhido(b, chess.E7, chess.E6) is None
    assert a.lance_escolhido(chess.Board(), chess.G1, chess.F3) == M("g1f3")


def test_explicar_sem_lance_da_ia():
    a = criar()
    assert a.explicar_lance_ia(chess.Board(), chess.BLACK) == ["A IA ainda não jogou."]
    b = chess.Board()
    b.push_san("e4")
    assert a.explicar_lance_ia(b, chess.BLACK) == [
        "O último lance foi seu; a IA ainda não respondeu."
    ]


def test_explicar_lance_bom_da_ia():
    b = chess.Board()
    b.push_san("e4")
    antes = b.copy()
    av = AvaliadorFalso()
    av.definir(antes, 30, "e7e5")
    b.push_san("e5")
    linhas = criar(av).explicar_lance_ia(b, chess.BLACK)
    assert linhas[0].startswith("A IA jogou e5 (")
    assert linhas[0].endswith("Era o melhor lance segundo a análise.")


def test_explicar_erro_da_ia_usa_o_melhor_lance():
    b = chess.Board("4k3/8/8/3p4/8/8/8/4KB2 w - - 0 1")
    antes = b.copy()
    av = AvaliadorFalso()
    av.definir(antes, 0, "f1d3")
    b.push(M("f1c4"))
    av.definir(b, -320, "d5c4")
    linhas = criar(av).explicar_lance_ia(b, chess.WHITE)
    assert linhas[0] == "A IA jogou Bc4, e não foi um bom lance:"
    assert "Bd3" in linhas[1]  # o texto padrão cita o melhor lance da análise


def test_dica_para_quem_clica():
    b = chess.Board()
    av = AvaliadorFalso()
    av.definir(b, 30, "g1f3")
    a = criar(av)
    assert a.dica(b, digitando=False)[1] == "(Clique em Dica de novo para uma dica maior.)"
    assert a.dica(b, digitando=False)[1] == "(Mais um clique em Dica mostra o lance.)"
