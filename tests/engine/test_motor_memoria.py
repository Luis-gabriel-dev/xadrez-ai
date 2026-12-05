"""O motor consulta a memória: descarta erros graves e penaliza os outros."""

import random

import chess
import pytest

from xadrez3d.engine.motor import escolher_lance, filtrar_pela_memoria
from xadrez3d.engine.niveis import ParametrosForca
from xadrez3d.memory.banco import ErroMemorizado
from xadrez3d.memory.chave import chave_posicao

M = chess.Move.from_uci

# Dxd5?? perde a dama para exd5. Com profundidade 1 e sem quiescência, o motor "guloso"
# só vê o peão ganho e cai na armadilha. É o erro que a memória precisa corrigir.
ARMADILHA = "4k3/8/4p3/3p4/8/8/8/3QK3 w - - 0 1"
GULOSO = ParametrosForca(profundidade=1, profundidade_quiescencia=0)


class MemoriaFalsa:
    def __init__(self, erros: dict[str, list[ErroMemorizado]] | None = None) -> None:
        self.erros = erros or {}
        self.consultas: list[str] = []

    def erros_na_posicao(self, chave: str) -> list[ErroMemorizado]:
        self.consultas.append(chave)
        return self.erros.get(chave, [])


def erro(lance: str, perda: int, categoria: str) -> ErroMemorizado:
    return ErroMemorizado(M(lance), None, perda, categoria, "peca_pendurada", 1)


def test_sem_memoria_o_guloso_cai_na_armadilha():
    assert escolher_lance(chess.Board(ARMADILHA), GULOSO) == M("d1d5")


def test_erro_grave_conhecido_e_descartado():
    b = chess.Board(ARMADILHA)
    mem = MemoriaFalsa({chave_posicao(b): [erro("d1d5", 900, "erro_grave")]})
    lance = escolher_lance(b, GULOSO, memoria=mem)
    assert lance != M("d1d5")
    assert mem.consultas == [chave_posicao(b)]


def test_lance_aleatorio_tambem_respeita_a_memoria():
    b = chess.Board(ARMADILHA)
    sempre_aleatorio = ParametrosForca(profundidade=1, chance_aleatorio=1.0)
    graves = [erro(m.uci(), 900, "erro_grave") for m in b.legal_moves if m != M("e1e2")]
    mem = MemoriaFalsa({chave_posicao(b): graves})
    for seed in range(10):
        assert escolher_lance(b, sempre_aleatorio, random.Random(seed), mem) == M("e1e2")


def test_se_todos_sao_graves_nenhum_e_descartado():
    b = chess.Board(ARMADILHA)
    graves = [erro(m.uci(), 900, "erro_grave") for m in b.legal_moves]
    permitidos, _ = filtrar_pela_memoria(
        b, list(b.legal_moves), MemoriaFalsa({chave_posicao(b): graves})
    )
    assert set(permitidos) == set(b.legal_moves)


def test_erro_nao_grave_recebe_penalidade_e_muda_a_escolha():
    b = chess.Board(ARMADILHA)
    # Mesmo sem descartar, uma penalidade grande o bastante tira Dxd5 da frente.
    mem = MemoriaFalsa({chave_posicao(b): [erro("d1d5", 299, "erro")]})
    permitidos, penalidades = filtrar_pela_memoria(b, list(b.legal_moves), mem)
    assert M("d1d5") in permitidos and penalidades == {M("d1d5"): 299}
    assert escolher_lance(b, GULOSO, memoria=mem) != M("d1d5")


def test_penalidade_pequena_nao_impede_lance_muito_melhor():
    # Mate em 1 é sempre jogado, mesmo marcado na memória (mate nunca é erro de verdade).
    b = chess.Board("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1")
    mem = MemoriaFalsa({chave_posicao(b): [erro("d1d8", 50, "imprecisao")]})
    assert escolher_lance(b, 4, memoria=mem) == M("d1d8")


def test_memoria_de_outra_posicao_nao_interfere():
    b = chess.Board(ARMADILHA)
    mem = MemoriaFalsa({"outra chave": [erro("d1d5", 900, "erro_grave")]})
    assert escolher_lance(b, GULOSO, memoria=mem) == M("d1d5")


@pytest.mark.parametrize("nivel", [1, 2, 3])
def test_niveis_com_ruido_tambem_obedecem(nivel):
    b = chess.Board(ARMADILHA)
    mem = MemoriaFalsa({chave_posicao(b): [erro("d1d5", 900, "erro_grave")]})
    for seed in range(5):
        assert escolher_lance(b, nivel, random.Random(seed), mem) != M("d1d5")
