"""Casas do tabuleiro <-> posições na cena 3D do Ursina.

O que se move em cada lance (roque, en passant) está em `aplicacao/movimentos.py`.

A casa a1 fica em (0, 0, 0) e a h8 em (7, 0, 7): a coluna vai no eixo x e a fileira no
eixo z. Jogar de pretas só gira a câmera; as coordenadas nunca mudam.
"""

from __future__ import annotations

import chess

CENTRO = (3.5, 0.0, 3.5)
"""O meio do tabuleiro, para onde a câmera olha."""


def casa_para_pos(casa: chess.Square) -> tuple[float, float, float]:
    return (float(chess.square_file(casa)), 0.0, float(chess.square_rank(casa)))


def pos_para_casa(x: float, z: float) -> chess.Square | None:
    """A casa que contém o ponto (x, z), ou None fora do tabuleiro."""
    coluna, fileira = round(x), round(z)
    if 0 <= coluna <= 7 and 0 <= fileira <= 7:
        return chess.square(coluna, fileira)
    return None
