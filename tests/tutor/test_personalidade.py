import chess

from xadrez3d.memory.banco import Memoria, RegistroErro
from xadrez3d.memory.chave import chave_posicao
from xadrez3d.tutor.personalidade import Personalidade
from xadrez3d.tutor.tutor import Tutor

from .cliente_falso import ClienteFalso

M = chess.Move.from_uci
FEN = "4k3/8/8/3p4/8/8/8/4KB2 w - - 0 1"


def memoria_com_erro(categoria="erro_grave") -> Memoria:
    mem = Memoria(":memory:")
    pid = mem.registrar_partida(pgn="", resultado="*", nivel=1, modo="fixo", cor_ia=chess.WHITE)
    b = chess.Board(FEN)
    mem.registrar_erro(
        pid,
        RegistroErro(chave_posicao(b), FEN, M("f1c4"), M("f1d3"), 320, categoria, "peca_pendurada"),
    )
    return mem


def personalidade(mem, max_comentarios=3):
    cliente = ClienteFalso(padrao="Dessa vez não caio: Bc4 me custou caro, então fui de Bd3.")
    return Personalidade(Tutor(cliente), mem, max_comentarios=max_comentarios), cliente


def test_comenta_quando_evita_erro_conhecido():
    with memoria_com_erro() as mem:
        p, _ = personalidade(mem)
        assert "Bc4" in p.depois_do_lance_da_ia(chess.Board(FEN), M("f1d3"))
        assert p.feitos == 1


def test_nao_comenta_se_repetiu_o_erro_ou_posicao_nova():
    with memoria_com_erro() as mem:
        p, cliente = personalidade(mem)
        assert p.depois_do_lance_da_ia(chess.Board(FEN), M("f1c4")) is None
        assert p.depois_do_lance_da_ia(chess.Board(), M("e2e4")) is None
        assert cliente.chamadas == []


def test_imprecisao_nao_rende_comentario():
    with memoria_com_erro("imprecisao") as mem:
        p, _ = personalidade(mem)
        assert p.depois_do_lance_da_ia(chess.Board(FEN), M("f1d3")) is None


def test_limite_de_comentarios_por_partida():
    with memoria_com_erro() as mem:
        p, cliente = personalidade(mem, max_comentarios=2)
        for _ in range(4):
            p.depois_do_lance_da_ia(chess.Board(FEN), M("f1d3"))
        assert len(cliente.chamadas) == 2 and p.esgotada


def test_inicio_usa_a_licao_mais_recente():
    with Memoria(":memory:") as mem:
        p, cliente = personalidade(mem)
        assert p.inicio("1") is None  # sem lição, sem saudação
        mem.registrar_licao(tipo="garfo_sofrido", texto="Eu costumo cair em garfos.", erro_ids=[1])
        mem.registrar_licao(tipo="peca_pendurada", texto="Eu costumo soltar bispos.", erro_ids=[2])
        cliente.padrao = "Olá! Treino para não soltar bispos."
        assert p.inicio("1") == "Olá! Treino para não soltar bispos."
        assert "Eu costumo soltar bispos." in cliente.chamadas[0]["prompt"]
