"""Prova de que a IA aprende: erra, a análise grava o erro, e na mesma posição ela muda.

Uma versão usa um avaliador falso (roda sempre); a outra usa o Stockfish de verdade.
"""

import chess
import pytest

from xadrez3d.analysis.avaliador import AvaliadorStockfish
from xadrez3d.analysis.pos_partida import registrar_e_analisar
from xadrez3d.config import carregar_config
from xadrez3d.core.partida import Partida
from xadrez3d.engine.motor import escolher_lance
from xadrez3d.engine.niveis import ParametrosForca
from xadrez3d.memory.banco import Memoria

from .avaliador_falso import AvaliadorFalso

M = chess.Move.from_uci
ARMADILHA = "4k3/8/4p3/3p4/8/8/8/3QK3 w - - 0 1"  # Dxd5?? exd5
GULOSO = ParametrosForca(profundidade=1, profundidade_quiescencia=0)


def jogar_contra_si(memoria: Memoria) -> Partida:
    """A IA (brancas, gulosa) joga 1 lance; o adversário responde com a melhor captura."""
    p = Partida(ARMADILHA)
    p.fazer_lance(escolher_lance(p.tabuleiro, GULOSO, memoria=memoria))
    p.fazer_lance(escolher_lance(p.tabuleiro, 4))
    return p


def ciclo(memoria: Memoria, avaliador) -> tuple[chess.Move, chess.Move]:
    primeira = jogar_contra_si(memoria)
    registrar_e_analisar(
        memoria,
        primeira.tabuleiro,
        pgn=primeira.pgn(),
        resultado="*",
        nivel=1,
        modo="aprende",
        cor_ia=chess.WHITE,
        avaliador=avaliador,
    )
    segunda = jogar_contra_si(memoria)
    return primeira.lances[0], segunda.lances[0]


def test_ia_aprende_com_avaliador_falso():
    av = AvaliadorFalso()
    av.definir(chess.Board(ARMADILHA), 150, "e1e2")
    av.definir(chess.Board("4k3/8/4p3/3Q4/8/8/8/4K3 b - - 0 1"), -800, "e6d5")
    with Memoria(":memory:") as mem:
        antes, depois = ciclo(mem, av)
        assert antes == M("d1d5")
        assert depois != M("d1d5")
        [s] = mem.estatisticas()
        assert s.erros_graves == 1


STOCKFISH = carregar_config().stockfish.caminho


@pytest.mark.stockfish
@pytest.mark.skipif(not STOCKFISH.exists(), reason="Stockfish não encontrado")
def test_ia_aprende_com_stockfish():
    with Memoria(":memory:") as mem, AvaliadorStockfish(STOCKFISH, profundidade=12) as av:
        antes, depois = ciclo(mem, av)
        assert antes == M("d1d5")
        assert depois != M("d1d5")
        [erro] = mem.erros_na_posicao(" ".join(chess.Board(ARMADILHA).fen().split()[:4]))
        assert erro.grave and erro.tipo == "peca_pendurada"
