"""Chave de posição usada para buscar erros na memória.

É o FEN sem os dois contadores de lance: peças, vez, roque e en passant.
Assim, a mesma posição alcançada por ordens de lance diferentes gera a mesma chave.
Use sempre esta função; nunca monte a chave à mão.
"""

from __future__ import annotations

import chess


def chave_posicao(tabuleiro: chess.Board) -> str:
    # O python-chess só escreve a casa de en passant quando a captura é legal,
    # então posições iguais na prática não ficam com chaves diferentes por causa dela.
    return " ".join(tabuleiro.fen().split()[:4])
